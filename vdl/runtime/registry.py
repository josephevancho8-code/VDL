"""Persistent dependency registry for VDL."""

import json
import os
import tempfile
from pathlib import Path


class DependencyRegistry:

    def __init__(self, directory):
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=True)
        self.path = self.directory / "registry.json"

    def installed(self):
        if not self.path.exists():
            return {}

        data = json.loads(self.path.read_text(encoding="utf-8"))

        if not isinstance(data, dict) or not all(
            isinstance(k, str) and isinstance(v, str)
            for k, v in data.items()
        ):
            raise ValueError("Invalid dependency registry.")

        return data

    def register(self, name, version):
        if not isinstance(name, str) or not name.strip():
            raise ValueError("Invalid dependency name.")

        if not isinstance(version, str) or not version.strip():
            raise ValueError("Invalid dependency version.")

        data = self.installed()
        data[name] = version

        fd, temporary = tempfile.mkstemp(dir=self.directory)

        try:
            with os.fdopen(fd, "w", encoding="utf-8") as file:
                json.dump(data, file, indent=4)

            os.replace(temporary, self.path)
        finally:
            Path(temporary).unlink(missing_ok=True)
