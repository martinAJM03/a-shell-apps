"""The a-Shell bridge for NexStore, modeled on BariStore's bridge.py (MIT).

NexStore runs inside a-Shell's own process, so Python reaches UIKit and
WebKit through the Objective-C runtime (ctypes) to show the page in a web
view of NexStore's own, in a plain view controller presented full screen
over a-Shell's root controller, pinned above the keyboard layout guide. That
removes a-Shell's navigator bar and lays the page out as an app on iPhone
and iPad. Where that cannot be done it falls back to a-Shell's web view: the
navigator bar is hidden, WebKit's edge swipes are turned off and the history
before the page is cleared. Everything changed is put back on stop.

Public UIKit and WebKit API only, except WKBackForwardList's _clear (looked
for first) for the fallback. Off a device (Linux, tests) there is no runtime
and the bridge does nothing. Device behavior is untested until checked on an
iPhone or iPad.
"""

import collections
import ctypes
import itertools
import os
import sys
import threading

from . import ashell

MAIN_WAIT = 3.0         # seconds a call on the main thread may take; later, the bridge is let go
NAV_AGAIN = 6           # how many times the navigator bar is hidden again (SwiftUI showing it each time)

_id, _sel, _bool, _long, _ulong = (ctypes.c_void_p, ctypes.c_void_p, ctypes.c_bool, ctypes.c_long,
                                    ctypes.c_ulong)
_turn = ctypes.CFUNCTYPE(None, ctypes.c_void_p)         # dispatch_sync_f's work function (its context)
STYLES = {"system": 0, "light": 1, "dark": 2}           # UIUserInterfaceStyle of each theme

# Recent bridge lines, kept in memory for logs; printed to stderr only when NEXSTORE_BRIDGE_LOG is set.
LOGS = collections.deque(maxlen=200)


def _log(text):
    line = "bridge: " + str(text)
    LOGS.append(line)
    if os.environ.get("NEXSTORE_BRIDGE_LOG"):
        try:
            print(line, file=sys.stderr, flush=True)
        except (OSError, ValueError):
            pass


def recent():
    """The last bridge log lines (without the timestamp)."""
    return list(LOGS)


class Missing(Exception):
    """What the bridge needs is not there (a class, a method, the web view)."""


