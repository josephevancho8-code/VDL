"""Multi-volume storage management for VDL virtual devices."""

import json
import os
import re
import tempfile
from dataclasses import dataclass
from pathlib import Path

from vdl.storage.filesystem import VirtualFilesystem


class StorageManagerError(Exception):
    """Base error for storage manager operations."""


class StorageUnavailableError(StorageManagerError):
    """Raised when a storage volume is unavailable."""


@dataclass
class StorageVolume:
    volume_id: str
    label: str
    kind: str
    root: Path
    capacity_mb: int
    mount_path: Path | None = None
    device_number: int | None = None

    def information(self, available=True):
        return {
            "volume_id": self.volume_id,
            "label": self.label,
            "kind": self.kind,
            "root": str(self.root),
            "capacity_mb": self.capacity_mb,
            "available": available,
            "mount_path": (
                str(self.mount_path) if self.mount_path else None
            ),
        }


class StorageManager:
    """Manage internal and removable storage for one virtual device."""

    INTERNAL_VOLUME_ID = "internal"

    def __init__(self, storage_root, capacity_mb):
        if (
            not isinstance(capacity_mb, int)
            or isinstance(capacity_mb, bool)
            or capacity_mb <= 0
        ):
            raise ValueError("Storage capacity must be a positive integer.")

        self.internal_root = Path(storage_root).expanduser().resolve()
        self.device_id = self.internal_root.name

        if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", self.device_id):
            raise ValueError("Invalid device storage directory name.")

        self.internal_root.mkdir(parents=True, exist_ok=True)

        self.metadata_path = (
            self.internal_root.parent
            / f".{self.device_id}-volumes.json"
        )

        self.volumes = {}
        self.filesystems = {}

        internal = StorageVolume(
            volume_id=self.INTERNAL_VOLUME_ID,
            label="Internal Storage",
            kind="internal",
            root=self.internal_root,
            capacity_mb=capacity_mb,
        )

        self.volumes[self.INTERNAL_VOLUME_ID] = internal
        self.filesystems[self.INTERNAL_VOLUME_ID] = VirtualFilesystem(
            self.internal_root,
            capacity_mb,
        )

        self.default_volume_id = self.INTERNAL_VOLUME_ID

        self._load_metadata()

    @staticmethod
    def _validate_id(value):
        if (
            not isinstance(value, str)
            or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", value)
        ):
            raise ValueError("Volume ID must contain only letters, numbers, _ or -.")

    @staticmethod
    def _validate_capacity(capacity_mb):
        if (
            not isinstance(capacity_mb, int)
            or isinstance(capacity_mb, bool)
            or capacity_mb <= 0
        ):
            raise ValueError("Storage capacity must be a positive integer.")

    def _external_root(self, mount_path, volume_id):
        return (
            mount_path
            / "VDL"
            / self.device_id
            / volume_id
        )

    def _save_metadata(self):
        external = []

        for volume in self.volumes.values():
            if volume.kind != "internal":
                external.append({
                    "volume_id": volume.volume_id,
                    "label": volume.label,
                    "capacity_mb": volume.capacity_mb,
                    "mount_path": str(volume.mount_path),
                    "device_number": volume.device_number,
                })

        data = {
            "version": 1,
            "default_volume_id": self.default_volume_id,
            "external_volumes": external,
        }

        self.metadata_path.parent.mkdir(parents=True, exist_ok=True)

        fd, temporary_name = tempfile.mkstemp(
            prefix=".vdl-storage-",
            dir=self.metadata_path.parent,
        )

        try:
            with os.fdopen(fd, "w", encoding="utf-8") as file:
                json.dump(data, file, indent=2)

            os.replace(temporary_name, self.metadata_path)

        except Exception:
            Path(temporary_name).unlink(missing_ok=True)
            raise

    def _load_metadata(self):
        if not self.metadata_path.is_file():
            return

        try:
            data = json.loads(
                self.metadata_path.read_text(encoding="utf-8")
            )

            if data.get("version") != 1:
                raise ValueError("Unsupported storage metadata version.")

            for item in data.get("external_volumes", []):
                volume_id = item["volume_id"]
                self._validate_id(volume_id)

                if volume_id == self.INTERNAL_VOLUME_ID:
                    continue

                mount_path = Path(item["mount_path"]).resolve()
                capacity_mb = item["capacity_mb"]
                self._validate_capacity(capacity_mb)

                volume = StorageVolume(
                    volume_id=volume_id,
                    label=item["label"],
                    kind="removable",
                    root=self._external_root(mount_path, volume_id),
                    capacity_mb=capacity_mb,
                    mount_path=mount_path,
                    device_number=item.get("device_number"),
                )

                self.volumes[volume_id] = volume

            requested_default = data.get(
                "default_volume_id",
                self.INTERNAL_VOLUME_ID,
            )

            if requested_default in self.volumes:
                self.default_volume_id = requested_default

        except (OSError, KeyError, TypeError, ValueError) as error:
            raise StorageManagerError(
                f"Could not load storage configuration: {error}"
            ) from error

    def attach_volume(
        self,
        volume_id,
        label,
        mount_path,
        capacity_mb,
    ):
        """Attach an existing directory without formatting its drive."""
        self._validate_id(volume_id)
        self._validate_capacity(capacity_mb)

        if volume_id == self.INTERNAL_VOLUME_ID:
            raise ValueError("The internal volume ID is reserved.")

        if volume_id in self.volumes:
            raise ValueError("That volume ID is already registered.")

        if not isinstance(label, str) or not label.strip():
            raise ValueError("Volume label cannot be empty.")

        selected_path = Path(mount_path).expanduser()

        if not selected_path.exists() or not selected_path.is_dir():
            raise StorageUnavailableError(
                "The selected storage location does not exist."
            )

        selected_path = selected_path.resolve()

        if not os.access(selected_path, os.R_OK | os.W_OK):
            raise StorageUnavailableError(
                "The selected storage location is not readable and writable."
            )

        device_number = selected_path.stat().st_dev
        guest_root = self._external_root(selected_path, volume_id)

        current = selected_path

        for part in guest_root.relative_to(selected_path).parts:
            current = current / part

            if current.is_symlink():
                raise StorageManagerError(
                    "Symbolic links are not allowed in storage paths."
                )

            current.mkdir(exist_ok=True)

        volume = StorageVolume(
            volume_id=volume_id,
            label=label.strip(),
            kind="removable",
            root=guest_root,
            capacity_mb=capacity_mb,
            mount_path=selected_path,
            device_number=device_number,
        )

        filesystem = VirtualFilesystem(guest_root, capacity_mb)

        self.volumes[volume_id] = volume
        self.filesystems[volume_id] = filesystem

        self._save_metadata()

        return volume.information()

    def _is_available(self, volume):
        if volume.kind == "internal":
            return True

        try:
            if not volume.mount_path.is_dir():
                return False

            current_device = volume.mount_path.stat().st_dev

            if current_device != volume.device_number:
                return False

            return volume.root.is_dir()

        except OSError:
            return False

    def list_volumes(self):
        return [
            volume.information(self._is_available(volume))
            for volume in self.volumes.values()
        ]

    def get_volume(self, volume_id):
        if volume_id not in self.volumes:
            raise KeyError(f"Unknown storage volume: {volume_id}")

        volume = self.volumes[volume_id]

        if not self._is_available(volume):
            raise StorageUnavailableError(
                f"Storage volume '{volume.label}' is unavailable."
            )

        return volume

    def get_filesystem(self, volume_id):
        volume = self.get_volume(volume_id)

        if volume_id not in self.filesystems:
            self.filesystems[volume_id] = VirtualFilesystem(
                volume.root,
                volume.capacity_mb,
            )

        return self.filesystems[volume_id]

    def get_active_filesystem(self):
        """Return the selected filesystem; never silently switch volumes."""
        return self.get_filesystem(self.default_volume_id)

    def set_default_volume(self, volume_id):
        self.get_volume(volume_id)

        self.default_volume_id = volume_id
        self._save_metadata()

        return volume_id

    def detach_volume(self, volume_id):
        """Forget a removable volume without deleting its files."""
        if volume_id == self.INTERNAL_VOLUME_ID:
            raise ValueError("Internal storage cannot be detached.")

        if volume_id not in self.volumes:
            raise KeyError(f"Unknown storage volume: {volume_id}")

        del self.volumes[volume_id]
        self.filesystems.pop(volume_id, None)

        if self.default_volume_id == volume_id:
            self.default_volume_id = self.INTERNAL_VOLUME_ID

        self._save_metadata()

        return True
