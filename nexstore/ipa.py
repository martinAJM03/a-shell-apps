"""IPA files: inspect, download, import and sign/modify.

This is the a-Shell port of NexStore's AppFileHandler, SigningHandler and
ZsignHandler.  Zsign is a Swift library inside NexStore, so this module does
the IPA changes in Python (Info.plist edits, tweak copying, repacking) and
signs the app with the certificate's .p12 and .mobileprovision.

The code signer in `nexstore/sign/` is ported from BariStore (MIT), which
writes Mach-O code signatures, seals CodeResources, embeds the profile and
packs the signed IPA on the device.
"""

import glob
import io
import os
import plistlib
import random
import re
import shutil
import string
import tarfile
import tempfile
import time
import urllib.error
import urllib.request
import zipfile

from . import net

MAX_DOWNLOAD = 4 << 30
CHUNK = 128 << 10
PACKAGE_DIR = os.path.dirname(os.path.abspath(__file__))


class IPAError(Exception):
    """An IPA action failed, with a sentence for the page."""


def _text(value):
    return value.strip() if isinstance(value, str) else ""


def _random_suffix():
    alphabet = string.ascii_lowercase + string.digits
    return "".join(random.choice(alphabet) for _ in range(6))


def inspect_ipa(path):
    """Read the app bundle inside an IPA. Returns (meta, icon_bytes or None)."""
    try:
        archive = zipfile.ZipFile(path)
    except (OSError, zipfile.BadZipFile) as e:
        raise IPAError("The file is not a valid IPA (it is not a ZIP).") from e
    with archive:
        names = archive.namelist()
        plists = [name for name in names if re.match(r"^Payload/[^/]+\.app/Info\.plist$", name)]
        if not plists:
            raise IPAError("The file is not an IPA: Payload/*.app/Info.plist is missing.")
        plists.sort(key=len)
        info_path = plists[0]
        app_prefix = info_path[: -len("Info.plist")]
        try:
            info = plistlib.loads(archive.read(info_path))
        except Exception as e:  # noqa: BLE001
            raise IPAError("The app's Info.plist could not be read.") from e
        if not isinstance(info, dict):
            raise IPAError("The app's Info.plist could not be read.")

        name = (
            _text(info.get("CFBundleDisplayName"))
            or _text(info.get("CFBundleName"))
            or app_prefix.split("/")[-1][:-4]
        )
        identifier = _text(info.get("CFBundleIdentifier"))
        version = _text(info.get("CFBundleShortVersionString")) or _text(info.get("CFBundleVersion"))
        min_os = _text(info.get("MinimumOSVersion"))

        icon_names = set()
        icons = info.get("CFBundleIcons")
        if isinstance(icons, dict):
            primary = icons.get("CFBundlePrimaryIcon")
            if isinstance(primary, dict):
                icon_name = _text(primary.get("CFBundleIconName"))
                if icon_name:
                    icon_names.add(icon_name)
                for item in primary.get("CFBundleIconFiles") or []:
                    if isinstance(item, str):
                        icon_names.add(item)

        icon_candidates = []
        frameworks = []
        plugins = []
        dylibs = []
        for entry in names:
            if not entry.startswith(app_prefix):
                continue
            rel = entry[len(app_prefix):]
            if not rel:
                continue
            if "/" not in rel:
                base = rel
                if base.lower().endswith(".png"):
                    stem = base[:-4]
                    if (
                        stem.startswith("AppIcon")
                        or "Icon" in stem
                        or stem in icon_names
                        or any(stem.startswith(item) for item in icon_names)
                    ):
                        icon_candidates.append((archive.getinfo(entry).file_size, entry))
                elif base.endswith(".dylib") and base not in dylibs:
                    dylibs.append(base)
                continue
            match = re.match(r"^Frameworks/([^/]+\.framework)/", rel)
            if match and match.group(1) not in frameworks:
                frameworks.append(match.group(1))
            match = re.match(r"^Frameworks/([^/]+\.dylib)$", rel)
            if match and match.group(1) not in dylibs:
                dylibs.append(match.group(1))
            match = re.match(r"^PlugIns/([^/]+\.appex)/Info\.plist$", rel)
            if match:
                plugin_name = match.group(1)
                try:
                    plugin_info = plistlib.loads(archive.read(entry))
                    plugin_name = (
                        _text(plugin_info.get("CFBundleDisplayName"))
                        or _text(plugin_info.get("CFBundleName"))
                        or plugin_name
                    )
                except Exception:  # noqa: BLE001
                    pass
                plugins.append(plugin_name)

        icon_bytes = None
        icon_candidates.sort(reverse=True)
        for size, entry in icon_candidates:
            if size <= (4 << 20):
                try:
                    icon_bytes = archive.read(entry)
                except Exception:  # noqa: BLE001
                    icon_bytes = None
                if icon_bytes:
                    break

        meta = {
            "name": name,
            "identifier": identifier,
            "version": version,
            "min_os": min_os,
            "build": _text(info.get("CFBundleVersion")),
            "size": os.path.getsize(path),
            "frameworks": frameworks[:40],
            "plugins": plugins[:20],
            "dylibs": dylibs[:40],
        }
        return meta, icon_bytes