class Runtime:
    """The Objective-C runtime, through ctypes. Each message is sent with its
    own prototype (arm64 needs the exact one)."""

    FRAMEWORKS = ("/System/Library/Frameworks/Foundation.framework/Foundation",
                  "/System/Library/Frameworks/UIKit.framework/UIKit",
                  "/System/Library/Frameworks/WebKit.framework/WebKit")

    def __init__(self):
        self.objc = ctypes.CDLL("/usr/lib/libobjc.A.dylib")
        for path in self.FRAMEWORKS:
            ctypes.CDLL(path)
        o = self.objc
        o.objc_getClass.restype, o.objc_getClass.argtypes = _id, [ctypes.c_char_p]
        o.sel_registerName.restype, o.sel_registerName.argtypes = _sel, [ctypes.c_char_p]
        o.object_getClass.restype, o.object_getClass.argtypes = _id, [_id]
        o.class_getInstanceVariable.restype, o.class_getInstanceVariable.argtypes = _id, [_id, ctypes.c_char_p]
        o.object_getIvar.restype, o.object_getIvar.argtypes = _id, [_id, _id]
        o.class_getInstanceMethod.restype, o.class_getInstanceMethod.argtypes = _id, [_id, _sel]
        o.method_getImplementation.restype, o.method_getImplementation.argtypes = ctypes.c_void_p, [_id]
        o.method_setImplementation.restype, o.method_setImplementation.argtypes = ctypes.c_void_p, [_id, ctypes.c_void_p]
        self.send_at = ctypes.cast(o.objc_msgSend, ctypes.c_void_p).value
        self.protos = {}
        self.stuck = False
        self.jobs = {}                  # the turns waiting for the main thread, by the context they are sent with
        self.keys = itertools.count(1)
        self.dispatch = self.main_queue = self.callback = None

    def cls(self, name):
        c = self.objc.objc_getClass(name.encode())
        if not c:
            raise Missing("no class %s" % name)
        return c

    def sel(self, name):
        return self.objc.sel_registerName(name.encode())

    def send(self, obj, name, *args, restype=_id, argtypes=()):
        """[obj name args…] on this thread."""
        key = (restype, tuple(argtypes))
        fn = self.protos.get(key)
        if fn is None:
            fn = self.protos[key] = ctypes.CFUNCTYPE(restype, _id, _sel, *argtypes)(self.send_at)
        return fn(obj, self.sel(name), *args)

    def responds(self, obj, name):
        return bool(obj) and self.send(obj, "respondsToSelector:", self.sel(name), restype=_bool, argtypes=[_sel])

    def kind_of(self, obj, class_name):
        try:
            return bool(obj) and self.send(obj, "isKindOfClass:", self.cls(class_name), restype=_bool, argtypes=[_id])
        except Missing:
            return False

    def string(self, text):
        return self.send(self.cls("NSString"), "stringWithUTF8String:", text.encode(), argtypes=[ctypes.c_char_p])

    def text(self, obj):
        if not obj:
            return ""
        raw = self.send(obj, "UTF8String", restype=ctypes.c_char_p)
        return raw.decode("utf-8", "replace") if raw else ""

    def ivar(self, obj, name):
        """A stored property of a Swift class made for Objective-C (its ivar)."""
        v = self.objc.class_getInstanceVariable(self.objc.object_getClass(obj), name.encode())
        return self.objc.object_getIvar(obj, v) if v else None

    def items(self, collection):
        """The objects of an NSArray or NSSet."""
        if not collection:
            return []
        if self.responds(collection, "allObjects"):
            collection = self.send(collection, "allObjects")
        n = self.send(collection, "count", restype=_ulong)
        return [self.send(collection, "objectAtIndex:", i, argtypes=[_ulong]) for i in range(n)]

    def pool(self):
        return Pool(self)

    def class_of(self, obj):
        return self.objc.object_getClass(obj)

    def method(self, cls, name):
        """The Method of `cls`'s instance method `name` (its own or inherited), or None."""
        return self.objc.class_getInstanceMethod(cls, self.sel(name)) or None

    def imp(self, method):
        """The address of a Method's implementation."""
        return self.objc.method_getImplementation(method)

    def set_imp(self, method, address):
        self.objc.method_setImplementation(method, address)

    def on_main(self, obj, name, args=(), ret=None):
        """[obj name args…] on the main thread, its answer when `ret` (a
        ctypes scalar type) is given. `args`: (ctypes type, value) each. A
        call that does not come back in MAIN_WAIT leaves the bridge stuck."""
        if self.stuck:
            raise Missing("the main thread did not answer before")
        sel = self.sel(name)
        sig = self.send(obj, "methodSignatureForSelector:", sel, argtypes=[_sel])
        if not sig:
            raise Missing("no method %s" % name)
        inv = self.send(self.cls("NSInvocation"), "invocationWithMethodSignature:", sig, argtypes=[_id])
        self.send(inv, "setTarget:", obj, restype=None, argtypes=[_id])
        self.send(inv, "setSelector:", sel, restype=None, argtypes=[_sel])
        kept = []
        for i, (kind, value) in enumerate(args):
            buf = kind(value)
            kept.append(buf)
            self.send(inv, "setArgument:atIndex:", ctypes.addressof(buf), i + 2, restype=None, argtypes=[_id, _long])
        self.send(inv, "retainArguments", restype=None)
        self.send(inv, "retain")
        done = threading.Event()

        def perform():
            self.send(inv, "performSelectorOnMainThread:withObject:waitUntilDone:", self.sel("invoke"), None, True,
                      restype=None, argtypes=[_sel, _id, _bool])
            done.set()

        threading.Thread(target=perform, daemon=True, name="bridge-main").start()
        if not done.wait(MAIN_WAIT):
            self.stuck = True       # the invocation stays kept: the main thread may still run it
            raise Missing("the main thread did not answer %s" % name)
        try:
            if ret is None:
                return None
            buf = ret()
            self.send(inv, "getReturnValue:", ctypes.addressof(buf), restype=None, argtypes=[_id])
            return buf.value
        finally:
            self.send(inv, "release", restype=None)

    def main(self, fn, late=None, always=False):
        """`fn()` on the main thread, in one turn of it and inside an autorelease pool, so a sequence of calls
        sent with `send` runs together and what it makes lives until it returns; its answer, or what it raised.
        The main thread is asked through dispatch_sync_f from a thread of its own, as `on_main` is, and a turn
        that does not come in MAIN_WAIT leaves the bridge stuck and is not run if the main thread gets to it
        later; one that was running then answers to `late(answer)` there instead (what it made is undone).
        `always`: asked even when the bridge is stuck (NexStore's own view is never left over a-Shell). `fn`
        never takes the bridge's lock: the thread that waits may hold it."""
        if self.stuck and not always:
            raise Missing("the main thread did not answer before")
        self._prepare()
        key = next(self.keys)
        job = self.jobs[key] = Turn(fn)
        job.late = late
        done = threading.Event()

        def ask():
            try:
                self._sync(key)
            finally:
                done.set()

        threading.Thread(target=ask, daemon=True, name="bridge-main").start()
        if not done.wait(MAIN_WAIT):
            self.stuck = True
            job.skip = True
            raise Missing("the main thread did not answer")
        if job.error is not None:
            raise job.error
        return job.answer

    def _prepare(self):
        if self.dispatch is not None:
            return
        try:
            libc = ctypes.CDLL(None)
            queue_at = ctypes.addressof(ctypes.c_char.in_dll(libc, "_dispatch_main_q"))
            dispatch = libc.dispatch_sync_f
        except (OSError, AttributeError, ValueError) as e:
            raise Missing("no dispatch_sync_f (%s)" % e)
        dispatch.restype, dispatch.argtypes = None, [ctypes.c_void_p, ctypes.c_void_p, _turn]
        self.callback = _turn(self._run)
        self.main_queue, self.dispatch = queue_at, dispatch

    def _sync(self, key):
        self.dispatch(self.main_queue, key, self.callback)

    def _run(self, key):
        """The turn `key`, on the main thread; nothing raised into native code."""
        job = self.jobs.pop(key, None)
        if job is None or job.skip:
            return
        try:
            with self.pool():
                job.answer = job.fn()
                if job.skip and job.late is not None:
                    job.late(job.answer)        # the caller gave up while it ran
        except BaseException as e:
            job.error = e


