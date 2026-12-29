import json
import tempfile
import unittest

from pathlib import Path

from vdl.runtime.engine import (
    OSRuntime,
    OSRuntimeError,
    OSState,
)


class OSRuntimeTests(unittest.TestCase):

    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.os_directory = Path(self.temporary_directory.name)

        manifest = {
            "name": "Test OS",
            "display_name": "Test Desktop",
            "version": "0.1.0",
            "apps": [
                {"id": "settings", "name": "Settings"},
                {"id": "files", "name": "Files"},
            ],
        }

        (self.os_directory / "manifest.json").write_text(
            json.dumps(manifest),
            encoding="utf-8",
        )

        self.runtime = OSRuntime(self.os_directory)

    def tearDown(self):
        self.temporary_directory.cleanup()

    def test_initial_state_is_off(self):
        self.assertEqual(self.runtime.state, OSState.OFF)

    def test_boot_reaches_home(self):
        screen = self.runtime.boot()

        self.assertEqual(self.runtime.state, OSState.HOME)
        self.assertEqual(screen.screen_id, "home")
        self.assertEqual(screen.title, "Test Desktop")

    def test_boot_records_startup_phases(self):
        self.runtime.boot()

        self.assertGreater(len(self.runtime.boot_log), 0)
        self.assertEqual(self.runtime.boot_log[-1], "System ready")

    def test_open_application(self):
        self.runtime.boot()
        screen = self.runtime.open_app("settings")

        self.assertEqual(self.runtime.state, OSState.APP)
        self.assertEqual(screen.title, "Settings")
        self.assertEqual(screen.screen_type, "app")

    def test_reject_unknown_application(self):
        self.runtime.boot()

        with self.assertRaises(OSRuntimeError):
            self.runtime.open_app("missing")

    def test_return_home(self):
        self.runtime.boot()
        self.runtime.open_app("settings")
        screen = self.runtime.go_home()

        self.assertEqual(self.runtime.state, OSState.HOME)
        self.assertEqual(screen.screen_id, "home")
        self.assertIsNone(self.runtime.current_app)

    def test_shutdown(self):
        self.runtime.boot()
        self.runtime.shutdown()

        self.assertEqual(self.runtime.state, OSState.OFF)
        self.assertIsNone(self.runtime.current_screen)

    def test_reject_double_boot(self):
        self.runtime.boot()

        with self.assertRaises(OSRuntimeError):
            self.runtime.boot()

    def test_reject_opening_app_before_boot(self):
        with self.assertRaises(OSRuntimeError):
            self.runtime.open_app("settings")

    def test_reject_shutdown_when_already_off(self):
        with self.assertRaises(OSRuntimeError):
            self.runtime.shutdown()

    def test_list_available_apps(self):
        apps = self.runtime.get_available_apps()

        self.assertEqual(len(apps), 2)
        self.assertEqual(apps[0]["id"], "settings")



if __name__ == "__main__":
    unittest.main()


