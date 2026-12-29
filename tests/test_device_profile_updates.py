import tempfile
import unittest

from pathlib import Path

from vdl.devices.profiles import (
    DeviceProfile,
    DeviceProfileManager,
)


class TestDeviceProfileUpdates(unittest.TestCase):

    def setUp(self):
        self.temp_directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_directory.cleanup)

        self.manager = DeviceProfileManager(
            Path(self.temp_directory.name)
        )

        self.profile = DeviceProfile(
            device_id="settings-test",
            name="Settings Test Phone",
            device_type="phone",
            screen_width=720,
            screen_height=1600,
            ram_mb=2048,
            cpu_cores=2,
            storage_mb=32768,
        )

        self.manager.save(self.profile)

    def test_update_profile_saves_changes(self):
        updated = self.manager.update_profile(
            "settings-test",
            ram_mb=4096,
            cpu_cores=4,
        )

        loaded = self.manager.load("settings-test")

        self.assertEqual(updated.ram_mb, 4096)
        self.assertEqual(updated.cpu_cores, 4)
        self.assertEqual(loaded.ram_mb, 4096)
        self.assertEqual(loaded.cpu_cores, 4)

    def test_update_preserves_unchanged_fields(self):
        updated = self.manager.update_profile(
            "settings-test",
            ram_mb=4096,
        )

        self.assertEqual(updated.screen_width, 720)
        self.assertEqual(updated.screen_height, 1600)
        self.assertEqual(updated.cpu_cores, 2)

    def test_invalid_hardware_value_is_rejected(self):
        with self.assertRaises(ValueError):
            self.manager.update_profile(
                "settings-test",
                ram_mb=100,
            )

        self.assertEqual(
            self.manager.load("settings-test").ram_mb,
            2048,
        )

    def test_unknown_field_is_rejected(self):
        with self.assertRaises(ValueError):
            self.manager.update_profile(
                "settings-test",
                graphics_card="imaginary",
            )

    def test_device_id_cannot_be_changed(self):
        with self.assertRaises(ValueError):
            self.manager.update_profile(
                "settings-test",
                device_id="different-device",
            )

        self.assertEqual(
            self.manager.load("settings-test").device_id,
            "settings-test",
        )


if __name__ == "__main__":
    unittest.main()


class TestDeviceIdentityUpdates(TestDeviceProfileUpdates):

    def test_update_device_name(self):
        updated = self.manager.update_profile(
            "settings-test",
            name="My Custom Device",
        )

        self.assertEqual(updated.name, "My Custom Device")
        self.assertEqual(
            self.manager.load("settings-test").name,
            "My Custom Device",
        )

    def test_update_device_type(self):
        updated = self.manager.update_profile(
            "settings-test",
            device_type="tablet",
        )

        self.assertEqual(updated.device_type, "tablet")
        self.assertEqual(
            self.manager.load("settings-test").device_type,
            "tablet",
        )

    def test_invalid_device_type_does_not_change_saved_profile(self):
        with self.assertRaises(ValueError):
            self.manager.update_profile(
                "settings-test",
                device_type="spaceship",
            )

        self.assertEqual(
            self.manager.load("settings-test").device_type,
            "phone",
        )

    def test_empty_device_name_is_rejected(self):
        with self.assertRaises(ValueError):
            self.manager.update_profile(
                "settings-test",
                name="   ",
            )

        self.assertEqual(
            self.manager.load("settings-test").name,
            "Settings Test Phone",
        )
