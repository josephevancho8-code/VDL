"""Virtual device lifecycle management for VDL."""

from dataclasses import dataclass
from enum import Enum

from vdl.devices.profiles import DeviceProfile, DeviceProfileManager


class DeviceState(str, Enum):
    STOPPED = "stopped"
    RUNNING = "running"
    PAUSED = "paused"


class DeviceLifecycleError(RuntimeError):
    """Raised when a device lifecycle operation is invalid."""


@dataclass
class VirtualDevice:
    profile: DeviceProfile
    state: DeviceState = DeviceState.STOPPED

    @property
    def device_id(self):
        return self.profile.device_id

    @property
    def name(self):
        return self.profile.name


class DeviceLifecycleManager:
    """Manages the simulated runtime state of virtual devices."""

    def __init__(self, profile_manager: DeviceProfileManager):
        self.profile_manager = profile_manager
        self._devices = {}

    def create_device(self, device_id):
        """Create a stopped virtual device from a saved profile."""
        if device_id in self._devices:
            raise DeviceLifecycleError(
                f"Device already exists: {device_id}"
            )

        profile = self.profile_manager.load(device_id)
        device = VirtualDevice(profile=profile)
        self._devices[device_id] = device

        return device

    def start(self, device_id):
        device = self._get_device(device_id)

        if device.state != DeviceState.STOPPED:
            raise DeviceLifecycleError(
                f"Cannot start device while it is {device.state.value}."
            )

        device.state = DeviceState.RUNNING
        return device

    def pause(self, device_id):
        device = self._get_device(device_id)

        if device.state != DeviceState.RUNNING:
            raise DeviceLifecycleError(
                "Only running devices can be paused."
            )

        device.state = DeviceState.PAUSED
        return device

    def resume(self, device_id):
        device = self._get_device(device_id)

        if device.state != DeviceState.PAUSED:
            raise DeviceLifecycleError(
                "Only paused devices can be resumed."
            )

        device.state = DeviceState.RUNNING
        return device

    def stop(self, device_id):
        device = self._get_device(device_id)

        if device.state == DeviceState.STOPPED:
            raise DeviceLifecycleError(
                "Device is already stopped."
            )

        device.state = DeviceState.STOPPED
        return device

    def get_device(self, device_id):
        return self._get_device(device_id)

    def list_devices(self):
        return list(self._devices.values())

    def remove_device(self, device_id):
        device = self._get_device(device_id)

        if device.state != DeviceState.STOPPED:
            raise DeviceLifecycleError(
                "Stop the device before removing it."
            )

        del self._devices[device_id]

    def _get_device(self, device_id):
        try:
            return self._devices[device_id]
        except KeyError:
            raise DeviceLifecycleError(
                f"Device is not registered: {device_id}"
            ) from None