class Turn:
    """What `Runtime.main` waits for."""

    def __init__(self, fn):
        self.fn, self.answer, self.error, self.skip, self.late = fn, None, None, False, None


class Pool:
    """An autorelease pool around what one call of the bridge makes."""

    def __init__(self, rt):
        self.rt = rt

    def __enter__(self):
        self.pool = self.rt.send(self.rt.send(self.rt.cls("NSAutoreleasePool"), "alloc"), "init")
        return self

    def __exit__(self, *exc):
        self.rt.send(self.pool, "drain", restype=None)


def context():
    """This thread's a-Shell window (its scene session's identifier), from
    ios_system's context, which a-Shell sets for a command's own thread
    (SceneDelegate.swift); "" elsewhere (one of Python's threads, off a device)."""
    if not ashell.is_ashell():
        return ""
    try:
        get = ctypes.CDLL(None).ios_getContext
    except (OSError, AttributeError):
        return ""
    get.restype, get.argtypes = ctypes.c_void_p, []
    at = get()
    return ctypes.string_at(at).decode("utf-8", "replace") if at else ""


class View:
    """A web view that shows the page, as the bridge changed it."""

    def __init__(self, web_view):
        self.web_view = web_view        # retained while kept
        self.nav = None                 # the navigation controller whose bar is hidden (retained)
        self.nav_again = 0
        self.edge_off = False           # WebKit's swipes at the edges turned off


BOTTOM = 4          # NSLayoutAttributeBottom


class Own:
    """NexStore's own view: the view controller that is presented, its web view
    (both retained while kept) and the window it is in (its scene session's identifier)."""

    def __init__(self, vc, wv, window, pinned=False):
        self.pinned = pinned            # its bottom is the screen's (fit)
        self.vc, self.wv, self.window = vc, wv, window


