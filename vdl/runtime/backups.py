"""Verified, non-destructive snapshots of VDL user data."""

import hashlib
import json
import shutil
import stat
import tempfile

from datetime import datetime, timezone
from pathlib import Path


class BackupError(RuntimeError):
    pass


def _inventory(root):
    if root.is_symlink() or not root.is_dir():
        raise BackupError(f"Invalid backup directory: {root}")

    result = {}

    for path in sorted(root.rglob("*")):
        name = path.relative_to(root).as_posix()
        mode = path.lstat().st_mode

        if stat.S_ISDIR(mode):
            result[name] = {"type": "directory"}

        elif stat.S_ISREG(mode):
            digest = hashlib.sha256()

            with path.open("rb") as handle:
                for chunk in iter(
                    lambda: handle.read(1024 * 1024), b""
                ):
                    digest.update(chunk)

            result[name] = {
                "type": "file",
                "size": path.stat().st_size,
                "sha256": digest.hexdigest(),
            }

        else:
            raise BackupError(
                f"Unsupported file in snapshot: {path}"
            )

    return result


def _destination(path, protected):
    path = Path(path).expanduser().absolute()

    if path.exists() or path.is_symlink():
        raise FileExistsError(path)

    path = path.resolve()

    if any(path.is_relative_to(root) for root in protected):
        raise BackupError(
            "Destination must be outside the source data."
        )

    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def _check_space(destination, inventories):
    required = 1024 * 1024

    for inventory in inventories.values():
        required += sum(
            entry.get("size", 0)
            for entry in inventory.values()
        )

    if shutil.disk_usage(destination.parent).free < required:
        raise BackupError(
            "Not enough free storage for this snapshot."
        )


def _publish(staging, destination):
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(destination)

    staging.rename(destination)


def create_backup(data_root, config_root, destination):
    """Capture user data and optional separate Studio configuration."""

    data = Path(data_root).expanduser().resolve(strict=True)
    config = Path(config_root).expanduser().resolve()

    sources = {"data": data}

    if config.exists() and not config.is_relative_to(data):
        if data.is_relative_to(config):
            raise BackupError(
                "Configuration cannot contain the data root."
            )

        sources["config"] = config

    destination = _destination(
        destination, sources.values()
    )

    inventories = {
        name: _inventory(root)
        for name, root in sources.items()
    }

    _check_space(destination, inventories)

    metadata = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "inventory": inventories,
    }

    with tempfile.TemporaryDirectory(
        dir=destination.parent
    ) as folder:

        staging = Path(folder) / "snapshot"
        staging.mkdir(mode=0o700)

        for name, root in sources.items():
            shutil.copytree(
                root, staging / name, symlinks=True
            )

        (staging / "backup.json").write_text(
            json.dumps(metadata, indent=2) + "\n",
            encoding="utf-8"
        )

        verify_backup(staging)
        _publish(staging, destination)

    return destination


def verify_backup(snapshot):
    snapshot = Path(snapshot).expanduser()

    if snapshot.is_symlink() or not snapshot.is_dir():
        raise BackupError("Invalid snapshot folder.")

    manifest = snapshot / "backup.json"

    if manifest.is_symlink() or not manifest.is_file():
        raise BackupError("Backup manifest missing.")

    metadata = json.loads(
        manifest.read_text(encoding="utf-8")
    )

    if (
        not isinstance(metadata, dict)
        or metadata.get("schema_version") != 1
    ):
        raise BackupError("Unsupported backup manifest.")

    expected = metadata.get("inventory")

    if not isinstance(expected, dict) or set(expected) not in (
        {"data"}, {"data", "config"}
    ):
        raise BackupError("Invalid backup roots.")

    if {p.name for p in snapshot.iterdir()} != set(expected) | {
        "backup.json"
    }:
        raise BackupError("Unexpected files in snapshot.")

    for name, inventory in expected.items():
        if _inventory(snapshot / name) != inventory:
            raise BackupError(
                f"Backup integrity check failed: {name}"
            )

    return metadata


def restore_backup(snapshot, destination):
    """Recover into a new directory without overwriting live data."""

    snapshot = Path(snapshot).expanduser().resolve(strict=True)

    metadata = verify_backup(snapshot)
    destination = _destination(destination, (snapshot,))

    _check_space(destination, metadata["inventory"])

    with tempfile.TemporaryDirectory(
        dir=destination.parent
    ) as folder:

        staging = Path(folder) / "recovery"
        staging.mkdir(mode=0o700)

        for name in metadata["inventory"]:
            shutil.copytree(
                snapshot / name,
                staging / name,
                symlinks=True
            )

        shutil.copy2(
            snapshot / "backup.json",
            staging / "backup.json"
        )

        verify_backup(staging)
        _publish(staging, destination)

    return destination
