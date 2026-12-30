"""Portable VDL application package creation and validation."""

import hashlib
import json
import os
import re
import stat
import tempfile
import zipfile

from pathlib import Path, PurePosixPath

from vdl.studio.artifacts import ArtifactManager
from vdl.studio.project_manager import (
    ProjectManager,
    ProjectManagerError,
)


PACKAGE_SCHEMA_VERSION = 1
PACKAGE_EXTENSION = ".vdlapp"

EXCLUDED_DIRECTORIES = {
    ".git",
    ".venv",
    "venv",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    "node_modules",
    "build",
    "dist",
    "coverage",
}

EXCLUDED_FILES = {
    ".DS_Store",
    "Thumbs.db",
}

EXCLUDED_SUFFIXES = {
    ".pyc",
    ".pyo",
}

MAX_PACKAGE_FILES = 10000
MAX_PACKAGE_SIZE = 512 * 1024 * 1024


class PackageBuilderError(Exception):
    """Raised when an application package cannot be created or validated."""


class PackageBuilder:
    """Build and verify portable .vdlapp application packages."""

    def __init__(self, project_root):
        self.project_root = Path(project_root).expanduser().resolve()

        if not self.project_root.is_dir():
            raise PackageBuilderError("Project directory does not exist.")

        try:
            self.project = ProjectManager().open_project(
                self.project_root
            )
        except ProjectManagerError as error:
            raise PackageBuilderError(str(error)) from error

        self.artifact_manager = ArtifactManager(self.project_root)
        self.build_directory = self.artifact_manager.build_directory

    @staticmethod
    def _sha256(data):
        return hashlib.sha256(data).hexdigest()

    @staticmethod
    def _safe_archive_path(value):
        if not isinstance(value, str) or not value:
            raise PackageBuilderError("Invalid package file path.")

        if "\\" in value or "\x00" in value:
            raise PackageBuilderError("Unsafe package file path.")

        path = PurePosixPath(value)

        if (
            path.is_absolute()
            or ".." in path.parts
            or not path.parts
            or path.as_posix() != value
        ):
            raise PackageBuilderError("Unsafe package file path.")

        return path

    def _collect_files(self):
        collected = []
        total_size = 0

        for current_root, directories, filenames in os.walk(
            self.project_root,
            topdown=True,
            followlinks=False,
        ):
            current = Path(current_root)

            for directory in list(directories):
                candidate = current / directory

                if candidate.is_symlink():
                    raise PackageBuilderError(
                        f"Symbolic links are not allowed: {candidate}"
                    )

                if directory in EXCLUDED_DIRECTORIES:
                    directories.remove(directory)

            directories.sort()

            for filename in sorted(filenames):
                candidate = current / filename

                if candidate.is_symlink():
                    raise PackageBuilderError(
                        f"Symbolic links are not allowed: {candidate}"
                    )

                if filename in EXCLUDED_FILES:
                    continue

                if candidate.suffix.lower() in EXCLUDED_SUFFIXES:
                    continue

                if not candidate.is_file():
                    raise PackageBuilderError(
                        f"Unsupported project file: {candidate}"
                    )

                relative = candidate.relative_to(
                    self.project_root
                ).as_posix()

                # The package must not include itself or previous builds.
                if relative == "vdl-project.json":
                    pass

                try:
                    relative_path = candidate.relative_to(
                        self.build_directory
                    )
                    if relative_path.parts:
                        continue
                except ValueError:
                    pass

                data = candidate.read_bytes()
                total_size += len(data)

                if len(collected) >= MAX_PACKAGE_FILES:
                    raise PackageBuilderError(
                        "Project contains too many files to package."
                    )

                if total_size > MAX_PACKAGE_SIZE:
                    raise PackageBuilderError(
                        "Project exceeds the package size limit."
                    )

                collected.append({
                    "path": relative,
                    "size_bytes": len(data),
                    "sha256": self._sha256(data),
                    "data": data,
                })

        if not any(
            item["path"] == self.project.entry_point
            for item in collected
        ):
            raise PackageBuilderError(
                "Project entry point is missing from package files."
            )

        if not any(
            item["path"] == "vdl-project.json"
            for item in collected
        ):
            raise PackageBuilderError(
                "Project manifest is missing from package files."
            )

        return collected

    def _default_output_path(self):
        slug = re.sub(
            r"[^a-z0-9]+",
            "-",
            self.project.name.lower(),
        ).strip("-")

        if not slug:
            slug = "application"

        filename = (
            f"{slug}-{self.project.version}{PACKAGE_EXTENSION}"
        )

        return self.build_directory / filename

    def _resolve_output_path(self, output_path):
        if output_path is None:
            destination = self._default_output_path()
        else:
            supplied = Path(output_path).expanduser()
            destination = (
                supplied if supplied.is_absolute()
                else self.build_directory / supplied
            )

        if destination.suffix.lower() != PACKAGE_EXTENSION:
            raise PackageBuilderError(
                f"Package filename must end in {PACKAGE_EXTENSION}."
            )

        if destination.exists():
            raise PackageBuilderError(
                f"Package already exists: {destination.name}"
            )

        try:
            relative = destination.relative_to(
                self.build_directory
            )
        except ValueError as error:
            raise PackageBuilderError(
                "Package output must be inside the project build directory."
            ) from error

        current = self.build_directory

        for part in relative.parts[:-1]:
            current = current / part

            if current.is_symlink():
                raise PackageBuilderError(
                    "Package output cannot use symbolic links."
                )

        if destination.parent.is_symlink():
            raise PackageBuilderError(
                "Package output directory cannot be a symbolic link."
            )

        destination.parent.mkdir(parents=True, exist_ok=True)

        return destination

    def build_package(self, output_path=None):
        """Create, validate, and register a .vdlapp package."""

        destination = self._resolve_output_path(output_path)
        files = self._collect_files()

        file_inventory = [
            {
                "path": item["path"],
                "size_bytes": item["size_bytes"],
                "sha256": item["sha256"],
            }
            for item in files
        ]

        package_manifest = {
            "schema_version": PACKAGE_SCHEMA_VERSION,
            "package_format": "vdlapp",
            "package_version": "1.0",
            "application": {
                "project_id": self.project.project_id,
                "name": self.project.name,
                "version": self.project.version,
                "project_type": self.project.project_type,
                "language": self.project.language,
                "framework": self.project.framework,
                "entry_point": self.project.entry_point,
            },
            "file_count": len(file_inventory),
            "total_size_bytes": sum(
                item["size_bytes"] for item in file_inventory
            ),
            "files": file_inventory,
        }

        manifest_bytes = (
            json.dumps(
                package_manifest,
                indent=4,
                sort_keys=True,
            ) + "\n"
        ).encode("utf-8")

        descriptor, temporary_name = tempfile.mkstemp(
            prefix=".vdl-package-",
            suffix=".tmp",
            dir=destination.parent,
        )
        os.close(descriptor)

        temporary_path = Path(temporary_name)

        try:
            with zipfile.ZipFile(
                temporary_path,
                "w",
                compression=zipfile.ZIP_DEFLATED,
                compresslevel=6,
            ) as archive:
                archive.writestr(
                    "manifest.json",
                    manifest_bytes,
                )

                for item in files:
                    archive.writestr(
                        "project/" + item["path"],
                        item["data"],
                    )

            self.validate_package(temporary_path)

            os.replace(temporary_path, destination)

        except Exception:
            temporary_path.unlink(missing_ok=True)
            raise

        try:
            artifact = self.artifact_manager.register_artifact(
                destination,
                "application",
                build_status="succeeded",
                metadata={
                    "package_format": "vdlapp",
                    "project_id": self.project.project_id,
                    "project_version": self.project.version,
                    "file_count": len(files),
                },
                name=destination.name,
            )
        except Exception:
            destination.unlink(missing_ok=True)
            raise

        return artifact

    @classmethod
    def validate_package(cls, package_path):
        """Verify package structure, inventory, and file checksums."""

        package_path = Path(package_path)

        if not package_path.is_file():
            raise PackageBuilderError(
                "Package file does not exist."
            )

        try:
            with zipfile.ZipFile(package_path, "r") as archive:
                entries = archive.infolist()
                names = [entry.filename for entry in entries]

                if len(names) != len(set(names)):
                    raise PackageBuilderError(
                        "Package contains duplicate archive paths."
                    )

                for entry in entries:
                    cls._safe_archive_path(entry.filename)

                    mode = entry.external_attr >> 16

                    if stat.S_ISLNK(mode):
                        raise PackageBuilderError(
                            "Package contains a symbolic link."
                        )

                if "manifest.json" not in names:
                    raise PackageBuilderError(
                        "Package manifest is missing."
                    )

                manifest = json.loads(
                    archive.read("manifest.json").decode("utf-8")
                )

                if (
                    not isinstance(manifest, dict)
                    or manifest.get("schema_version")
                    != PACKAGE_SCHEMA_VERSION
                    or manifest.get("package_format") != "vdlapp"
                ):
                    raise PackageBuilderError(
                        "Package manifest is invalid or unsupported."
                    )

                application = manifest.get("application")

                if not isinstance(application, dict):
                    raise PackageBuilderError(
                        "Package application metadata is invalid."
                    )

                required_fields = (
                    "project_id",
                    "name",
                    "version",
                    "project_type",
                    "language",
                    "entry_point",
                )

                if any(
                    not isinstance(application.get(field), str)
                    or not application[field].strip()
                    for field in required_fields
                ):
                    raise PackageBuilderError(
                        "Package application metadata is incomplete."
                    )

                entry_point = application["entry_point"]
                cls._safe_archive_path(entry_point)

                inventory = manifest.get("files")

                if not isinstance(inventory, list):
                    raise PackageBuilderError(
                        "Package file inventory is invalid."
                    )

                expected_names = {"manifest.json"}
                seen_paths = set()
                total_size = 0

                for item in inventory:
                    if not isinstance(item, dict):
                        raise PackageBuilderError(
                            "Invalid package inventory entry."
                        )

                    relative = item.get("path")
                    cls._safe_archive_path(relative)

                    if relative in seen_paths:
                        raise PackageBuilderError(
                            "Duplicate file in package inventory."
                        )

                    seen_paths.add(relative)

                    archive_name = "project/" + relative
                    expected_names.add(archive_name)

                    if archive_name not in names:
                        raise PackageBuilderError(
                            f"Package file is missing: {relative}"
                        )

                    data = archive.read(archive_name)

                    if item.get("size_bytes") != len(data):
                        raise PackageBuilderError(
                            f"File size mismatch: {relative}"
                        )

                    if item.get("sha256") != cls._sha256(data):
                        raise PackageBuilderError(
                            f"File checksum mismatch: {relative}"
                        )

                    total_size += len(data)

                if set(names) != expected_names:
                    raise PackageBuilderError(
                        "Package contains unlisted or unexpected files."
                    )

                if manifest.get("file_count") != len(inventory):
                    raise PackageBuilderError(
                        "Package file count does not match inventory."
                    )

                if manifest.get("total_size_bytes") != total_size:
                    raise PackageBuilderError(
                        "Package total size does not match inventory."
                    )

                if entry_point not in seen_paths:
                    raise PackageBuilderError(
                        "Application entry point is not included."
                    )

                if "vdl-project.json" not in seen_paths:
                    raise PackageBuilderError(
                        "Original project manifest is not included."
                    )

                return {
                    "valid": True,
                    "application": dict(application),
                    "file_count": len(inventory),
                    "total_size_bytes": total_size,
                }

        except PackageBuilderError:
            raise
        except (
            OSError,
            UnicodeError,
            zipfile.BadZipFile,
            json.JSONDecodeError,
            KeyError,
            TypeError,
            ValueError,
        ) as error:
            raise PackageBuilderError(
                f"Could not validate package: {error}"
            ) from error
