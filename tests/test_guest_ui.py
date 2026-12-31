"""Guest-defined UI and update workflow tests."""

import json
import shutil
import tempfile
import unittest

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

from vdl.runtime.engine import OSRuntime

from vdl.runtime.guest_ui import (
    default_ui,
    initialize_guest_ui,
    load_guest_ui,
    validate_guest_ui,
)

from vdl.runtime.updates import (
    build_update,
    install_update,
    rollback_update,
)

from vdl.display.layouts import (
    get_supported_form_factors,
    get_oriented_form_factor_layout,
)

from vdl.display.guest_ui import (
    home_geometry,
    app_geometry,
    handle_guest_app_tap,
)

from vdl.studio.terminal import ControlledTerminal


class GuestUITests(unittest.TestCase):

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)

        self.root = Path(temporary.name)
        self.project = self.root / "project"
        self.project.mkdir()

        self.manifest = {
            "name": "VDL Test OS",
            "display_name": "Test OS",
            "version": "1.0.0",
            "apps": [
                {"id": "settings", "name": "Settings"},
                {"id": "welcome", "name": "Welcome"},
            ],
        }

        self.write_manifest()

        config = {
            "schema_version": 1,
            "project_id": "test-ui",
            "name": "Test UI",
            "project_type": "virtual_os",
            "language": "python",
            "framework": None,
            "version": "1.0.0",
            "entry_point": "main.py",
        }

        (self.project / "vdl-project.json").write_text(
            json.dumps(config)
        )

        (self.project / "main.py").write_text("# Test OS")

    def write_manifest(self):
        (self.project / "manifest.json").write_text(
            json.dumps(self.manifest)
        )

    def write_ui(self, definition):
        (self.project / "ui.json").write_text(
            json.dumps(definition)
        )

    def custom_ui(self):
        definition = default_ui()

        definition["apps"]["welcome"] = {
            "title": "Welcome",
            "text": "Created inside VDL",
            "buttons": [
                {
                    "label": "Settings",
                    "action": "open_app",
                    "target": "settings"
                }
            ]
        }

        return definition

    def test_legacy_os_compatible(self):
        self.assertIsNone(OSRuntime(self.project).guest_ui)

    def test_initialize_preserves_existing_ui(self):
        path, created = initialize_guest_ui(self.project)
        self.assertTrue(created)

        custom = self.custom_ui()
        self.write_ui(custom)

        _, created = initialize_guest_ui(self.project)

        self.assertFalse(created)
        self.assertEqual(load_guest_ui(self.project), custom)

    def test_invalid_color_rejected(self):
        definition = default_ui()
        definition["home"]["background"] = "invalid"

        with self.assertRaises(ValueError):
            validate_guest_ui(definition, self.manifest)

    def test_unsupported_action_rejected(self):
        definition = self.custom_ui()
        definition["apps"]["welcome"]["buttons"][0]["action"] = "run"

        with self.assertRaises(ValueError):
            validate_guest_ui(definition, self.manifest)

    def test_protected_native_app_rejected(self):
        definition = self.custom_ui()
        definition["apps"]["settings"] = definition["apps"]["welcome"]

        with self.assertRaises(ValueError):
            validate_guest_ui(definition, self.manifest)

    def test_ui_update_and_rollback(self):
        installed = self.root / "installed"
        shutil.copytree(self.project, installed)

        self.manifest["version"] = "1.0.1"
        self.write_manifest()

        definition = self.custom_ui()
        self.write_ui(definition)

        package = build_update(
            self.project,
            self.root / "ui.vdlupdate",
            "1.0.0",
            ["phone"]
        )

        _, backup = install_update(
            package, installed, "phone"
        )

        self.assertEqual(
            OSRuntime(installed).guest_ui,
            definition
        )

        rollback_update(installed, backup)

        self.assertIsNone(
            OSRuntime(installed).guest_ui
        )

    def test_invalid_ui_blocks_update_build(self):
        definition = default_ui()
        definition["home"]["columns_portrait"] = 100

        self.write_ui(definition)
        self.manifest["version"] = "1.0.1"
        self.write_manifest()

        package = self.root / "invalid.vdlupdate"

        with self.assertRaises(ValueError):
            build_update(
                self.project, package, "1.0.0", ["phone"]
            )

        self.assertFalse(package.exists())

    def test_terminal_ui_commands(self):
        terminal = ControlledTerminal(self.project)

        self.assertIn(
            "Created ui.json",
            terminal.execute("ui-init")
        )

        self.assertIn(
            "PASS",
            terminal.execute("ui-check")
        )

    def test_all_device_layouts(self):
        theme = default_ui()["home"]

        for device in get_supported_form_factors():
            for orientation in ("portrait", "landscape"):

                layout = get_oriented_form_factor_layout(
                    device, orientation
                )

                geometry = home_geometry(layout, theme, 30)
                screen = geometry["screen"]

                for _, tile in geometry["items"]:
                    self.assertTrue(
                        screen.contains(tile.x, tile.y)
                    )

                    self.assertLessEqual(
                        tile.x + tile.width,
                        screen.x + screen.width
                    )

                    self.assertLessEqual(
                        tile.y + tile.height,
                        geometry["previous"].y
                    )

    def test_pagination(self):
        layout = get_oriented_form_factor_layout(
            "phone", "portrait"
        )

        theme = default_ui()["home"]

        first = home_geometry(layout, theme, 200)
        last = home_geometry(layout, theme, 200, 999)

        self.assertGreater(first["pages"], 1)

        self.assertEqual(
            last["page"],
            last["pages"] - 1
        )

        self.assertEqual(last["items"][-1][0], 199)

    def test_custom_application_navigation(self):
        layout = get_oriented_form_factor_layout(
            "phone", "portrait"
        )

        runtime = Mock()
        runtime.guest_ui = self.custom_ui()
        runtime.current_app = "welcome"

        controller = SimpleNamespace(
            runtime=runtime,
            form_factor_layout=layout
        )

        _, _, buttons, home = app_geometry(layout, 1)

        button = buttons[0]

        handle_guest_app_tap(
            controller,
            button.x + 2,
            button.y + 2
        )

        runtime.open_app.assert_called_once_with("settings")

        handle_guest_app_tap(
            controller,
            home.x + 2,
            home.y + 2
        )

        runtime.go_home.assert_called_once()
