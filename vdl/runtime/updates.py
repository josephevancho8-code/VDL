"""Versioned virtual OS update packages."""

import hashlib
import json
import re
import tempfile
from pathlib import Path
from zipfile import ZipFile, ZIP_STORED

from vdl.devices.profiles import DEVICE_TYPES
from vdl.runtime.transfer import export_project
from vdl.studio.project_manager import ProjectManager


MAX_PAYLOAD = 512 * 1024 * 1024
MAX_METADATA = 64 * 1024


def version_parts(version):
    if not isinstance(version, str) or not re.fullmatch(
        r"(0|[1-9][0-9]{0,5})\.(0|[1-9][0-9]{0,5})\.(0|[1-9][0-9]{0,5})",
        version
    ):
        raise ValueError("Expected a numeric major.minor.patch version.")

    return tuple(int(part) for part in version.split("."))


def checksum(path):
    digest = hashlib.sha256()

    with Path(path).open("rb") as file:
        for chunk in iter(lambda: file.read(65536), b""):
            digest.update(chunk)

    return digest.hexdigest()


def validate_metadata(data):
    if not isinstance(data, dict):
        raise ValueError("Invalid update metadata.")

    if type(data.get("schema_version")) is not int:
        raise ValueError("Invalid update schema.")

    if data["schema_version"] != 1:
        raise ValueError("Unsupported update schema.")

    identity = data.get("os_id")

    if not isinstance(identity, str) or not identity.strip():
        raise ValueError("Invalid OS identity.")

    previous = version_parts(data.get("from_version"))
    target = version_parts(data.get("to_version"))

    if target <= previous:
        raise ValueError("Update version must be newer.")

    devices = data.get("device_types")

    if (
        not isinstance(devices, list)
        or not devices
        or not all(isinstance(x, str) and x in DEVICE_TYPES for x in devices)
        or len(set(devices)) != len(devices)
    ):
        raise ValueError("Invalid target device types.")

    size = data.get("payload_bytes")

    if type(size) is not int or not 0 < size <= MAX_PAYLOAD:
        raise ValueError("Invalid update payload size.")

    digest = data.get("payload_sha256")

    if not isinstance(digest, str) or not re.fullmatch(
        r"[a-f0-9]{64}", digest
    ):
        raise ValueError("Invalid update checksum.")

    if not isinstance(data.get("release_notes"), str):
        raise ValueError("Invalid release notes.")

    return data


def build_update(
    project, destination, from_version,
    device_types, release_notes=""
):
    project = Path(project).resolve()
    destination = Path(destination).resolve()

    ProjectManager().open_project(project)

    if destination.suffix != ".vdlupdate":
        raise ValueError("Expected a .vdlupdate destination.")

    if destination.is_relative_to(project):
        raise ValueError("Update must be built outside the source project.")

    manifest = json.loads(
        (project / "manifest.json").read_text(encoding="utf-8")
    )

    from vdl.runtime.guest_ui import load_guest_ui

    load_guest_ui(project, manifest)

    with tempfile.TemporaryDirectory() as folder:
        payload = Path(folder) / "system.vdlproject"

        export_project(project, payload)

        with ZipFile(payload) as archive:
            entries = archive.infolist()

            if (
                len(entries) > 10000
                or sum(entry.file_size for entry in entries) > MAX_PAYLOAD
            ):
                raise ValueError("Update exceeds project import limits.")

        metadata = validate_metadata({
            "schema_version": 1,
            "os_id": manifest["name"],
            "from_version": from_version,
            "to_version": manifest["version"],
            "device_types": sorted(device_types),
            "release_notes": release_notes,
            "payload_bytes": payload.stat().st_size,
            "payload_sha256": checksum(payload),
        })

        encoded = json.dumps(
            metadata, indent=4
        ).encode("utf-8")

        if len(encoded) > MAX_METADATA:
            raise ValueError("Update metadata is too large.")

        destination.parent.mkdir(parents=True, exist_ok=True)

        created = False

        try:
            with destination.open("xb") as file:
                created = True

                with ZipFile(file, "w", ZIP_STORED) as archive:
                    archive.writestr("update.json", encoded)
                    archive.write(payload, "system.vdlproject")

        except Exception:
            if created:
                destination.unlink(missing_ok=True)
            raise

    return destination


def inspect_update(package):
    package = Path(package)

    if package.suffix != ".vdlupdate":
        raise ValueError("Invalid update package extension.")

    with ZipFile(package) as archive:
        entries = archive.infolist()

        if (
            len(entries) != 2
            or {entry.filename for entry in entries}
            != {"update.json", "system.vdlproject"}
        ):
            raise ValueError("Invalid update package contents.")

        info = archive.getinfo("update.json")

        if info.file_size > MAX_METADATA:
            raise ValueError("Update metadata is too large.")

        metadata = validate_metadata(
            json.loads(archive.read(info))
        )

        payload = archive.getinfo("system.vdlproject")

        if payload.file_size != metadata["payload_bytes"]:
            raise ValueError("Update payload size mismatch.")

        digest = hashlib.sha256()

        with archive.open(payload) as file:
            for chunk in iter(lambda: file.read(65536), b""):
                digest.update(chunk)

        if digest.hexdigest() != metadata["payload_sha256"]:
            raise ValueError("Update integrity verification failed.")

        return metadata


