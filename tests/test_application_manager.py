"""Tests for safe virtual application installation."""

import hashlib
import json
import tempfile
import unittest
import zipfile

from io import BytesIO
from pathlib import Path

from vdl.runtime.applications import (
    ApplicationManager,
    ApplicationManagerError,
)
from vdl.storage.manager import StorageManager


class ApplicationManagerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.base = Path(self.temp.name)
        self.storage = StorageManager(
            self.base / "storage" / "test-device",
            64,
        )
        self.system_apps = [
            {"id": "settings", "name": "Settings"},
            {"id": "files", "name": "Files"},
            {"id": "browser", "name": "Browser"},
            {"id": "music", "name": "Music"},
        ]
        self.manager = ApplicationManager(
            self.storage,
            self.system_apps,
        )

    def tearDown(self):
        self.temp.cleanup()

    def make_package(
        self,
        project_id="demo-app",
        name="Demo App",
        files=None,
    ):
        files = files or {
            "main.py": b'print("Hello from VDL")\n',
            "vdl-project.json": b'{"project_type":"application"}\n',
        }

        inventory = [
            {
                "path": path,
                "size_bytes": len(data),
                "sha256": hashlib.sha256(data).hexdigest(),
            }
            for path, data in files.items()
        ]

        manifest = {
            "schema_version": 1,
            "package_format": "vdlapp",
            "package_version": "1.0",
            "application": {
                "project_id": project_id,
                "name": name,
                "version": "1.0.0",
                "project_type": "application",
                "language": "python",
                "framework": None,
                "entry_point": "main.py",
            },
            "file_count": len(inventory),
            "total_size_bytes": sum(
                item["size_bytes"] for item in inventory
            ),
            "files": inventory,
        }

        output = BytesIO()
        with zipfile.ZipFile(
            output, "w", compression=zipfile.ZIP_STORED
        ) as archive:
            archive.writestr(
                "manifest.json",
                json.dumps(manifest),
            )
            for path, data in files.items():
                archive.writestr("project/" + path, data)

        return output.getvalue()

    def test_install_package_extracts_and_registers_application(self):
        record = self.manager.install_package(self.make_package())

        self.assertEqual(record["id"], "demo-app")
        self.assertEqual(record["name"], "Demo App")
        self.assertEqual(
            self.storage.get_active_filesystem().read_text(
                "Applications/Installed/demo-app/main.py"
            ),
            'print("Hello from VDL")\n',
        )
        self.assertEqual(
            self.manager.get_application("demo-app")["version"],
            "1.0.0",
        )

    def test_installed_application_persists_in_registry(self):
        self.manager.install_package(self.make_package())

        restored = ApplicationManager(
            self.storage,
            self.system_apps,
        )

        self.assertEqual(
            restored.get_application("demo-app")["name"],
            "Demo App",
        )

    def test_uninstall_removes_application_and_registry_entry(self):
        self.manager.install_package(self.make_package())

        self.assertTrue(
            self.manager.uninstall_application("demo-app")
        )
        self.assertIsNone(
            self.manager.get_application("demo-app")
        )
        self.assertFalse(
            self.storage.get_active_filesystem()
            ._resolve("Applications/Installed/demo-app")
            .exists()
        )

    def test_duplicate_installation_is_rejected(self):
        package = self.make_package()
        self.manager.install_package(package)

        with self.assertRaises(ApplicationManagerError):
            self.manager.install_package(package)

    def test_system_app_id_is_protected(self):
        package = self.make_package(
            project_id="settings",
            name="Different Settings",
        )

        with self.assertRaises(ApplicationManagerError):
            self.manager.install_package(package)

    def test_system_app_name_is_protected(self):
        package = self.make_package(
            project_id="my-settings",
            name="Settings",
        )

        with self.assertRaises(ApplicationManagerError):
            self.manager.install_package(package)

    def test_duplicate_application_name_is_rejected(self):
        self.manager.install_package(self.make_package())

        package = self.make_package(
            project_id="another-app",
            name="demo app",
        )

        with self.assertRaises(ApplicationManagerError):
            self.manager.install_package(package)

    def test_system_application_cannot_be_uninstalled(self):
        with self.assertRaises(ApplicationManagerError):
            self.manager.uninstall_application("settings")

    def test_unknown_application_cannot_be_uninstalled(self):
        with self.assertRaises(ApplicationManagerError):
            self.manager.uninstall_application("missing")

    def test_invalid_archive_is_rejected(self):
        with self.assertRaises(ApplicationManagerError):
            self.manager.install_package(b"not a zip file")

    def test_path_traversal_is_rejected(self):
        package = self.make_package(
            files={
                "../escape.txt": b"unsafe",
                "main.py": b"print('test')",
                "vdl-project.json": b"{}",
            }
        )

        with self.assertRaises(ApplicationManagerError):
            self.manager.install_package(package)

    def test_tampered_package_file_is_rejected(self):
        package = self.make_package()
        source = BytesIO(package)
        output = BytesIO()

        with zipfile.ZipFile(source, "r") as original:
            with zipfile.ZipFile(output, "w") as modified:
                for item in original.infolist():
                    data = original.read(item.filename)
                    if item.filename == "project/main.py":
                        data = b"tampered"
                    modified.writestr(item.filename, data)

        with self.assertRaises(ApplicationManagerError):
            self.manager.install_package(output.getvalue())

    def test_non_application_project_is_rejected(self):
        package = self.make_package()
        source = BytesIO(package)
        output = BytesIO()

        with zipfile.ZipFile(source, "r") as original:
            manifest = json.loads(original.read("manifest.json"))
            manifest["application"]["project_type"] = "operating_system"

            with zipfile.ZipFile(output, "w") as modified:
                for item in original.infolist():
                    data = original.read(item.filename)
                    if item.filename == "manifest.json":
                        data = json.dumps(manifest).encode("utf-8")
                    modified.writestr(item.filename, data)

        with self.assertRaises(ApplicationManagerError):
            self.manager.install_package(output.getvalue())

    def test_user_apps_are_separate_from_system_app_list(self):
        self.manager.install_package(self.make_package())

        installed = self.manager.list_applications()

        self.assertEqual(len(installed), 1)
        self.assertEqual(installed[0]["id"], "demo-app")
        self.assertEqual(
            [item["id"] for item in self.system_apps],
            ["settings", "files", "browser", "music"],
        )


if __name__ == "__main__":
    unittest.main()