class OSRuntimeStorageTests(unittest.TestCase):

    def setUp(self):
        from vdl.storage.manager import StorageManager

        self.temporary_directory = tempfile.TemporaryDirectory()
        self.base = Path(self.temporary_directory.name)

        os_directory = self.base / "os"
        os_directory.mkdir()

        manifest = {
            "name": "Test OS",
            "display_name": "Test Desktop",
            "version": "0.1.0",
            "apps": [
                {"id": "settings", "name": "Settings"},
                {"id": "files", "name": "Files"},
            ],
        }

        (os_directory / "manifest.json").write_text(
            json.dumps(manifest),
            encoding="utf-8",
        )

        storage = StorageManager(
            self.base / "storage" / "test-device",
            128,
        )

        self.runtime = OSRuntime(
            os_directory,
            storage_manager=storage,
        )

    def tearDown(self):
        self.temporary_directory.cleanup()

    def test_move_file_through_runtime(self):
        self.runtime.write_file("Documents/source.txt", "Runtime move")

        self.runtime.move_file(
            "Documents/source.txt",
            "Downloads/source.txt",
        )

        self.assertEqual(
            self.runtime.read_file("Downloads/source.txt"),
            "Runtime move",
        )

        with self.assertRaises(FileNotFoundError):
            self.runtime.read_file("Documents/source.txt")

    def test_move_folder_through_runtime(self):
        self.runtime.create_folder("Documents/Project")
        self.runtime.write_file(
            "Documents/Project/notes.txt",
            "Project notes",
        )

        self.runtime.move_file(
            "Documents/Project",
            "Downloads/Project",
        )

        self.assertEqual(
            self.runtime.read_file("Downloads/Project/notes.txt"),
            "Project notes",
        )

        self.assertEqual(
            self.runtime.list_files("Documents"),
            [],
        )

    def test_move_collision_through_runtime_preserves_files(self):
        self.runtime.write_file("Documents/source.txt", "Original")
        self.runtime.write_file("Downloads/source.txt", "Existing")

        with self.assertRaises(FileExistsError):
            self.runtime.move_file(
                "Documents/source.txt",
                "Downloads/source.txt",
            )

        self.assertEqual(
            self.runtime.read_file("Documents/source.txt"),
            "Original",
        )
        self.assertEqual(
            self.runtime.read_file("Downloads/source.txt"),
            "Existing",
        )

    def test_copy_file_through_runtime(self):
        self.runtime.write_file("Documents/source.txt", "Runtime copy")
        self.runtime.copy_file("Documents/source.txt", "Downloads/copied.txt")

        self.assertEqual(
            self.runtime.read_file("Downloads/copied.txt"),
            "Runtime copy",
        )
        self.assertEqual(
            self.runtime.read_file("Documents/source.txt"),
            "Runtime copy",
        )

    def test_rename_file_through_runtime(self):
        self.runtime.write_file("Documents/old.txt", "Runtime rename")

        self.runtime.rename_file("Documents/old.txt", "new.txt")

        self.assertEqual(
            self.runtime.read_file("Documents/new.txt"),
            "Runtime rename",
        )
        self.assertEqual(
            self.runtime.list_files("Documents")[0]["name"],
            "new.txt",
        )

    def test_list_default_folders(self):
        entries = self.runtime.list_files()

        self.assertEqual(
            {entry["name"] for entry in entries},
            {"Documents", "Downloads", "Pictures", "Music"},
        )

    def test_create_and_list_folder(self):
        self.runtime.create_folder("Documents/Projects")

        entries = self.runtime.list_files("Documents")

        self.assertEqual(entries[0]["name"], "Projects")
        self.assertEqual(entries[0]["type"], "folder")

    def test_write_and_read_file(self):
        self.runtime.write_file(
            "Documents/hello.txt",
            "Hello from the virtual OS!",
        )

        self.assertEqual(
            self.runtime.read_file("Documents/hello.txt"),
            "Hello from the virtual OS!",
        )

    def test_delete_file(self):
        self.runtime.write_file("Documents/delete.txt", "Remove me")

        self.runtime.delete_file("Documents/delete.txt")

        self.assertEqual(
            self.runtime.list_files("Documents"),
            [],
        )

    def test_storage_information(self):
        self.runtime.write_file("Documents/data.txt", "12345")

        info = self.runtime.get_storage_information()

        self.assertEqual(info["used_bytes"], 5)
        self.assertGreater(info["available_bytes"], 0)

    def test_storage_volumes(self):
        volumes = self.runtime.get_storage_volumes()

        self.assertEqual(len(volumes), 1)
        self.assertEqual(volumes[0]["volume_id"], "internal")

    def test_runtime_without_storage_rejects_file_operations(self):
        runtime = OSRuntime(self.base / "os")

        with self.assertRaises(OSRuntimeError):
            runtime.list_files()
