import tempfile
import unittest
from pathlib import Path

from vdl.storage.manager import (
    StorageManager,
    StorageManagerError,
    StorageUnavailableError,
)


class StorageManagerTests(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.base = Path(self.temp_dir.name)
        self.internal = self.base / "vdl-demo-phone"

        self.manager = StorageManager(self.internal, 1024)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_internal_storage_is_created(self):
        volumes = self.manager.list_volumes()

        self.assertEqual(len(volumes), 1)
        self.assertEqual(volumes[0]["volume_id"], "internal")
        self.assertTrue(volumes[0]["available"])

    def test_internal_filesystem_is_available(self):
        filesystem = self.manager.get_active_filesystem()

        filesystem.write_text("Documents/internal.txt", "Internal data")

        self.assertEqual(
            filesystem.read_text("Documents/internal.txt"),
            "Internal data",
        )

    def test_attach_external_volume(self):
        usb = self.base / "usb"
        usb.mkdir()

        result = self.manager.attach_volume(
            "usb-one",
            "USB Drive",
            usb,
            4096,
        )

        self.assertEqual(result["kind"], "removable")
        self.assertTrue(result["available"])
        self.assertTrue((usb / "VDL").is_dir())

    def test_external_volume_has_isolated_filesystem(self):
        usb = self.base / "usb"
        usb.mkdir()

        self.manager.attach_volume("usb-one", "USB Drive", usb, 4096)

        filesystem = self.manager.get_filesystem("usb-one")
        filesystem.write_text("Documents/usb.txt", "USB data")

        self.assertEqual(
            filesystem.read_text("Documents/usb.txt"),
            "USB data",
        )

        self.assertFalse(
            (self.internal / "Documents" / "usb.txt").exists()
        )

    def test_default_volume_can_be_changed(self):
        usb = self.base / "usb"
        usb.mkdir()

        self.manager.attach_volume("usb-one", "USB Drive", usb, 4096)
        self.manager.set_default_volume("usb-one")

        self.assertEqual(
            self.manager.get_active_filesystem().root,
            (usb / "VDL" / "vdl-demo-phone" / "usb-one").resolve(),
        )

    def test_default_volume_is_persisted(self):
        usb = self.base / "usb"
        usb.mkdir()

        self.manager.attach_volume("usb-one", "USB Drive", usb, 4096)
        self.manager.set_default_volume("usb-one")

        restored = StorageManager(self.internal, 1024)

        self.assertEqual(restored.default_volume_id, "usb-one")
        self.assertTrue(restored.get_active_filesystem())

    def test_unavailable_usb_does_not_replace_internal_storage(self):
        usb = self.base / "usb"
        usb.mkdir()

        self.manager.attach_volume("usb-one", "USB Drive", usb, 4096)
        self.manager.set_default_volume("usb-one")

        guest_root = usb / "VDL" / "vdl-demo-phone" / "usb-one"

        for child in sorted(guest_root.rglob("*"), reverse=True):
            if child.is_dir():
                child.rmdir()
            else:
                child.unlink()

        guest_root.rmdir()

        with self.assertRaises(StorageUnavailableError):
            self.manager.get_active_filesystem()

        internal = self.manager.get_filesystem("internal")
        internal.write_text("Documents/safe.txt", "Still available")

        self.assertEqual(
            internal.read_text("Documents/safe.txt"),
            "Still available",
        )

    def test_detaching_default_volume_returns_to_internal(self):
        usb = self.base / "usb"
        usb.mkdir()

        self.manager.attach_volume("usb-one", "USB Drive", usb, 4096)
        self.manager.set_default_volume("usb-one")

        self.manager.detach_volume("usb-one")

        self.assertEqual(self.manager.default_volume_id, "internal")

    def test_internal_volume_cannot_be_detached(self):
        with self.assertRaises(ValueError):
            self.manager.detach_volume("internal")

    def test_duplicate_volume_id_is_rejected(self):
        usb = self.base / "usb"
        usb.mkdir()

        self.manager.attach_volume("usb-one", "USB Drive", usb, 4096)

        with self.assertRaises(ValueError):
            self.manager.attach_volume(
                "usb-one",
                "Another Drive",
                usb,
                4096,
            )

    def test_invalid_mount_location_is_rejected(self):
        with self.assertRaises(StorageUnavailableError):
            self.manager.attach_volume(
                "usb-one",
                "Missing Drive",
                self.base / "missing",
                4096,
            )

    def test_volume_metadata_is_outside_internal_storage(self):
        self.assertFalse(
            self.manager.metadata_path.is_relative_to(self.internal)
        )

    def test_invalid_volume_id_is_rejected(self):
        usb = self.base / "usb"
        usb.mkdir()

        with self.assertRaises(ValueError):
            self.manager.attach_volume(
                "../unsafe",
                "USB Drive",
                usb,
                4096,
            )


if __name__ == "__main__":
    unittest.main()
