"""Signing options, the same fields as NexStore's Options (OptionsManager.swift)."""

import random
import string

APPEARANCES = ("default", "Light", "Dark")
MINIMUM_OS = ("default", "16.0", "15.0", "14.0", "13.0", "12.0")
SIGNING_OPTIONS = ("default", "onlyModify")
INJECT_PATHS = ("@executable_path", "@rpath")
INJECT_FOLDERS = ("/", "/Frameworks/")

BOOL_KEYS = (
    "ppq_protection",
    "dynamic_protection",
    "file_sharing",
    "itunes_file_sharing",
    "pro_motion",
    "game_mode",
    "ipad_fullscreen",
    "remove_url_scheme",
    "remove_provisioning",
    "change_language_files",
    "inject_into_extensions",
    "experiment_support_liquid_glass",
    "experiment_replace_substrate_with_ellekit",
    "post_install_app_after_signed",
    "post_delete_app_after_signed",
)
LIST_KEYS = ("injection_files", "disinjection_files", "remove_files")
MAP_KEYS = ("identifiers", "display_names")


def random_ppq_string():
    alphabet = string.ascii_letters + string.digits
    return "".join(random.choice(alphabet) for _ in range(6))


def defaults():
    return {
        "app_name": None,
        "app_version": None,
        "app_identifier": None,
        "app_appearance": "default",
        "minimum_app_requirement": "default",
        "signing_option": "default",
        "inject_path": "@executable_path",
        "inject_folder": "/Frameworks/",
        "ppq_string": random_ppq_string(),
        "ppq_protection": False,
        "dynamic_protection": False,
        "identifiers": {},
        "display_names": {},
        "injection_files": [],
        "disinjection_files": [],
        "remove_files": [],
        "file_sharing": False,
        "itunes_file_sharing": False,
        "pro_motion": False,
        "game_mode": False,
        "ipad_fullscreen": False,
        "remove_url_scheme": False,
        "remove_provisioning": False,
        "change_language_files": False,
        "inject_into_extensions": False,
        "experiment_support_liquid_glass": False,
        "experiment_replace_substrate_with_ellekit": False,
        "post_install_app_after_signed": False,
        "post_delete_app_after_signed": False,
    }


def _bool(value):
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    if isinstance(value, str):
        return value.strip().lower() in ("1", "true", "yes", "on")
    return bool(value)


def normalize(raw, base=None):
    """Return a complete options dict from `raw`, over `base` (or the defaults)."""
    result = dict(defaults() if base is None else base)
    raw = raw if isinstance(raw, dict) else {}

    for key in ("app_name", "app_version", "app_identifier"):
        if key in raw:
            value = raw[key]
            if value is None:
                result[key] = None
            elif isinstance(value, str):
                result[key] = value.strip() or None
            else:
                result[key] = str(value).strip() or None

    if isinstance(raw.get("app_appearance"), str):
        value = raw["app_appearance"].strip()
        low = value.lower()
        if value in APPEARANCES:
            result["app_appearance"] = value
        elif low == "light":
            result["app_appearance"] = "Light"
        elif low == "dark":
            result["app_appearance"] = "Dark"
        else:
            result["app_appearance"] = "default"

    if isinstance(raw.get("minimum_app_requirement"), str):
        value = raw["minimum_app_requirement"].strip()
        result["minimum_app_requirement"] = value if value in MINIMUM_OS else "default"

    if isinstance(raw.get("signing_option"), str):
        value = raw["signing_option"].strip()
        if value in ("modify", "Modify", "only_modify"):
            value = "onlyModify"
        result["signing_option"] = value if value in SIGNING_OPTIONS else "default"

    if isinstance(raw.get("inject_path"), str):
        value = raw["inject_path"].strip()
        result["inject_path"] = value if value in INJECT_PATHS else "@executable_path"

    if isinstance(raw.get("inject_folder"), str):
        value = raw["inject_folder"].strip()
        if value == "Frameworks":
            value = "/Frameworks/"
        result["inject_folder"] = value if value in INJECT_FOLDERS else "/Frameworks/"

    if isinstance(raw.get("ppq_string"), str):
        result["ppq_string"] = raw["ppq_string"].strip()[:32]

    for key in BOOL_KEYS:
        if key in raw:
            result[key] = _bool(raw[key])

    for key in LIST_KEYS:
        if key in raw:
            value = raw[key]
            if isinstance(value, str):
                items = [line.strip() for line in value.splitlines() if line.strip()]
            elif isinstance(value, list):
                items = [str(item).strip() for item in value if str(item).strip()]
            else:
                items = []
            clean = []
            for item in items:
                if item not in clean:
                    clean.append(item)
            result[key] = clean[:200]

    for key in MAP_KEYS:
        if key in raw:
            value = raw[key]
            if isinstance(value, str):
                mapping = {}
                for line in value.splitlines():
                    if "=" in line:
                        old, new = line.split("=", 1)
                        if old.strip() and new.strip():
                            mapping[old.strip()] = new.strip()
                result[key] = mapping
            elif isinstance(value, dict):
                clean = {}
                for old, new in value.items():
                    if isinstance(old, str) and isinstance(new, str) and old.strip() and new.strip():
                        clean[old.strip()] = new.strip()
                result[key] = clean
            else:
                result[key] = {}

    return result
