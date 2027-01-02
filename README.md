# a-shell-apps

The App Library for [a-Shell](https://apps.apple.com/app/id1473805438). It copies the way
[BariStore](https://github.com/barismd/BariStore) works inside a-Shell:

- a local Python HTTP server serves a plain web page, and a-Shell displays it in a web view;
- the library pulls an AltSource-format JSON catalog from this GitHub repository;
- each app has a curl install command. Tapping Install runs that command in a-Shell's shell.
  When it is installed, its command is in `~/Documents/bin` and Open shows the app in the library.

The App Library is not an App Store installer. It does not sign or install IPAs.

## NexStore for a-Shell

A NexStore clone also lives in this repository. It is a port of
[NexStore](https://github.com/NexSideloading/NexStore) to a-Shell and installs the same way as BariStore:

```sh
curl -fsSL https://raw.githubusercontent.com/martinAJM03/a-shell-apps/main/nexstore/install.sh | sh
nexstore
```

It serves a page on `127.0.0.1` under a random key and shows it full screen in its own web view over a-Shell
(the BariStore bridge: no a-Shell navigator bar, layout above the keyboard). Where that cannot be done it falls
back to a-Shell's web view with the navigator bar hidden. The page uses BariStore's UI style (grouped cards
with a hairline and no shadow, floating pill tab bar, large titles, navy accent) with NexStore's layout:
grouped lists, app icons, bottom tabs (Sources, Library, Settings), search bars, News cards, expiry pills and
sheets. Certificates, Signing Options and Logs live under Settings.
It has the NexStore features:

- **Sources (app repos):** AltSource repositories, including NexStore's own `app-repo.json` by default, the
  Featured recommended repositories, app details with versions, screenshots and permissions, and import codes
  from eSign, KravaSign and MapleSign. An app's IPA is downloaded into the Library.
- **NexCerts certificates:** the catalog from `https://sideloading.net/api/certificates/list/all`, with
  Signed/Revoked/Expired status (and grouped versions), import of the `.p12`, `.mobileprovision` and password,
  manual certificate-file add by file picker (or by path or URL), certificate info and entitlements, the Apple
  status check (`/api/certchecker/checkCert`), the default certificate, and delete. A bundled snapshot is used
  when the NexCerts API cannot be reached.
- **Library (installed and signed apps):** imported IPAs and signed apps are tracked in
  `~/Documents/.nexstore/state.json`. **Sign** applies the signing options to the IPA (bundle id, name, version,
  minimum iOS, appearance, file sharing, Game Mode, fullscreen, PPQ protection, tweaks, removed files,
  provisioning profile embedding and more), code-signs every bundle in Python with the selected certificate
  (CodeDirectory, entitlements, CMS signature, CodeResources, embedded profile) and records the certificate it
  was signed with. **Install** exports the signed IPA to `~/Documents/NexStore/` and opens a-Shell's `open` share
  sheet, then marks the app installed. **Import** works from the file picker (one or many `.ipa`/`.tipa` files),
  from a URL, or from a local path.
- **Signing options:** saved in Settings → Signing Options. **Settings** also has Appearance (theme and tint),
  Certificates, Folders, Logs and About. **Logs** shows what the app is doing (every task step, signing result
  and error); the same lines are in `~/Documents/.nexstore/nexstore.log` and `nexstore log` prints them.
- **Full screen:** `bridge.py` (ported from BariStore) presents its own WKWebView over a-Shell's root controller,
  so the page fills the screen on iPhone and iPad. Settings → Quit NexStore closes it and returns to the terminal.

The CLI also works without the page:

```text
nexstore                 open NexStore in a-Shell's web view
nexstore refresh         pull all sources and print the catalog
nexstore certs           pull the NexCerts catalog and print it
nexstore sources         print the sources and their apps
nexstore library         print signed/imported apps and certificates
nexstore import PATH|URL import an IPA into the Library
nexstore add-source URL  add an AltSource repository
nexstore log             print the log (also saved in ~/Documents/.nexstore/nexstore.log)
nexstore update          install the latest NexStore package
nexstore --version
```

Options: `--port PORT`, `--no-browser`, `--tab sources|library|certificates|settings`. Set `NEXSTORE_HOME`
to use another data folder.

**Signing note:** NexStore uses the Zsign Swift library. a-Shell has no Swift, so this port signs in Python
with the code signer from BariStore (`nexstore/sign/`, MIT; see `nexstore/THIRD_PARTY_NOTICES.md`). It needs
the `cryptography` package that a-Shell's Python ships. **Sign** applies the signing options, then signs every
app, extension and dylib with the selected `.p12` and `.mobileprovision` (Mach-O code signature, entitlements,
Apple certificate chain, `CodeResources`, embedded profile) and writes a signed IPA. **Only Modify** skips code
signing. The Install button opens the share sheet or writes to `~/Documents/NexStore/`; installing through
iTunes/SideStore requires a separate installer.

## How BariStore works inside a-Shell

This section describes BariStore's `main` branch as read on 2026-12-28. The important files are
[`baristore/main.py`](https://github.com/barismd/BariStore/blob/main/baristore/main.py),
[`baristore/web.py`](https://github.com/barismd/BariStore/blob/main/baristore/web.py),
[`baristore/bridge.py`](https://github.com/barismd/BariStore/blob/main/baristore/bridge.py),
[`baristore/store.py`](https://github.com/barismd/BariStore/blob/main/baristore/store.py), and
[`docs/how-it-works.md`](https://github.com/barismd/BariStore/blob/main/docs/how-it-works.md).

### Install and start

The install line downloads the `main` tarball, puts the Python package in
`~/Documents/.baristore/app/baristore`, and copies a small command to `~/Documents/bin/baristore`.
a-Shell looks for commands in `~/Documents/bin` and runs a file whose first line is
`#!/usr/bin/env python3` through Python.

`baristore` then runs as a Python command inside a-Shell's own process. It uses only the standard
library plus `cryptography` and Pillow, which a-Shell already ships. There is no pip install step.

### How the app is rendered

BariStore does not draw native buttons. It runs a local web app:

1. Python starts a small HTTP server on `127.0.0.1` at a free port. Every route is under a random
   32-character key, so the address looks like `http://127.0.0.1:<port>/<key>/`. The server checks the
   `Host` header and rejects other hosts. This keeps other apps and websites on the device from
   reading the page or sending actions to the server.
2. The page is plain HTML, CSS, and JavaScript in `baristore/page/`. The server sends those files as
   they are; there is no build step. The page polls `GET /api/state` about once a second and sends
   taps to `POST /api/action`. Python answers from memory. Slow work runs on one task thread at a
   time, and the page shows its step and asks questions while still polling.
3. BariStore normally shows the page in a `WKWebView` of its own. Because Python runs inside the
   a-Shell process, `bridge.py` uses the Objective-C runtime through `ctypes` on the main thread. It
   creates a view controller presented full screen over a-Shell's window and pins the web view above
   the keyboard layout guide. BariStore added this because a-Shell's own browser view jumped with the
   keyboard and did not resize after the device turned. BariStore's own view also turns off WebKit's
   edge swipes, hides a-Shell's navigator bar, and puts a-Shell back when BariStore quits.
4. If the own view cannot be presented, BariStore falls back to a-Shell's own web view:
   `internalbrowser <url>`, with the navigator bar hidden. That is the same command a user can type
   in a-Shell.
5. iOS can suspend a-Shell when it leaves the foreground, and a-Shell reloads its page when it comes
   back. BariStore watches for this. Its server makes its listener again on the same port, the page
   shows "Reconnecting…" and keeps polling, and the page saves navigation state and the last answer
   in `sessionStorage` so it can paint the previous screen before the new state arrives. After a
   self-update, BariStore starts the new build in the same Python at the same address and the page
   reloads itself.

The test app in this repository follows the same pattern in a smaller form: a Python server on a
random local port under a random key, a page that polls state and posts actions, and rendering with
`internalbrowser <url>`. It does not use BariStore's Objective-C view bridge.

### How it downloads from the source

A BariStore **source** is an AltStore-format JSON file. It has a name, an identifier, and an `apps`
list. Each app has details such as `bundleIdentifier`, `name`, `developerName`, and `versions`; each
version has `version`, `downloadURL`, `size`, and other fields. BariStore also reads optional fields
such as `sha256` and beta tracks (`releaseChannels`).

When BariStore refreshes its sources:

1. `store.read_source()` does an HTTPS GET of each enabled source with a `BariStore/<version>` user
   agent. A source that does not answer, answers with an error, or is not valid AltSource JSON is
   rejected. An added source is read before it is saved. Sources are read eight at a time.
2. `parse_source()` turns the JSON into the catalog shape the page uses: one entry per app, with one
   version per source and track. An app listed by several sources keeps the first source's details
   and the other sources' versions.
3. The parsed result and the built catalog are written under `~/Documents/.baristore/` so the next
   start can show the last catalog before the network answers. A source that fails keeps what it gave
   last. Icons and screenshots are shrunk and cached.
4. BariStore's own source is not fetched from GitHub's API at runtime. A GitHub Actions workflow
   builds `apps.json` on the `altsource` branch every hour, so the store avoids GitHub API rate
   limits. The source is still an ordinary AltSource and can be removed like any other.

When the user installs or updates an app:

1. BariStore takes the version's `downloadURL` and calls `store.download()`. It streams the IPA to a
   `.part` file in `~/Documents/.baristore/ipas/`, one chunk at a time, so a large IPA is not held in
   memory.
2. The download is accepted only when it has the length the server gave in `Content-Length`, when
   its SHA-256 matches the source's published `sha256` if one was given, and when the end of a ZIP
   directory is present. A checked earlier copy is reused. The source's `size` field is used for the
   progress display; it is not trusted as the final size because some sources publish wrong values.
3. The verified IPA goes through the rest of the pipeline: read its bundle, create App IDs and
   profiles with Apple, sign it with the certificate and key, repack it, then send it to the device
   over AFC and install it through `installation_proxy`.

BariStore updates itself the same way in miniature: it downloads the branch tarball, checks the
version and that every file compiles, then swaps the new package and command into place with a
rename.

## How the App Library maps to BariStore

| BariStore | This App Library |
|---|---|
| `curl -fsSL .../install.sh \| sh` | Same pattern: `install.sh` downloads the branch tarball, validates it, puts the package in `~/Documents/.ashell-test/app/ashelltest`, and installs `~/Documents/bin/ashell-test` and `app-library` |
| Local HTTP server on `127.0.0.1`, random port and key | Same, in `ashelltest/web.py` |
| Plain HTML/CSS/JS page in `baristore/page/`, no build step | Plain pages in `ashelltest/page/` (library, Pen Test, Hello) |
| Page polls `/api/state`, sends taps to `/api/action` | Same routes and polling pattern |
| Own `WKWebView` via `bridge.py`, fallback `internalbrowser` | `internalbrowser` directly |
| AltSource JSON fetched over HTTPS and parsed into a catalog | `ashelltest/source.py` fetches and parses `ashelltest/source.json` from GitHub |
| Install runs through BariStore's own installer | Each app has a curl install command (`downloadURL` is its install script). Install runs `curl -fsSL '<script>' \| sh` through a-Shell's `sh`, then checks the app command is in `~/Documents/bin` |
| Writes the last catalog to disk | Same, in `~/Documents/.ashell-test/catalog.json` |

If GitHub cannot be reached, the test app loads a copy installed with the package and says so on the
page. It does not hide the failure. The bundled copy makes the app usable for a local test while the
repository is private, because GitHub serves raw files from private repositories only with a token.

## Install and use

In a-Shell or a-Shell mini, this line installs both the App Library and NexStore:

```sh
curl -fsSL https://raw.githubusercontent.com/martinAJM03/a-shell-apps/main/install.sh | sh
```

To install only NexStore, use its own line:

```sh
curl -fsSL https://raw.githubusercontent.com/martinAJM03/a-shell-apps/main/nexstore/install.sh | sh
```

Then open the App Library or NexStore:

```sh
app-library
nexstore
```

`ashell-test` runs the same App Library. The page opens in a-Shell's web view and pulls the app
catalog from GitHub. Tap **Refresh from GitHub** to pull it again.

Each app card shows its command and its install command, for example:

```sh
curl -fsSL 'https://raw.githubusercontent.com/martinAJM03/a-shell-apps/main/apps/pen/install.sh' | sh
```

Tap **Install** to run that line. Python feeds it to a-Shell's `sh` (the way BariStore runs
a-Shell commands through subprocess), shows the output, and marks the app installed when its
command appears in `~/Documents/bin`. Tap **Open** to use the app inside the library. The apps are:

- **Pen Test** (`pen-test`): a drawing page for Apple Pencil with five brushes: **Pen**,
  **Marker**, **Pencil**, **Highlighter** and **Eraser**. Pen strokes use pressure for width,
  and the top bar shows the input type, pressure and tilt. Turn on **Pen only** to ignore finger
  touches. It cannot use native Pencil features such as double tap or squeeze, because a web
  view does not receive them.
- **Hello a-Shell** (`hello-ashell`): a small sample page.

Swipe back to the terminal and type `quit` to stop the library; `log` prints its log. You can
also run the pull without the page:

```sh
ashell-test refresh
ashell-test --version
```

Each installed app command works on its own in the terminal too: `pen-test` opens the drawing
page and `hello-ashell` opens the Hello page. Each app also has its own install line, for
example `curl -fsSL https://raw.githubusercontent.com/martinAJM03/a-shell-apps/main/apps/pen/install.sh | sh`.

Options:

```text
app-library [--source URL] [--port PORT] [--no-browser] [--page draw|hello]
ashell-test [the same options]
ashell-test refresh [--source URL]
```

`--source` defaults to
`https://raw.githubusercontent.com/martinAJM03/a-shell-apps/main/ashelltest/source.json`. The same
default can be changed with the `ASHELL_TEST_SOURCE` environment variable.

**Repository visibility:** GitHub only serves `raw.githubusercontent.com` and `codeload.github.com`
files without authentication when the repository is public. If this repository is private, make it
public before running the install line on a phone, or install from a local tarball with
`ASHELL_TEST_TARBALL=file:///path/to/a-shell-apps-main.tar.gz`.

For local testing outside a-Shell:

```sh
python3 -m ashelltest.main refresh --source http://127.0.0.1:8000/ashelltest/source.json
python3 -m ashelltest.main --source http://127.0.0.1:8000/ashelltest/source.json --no-browser
```

## Repository layout

```text
install.sh                  one-line installer (same flow as BariStore's); installs
                            the App Library and NexStore
apps/
  pen/install.sh            install script for Pen Test (APP_LIBRARY_APP=pen)
  hello/install.sh          install script for Hello a-Shell (APP_LIBRARY_APP=hello)
nexstore/                   NexStore clone for a-Shell (command: nexstore)
  install.sh                direct install line; sets NEXSTORE_ONLY=1
  __init__.py               version, repository, NexCerts addresses, recommended sources
  command.py                copied to ~/Documents/bin/nexstore
  main.py                   command line, local server, full-screen bridge, fallback internalbrowser
  web.py                    localhost server, random key, state/action/icon/upload/bridge routes
  bridge.py                 full-screen own WKWebView over a-Shell (from BariStore, MIT)
  ashell.py                 a-Shell check
  store.py                  state, one task at a time, logs, sources/certs/library/signing jobs
  net.py                    HTTPS helpers with size limits
  sources.py                AltSource fetch/parse and eSign/KravaSign/MapleSign codes
  certs.py                  NexCerts catalog, downloads, profile/p12 parsing, status
  ipa.py                    IPA inspect/download, Info.plist changes, signing/repacking
  sign/                     Mach-O/bundle code signer, PKCS#12 and zip writer (from BariStore, MIT)
  crypto.py, der.py         cryptography and DER helpers for the signer (from BariStore, MIT)
  certs/                    Apple intermediate and root certificates for the signing chain
  THIRD_PARTY_NOTICES.md    BariStore MIT notice
  options.py                signing options (same fields as NexStore's Options)
  esign_key.py              eSign source XOR key from AltSourceKit
  default_source.json       bundled copy of NexStore's app-repo.json
  nexcerts_fallback.json    bundled NexCerts snapshot for offline fallback
  validate.py               install-time check: required files, every .py compiles
  page/
    index.html              NexStore page
    style.css
    app.js                  polls /api/state, posts /api/action
ashelltest/
  __init__.py               version and GitHub addresses
  command.py                copied to ~/Documents/bin/ashell-test, app-library,
                            pen-test, hello-ashell; the name picks the page
  validate.py               install-time check: required files, every .py compiles
  main.py                   command line, local server, internalbrowser
  web.py                    localhost server, random key, state/action routes
  store.py                  state, one task at a time, source pulls and installs
  source.py                 AltSource fetch/parse; install script downloads
  installer.py              runs the curl install command through sh
  source.json               AltSource-format app catalog
  page/
    index.html              App Library
    style.css
    app.js                  polls /api/state, posts /api/action
    hello.html              Hello a-Shell app page
    draw.html               Pen Test app page (Apple Pencil drawing)
    draw.css
    draw.js                 pointer events: pen pressure and tilt
```

The app uses only the Python standard library and targets the Python 3.13 that a-Shell ships. The
code was tested locally on Python 3.12 and avoids syntax newer than Python 3.9.
