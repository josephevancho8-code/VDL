"""Virtual device profiles for VDL."""

from dataclasses import asdict, dataclass, replace
from pathlib import Path
import json
import re
import tempfile
import os


DEVICE_TYPES = {
    "phone",
    "tablet",
    "laptop",
    "workstation",
    "television",
    "console",
}


@dataclass
class DeviceProfile:
    device_id: str
    name: str
    device_type: str
    screen_width: int
    screen_height: int
    ram_mb: int
    cpu_cores: int
    storage_mb: int

    def __post_init__(self):
        if not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", self.device_id):
            raise ValueError("Invalid device ID.")

        if not self.name.strip():
            raise ValueError("Device name cannot be empty.")

        if self.device_type not in DEVICE_TYPES:
            raise ValueError("Unsupported device type.")

        limits = {
            "screen_width": (240, 7680),
            "screen_height": (320, 7680),
            "ram_mb": (256, 65536),
            "cpu_cores": (1, 64),
            "storage_mb": (128, 1048576),
        }

        for field, (minimum, maximum) in limits.items():
            value = getattr(self, field)

            if not isinstance(value, int) or isinstance(value, bool):
                raise ValueError(f"{field} must be an integer.")

            if not minimum <= value <= maximum:
                raise ValueError(f"{field} is outside allowed limits.")

    def to_dict(self):
        return asdict(self)

    @classmethod
    def from_dict(cls, data):
        return cls(**data)


class DeviceProfileManager:
    """Creates and manages persistent virtual device profiles."""

    def __init__(self, profile_directory):
        self.profile_directory = Path(profile_directory).expanduser()
        self.profile_directory.mkdir(parents=True, exist_ok=True)

    def _profile_path(self, device_id):
        if not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", device_id):
            raise ValueError("Invalid device ID.")

        return self.profile_directory / f"{device_id}.json"

    def save(self, profile):
        if not isinstance(profile, DeviceProfile):
            raise TypeError("Expected a DeviceProfile.")

        target = self._profile_path(profile.device_id)

        fd, temporary_path = tempfile.mkstemp(
            dir=self.profile_directory,
            suffix=".tmp",
        )

        try:
            with os.fdopen(fd, "w", encoding="utf-8") as file:
                json.dump(profile.to_dict(), file, indent=4)
                file.write("\n")

            os.replace(temporary_path, target)

        except Exception:
            Path(temporary_path).unlink(missing_ok=True)
            raise

        return target

    def load(self, device_id):
        path = self._profile_path(device_id)

        if not path.is_file():
            raise FileNotFoundError(f"Device profile not found: {device_id}")

        with path.open("r", encoding="utf-8") as file:
            data = json.load(file)

        return DeviceProfile.from_dict(data)

    def update_profile(self, profile_id, **changes):
        """Validate, update, and persist selected profile fields."""
        allowed_fields = {
            "name",
            "device_type",
            "screen_width",
            "screen_height",
            "ram_mb",
            "cpu_cores",
            "storage_mb",
        }

        unknown = set(changes) - allowed_fields
        if unknown:
            raise ValueError(
                f"Unsupported profile fields: {', '.join(sorted(unknown))}"
            )

        current = self.load(profile_id)
        updated = replace(current, **changes)
        self.save(updated)
        return updated

    def list_profiles(self):
        profiles = []

        for path in sorted(self.profile_directory.glob("*.json")):
            with path.open("r", encoding="utf-8") as file:
                profiles.append(DeviceProfile.from_dict(json.load(file)))

        return profiles

    def delete(self, device_id):
        path = self._profile_path(device_id)

        if not path.is_file():
            raise FileNotFoundError(f"Device profile not found: {device_id}")

        path.unlink()