def download_to_file(url, dest, limit=MAX_DOWNLOAD, timeout=60, progress=None):
    """Stream a URL to `dest` through a .part file; progress(done, total)."""
    req = net.request(url, accept="*/*")
    part = dest + ".part"
    try:
        os.makedirs(os.path.dirname(dest) or ".", exist_ok=True)
        with urllib.request.urlopen(req, timeout=timeout) as response:
            status = getattr(response, "status", 200)
            if status != 200:
                raise IPAError("The download failed: it answered HTTP %d." % status)
            stated = response.headers.get("Content-Length")
            total = int(stated) if stated and stated.isdigit() else 0
            if total and total > limit:
                raise IPAError("The file is too large.")
            done = 0
            last_report = 0.0
            with open(part, "wb") as handle:
                while True:
                    chunk = response.read(CHUNK)
                    if not chunk:
                        break
                    done += len(chunk)
                    if done > limit:
                        raise IPAError("The file is too large.")
                    handle.write(chunk)
                    if progress and (time.time() - last_report > 0.25 or done == total):
                        last_report = time.time()
                        progress(done, total)
            if total and done != total:
                raise IPAError("The download stopped early (%d of %d bytes)." % (done, total))
        os.replace(part, dest)
        return done
    except urllib.error.HTTPError as e:
        raise IPAError("The download failed: it answered HTTP %d." % e.code) from e
    except urllib.error.URLError as e:
        raise IPAError("The download failed: it could not be reached (%s)." % (e.reason,)) from e
    except IPAError:
        raise
    except (TimeoutError, OSError, ValueError) as e:
        raise IPAError("The download failed (%s)." % e) from e
    finally:
        if os.path.exists(part):
            try:
                os.remove(part)
            except OSError:
                pass


def _safe_members(archive):
    for info in archive.infolist():
        name = info.filename
        if name.startswith("/") or name.startswith("\\"):
            raise IPAError("The IPA has an unsafe file path.")
        if ".." in name.split("/"):
            raise IPAError("The IPA has an unsafe file path.")
        yield info


def _extract(archive, dest):
    for info in _safe_members(archive):
        name = info.filename
        target = os.path.join(dest, *name.split("/"))
        if info.is_dir() or name.endswith("/"):
            os.makedirs(target, exist_ok=True)
            continue
        os.makedirs(os.path.dirname(target), exist_ok=True)
        with archive.open(info) as source, open(target, "wb") as out:
            shutil.copyfileobj(source, out, 1 << 20)
        mode = (info.external_attr >> 16) & 0o777
        if mode:
            try:
                os.chmod(target, mode)
            except OSError:
                pass


def _repack(src_dir, dest):
    os.makedirs(os.path.dirname(dest) or ".", exist_ok=True)
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED, allowZip64=True) as archive:
        for base, dirs, files in os.walk(src_dir):
            dirs.sort()
            files.sort()
            rel_base = os.path.relpath(base, src_dir)
            if rel_base == ".":
                rel_base = ""
            for name in files:
                full = os.path.join(base, name)
                arcname = (rel_base + "/" + name).lstrip("/") if rel_base else name
                arcname = arcname.replace(os.sep, "/")
                archive.write(full, arcname)


