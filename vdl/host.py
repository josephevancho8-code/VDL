"""Cross-platform host interface for VDL."""

import os
import sys
from pathlib import Path


class HostInterface:

    @staticmethod
    def platform():
        if sys.platform.startswith("linux"):
            return "linux"
        if sys.platform == "darwin":
            return "macos"
        if sys.platform == "win32":
            return "windows"
        return "unsupported"

    @classmethod
    def data_directory(cls):
        override = os.environ.get("VDL_DATA_DIR")
        if override:
            return Path(override).expanduser()

        home = Path.home()
        platform = cls.platform()

        if platform == "macos":
            return home / "Library" / "Application Support" / "VDL"

        if platform == "windows":
            return Path(
                os.environ.get(
                    "LOCALAPPDATA",
                    home / "AppData" / "Local"
                )
            ) / "VDL"

        return home / ".local" / "share" / "vdl"
