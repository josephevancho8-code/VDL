"""Launch the VDL virtual device laboratory."""

import tkinter as tk
from pathlib import Path

from vdl.devices.profiles import (
    DeviceProfile,
    DeviceProfileManager,
)
from vdl.core.lifecycle import DeviceLifecycleManager
from vdl.display.window import DeviceWindow
from vdl.runtime.engine import OSRuntime
from vdl.storage.manager import StorageManager


PROJECT_ROOT = Path(__file__).resolve().parent.parent
PROFILE_DIRECTORY = PROJECT_ROOT / "workspace" / "profiles"

DEMO_DEVICE_ID = "vdl-demo-phone"


def main():
    profile_manager = DeviceProfileManager(PROFILE_DIRECTORY)

    try:
        profile_manager.load(DEMO_DEVICE_ID)
    except FileNotFoundError:
        demo_profile = DeviceProfile(
            device_id=DEMO_DEVICE_ID,
            name="VDL Demo Phone",
            device_type="phone",
            screen_width=720,
            screen_height=1600,
            ram_mb=2048,
            cpu_cores=2,
            storage_mb=32768,
        )
        profile_manager.save(demo_profile)

    lifecycle_manager = DeviceLifecycleManager(profile_manager)
    device = lifecycle_manager.create_device(DEMO_DEVICE_ID)

    storage_manager = StorageManager(
        PROJECT_ROOT / "workspace" / "storage" / device.device_id,
        device.profile.storage_mb,
    )

    runtime = OSRuntime(
        PROJECT_ROOT / "workspace" / "os",
        storage_manager=storage_manager,
    )

    root = tk.Tk()
    DeviceWindow(
        root, lifecycle_manager, device, runtime, profile_manager
    )

    root.mainloop()


if __name__ == "__main__":
    main()
