"""Application and per-user VDL data paths."""

import shutil
from pathlib import Path
from vdl.host import HostInterface

APP_ROOT = Path(__file__).resolve().parent.parent
DATA_ROOT = HostInterface.data_directory()
WORKSPACE_ROOT = DATA_ROOT / "workspace"


def initialize_user_workspace():
    WORKSPACE_ROOT.mkdir(parents=True, exist_ok=True)

    for name in ("os", "bus", "plane", "ship", "valet"):
        source = APP_ROOT / "workspace" / name
        destination = WORKSPACE_ROOT / name

        if source.is_dir() and not destination.exists():
            shutil.copytree(source, destination)

    (WORKSPACE_ROOT / "profiles").mkdir(exist_ok=True)
    (WORKSPACE_ROOT / "storage").mkdir(exist_ok=True)