def check_update_compatibility(metadata, current_manifest, device_type):
    validate_metadata(metadata)

    errors = []

    if metadata["os_id"] != current_manifest.get("name"):
        errors.append("Update belongs to a different operating system.")

    if metadata["from_version"] != current_manifest.get("version"):
        errors.append(
            f'Update requires OS version {metadata["from_version"]}.'
        )

    if device_type not in metadata["device_types"]:
        errors.append(f"Update does not support {device_type}.")

    return {
        "compatible": not errors,
        "errors": errors,
    }


def stage_update(
    package, destination, current_manifest,
    device_type, runtime_environment=None
):
    from vdl.runtime.transfer import import_project
    from vdl.runtime.engine import OSRuntime

    metadata = inspect_update(package)

    result = check_update_compatibility(
        metadata, current_manifest, device_type
    )

    if not result["compatible"]:
        raise ValueError("; ".join(result["errors"]))

    destination = Path(destination).absolute()

    if destination.exists() or destination.is_symlink():
        raise FileExistsError("Update staging directory already exists.")

    destination.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(
        dir=destination.parent
    ) as folder:

        root = Path(folder)
        payload = root / "system.vdlproject"

        digest = hashlib.sha256()
        size = 0

        with ZipFile(package) as archive:
            entry = archive.getinfo("system.vdlproject")

            if entry.file_size != metadata["payload_bytes"]:
                raise ValueError("Update size mismatch.")

            with archive.open(entry) as source:
                with payload.open("xb") as target:
                    for chunk in iter(lambda: source.read(65536), b""):
                        size += len(chunk)

                        if size > metadata["payload_bytes"]:
                            raise ValueError("Update payload too large.")

                        digest.update(chunk)
                        target.write(chunk)

        if (
            size != metadata["payload_bytes"]
            or digest.hexdigest() != metadata["payload_sha256"]
        ):
            raise ValueError("Update integrity check failed.")

        staged = import_project(payload, root / "staged")

        ProjectManager().open_project(staged)

        runtime = OSRuntime(
            staged,
            runtime_environment=runtime_environment
        )

        if runtime.manifest["name"] != metadata["os_id"]:
            raise ValueError("OS payload identity mismatch.")

        if runtime.manifest["version"] != metadata["to_version"]:
            raise ValueError("OS payload version mismatch.")

        if destination.exists() or destination.is_symlink():
            raise FileExistsError("Update staging directory already exists.")

        staged.rename(destination)

    return destination, metadata


def _pending_path(installed):
    return installed.with_name("." + installed.name + "-pending")


def _recovery_directory(installed):
    return installed.with_name(installed.name + "-recovery")


def _validate_installed_os(directory, environment=None):
    from vdl.runtime.engine import OSRuntime

    directory = Path(directory)

    if directory.is_symlink() or not directory.is_dir():
        raise ValueError("Invalid OS installation directory.")

    ProjectManager().open_project(directory)

    return OSRuntime(
        directory,
        runtime_environment=environment
    ).manifest


def _archive_previous_os(installed):
    import time
    import uuid

    recovery = _recovery_directory(installed)

    if recovery.is_symlink():
        raise ValueError("Invalid recovery directory.")

    recovery.mkdir(exist_ok=True)

    backup = recovery / (
        f"{time.time_ns():020d}-{uuid.uuid4().hex}"
    )

    _pending_path(installed).rename(backup)

    return backup


def recover_interrupted_install(installed, runtime_environment=None):
    installed = Path(installed).absolute()
    pending = _pending_path(installed)

    if pending.is_symlink() or installed.is_symlink():
        raise ValueError("Invalid OS recovery location.")

    if not pending.exists():
        return

    previous = _validate_installed_os(
        pending, runtime_environment
    )

    if not installed.exists():
        pending.rename(installed)
        return

    current = _validate_installed_os(
        installed, runtime_environment
    )

    if current["name"] != previous["name"]:
        raise ValueError("Interrupted update requires manual recovery.")

    _archive_previous_os(installed)


def _replace_installed_os(installed, replacement, environment):
    pending = _pending_path(installed)

    if pending.exists() or pending.is_symlink():
        raise ValueError("An unfinished installation exists.")

    _validate_installed_os(installed, environment)
    _validate_installed_os(replacement, environment)

    installed.rename(pending)

    moved = False

    try:
        if installed.exists() or installed.is_symlink():
            raise FileExistsError("Installation location occupied.")

        replacement.rename(installed)
        moved = True

        _validate_installed_os(installed, environment)

        return _archive_previous_os(installed)

    except Exception:
        if moved:
            installed.rename(replacement)

        if not installed.exists() and pending.exists():
            pending.rename(installed)

        raise


