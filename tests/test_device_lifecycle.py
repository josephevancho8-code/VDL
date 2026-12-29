import tempfile
import unittest

from pathlib import Path

from vdl.devices.profiles import (
    DeviceProfile,
    DeviceProfileManager,
)
from vdl.core.lifecycle import (
    DeviceLifecycleError,
    DeviceLifecycleManager,
    DeviceState,
)


class DeviceLifecycleTests(unittest.TestCase):

    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()

        self.profile_manager = DeviceProfileManager(
            Path(self.temporary_directory.name) / "profiles"
        )

        profile = DeviceProfile(
            device_id="test-phone",
            name="Test Phone",
            device_type="phone",
            screen_width=720,
            screen_height=1600,
            ram_mb=2048,
            cpu_cores=2,
            storage_mb=32768,
        )

        self.profile_manager.save(profile)

        self.manager = DeviceLifecycleManager(
            self.profile_manager
        )

        self.device = self.manager.create_device("test-phone")

    def tearDown(self):
        self.temporary_directory.cleanup()

    def test_device_starts_stopped(self):
        self.assertEqual(
            self.device.state,
            DeviceState.STOPPED,
        )

    def test_start_device(self):
        self.manager.start("test-phone")

        self.assertEqual(
            self.device.state,
            DeviceState.RUNNING,
        )

    def test_pause_and_resume_device(self):
        self.manager.start("test-phone")
        self.manager.pause("test-phone")

        self.assertEqual(
            self.device.state,
            DeviceState.PAUSED,
        )

        self.manager.resume("test-phone")

        self.assertEqual(
            self.device.state,
            DeviceState.RUNNING,
        )

    def test_stop_device(self):
        self.manager.start("test-phone")
        self.manager.stop("test-phone")

        self.assertEqual(
            self.device.state,
            DeviceState.STOPPED,
        )

    def test_reject_duplicate_device(self):
        with self.assertRaises(DeviceLifecycleError):
            self.manager.create_device("test-phone")

    def test_reject_starting_running_device(self):
        self.manager.start("test-phone")

        with self.assertRaises(DeviceLifecycleError):
            self.manager.start("test-phone")

    def test_reject_pausing_stopped_device(self):
        with self.assertRaises(DeviceLifecycleError):
            self.manager.pause("test-phone")

    def test_reject_resuming_unpaused_device(self):
        with self.assertRaises(DeviceLifecycleError):
            self.manager.resume("test-phone")

    def test_reject_removing_running_device(self):
        self.manager.start("test-phone")

        with self.assertRaises(DeviceLifecycleError):
            self.manager.remove_device("test-phone")

    def test_remove_stopped_device(self):
        self.manager.remove_device("test-phone")

        self.assertEqual(
            self.manager.list_devices(),
            [],
        )

    def test_reject_unknown_device(self):
        with self.assertRaises(DeviceLifecycleError):
            self.manager.start("missing-device")


if __name__ == "__main__":
    unittest.main()
