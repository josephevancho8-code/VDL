import tempfile
import unittest
from pathlib import Path

from vdl.storage.filesystem import (
    VirtualFilesystem,
    VirtualFilesystemError,
    StorageLimitError,
)


class VirtualFilesystemTests(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name) / "virtual-device"
        self.filesystem = VirtualFilesystem(self.root, 1)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_creates_default_folders(self):
        entries = self.filesystem.list_directory("")
        names = {entry["name"] for entry in entries}

        self.assertEqual(
            names,
            {"Documents", "Downloads", "Pictures", "Music"},
        )

    def test_create_folder(self):
        self.filesystem.create_folder("Documents/Projects")

        self.assertTrue(
            (self.root / "Documents" / "Projects").is_dir()
        )

    def test_write_and_read_text(self):
        self.filesystem.write_text(
            "Documents/hello.txt",
            "Hello from VDL!",
        )

        content = self.filesystem.read_text("Documents/hello.txt")
        self.assertEqual(content, "Hello from VDL!")

    def test_write_and_read_binary(self):
        content = bytes([0, 1, 2, 127, 128, 255])

        self.filesystem.write_bytes("Downloads/package.vdlapp", content)

        self.assertEqual(
            self.filesystem.read_bytes("Downloads/package.vdlapp"),
            content,
        )

    def test_binary_write_rejects_text(self):
        with self.assertRaises(TypeError):
            self.filesystem.write_bytes("Downloads/package.vdlapp", "not bytes")

    def test_binary_write_enforces_storage_limit(self):
        filesystem = VirtualFilesystem(self.root / "binary-small", 1)

        with self.assertRaises(StorageLimitError):
            filesystem.write_bytes(
                "large.vdlapp",
                b"x" * (1024 * 1024 + 1),
            )

    def test_binary_write_replaces_existing_file_safely(self):
        self.filesystem.write_bytes("Downloads/package.vdlapp", b"original")
        self.filesystem.write_bytes("Downloads/package.vdlapp", b"updated")

        self.assertEqual(
            self.filesystem.read_bytes("Downloads/package.vdlapp"),
            b"updated",
        )

    def test_list_directory(self):
        self.filesystem.write_text("Documents/note.txt", "Test")

        entries = self.filesystem.list_directory("Documents")

        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]["name"], "note.txt")
        self.assertEqual(entries[0]["type"], "file")
        self.assertEqual(entries[0]["size_bytes"], 4)

    def test_delete_file(self):
        self.filesystem.write_text("Documents/delete.txt", "Remove me")

        self.filesystem.delete("Documents/delete.txt")

        self.assertEqual(
            self.filesystem.list_directory("Documents"),
            [],
        )

    def test_delete_nonempty_folder_requires_recursive(self):
        self.filesystem.write_text("Documents/keep.txt", "Data")

        with self.assertRaises(OSError):
            self.filesystem.delete("Documents")

        self.filesystem.delete("Documents", recursive=True)

        self.assertFalse((self.root / "Documents").exists())

    def test_storage_usage(self):
        self.filesystem.write_text("Documents/usage.txt", "12345")

        info = self.filesystem.storage_information()

        self.assertEqual(info["used_bytes"], 5)
        self.assertEqual(
            info["available_bytes"],
            info["capacity_bytes"] - 5,
        )

    def test_storage_limit_is_enforced(self):
        filesystem = VirtualFilesystem(self.root / "small", 1)

        with self.assertRaises(StorageLimitError):
            filesystem.write_text(
                "large.txt",
                "x" * (1024 * 1024 + 1),
            )

    def test_path_traversal_is_rejected(self):
        with self.assertRaises(ValueError):
            self.filesystem.write_text("../outside.txt", "Unsafe")

    def test_absolute_paths_are_rejected(self):
        with self.assertRaises(ValueError):
            self.filesystem.read_text("/etc/passwd")

    def test_storage_root_cannot_be_deleted(self):
        with self.assertRaises(ValueError):
            self.filesystem.delete("")

    def test_symlink_escape_is_rejected(self):
        outside = Path(self.temp_dir.name) / "outside"
        outside.mkdir()

        link = self.root / "external"
        link.symlink_to(outside, target_is_directory=True)

        with self.assertRaises(VirtualFilesystemError):
            self.filesystem.list_directory("external")

    def test_overwriting_file_updates_usage(self):
        self.filesystem.write_text("Documents/change.txt", "12345")
        self.filesystem.write_text("Documents/change.txt", "12")

        info = self.filesystem.storage_information()

        self.assertEqual(info["used_bytes"], 2)


    def test_rename_file_preserves_content(self):
        self.filesystem.write_text("Documents/old.txt", "Important data")

        self.filesystem.rename("Documents/old.txt", "new.txt")

        self.assertEqual(
            self.filesystem.read_text("Documents/new.txt"),
            "Important data",
        )
        self.assertFalse((self.root / "Documents" / "old.txt").exists())

    def test_rename_folder(self):
        self.filesystem.create_folder("Documents/OldFolder")
        self.filesystem.write_text(
            "Documents/OldFolder/note.txt",
            "Keep this",
        )

        self.filesystem.rename("Documents/OldFolder", "NewFolder")

        self.assertEqual(
            self.filesystem.read_text("Documents/NewFolder/note.txt"),
            "Keep this",
        )

    def test_rename_rejects_existing_destination(self):
        self.filesystem.write_text("Documents/first.txt", "First")
        self.filesystem.write_text("Documents/second.txt", "Second")

        with self.assertRaises(FileExistsError):
            self.filesystem.rename("Documents/first.txt", "second.txt")

        self.assertEqual(
            self.filesystem.read_text("Documents/first.txt"),
            "First",
        )

    def test_rename_rejects_invalid_names(self):
        self.filesystem.write_text("Documents/file.txt", "Data")

        for invalid_name in ("", "   ", ".", "..", "../outside.txt", "bad/name", "bad\\\\name"):
            with self.subTest(name=invalid_name):
                with self.assertRaises(ValueError):
                    self.filesystem.rename("Documents/file.txt", invalid_name)

    def test_rename_rejects_missing_source(self):
        with self.assertRaises(FileNotFoundError):
            self.filesystem.rename("Documents/missing.txt", "new.txt")

    def test_rename_rejects_storage_root(self):
        with self.assertRaises(ValueError):
            self.filesystem.rename("", "NewRoot")


    def test_move_file_preserves_content_and_removes_source(self):
        self.filesystem.write_text("Documents/source.txt", "Move this")
        self.filesystem.move("Documents/source.txt", "Downloads/source.txt")

        self.assertFalse((self.root / "Documents/source.txt").exists())
        self.assertEqual(
            self.filesystem.read_text("Downloads/source.txt"),
            "Move this",
        )

    def test_move_folder_preserves_structure_and_contents(self):
        self.filesystem.create_folder("Documents/Project/Notes")
        self.filesystem.write_text(
            "Documents/Project/Notes/plan.txt", "Project plan"
        )

        self.filesystem.move("Documents/Project", "Downloads/Project")

        self.assertFalse((self.root / "Documents/Project").exists())
        self.assertEqual(
            self.filesystem.read_text("Downloads/Project/Notes/plan.txt"),
            "Project plan",
        )

    def test_move_rejects_existing_destination_without_data_loss(self):
        self.filesystem.write_text("Documents/source.txt", "Source")
        self.filesystem.write_text("Downloads/source.txt", "Keep existing")

        with self.assertRaises(FileExistsError):
            self.filesystem.move(
                "Documents/source.txt", "Downloads/source.txt"
            )

        self.assertEqual(
            self.filesystem.read_text("Documents/source.txt"), "Source"
        )
        self.assertEqual(
            self.filesystem.read_text("Downloads/source.txt"), "Keep existing"
        )

    def test_move_rejects_moving_folder_into_itself(self):
        self.filesystem.create_folder("Documents/Project")

        with self.assertRaises(ValueError):
            self.filesystem.move(
                "Documents/Project", "Documents/Project/Backup"
            )

    def test_move_rejects_missing_source(self):
        with self.assertRaises(FileNotFoundError):
            self.filesystem.move(
                "Documents/missing.txt", "Downloads/missing.txt"
            )

    def test_move_rejects_storage_root(self):
        with self.assertRaises(ValueError):
            self.filesystem.move("", "Downloads/storage")

    def test_move_does_not_require_additional_storage_capacity(self):
        self.filesystem.write_text("Documents/source.txt", "123456")
        self.filesystem.capacity_bytes = 6

        self.filesystem.move("Documents/source.txt", "Downloads/source.txt")

        self.assertEqual(
            self.filesystem.read_text("Downloads/source.txt"), "123456"
        )

    def test_copy_file_preserves_content(self):
        self.filesystem.write_text("Documents/source.txt", "Copy this text")
        self.filesystem.copy("Documents/source.txt", "Downloads/source.txt")
        self.assertEqual(
            self.filesystem.read_text("Downloads/source.txt"),
            "Copy this text",
        )
        self.assertEqual(
            self.filesystem.read_text("Documents/source.txt"),
            "Copy this text",
        )

    def test_copy_folder_preserves_structure_and_contents(self):
        self.filesystem.create_folder("Documents/Project/Notes")
        self.filesystem.write_text(
            "Documents/Project/Notes/plan.txt", "Project plan"
        )
        self.filesystem.write_text(
            "Documents/Project/readme.txt", "Project readme"
        )

        self.filesystem.copy("Documents/Project", "Downloads/Project")

        self.assertEqual(
            self.filesystem.read_text("Downloads/Project/Notes/plan.txt"),
            "Project plan",
        )
        self.assertEqual(
            self.filesystem.read_text("Downloads/Project/readme.txt"),
            "Project readme",
        )
        self.assertTrue((self.root / "Documents/Project").is_dir())

    def test_copy_rejects_existing_destination(self):
        self.filesystem.write_text("Documents/source.txt", "Source")
        self.filesystem.write_text("Downloads/source.txt", "Keep existing")

        with self.assertRaises(FileExistsError):
            self.filesystem.copy("Documents/source.txt", "Downloads/source.txt")

        self.assertEqual(
            self.filesystem.read_text("Downloads/source.txt"),
            "Keep existing",
        )

    def test_copy_rejects_missing_source(self):
        with self.assertRaises(FileNotFoundError):
            self.filesystem.copy(
                "Documents/missing.txt", "Downloads/missing.txt"
            )

    def test_copy_rejects_copying_folder_into_itself(self):
        self.filesystem.create_folder("Documents/Project")
        self.filesystem.write_text("Documents/Project/note.txt", "Data")

        with self.assertRaises(ValueError):
            self.filesystem.copy(
                "Documents/Project", "Documents/Project/Backup"
            )

    def test_copy_enforces_storage_capacity(self):
        self.filesystem.write_text("Documents/source.txt", "1234")
        self.filesystem.capacity_bytes = 6

        with self.assertRaises(StorageLimitError):
            self.filesystem.copy("Documents/source.txt", "Downloads/copy.txt")

        self.assertFalse((self.root / "Downloads/copy.txt").exists())

    def test_copy_rejects_symlinks_inside_folder(self):
        self.filesystem.create_folder("Documents/LinkedFolder")
        outside_file = self.root.parent / "outside.txt"
        outside_file.write_text("Outside data")

        (self.root / "Documents/LinkedFolder/outside-link.txt").symlink_to(
            outside_file
        )

        with self.assertRaises(VirtualFilesystemError):
            self.filesystem.copy(
                "Documents/LinkedFolder", "Downloads/LinkedFolder"
            )

        self.assertFalse((self.root / "Downloads/LinkedFolder").exists())


if __name__ == "__main__":
    unittest.main()