def _remove_inside(app_dir, relatives):
    base = os.path.abspath(app_dir)
    for rel in relatives or []:
        rel = str(rel).strip().lstrip("/")
        if not rel:
            continue
        target = os.path.abspath(os.path.join(base, *rel.split("/")))
        if target != base and not target.startswith(base + os.sep):
            continue
        if os.path.isdir(target):
            shutil.rmtree(target, ignore_errors=True)
        elif os.path.lexists(target):
            try:
                os.remove(target)
            except OSError:
                pass


def _rewrite_plugins(app_dir, old_id, new_id):
    if not old_id or not new_id or old_id == new_id:
        return
    main_info = os.path.abspath(os.path.join(app_dir, "Info.plist"))
    for base, _dirs, files in os.walk(app_dir):
        if "Info.plist" not in files:
            continue
        path = os.path.abspath(os.path.join(base, "Info.plist"))
        if path == main_info:
            continue
        if not (base.endswith(".app") or base.endswith(".appex")):
            continue
        try:
            with open(path, "rb") as handle:
                data = plistlib.load(handle)
        except Exception:  # noqa: BLE001
            continue
        if not isinstance(data, dict):
            continue
        child_id = data.get("CFBundleIdentifier")
        if isinstance(child_id, str) and child_id.startswith(old_id):
            data["CFBundleIdentifier"] = new_id + child_id[len(old_id):]
            try:
                with open(path, "wb") as handle:
                    plistlib.dump(data, handle, fmt=plistlib.FMT_BINARY)
            except OSError:
                pass


def _apply_info(app_dir, info, options, cert, notes):
    old_id = info.get("CFBundleIdentifier") if isinstance(info.get("CFBundleIdentifier"), str) else ""
    new_id = old_id
    mapping = options.get("identifiers") if isinstance(options.get("identifiers"), dict) else {}
    if old_id and mapping.get(old_id):
        new_id = mapping[old_id]
    if options.get("app_identifier"):
        new_id = options["app_identifier"]
    suffix = ""
    if options.get("ppq_protection"):
        if options.get("ppq_string") and (cert is None or cert.get("ppq_check")):
            suffix = re.sub(r"[^A-Za-z0-9._-]", "", options["ppq_string"]) or ""
    if options.get("dynamic_protection"):
        suffix = _random_suffix()
        notes.append("Dynamic protection added a random suffix.")
    if suffix and new_id and not new_id.endswith("." + suffix):
        new_id = new_id + "." + suffix
    if new_id and new_id != old_id:
        info["CFBundleIdentifier"] = new_id

    custom_name = options.get("app_name")
    if not custom_name:
        display_map = options.get("display_names") if isinstance(options.get("display_names"), dict) else {}
        current_name = info.get("CFBundleDisplayName") or info.get("CFBundleName") or ""
        if current_name and display_map.get(current_name):
            custom_name = display_map[current_name]
    if custom_name:
        info["CFBundleDisplayName"] = custom_name
        info["CFBundleName"] = custom_name
        if options.get("change_language_files"):
            escaped = custom_name.replace('"', '\\"')
            for folder in glob.glob(os.path.join(app_dir, "*.lproj")):
                path = os.path.join(folder, "InfoPlist.strings")
                if not os.path.isfile(path):
                    continue
                try:
                    with open(path, "r", encoding="utf-8", errors="replace") as handle:
                        text = handle.read()
                    text = re.sub(
                        r'("?CFBundleDisplayName"?\s*=\s*")[^"]*(";)',
                        lambda m: m.group(1) + escaped + m.group(2),
                        text,
                    )
                    with open(path, "w", encoding="utf-8") as handle:
                        handle.write(text)
                except OSError:
                    pass
    custom_version = options.get("app_version")
    if custom_version:
        info["CFBundleShortVersionString"] = custom_version
        info["CFBundleVersion"] = custom_version
    if options.get("minimum_app_requirement") and options["minimum_app_requirement"] != "default":
        info["MinimumOSVersion"] = options["minimum_app_requirement"]
    if options.get("app_appearance") and options["app_appearance"] != "default":
        info["UIUserInterfaceStyle"] = options["app_appearance"]
    if options.get("file_sharing"):
        info["UISupportsDocumentBrowser"] = True
    if options.get("itunes_file_sharing"):
        info["UIFileSharingEnabled"] = True
    if options.get("pro_motion"):
        info["CADisableMinimumFrameDurationOnPhone"] = True
    if options.get("game_mode"):
        info["GCSupportsGameMode"] = True
    if options.get("ipad_fullscreen"):
        info["UIRequiresFullScreen"] = True
    if options.get("remove_url_scheme"):
        info.pop("CFBundleURLTypes", None)
    info.pop("UISupportedDevices", None)
    if options.get("experiment_support_liquid_glass"):
        info["DTSDKName"] = "iphoneos26.0"
        notes.append("Liquid Glass: SDK name set to 26.0 (Mach-O binary is not patched in a-Shell).")
    if options.get("experiment_replace_substrate_with_ellekit"):
        notes.append("ElleKit: requested; binary patching needs zsign on the device.")
    return old_id, new_id