def install_update(
    package, installed_directory, device_type,
    runtime_environment=None, *, expected_metadata=None
):
    installed = Path(installed_directory).absolute()

    recover_interrupted_install(
        installed, runtime_environment
    )

    current = _validate_installed_os(
        installed, runtime_environment
    )

    with tempfile.TemporaryDirectory(
        dir=installed.parent
    ) as folder:

        staged, metadata = stage_update(
            package,
            Path(folder) / "new-system",
            current,
            device_type,
            runtime_environment
        )

        if (
            expected_metadata is not None
            and metadata != expected_metadata
        ):
            raise ValueError("Update changed since the last check.")

        backup = _replace_installed_os(
            installed, staged, runtime_environment
        )

    return metadata, backup


def rollback_update(
    installed_directory, backup_directory,
    runtime_environment=None
):
    installed = Path(installed_directory).absolute()
    backup = Path(backup_directory).absolute()

    recover_interrupted_install(
        installed, runtime_environment
    )

    recovery = _recovery_directory(installed)

    if recovery.is_symlink() or backup.is_symlink():
        raise ValueError("Invalid recovery location.")

    if backup.parent.resolve() != recovery.resolve():
        raise ValueError("Backup is outside the recovery directory.")

    current = _validate_installed_os(
        installed, runtime_environment
    )

    previous = _validate_installed_os(
        backup, runtime_environment
    )

    if previous["name"] != current["name"]:
        raise ValueError("Recovery OS identity mismatch.")

    return _replace_installed_os(
        installed, backup, runtime_environment
    )


def update_inbox(installed_directory):
    installed = Path(installed_directory).absolute()
    inbox = installed.parent / "updates"

    if inbox.is_symlink():
        raise ValueError("Invalid update inbox.")

    inbox.mkdir(parents=True, exist_ok=True)

    return inbox


def discover_updates(
    installed_directory, current_manifest, device_type
):
    from zipfile import BadZipFile

    inbox = update_inbox(installed_directory)
    available = []
    rejected = []

    for package in sorted(inbox.glob("*.vdlupdate")):
        try:
            if package.is_symlink() or not package.is_file():
                raise ValueError("Invalid update file.")

            metadata = inspect_update(package)

            result = check_update_compatibility(
                metadata, current_manifest, device_type
            )

            if not result["compatible"]:
                raise ValueError("; ".join(result["errors"]))

            available.append({
                "path": package,
                "metadata": metadata,
            })

        except (OSError, ValueError, RuntimeError,
                KeyError, BadZipFile) as error:
            rejected.append({
                "path": package,
                "reason": str(error),
            })

    available.sort(
        key=lambda item: version_parts(
            item["metadata"]["to_version"]
        ),
        reverse=True
    )

    return {
        "available": available,
        "rejected": rejected,
    }


def list_recovery_versions(
    installed_directory, runtime_environment=None
):
    installed = Path(installed_directory).absolute()
    recovery = _recovery_directory(installed)

    if not recovery.exists():
        return []

    if recovery.is_symlink() or not recovery.is_dir():
        raise ValueError("Invalid recovery directory.")

    current = _validate_installed_os(
        installed, runtime_environment
    )

    results = []

    for backup in sorted(
        recovery.iterdir(), reverse=True
    ):
        if backup.is_symlink() or not backup.is_dir():
            continue

        try:
            manifest = _validate_installed_os(
                backup, runtime_environment
            )

            if manifest["name"] != current["name"]:
                continue

            if manifest["version"] == current["version"]:
                continue

            results.append({
                "path": backup,
                "version": manifest["version"],
            })

        except (OSError, ValueError, RuntimeError, ProjectManagerError):
            continue

    return results


def deliver_update(
    package, installed_directory,
    current_manifest, device_type
):
    """Validate and deliver an external update without installing it."""

    import os
    import tempfile

    source = Path(package)

    if source.suffix != ".vdlupdate":
        raise ValueError("Invalid update package extension.")

    if not source.is_file():
        raise ValueError("Update package not found.")

    limit = MAX_PAYLOAD + MAX_METADATA + 1024 * 1024

    if source.stat().st_size > limit:
        raise ValueError("Update package is too large.")

    inbox = update_inbox(installed_directory)

    with tempfile.TemporaryDirectory(
        prefix=".delivery-", dir=inbox
    ) as temporary:

        staged = Path(temporary) / "package.vdlupdate"
        digest = hashlib.sha256()
        total = 0

        with source.open("rb") as reader:
            with staged.open("xb") as writer:
                for chunk in iter(
                    lambda: reader.read(65536), b""
                ):
                    total += len(chunk)

                    if total > limit:
                        raise ValueError(
                            "Update package is too large."
                        )

                    digest.update(chunk)
                    writer.write(chunk)

        metadata = inspect_update(staged)

        compatibility = check_update_compatibility(
            metadata, current_manifest, device_type
        )

        if not compatibility["compatible"]:
            raise ValueError(
                "\n".join(compatibility["errors"])
            )

        destination = inbox / (
            f'update-{metadata["from_version"]}'
            f'-to-{metadata["to_version"]}'
            f'-{digest.hexdigest()[:16]}.vdlupdate'
        )

        try:
            os.link(staged, destination)
        except FileExistsError:
            raise ValueError(
                "This update package has already been delivered."
            ) from None

        return destination, metadata
