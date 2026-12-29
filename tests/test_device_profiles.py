import tempfile
import unittest

from pathlib import Path

from vdl.devices.profiles import (
    DeviceProfile,
    DeviceProfileManager,
)


class DeviceProfileTests(unittest.TestCase):

    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.manager = DeviceProfileManager(
            Path(self.temporary_directory.name) / "profiles"
        )

        self.profile = DeviceProfile(
            device_id="budget-phone",
            name="Budget Phone",
            device_type="phone",
            screen_width=720,
            screen_height=1600,
            ram_mb=2048,
            cpu_cores=2,
            storage_mb=32768,
        )

    def tearDown(self):
        self.temporary_directory.cleanup()

    def test_save_and_load(self):
        self.manager.save(self.profile)
        loaded = self.manager.load("budget-phone")

        self.assertEqual(loaded, self.profile)

    def test_list_profiles(self):
        self.manager.save(self.profile)

        profiles = self.manager.list_profiles()

        self.assertEqual(len(profiles), 1)
        self.assertEqual(profiles[0].device_id, "budget-phone")

    def test_delete_profile(self):
        self.manager.save(self.profile)
        self.manager.delete("budget-phone")

        self.assertEqual(self.manager.list_profiles(), [])

    def test_reject_invalid_device_type(self):
        with self.assertRaises(ValueError):
            DeviceProfile(
                device_id="bad-device",
                name="Invalid Device",
                device_type="unknown",
                screen_width=720,
                screen_height=1600,
                ram_mb=2048,
                cpu_cores=2,
                storage_mb=32768,
            )

    def test_reject_invalid_memory(self):
        with self.assertRaises(ValueError):
            DeviceProfile(
                device_id="bad-memory",
                name="Invalid Memory",
                device_type="phone",
                screen_width=720,
                screen_height=1600,
                ram_mb=64,
                cpu_cores=2,
                storage_mb=32768,
            )


if __name__ == "__main__":
    unittest.main()