def _extract_deb_dylibs(deb_path, dest_dir, notes):
    found = 0
    try:
        handle = open(deb_path, "rb")
    except OSError as e:
        notes.append("A .deb file could not be opened (%s)." % e)
        return 0
    with handle:
        if handle.read(8) != b"!<arch>\n":
            notes.append("%s is not a .deb archive." % os.path.basename(deb_path))
            return 0
        while True:
            header = handle.read(60)
            if len(header) < 60:
                break
            member = header[:16].decode("ascii", "replace").strip().rstrip("/")
            try:
                size = int(header[48:58].decode("ascii", "replace").strip() or "0")
            except ValueError:
                size = 0
            data = handle.read(size)
            if size % 2:
                handle.read(1)
            if not member.startswith("data.tar"):
                continue
            try:
                with tarfile.open(fileobj=io.BytesIO(data), mode="r:*") as archive:
                    for item in archive.getmembers():
                        if not item.isfile():
                            continue
                        filename = item.name.rsplit("/", 1)[-1]
                        if not filename.endswith(".dylib"):
                            continue
                        source = archive.extractfile(item)
                        if source is None:
                            continue
                        with open(os.path.join(dest_dir, filename), "wb") as out:
                            shutil.copyfileobj(source, out)
                        found += 1
            except Exception as e:  # noqa: BLE001
                notes.append("A .deb file could not be unpacked (%s)." % e)
    return found


def _inject_tweaks(app_dir, options, notes):
    injected = []
    files = options.get("injection_files") or []
    folder = options.get("inject_folder") or "/Frameworks/"
    dest_dir = os.path.join(app_dir, "Frameworks") if folder == "/Frameworks/" else app_dir
    os.makedirs(dest_dir, exist_ok=True)
    for raw in files:
        path = os.path.expanduser(str(raw))
        if not os.path.isfile(path):
            notes.append("Tweak not found: %s" % raw)
            continue
        lower = path.lower()
        try:
            if lower.endswith(".dylib"):
                name = os.path.basename(path)
                shutil.copyfile(path, os.path.join(dest_dir, name))
                injected.append(name)
            elif lower.endswith(".deb"):
                before = set(os.listdir(dest_dir))
                count = _extract_deb_dylibs(path, dest_dir, notes)
                for name in sorted(set(os.listdir(dest_dir)) - before):
                    if name.endswith(".dylib"):
                        injected.append(name)
                if not count:
                    notes.append("No .dylib files were found in %s." % os.path.basename(path))
            else:
                notes.append("Tweak skipped (only .dylib and .deb are supported): %s" % raw)
        except OSError as e:
            notes.append("Tweak could not be copied (%s): %s" % (e, os.path.basename(path)))
    return injected


def _cert_chain(leaf_info):
    """The leaf's Apple intermediate and root from the bundled Apple CAs."""
    from . import der
    folder = os.path.join(PACKAGE_DIR, "certs")
    intermediates = ("AppleWWDRCAG3.cer", "AppleWWDRCAG4.cer", "AppleWWDRCAG5.cer", "AppleWWDRCAG6.cer",
                     "AppleWWDRCAG2.cer")
    roots = ("AppleRootCA.cer", "AppleRootCAG3.cer")

    def read(name):
        try:
            with open(os.path.join(folder, name), "rb") as handle:
                return handle.read()
        except OSError:
            return b""

    for name in intermediates:
        cert = read(name)
        if not cert:
            continue
        try:
            info = der.cert_info(cert)
        except ValueError:
            continue
        if info.subject != leaf_info.issuer:
            continue
        chain = [cert]
        for root_name in roots:
            root = read(root_name)
            if not root:
                continue
            try:
                if der.cert_info(root).subject == info.issuer:
                    chain.append(root)
                    break
            except ValueError:
                continue
        return chain
    return []


