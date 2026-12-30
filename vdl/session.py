"""Launch the VDL virtual device laboratory."""

from pathlib import Path

from vdl.devices.profiles import (
    DeviceProfile,
    DeviceProfileManager,
)
from vdl.core.lifecycle import DeviceLifecycleManager
from vdl.runtime.engine import OSRuntime
from vdl.runtime.environment import RuntimeEnvironment
from vdl.runtime.os_installation import initialize_installed_os
from vdl.storage.manager import StorageManager
from vdl.paths import DATA_ROOT, WORKSPACE_ROOT, initialize_user_workspace


PROFILE_DIRECTORY = WORKSPACE_ROOT / "profiles"

DEMO_DEVICE_ID = "vdl-demo-phone"


def create_session():
    initialize_user_workspace()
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
        WORKSPACE_ROOT / "storage" / device.device_id,
        device.profile.storage_mb,
    )

    environment = RuntimeEnvironment()

    installed_os = initialize_installed_os(
        WORKSPACE_ROOT / "os",
        DATA_ROOT / "virtual-os" / device.device_id / "installed",
        runtime_environment=environment,
    )

    runtime = OSRuntime(
        installed_os,
        storage_manager=storage_manager,
        runtime_environment=environment,
    )

    return lifecycle_manager, device, runtime, profile_manager
