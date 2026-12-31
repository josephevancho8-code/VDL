"""Versioned, portable guest operating system UI definitions."""

import json
import re

from pathlib import Path


UI_FILENAME = "ui.json"
UI_SCHEMA_VERSION = 1
MAX_UI_BYTES = 65536

PROTECTED_APPS = {
    "settings", "files", "browser", "music"
}


def default_ui():
    return {
        "schema_version": 1,
        "home": {
            "title": "VDL Virtual OS",
            "subtitle": "Welcome to your virtual device",
            "background": "#E9EFF8",
            "foreground": "#263653",
            "secondary": "#65738A",
            "accent": "#3978D4",
            "columns_portrait": 3,
            "columns_landscape": 4
        },
        "apps": {}
    }


def _require_fields(value, required, label):
    if not isinstance(value, dict) or set(value) != set(required):
        raise ValueError(f"Invalid fields in {label}.")


def _text(value, label, maximum, allow_empty=False):
    if (
        not isinstance(value, str)
        or len(value) > maximum
        or (not allow_empty and not value.strip())
        or any(ord(c) < 32 and c != "\n" for c in value)
    ):
        raise ValueError(f"Invalid text: {label}.")


def validate_guest_ui(definition, manifest):
    _require_fields(
        definition,
        {"schema_version", "home", "apps"},
        "UI definition"
    )

    if (
        type(definition["schema_version"]) is not int
        or definition["schema_version"] != UI_SCHEMA_VERSION
    ):
        raise ValueError("Unsupported UI schema version.")

    home = definition["home"]

    _require_fields(
        home,
        {
            "title", "subtitle", "background", "foreground",
            "secondary", "accent",
            "columns_portrait", "columns_landscape"
        },
        "home screen"
    )

    _text(home["title"], "home title", 80)
    _text(home["subtitle"], "home subtitle", 120, True)

    for key in ("background", "foreground", "secondary", "accent"):
        value = home[key]

        if not isinstance(value, str) or not re.fullmatch(
            r"#[0-9a-fA-F]{6}", value
        ):
            raise ValueError(f"Invalid UI color: {key}.")

    for key, maximum in (
        ("columns_portrait", 5),
        ("columns_landscape", 8)
    ):
        value = home[key]

        if type(value) is not int or not 1 <= value <= maximum:
            raise ValueError(f"Invalid UI column count: {key}.")

    manifest_apps = manifest.get("apps")

    if not isinstance(manifest_apps, list) or not all(
        isinstance(app, dict)
        and isinstance(app.get("id"), str)
        for app in manifest_apps
    ):
        raise ValueError("Invalid OS application manifest.")

    app_ids = {app["id"] for app in manifest_apps}

    apps = definition["apps"]

    if not isinstance(apps, dict) or len(apps) > 100:
        raise ValueError("Invalid guest application definitions.")

    for app_id, screen in apps.items():

        if app_id not in app_ids:
            raise ValueError(f"Application not declared: {app_id}")

        if app_id in PROTECTED_APPS:
            raise ValueError(
                f"Native application UI cannot yet be replaced: {app_id}"
            )

        _require_fields(
            screen,
            {"title", "text", "buttons"},
            f"application {app_id}"
        )

        _text(screen["title"], "application title", 80)
        _text(screen["text"], "application content", 500, True)

        buttons = screen["buttons"]

        if not isinstance(buttons, list) or len(buttons) > 4:
            raise ValueError("Application supports up to four buttons.")

        for button in buttons:

            if not isinstance(button, dict):
                raise ValueError("Invalid UI button.")

            action = button.get("action")

            if action == "home":
                _require_fields(
                    button, {"label", "action"}, "home button"
                )

            elif action == "open_app":
                _require_fields(
                    button,
                    {"label", "action", "target"},
                    "application button"
                )

                if (
                    not isinstance(button["target"], str)
                    or button["target"] not in app_ids
                ):
                    raise ValueError("Unknown application target.")

            else:
                raise ValueError("Unsupported guest UI action.")

            _text(button["label"], "button label", 60)

    return definition


def load_guest_ui(directory, manifest=None):
    directory = Path(directory)
    path = directory / UI_FILENAME

    if path.is_symlink():
        raise ValueError("Symbolic UI file rejected.")

    if not path.exists():
        return None

    if not path.is_file():
        raise ValueError("Invalid UI file.")

    with path.open("rb") as file:
        content = file.read(MAX_UI_BYTES + 1)

    if len(content) > MAX_UI_BYTES:
        raise ValueError("UI definition exceeds 64 KB.")

    if manifest is None:
        manifest = json.loads(
            (directory / "manifest.json").read_text(encoding="utf-8")
        )

    if not isinstance(manifest, dict):
        raise ValueError("Invalid OS manifest.")

    definition = json.loads(content.decode("utf-8"))

    return validate_guest_ui(definition, manifest)


def initialize_guest_ui(directory):
    from vdl.studio.project_manager import ProjectManager

    directory = Path(directory)

    project = ProjectManager().open_project(directory)

    if project.project_type not in ("os", "virtual_os"):
        raise ValueError("Select a virtual OS project first.")

    path = directory / UI_FILENAME

    if path.exists() or path.is_symlink():
        load_guest_ui(directory)
        return path, False

    manifest = json.loads(
        (directory / "manifest.json").read_text(encoding="utf-8")
    )

    definition = validate_guest_ui(default_ui(), manifest)

    with path.open("x", encoding="utf-8") as file:
        json.dump(definition, file, indent=4)
        file.write("\n")

    return path, True