def _sign_modified(modified, dest_ipa, cert, options, notes, say):
    """Code-signs the modified IPA with the certificate and embeds the profile."""
    try:
        from . import der
        from .sign import bundle, codesign, p12
    except ImportError as e:
        raise IPAError("The cryptography package is missing, so the app could not be signed (%s)." % e) from e
    if cert is None:
        raise IPAError("No certificate was specified.")
    p12_path = cert.get("p12_path") or ""
    provision_path = cert.get("provision_path") or ""
    try:
        with open(p12_path, "rb") as handle:
            p12_data = handle.read()
    except OSError as e:
        raise IPAError("The certificate's .p12 file could not be read (%s)." % e) from e
    try:
        with open(provision_path, "rb") as handle:
            profile_data = handle.read()
    except OSError as e:
        raise IPAError("The provisioning profile could not be read (%s)." % e) from e
    say("Reading the certificate")
    try:
        leaf, key = p12.open_p12(p12_data, cert.get("password") or "")
    except p12.P12Error as e:
        raise IPAError("The certificate could not be opened: %s" % e) from e
    try:
        plist = bundle.profile_plist(profile_data)
    except bundle.BundleError as e:
        raise IPAError("The provisioning profile could not be read (%s)." % e) from e
    entitlements = plist.get("Entitlements") if isinstance(plist.get("Entitlements"), dict) else {}
    teams = plist.get("TeamIdentifier")
    team = teams[0] if isinstance(teams, list) and teams and isinstance(teams[0], str) else ""
    if not team:
        raise IPAError("The provisioning profile names no team.")
    try:
        leaf_info = der.cert_info(leaf)
        common_name = der.name_value(leaf_info.subject, "2.5.4.3") or "certificate"
    except ValueError as e:
        raise IPAError("The certificate could not be read (%s)." % e) from e
    app_identifier = entitlements.get("application-identifier")
    prefix = team + "."
    profile_app_id = app_identifier[len(prefix):] if isinstance(app_identifier, str) and app_identifier.startswith(prefix) else "*"
    one_app = bool(profile_app_id) and not profile_app_id.endswith("*")
    chain = _cert_chain(leaf_info)
    if not chain:
        notes.append("The certificate's issuer is not a bundled Apple CA; signed without a chain.")
    reading = [False]

    def on_read(done, total):
        if not reading[0]:
            reading[0] = True
            say("Reading the IPA for signing")

    try:
        ipa = bundle.Ipa(modified, progress=on_read)
        bundles = ipa.bundles()
        main = ipa.main_app()
    except bundle.BundleError as e:
        raise IPAError("The IPA could not be prepared for signing (%s)." % e) from e
    plan_bundles = {}
    for b in bundles:
        if b.kind == bundle.FRAMEWORK:
            continue
        app_id = profile_app_id if one_app else b.id
        if not app_id:
            raise IPAError("The app has no bundle identifier to sign with.")
        ents = dict(entitlements)
        ents["application-identifier"] = "%s.%s" % (team, app_id)
        ents["com.apple.developer.team-identifier"] = team
        profile = b"" if options.get("remove_provisioning") else profile_data
        plan_bundles[b.dir] = bundle.Signing(b.id, profile, ents)
    identity = codesign.Identity(leaf, chain, key, team, common_name)
    plan = bundle.Plan(identity, plan_bundles, {}, [])
    signed_out = os.path.join(os.path.dirname(modified), "signed.ipa")
    note = "Signed with %s" % common_name
    if one_app:
        note += " (App ID %s)" % profile_app_id
    notes.append(note + ".")
    last_say = [""]

    def on_sign(done, total):
        text = "Signing %d of %d" % (done, total)
        if text != last_say[0]:
            last_say[0] = text
            say(text)

    try:
        packing = bundle.sign(ipa, plan, signed_out, progress=on_sign)
        say("Packing the signed IPA")
        ipa.write(packing)
    except (bundle.BundleError, codesign.SignError, OSError, ValueError) as e:
        raise IPAError("The app could not be signed (%s)." % e) from e
    say("Saving the signed IPA")
    os.makedirs(os.path.dirname(dest_ipa) or ".", exist_ok=True)
    try:
        shutil.copyfile(signed_out, dest_ipa)
    except OSError as e:
        raise IPAError("The signed IPA could not be saved (%s)." % e) from e