class Bridge:
    """What the bridge changed in a-Shell, to put it back. `on`: it holds
    the web views that show the page, or NexStore's own."""

    def __init__(self, runtime=None):
        self.rt = runtime
        self.lock = threading.RLock()
        self.on = False
        self.views = []
        self.page_url = ""
        self.given_up = False           # a step failed: a-Shell is left as it is
        self.own = None                 # NexStore's own view (Own)

    @classmethod
    def make(cls, own=None):
        """The bridge where it can be (a-Shell on iOS), else one that does nothing. `own`: the view an update's
        last build handed over (`hand_over`), which this one keeps now."""
        if not ashell.is_ashell():
            return cls(None)
        try:
            bridge = cls(Runtime())
        except (OSError, AttributeError, Missing) as e:
            _log("no Objective-C runtime (%s): the page goes on alone" % e)
            if own:
                own["close"]()
            return cls(None)
        if own:
            bridge.own, bridge.on = Own(own["vc"], own["wv"], own["window"], own.get("pinned", False)), True
        return bridge

    def state(self):
        """For the page (its `bridge`): whether it holds the page's web views
        (`own`: NexStore's own; `pinned`: `fit`), and whether the edges are its own swipe."""
        mine = self.own is not None
        return {"on": self.on, "own": mine, "pinned": mine and self.own.pinned,
                "edges": self.on and (mine or all(v.edge_off for v in self.views))}

    def _bar(self):
        """Whether a-Shell's navigator bar is hidden on every web view held (NexStore's own has none)."""
        return self.on and (self.own is not None or all(v.nav is not None for v in self.views))

    # ------------------------------------------------------------ the web views
    def start(self, page_url):
        """Turns WebKit's swipes off and hides the navigator bar on each web
        view that shows `page_url`, those it did not yet, and answers whether
        it holds them (NexStore's own view is always held). Asked again as the
        page loads and comes in front (another window may show it now). A step
        that fails puts everything back, for good."""
        if self.rt is None:
            return False
        if self.own is not None:        # a-Shell's browsers were blanked as it came (`present`)
            return True
        if self.given_up:
            return False
        with self.lock:
            self.page_url = page_url
            try:
                with self.rt.pool():
                    found = self._find_web_views()
                    if not found and not self.views and self.own is None:
                        return False        # not shown yet: asked again
                    for wv in found:
                        view = next((v for v in self.views if v.web_view == wv), None)
                        if view is None:
                            view = self._take(wv)
                        self._hide_nav(view)
                if not self.on:
                    _log("on%s" % (" (navigator bar hidden)" if self._bar() else ""))
                self.on = True
                return True
            except Exception as e:      # a runtime that is not as read: never a crash of NexStore
                _log("could not start (%s): a-Shell is left as it is" % e)
                self.given_up = True
                self._undo()
                return False

    def _find_web_views(self):
        """Each window's browser (SceneDelegate's `webView`) that shows the
        page: asked on the main thread whether its address is the page's."""
        rt = self.rt
        app = rt.send(rt.cls("UIApplication"), "sharedApplication")
        shows = self._shows(self.page_url)
        out = []
        for scene in rt.items(rt.send(app, "connectedScenes")):
            wv = self._browser(scene)
            if wv and rt.on_main(shows, "evaluateWithObject:", [(_id, wv)], ret=_bool):
                out.append(wv)
        return out

    def _predicate(self, text):
        return self.rt.send(self.rt.cls("NSPredicate"), "predicateWithFormat:", self.rt.string(text), argtypes=[_id])

    def _shows(self, url):
        """A predicate that answers whether a web view's address is the page's."""
        return self._predicate("URL.absoluteString BEGINSWITH '%s'" % url)

    def _browser(self, scene):
        delegate = self.rt.send(scene, "delegate")
        wv = self.rt.ivar(delegate, "webView") if delegate else None
        return wv if wv and self.rt.kind_of(wv, "WKWebView") else None

    def _take(self, wv):
        if not self.rt.responds(wv, "reload"):
            raise Missing("the web view is not one")
        self.rt.send(wv, "retain")
        view = View(wv)
        self.views.append(view)
        self._edge(view, False)
        return view

    def hide_nav(self):
        """The navigator bar hidden again where SwiftUI showed it (the page
        asks as its size changes); whether it is hidden everywhere."""
        if self.rt is None or not self.on:
            return False
        with self.lock:
            try:
                with self.rt.pool():
                    for view in self.views:
                        self._hide_nav(view)
            except Exception as e:
                _log("the navigator bar stays (%s)" % e)
            return self._bar()

    def _hide_nav(self, view):
        """Hides the "a-Shell navigator" bar over `view`; left as it is when
        it cannot be, or keeps coming back."""
        rt = self.rt
        if view.nav_again > NAV_AGAIN:
            return
        nav = view.nav or self._navigation(view.web_view)
        if nav is None:
            return
        if not rt.on_main(nav, "isNavigationBarHidden", ret=_bool):
            if view.nav is not None:
                view.nav_again += 1
                if view.nav_again > NAV_AGAIN:
                    _log("the navigator bar keeps coming back: left as it is")
                    self._show_bar(view)
                    return
            rt.on_main(nav, "setNavigationBarHidden:animated:", [(_bool, True), (_bool, False)])
            if not rt.on_main(nav, "isNavigationBarHidden", ret=_bool):
                _log("the navigator bar could not be hidden")
                return
        if view.nav is None:
            rt.send(nav, "retain")
            view.nav = nav

    def _navigation(self, web_view):
        """The navigation controller over the web view (its responders up)."""
        rt = self.rt
        r = web_view
        for _ in range(64):
            r = rt.send(r, "nextResponder")
            if not r:
                return None
            if rt.kind_of(r, "UIViewController"):
                nav = r if rt.kind_of(r, "UINavigationController") else rt.send(r, "navigationController")
                if nav:
                    return nav
        return None

    def _show_bar(self, view):
        nav, view.nav = view.nav, None
        if nav is not None:
            try:
                self.rt.on_main(nav, "setNavigationBarHidden:animated:", [(_bool, False), (_bool, False)])
            finally:
                self.rt.send(nav, "release", restype=None)

    def clear_history(self):
        """a-Shell's history entries before the page's go, the page's own kept
        (WKBackForwardList's _clear keeps the current entry): the exit screen's
        is then the first, whose swipe at the edge a-Shell takes to its
        terminal (ContentView.swift:1204-1211, only where the web view cannot
        go back). Only where one web view shows the page (another window's
        history is its own); whether it was done."""
        if self.own is not None:
            return True             # nothing of a-Shell's before the page's
        if not self.on or len(self.views) != 1:
            return False
        with self.lock:
            try:
                with self.rt.pool():
                    entries = self.rt.on_main(self.views[0].web_view, "backForwardList", ret=_id)
                    if not self.rt.responds(entries, "_clear"):
                        raise Missing("no _clear")
                    self.rt.on_main(entries, "_clear")
                _log("a-Shell's history before the page cleared")
                return True
            except Exception as e:
                _log("a-Shell's history stays (%s)" % e)
                return False

    def _edge(self, view, on):
        if view.edge_off == (not on):
            return
        self.rt.on_main(view.web_view, "setAllowsBackForwardNavigationGestures:", [(_bool, on)])
        view.edge_off = not on

    def shown(self):
        """Whether a web view that shows the page is in a window now (not
        a-Shell's terminal in front of it); None when that cannot be told."""
        if self.own is not None:
            return True
        if not self.on:
            return False
        with self.lock:
            try:
                with self.rt.pool():
                    there = self._predicate("window != nil")
                    return any(self.rt.on_main(there, "evaluateWithObject:", [(_id, v.web_view)], ret=_bool)
                               for v in self.views)
            except Exception as e:
                _log("could not tell whether the page is shown (%s)" % e)
                return None

    def active(self):
        """Whether a-Shell is the app in front, with NexStore's own view over it. Asked with no mark left where the
        main thread does not answer: iOS may be stopping a-Shell."""
        if self.own is None or self.rt.stuck:
            return False
        rt = self.rt
        try:
            return rt.main(lambda: rt.send(rt.send(rt.cls("UIApplication"), "sharedApplication"), "applicationState",
                                           restype=_long)) == 0
        except Exception:
            rt.stuck = False
            return False

    def fit(self, typing):
        """NexStore's own view down to the screen's bottom, or to the keyboard's top while a field is typed in
        (`typing`). Asked for where the page finds room under it with no keyboard up."""
        rt, own = self.rt, self.own
        if own is None:
            return False

        def move():
            view = rt.send(own.vc, "view")
            if not own.pinned:
                rt.send(rt.send(view, "window"), "endEditing:", True, restype=_bool, argtypes=[_bool])
            to = rt.send(rt.send(view, "keyboardLayoutGuide"), "topAnchor") if typing else rt.send(view, "bottomAnchor")
            for fix in rt.items(rt.send(view, "constraints")):
                if rt.send(fix, "firstItem") == own.wv and rt.send(fix, "firstAttribute", restype=_long) == BOTTOM:
                    rt.send(fix, "setActive:", False, restype=None, argtypes=[_bool])
            fix = rt.send(rt.send(own.wv, "bottomAnchor"), "constraintEqualToAnchor:", to, argtypes=[_id])
            rt.send(fix, "setActive:", True, restype=None, argtypes=[_bool])
        try:
            rt.main(move)
        except Exception as e:
            _log("the own view keeps its height (%s)" % e)
            return False
        if not own.pinned:
            _log("room under the page with no keyboard: the own view goes down to the screen's bottom")
        own.pinned = True
        return True

    def window_shows(self, window, page_url=""):
        """Whether the a-Shell window `window` (its session's identifier)
        shows the page in its browser (brought in front, not loaded again)."""
        page_url = page_url or self.page_url
        if self.rt is None or not window or not page_url:
            return False
        if self.own_shows(window):
            return True
        rt = self.rt
        with self.lock:
            try:
                with rt.pool():
                    app = rt.send(rt.cls("UIApplication"), "sharedApplication")
                    shows = self._shows(page_url)
                    for scene in rt.items(rt.send(app, "connectedScenes")):
                        if rt.text(rt.send(rt.send(scene, "session"), "persistentIdentifier")) != window:
                            continue
                        wv = self._browser(scene)
                        return bool(wv) and rt.on_main(shows, "evaluateWithObject:", [(_id, wv)], ret=_bool)
            except Exception as e:
                _log("could not tell what the window shows (%s)" % e)
            return False

    def reload(self):
        """The page loaded again in the web views that show it (no new history entry):
        iOS ended its web process while a-Shell was away."""
        if not self.on:
            return False
        with self.lock:
            try:
                with self.rt.pool():
                    for wv in [v.web_view for v in self.views] + ([self.own.wv] if self.own else []):
                        self.rt.on_main(wv, "reload", ret=_id)
                _log("the page was loaded again")
                return True
            except Exception as e:
                _log("could not load the page again (%s)" % e)
                return False

    def end_page(self):
        """Ends the web process of the page, whatever runs in it, and loads the page again. Whether it could: what does
        it is WebKit's own, not in its public API."""
        kill = "_killWebContentProcessAndResetState"
        if not self.on:
            return False
        with self.lock:
            try:
                with self.rt.pool():
                    views = [v.web_view for v in self.views] + ([self.own.wv] if self.own else [])
                    if not all(self.rt.responds(wv, kill) for wv in views):
                        raise Missing("no method %s" % kill)
                    for wv in views:
                        self.rt.on_main(wv, kill)
            except Exception as e:
                _log("could not end the page's process (%s)" % e)
                return False
        _log("the page's process was ended")
        return self.reload()

    def stop(self, to_terminal=False, keep=False):
        """Puts back all that was changed; with `to_terminal`, a-Shell's
        terminal comes back in front (every window's). NexStore's own view is
        closed with the terminal, whatever the reason (never left over a-Shell
        with no store behind it), unless `keep`: an update hands it to the
        next build (`hand_over`)."""
        if self.rt is None:
            return
        with self.lock:
            try:
                with self.rt.pool():
                    closed = not keep and self._close_own()
                    self._undo()
                    if to_terminal and not closed:
                        center = self.rt.send(self.rt.cls("NSNotificationCenter"), "defaultCenter")
                        self.rt.on_main(center, "postNotificationName:object:",
                                        [(_id, self.rt.string("hideWebView")), (_id, None)])
                        _log("back to the terminal")
            except Exception as e:
                _log("could not put everything back (%s)" % e)

    def _undo(self):
        errors = []
        views, self.views = self.views, []
        for view in views:
            for step in (self._show_bar, lambda v: self._edge(v, True), self._release):
                try:
                    step(view)
                except Exception as e:
                    errors.append(str(e))
        if self.on and not errors and views:
            _log("a-Shell's bar and swipes put back")
        self.on = self.own is not None
        if errors:
            _log("putting back: %s" % "; ".join(errors))

    def _release(self, view):
        wv, view.web_view = view.web_view, None
        if wv:
            self.rt.send(wv, "release", restype=None)

    # ------------------------------------------------------------ NexStore's own view
    def own_shows(self, window):
        """Whether NexStore's own view is in the a-Shell window `window`."""
        return self.own is not None and bool(window) and window == self.own.window

    def present(self, url, window, theme):
        """The page in a web view of NexStore's own, presented over a-Shell's window `window` (the command's;
        else the only one, else the one in front); whether it is shown. a-Shell's browsers that still show the
        page are blanked, so the hidden page stops asking. A step that fails undoes what was done: nothing is
        presented, and a-Shell's browser is used (the caller's)."""
        if self.rt is None or self.own is not None:
            return False
        with self.lock:
            try:
                vc, wv, where = self.rt.main(lambda: self._present(url, window, theme),
                                             late=lambda made: self._dismiss(*made[:2], False))
            except Exception as e:
                _log("no own view (%s): a-Shell's browser" % e)
                return False
            self.own, self.on, self.page_url = Own(vc, wv, where), True, url
            self._blank()
        _log("the page in NexStore's own view")
        return True

    def _identifier(self, scene):
        return self.rt.text(self.rt.send(self.rt.send(scene, "session"), "persistentIdentifier"))

    def _scene(self, window):
        """a-Shell's window `window` (its scene, on the main thread); else the only one, else the one in front."""
        rt = self.rt
        app = rt.send(rt.cls("UIApplication"), "sharedApplication")
        scenes = rt.items(rt.send(app, "connectedScenes"))
        scene = next((c for c in scenes if window and self._identifier(c) == window), None)
        if scene is None:
            scene = scenes[0] if len(scenes) == 1 else next(
                (c for c in scenes if rt.send(c, "activationState", restype=_long) == 0), None)
        if scene is None:
            raise Missing("no window")
        return scene

    def _present(self, url, window, theme):
        """On the main thread (`Runtime.main`, so no lock here): a web view in a view controller, presented over
        the root one of the window. (the view controller, the web view, the window's identifier), each retained."""
        rt = self.rt

        scene = self._scene(window)
        delegate = rt.send(scene, "delegate")
        top = rt.send(delegate, "window") if rt.responds(delegate, "window") else None
        root = rt.send(top, "rootViewController") if top else None
        if not root:
            raise Missing("no root view controller")
        if rt.send(root, "presentedViewController"):
            raise Missing("a-Shell shows something over its window")
        wv = vc = None
        try:
            wv = rt.send(rt.send(rt.cls("WKWebView"), "alloc"), "init")
            vc = rt.send(rt.send(rt.cls("UIViewController"), "alloc"), "init")
            if not wv or not vc:
                raise Missing("no web view made")     # UIKit throws at a nil it is given: never sent one
            colours = rt.cls("UIColor")
            rt.send(top, "endEditing:", True, restype=_bool, argtypes=[_bool])     # a-Shell's terminal's keyboard
            rt.send(wv, "setTranslatesAutoresizingMaskIntoConstraints:", False, restype=None, argtypes=[_bool])
            rt.send(wv, "setOpaque:", False, restype=None, argtypes=[_bool])
            rt.send(wv, "setBackgroundColor:", rt.send(colours, "clearColor"), restype=None, argtypes=[_id])
            if rt.responds(wv, "setInspectable:"):
                rt.send(wv, "setInspectable:", True, restype=None, argtypes=[_bool])
            view = rt.send(vc, "view")
            if not view:
                raise Missing("no view")
            # The page's own grey (black in dark): nothing white shows before the page paints.
            rt.send(view, "setBackgroundColor:", rt.send(colours, "systemGroupedBackgroundColor"),
                    restype=None, argtypes=[_id])
            rt.send(view, "addSubview:", wv, restype=None, argtypes=[_id])
            if not rt.responds(view, "keyboardLayoutGuide"):
                raise Missing("no keyboard layout guide")
            guide = rt.send(view, "keyboardLayoutGuide")
            if not guide:
                raise Missing("no keyboard layout guide")
            if rt.responds(guide, "setUsesBottomSafeArea:"):
                rt.send(guide, "setUsesBottomSafeArea:", False, restype=None, argtypes=[_bool])
            for edge, to in (("topAnchor", rt.send(view, "topAnchor")),
                             ("leadingAnchor", rt.send(view, "leadingAnchor")),
                             ("trailingAnchor", rt.send(view, "trailingAnchor")),
                             ("bottomAnchor", rt.send(guide, "topAnchor"))):
                fix = rt.send(rt.send(wv, edge), "constraintEqualToAnchor:", to, argtypes=[_id])
                rt.send(fix, "setActive:", True, restype=None, argtypes=[_bool])
            rt.send(vc, "setModalPresentationStyle:", 0, restype=None, argtypes=[_long])      # full screen
            rt.send(vc, "setModalTransitionStyle:", 2, restype=None, argtypes=[_long])        # cross dissolve
            rt.send(vc, "setOverrideUserInterfaceStyle:", STYLES.get(theme, 0), restype=None, argtypes=[_long])
            self._load(wv, url)
            where = self._identifier(scene)
            rt.send(root, "presentViewController:animated:completion:", vc, True, None, restype=None,
                    argtypes=[_id, _bool, _id])
            return vc, wv, where
        except BaseException:
            for made in (wv, vc):
                if made:
                    rt.send(made, "release", restype=None)
            raise

    def _close_own(self):
        """NexStore's own view closed, a-Shell's terminal coming back first (its own handler of hideWebView gives
        it the keyboard and resets its browser's state). Whether there was one."""
        own, self.own = self.own, None
        if own is None:
            return False
        self._close(own)
        return True

    def _close(self, own):
        try:
            self.rt.main(lambda: self._dismiss(own.vc, own.wv, True), always=True)
            _log("NexStore's own view closed, back to the terminal")
        except Exception as e:
            _log("could not close NexStore's own view (%s): a-Shell may need to be closed from the app switcher" % e)

    def _dismiss(self, vc, wv, terminal):
        """On the main thread: the own view's controller dismissed and both let go; with `terminal`, a-Shell's
        terminal comes back first."""
        rt = self.rt
        if terminal:
            rt.send(rt.send(rt.cls("NSNotificationCenter"), "defaultCenter"), "postNotificationName:object:",
                    rt.string("hideWebView"), None, restype=None, argtypes=[_id, _id])
        rt.send(vc, "dismissViewControllerAnimated:completion:", True, None, restype=None, argtypes=[_bool, _id])
        for made in (wv, vc):       # on the main thread: the views go with them
            rt.send(made, "release", restype=None)

    def hand_over(self):
        """NexStore's own view for the next build of an update, and forgotten here: the view controller, the web
        view, the window, and `close` (with the terminal) for a build that does not start."""
        own, self.own = self.own, None
        if own is None:
            return None
        self.on = False
        return {"vc": own.vc, "wv": own.wv, "window": own.window, "pinned": own.pinned,
                "close": lambda: self._close(own)}

    def load(self, url):
        """The page's address in NexStore's own view (an update's build that serves it on another port)."""
        if self.own is not None:
            try:
                self.rt.main(lambda: self._load(self.own.wv, url))
            except Exception as e:
                _log("the own view could not load the page (%s)" % e)

    def _load(self, wv, url):
        rt = self.rt
        address = rt.send(rt.cls("NSURL"), "URLWithString:", rt.string(url), argtypes=[_id])
        if not address:
            raise Missing("not an address")
        rt.send(wv, "loadRequest:", rt.send(rt.cls("NSURLRequest"), "requestWithURL:", address, argtypes=[_id]),
                argtypes=[_id])

    def look(self, theme):
        """NexStore's own view in the theme (Appearance): its colours, and the status bar's, follow."""
        if self.own is None:
            return
        try:
            self.rt.main(lambda: self.rt.send(self.own.vc, "setOverrideUserInterfaceStyle:", STYLES.get(theme, 0),
                                              restype=None, argtypes=[_long]))
        except Exception as e:
            _log("the own view keeps its theme (%s)" % e)

    def _blank(self):
        """a-Shell's browsers that show the page (those the bridge took too), blank, and put back."""
        try:
            with self.rt.pool():
                shown = [v.web_view for v in self.views]
                shown += [wv for wv in self._find_web_views() if wv not in shown]
                for wv in shown:
                    self.rt.on_main(wv, "loadHTMLString:baseURL:", [(_id, self.rt.string("")), (_id, None)])
        except Exception as e:
            _log("a-Shell's browser keeps the page (%s)" % e)
        self._undo()

    def keep_running(self, seconds):
        """iOS suspends a-Shell within seconds behind another app, which has no background task of its own: a
        UIApplication background task (public API, no handler) keeps it running while Safari asks for a profile.
        Ended after `seconds` at the latest, never left (iOS ends an app whose task outlives its time). Returns
        its `end()`, which may be called more than once; one that does nothing where there is no task."""
        rt, ended, once = self.rt, threading.Event(), threading.Lock()
        if rt is None:
            return lambda: None
        try:
            app = rt.send(rt.cls("UIApplication"), "sharedApplication")

            def finish(task):       # on the main thread
                if task:
                    rt.send(app, "endBackgroundTask:", task, restype=None, argtypes=[_ulong])
            # A begin that comes after its wait gave up is ended at once (`late`): never a task no one ends.
            task = rt.main(lambda: rt.send(app, "beginBackgroundTaskWithName:expirationHandler:", rt.string("NexStore"),
                                           None, restype=_ulong, argtypes=[_id, _id]), late=finish)
        except Exception as e:
            _log("no background task (%s)" % e)
            return lambda: None
        if not task:
            _log("iOS gave no background task")
            return lambda: None

        def end():
            with once:
                if ended.is_set():
                    return
                ended.set()
            timer.cancel()      # no timer left behind an early end
            try:
                rt.main(lambda: finish(task), always=True)
            except Exception as e:
                _log("the background task did not end (%s)" % e)
        timer = threading.Timer(seconds, end)
        timer.daemon = True
        timer.start()
        return end