def sign_package(source_ipa, dest_ipa, cert, options, step=None, tmp_parent=None):
    """Modify and code-sign an IPA. Returns (meta, icon)."""
    notes = []

    def say(text):
        if step:
            step(text)

    work = tempfile.mkdtemp(prefix="nexstore-sign-", dir=tmp_parent)
    try:
        src_dir = os.path.join(work, "src")
        os.makedirs(src_dir)
        say("Reading the IPA")
        try:
            with zipfile.ZipFile(source_ipa) as archive:
                _extract(archive, src_dir)
        except IPAError:
            raise
        except (OSError, zipfile.BadZipFile) as e:
            raise IPAError("The IPA could not be opened.") from e

        payload = os.path.join(src_dir, "Payload")
        apps = []
        if os.path.isdir(payload):
            apps = sorted(
                name for name in os.listdir(payload)
                if name.endswith(".app") and os.path.isdir(os.path.join(payload, name))
            )
        if not apps:
            raise IPAError("The IPA has no Payload/*.app file.")
        app_dir = os.path.join(payload, apps[0])
        info_path = os.path.join(app_dir, "Info.plist")
        try:
            with open(info_path, "rb") as handle:
                info = plistlib.load(handle)
        except Exception as e:  # noqa: BLE001
            raise IPAError("The app's Info.plist could not be read.") from e
        if not isinstance(info, dict):
            raise IPAError("The app's Info.plist could not be read.")
        if not _text(info.get("CFBundleExecutable")):
            candidate = apps[0][:-4]
            if os.path.isfile(os.path.join(app_dir, candidate)):
                info["CFBundleExecutable"] = candidate

        say("Modifying the app")
        old_id, new_id = _apply_info(app_dir, info, options, cert, notes)
        if new_id and new_id != old_id:
            _rewrite_plugins(app_dir, old_id, new_id)
        with open(info_path, "wb") as handle:
            plistlib.dump(info, handle, fmt=plistlib.FMT_BINARY)
        _remove_inside(app_dir, options.get("remove_files"))
        injected = _inject_tweaks(app_dir, options, notes)
        if injected:
            notes.append("Added tweak files: " + ", ".join(injected))
            if options.get("inject_into_extensions"):
                copied = 0
                for plug in glob.glob(os.path.join(app_dir, "PlugIns", "*.appex")):
                    ext_fw = os.path.join(plug, "Frameworks")
                    for name in injected:
                        if not name.endswith(".dylib"):
                            continue
                        source = os.path.join(app_dir, "Frameworks", name)
                        if not os.path.isfile(source):
                            source = os.path.join(app_dir, name)
                        if not os.path.isfile(source):
                            continue
                        try:
                            os.makedirs(ext_fw, exist_ok=True)
                            shutil.copyfile(source, os.path.join(ext_fw, name))
                            copied += 1
                        except OSError:
                            pass
                if copied:
                    notes.append("Tweaks also copied into app extensions.")
        if options.get("disinjection_files"):
            notes.append("Dis-injection list recorded; removing Mach-O load paths is not supported in a-Shell.")
        signing_option = options.get("signing_option") or "default"
        if options.get("remove_provisioning"):
            for base, _dirs, files in os.walk(payload):
                for name in files:
                    if name == "embedded.mobileprovision":
                        try:
                            os.remove(os.path.join(base, name))
                        except OSError:
                            pass

        say("Writing the modified IPA")
        modified = os.path.join(work, "modified.ipa")
        _repack(src_dir, modified)
        signer = "modify"
        if signing_option == "default":
            say("Signing the app")
            _sign_modified(modified, dest_ipa, cert, options, notes, say)
            signer = "signed"
        else:
            say("Saving the modified IPA")
            os.makedirs(os.path.dirname(dest_ipa) or ".", exist_ok=True)
            shutil.copyfile(modified, dest_ipa)

        meta, icon = inspect_ipa(dest_ipa)
        meta["signer"] = signer
        meta["notes"] = notes
        meta["injected"] = injected
        meta["new_id"] = new_id or meta.get("identifier") or ""
        return meta, icon
    finally:
        shutil.rmtree(work, ignore_errors=True)
