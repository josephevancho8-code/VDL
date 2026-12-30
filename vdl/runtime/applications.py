"""Safe installation and registration of VDL virtual applications."""

import hashlib
import json
import re
import stat
import uuid
import zipfile

from io import BytesIO
from pathlib import PurePosixPath


MAX_PACKAGE_FILES = 10000
MAX_PACKAGE_SIZE = 512 * 1024 * 1024
MAX_MANIFEST_SIZE = 1024 * 1024
MAX_COMPRESSION_RATIO = 200
REGISTRY_PATH = "Applications/.vdl-app-registry.json"
INSTALL_ROOT = "Applications/Installed"


class ApplicationManagerError(Exception):
    """Raised when an application cannot be installed or managed."""


class ApplicationManager:
    """Manage installed user applications inside virtual device storage."""

    def __init__(self, storage_manager, system_apps=None):
        if storage_manager is None:
            raise ApplicationManagerError(
                "Virtual device storage is required."
            )

        self.storage = storage_manager
        self.filesystem = storage_manager.get_active_filesystem()
        self.system_apps = list(system_apps or [])

        self.filesystem.create_folder("Applications")
        self.filesystem.create_folder(INSTALL_ROOT)

        if not self.filesystem._resolve(REGISTRY_PATH).exists():
            self.filesystem.write_text(
                REGISTRY_PATH,
                json.dumps(
                    {"schema_version": 1, "applications": {}},
                    indent=4,
                ) + "\n",
            )

    @staticmethod
    def _safe_path(value):
        if (
            not isinstance(value, str)
            or not value
            or "\\" in value
            or "\x00" in value
        ):
            raise ApplicationManagerError(
                "Package contains an invalid file path."
            )

        path = PurePosixPath(value)

        if (
            path.is_absolute()
            or value.startswith("/")
            or any(part in {"", ".", ".."} for part in path.parts)
            or path.as_posix() != value
            or ":" in path.parts[0]
        ):
            raise ApplicationManagerError(
                "Package contains an unsafe file path."
            )

        return value

    def _read_registry(self):
        try:
            registry = json.loads(
                self.filesystem.read_text(REGISTRY_PATH)
            )
        except (OSError, ValueError, TypeError) as error:
            raise ApplicationManagerError(
                f"Application registry could not be read: {error}"
            ) from error

        if (
            not isinstance(registry, dict)
            or registry.get("schema_version") != 1
            or not isinstance(registry.get("applications"), dict)
        ):
            raise ApplicationManagerError(
                "The application registry is invalid."
            )

        return registry

    def list_applications(self):
        registry = self._read_registry()
        return [
            dict(application)
            for application in registry["applications"].values()
        ]

    def get_application(self, app_id):
        registry = self._read_registry()
        application = registry["applications"].get(app_id)

        return dict(application) if application else None

    def _validate_package(self, package_data):
        if not isinstance(package_data, (bytes, bytearray)):
            raise ApplicationManagerError(
                "Application package data must be binary."
            )

        if not package_data:
            raise ApplicationManagerError("Application package is empty.")

        if len(package_data) > MAX_PACKAGE_SIZE:
            raise ApplicationManagerError(
                "Application package exceeds the size limit."
            )

        try:
            archive = zipfile.ZipFile(BytesIO(package_data), "r")
        except (zipfile.BadZipFile, OSError) as error:
            raise ApplicationManagerError(
                "The application package is not a valid ZIP archive."
            ) from error

        with archive:
            entries = archive.infolist()
            names = [entry.filename for entry in entries]

            if len(entries) > MAX_PACKAGE_FILES + 1:
                raise ApplicationManagerError(
                    "Application package contains too many files."
                )

            if len(names) != len(set(names)):
                raise ApplicationManagerError(
                    "Application package contains duplicate paths."
                )

            for entry in entries:
                self._safe_path(entry.filename)

                mode = entry.external_attr >> 16
                if stat.S_ISLNK(mode) or entry.is_dir():
                    raise ApplicationManagerError(
                        "Application package contains an unsupported entry."
                    )

                if entry.file_size > MAX_PACKAGE_SIZE:
                    raise ApplicationManagerError(
                        "A package file exceeds the size limit."
                    )

                if entry.file_size:
                    if entry.compress_size == 0:
                        raise ApplicationManagerError(
                            "Application package has an invalid compression ratio."
                        )

                    if (
                        entry.file_size / entry.compress_size
                        > MAX_COMPRESSION_RATIO
                    ):
                        raise ApplicationManagerError(
                            "Application package compression ratio is too high."
                        )

            if "manifest.json" not in names:
                raise ApplicationManagerError(
                    "Application package manifest is missing."
                )

            manifest_info = archive.getinfo("manifest.json")
            if manifest_info.file_size > MAX_MANIFEST_SIZE:
                raise ApplicationManagerError(
                    "Application package manifest is too large."
                )

            try:
                manifest = json.loads(
                    archive.read("manifest.json").decode("utf-8")
                )
            except (UnicodeError, ValueError) as error:
                raise ApplicationManagerError(
                    "Application package manifest is invalid."
                ) from error

            if (
                not isinstance(manifest, dict)
                or manifest.get("schema_version") != 1
                or manifest.get("package_format") != "vdlapp"
            ):
                raise ApplicationManagerError(
                    "Unsupported application package format."
                )

            app = manifest.get("application")
            required = (
                "project_id",
                "name",
                "version",
                "project_type",
                "language",
                "entry_point",
            )

            if (
                not isinstance(app, dict)
                or any(
                    not isinstance(app.get(field), str)
                    or not app[field].strip()
                    for field in required
                )
            ):
                raise ApplicationManagerError(
                    "Application metadata is incomplete."
                )

            if app["project_type"] != "application":
                raise ApplicationManagerError(
                    "Only application projects can be installed."
                )

            app_id = app["project_id"]

            if (
                len(app_id) > 128
                or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", app_id)
            ):
                raise ApplicationManagerError(
                    "Application has an invalid project ID."
                )

            if len(app["name"]) > 120:
                raise ApplicationManagerError(
                    "Application name is too long."
                )

            entry_point = self._safe_path(app["entry_point"])
            inventory = manifest.get("files")

            if not isinstance(inventory, list) or not inventory:
                raise ApplicationManagerError(
                    "Application file inventory is invalid."
                )

            if len(inventory) > MAX_PACKAGE_FILES:
                raise ApplicationManagerError(
                    "Application package contains too many files."
                )

            expected_names = {"manifest.json"}
            extracted = {}
            seen = set()
            total_size = 0

            for item in inventory:
                if not isinstance(item, dict):
                    raise ApplicationManagerError(
                        "Application file inventory entry is invalid."
                    )

                relative = self._safe_path(item.get("path"))

                if relative in seen:
                    raise ApplicationManagerError(
                        "Application package contains duplicate inventory paths."
                    )

                seen.add(relative)
                archive_name = "project/" + relative
                expected_names.add(archive_name)

                if archive_name not in names:
                    raise ApplicationManagerError(
                        f"Application package is missing: {relative}"
                    )

                data = archive.read(archive_name)

                if (
                    not isinstance(item.get("size_bytes"), int)
                    or item["size_bytes"] != len(data)
                    or not isinstance(item.get("sha256"), str)
                    or item["sha256"] != hashlib.sha256(data).hexdigest()
                ):
                    raise ApplicationManagerError(
                        f"Application file failed verification: {relative}"
                    )

                total_size += len(data)
                if total_size > MAX_PACKAGE_SIZE:
                    raise ApplicationManagerError(
                        "Application contents exceed the size limit."
                    )

                extracted[relative] = data

            if set(names) != expected_names:
                raise ApplicationManagerError(
                    "Application package contains unexpected files."
                )

            if (
                manifest.get("file_count") != len(inventory)
                or manifest.get("total_size_bytes") != total_size
                or entry_point not in seen
                or "vdl-project.json" not in seen
            ):
                raise ApplicationManagerError(
                    "Application package inventory does not match its contents."
                )

            return dict(app), extracted

    def install_package(self, package_data):
        """Validate and install a .vdlapp package from binary data."""
        app, files = self._validate_package(package_data)
        registry = self._read_registry()
        applications = registry["applications"]

        app_id = app["project_id"]
        app_name = app["name"]

        if app_id in applications:
            raise ApplicationManagerError(
                "This application is already installed."
            )

        reserved_ids = {
            str(item.get("id", "")).casefold()
            for item in self.system_apps
        }
        reserved_names = {
            str(item.get("name", "")).casefold()
            for item in self.system_apps
        }

        if (
            app_id.casefold() in reserved_ids
            or app_name.casefold() in reserved_names
        ):
            raise ApplicationManagerError(
                "This application conflicts with a protected system app."
            )

        if any(
            item.get("name", "").casefold() == app_name.casefold()
            for item in applications.values()
        ):
            raise ApplicationManagerError(
                "An application with this name is already installed."
            )

        install_path = f"{INSTALL_ROOT}/{app_id}"
        staging_path = f"{INSTALL_ROOT}/.staging-{uuid.uuid4().hex}"

        if self.filesystem._resolve(install_path).exists():
            raise ApplicationManagerError(
                "The application installation directory already exists."
            )

        self.filesystem.create_folder(staging_path)

        try:
            for relative, data in files.items():
                destination = f"{staging_path}/{relative}"
                parent = str(PurePosixPath(destination).parent)

                if parent != ".":
                    self.filesystem.create_folder(parent)

                self.filesystem.write_bytes(destination, data)

            self.filesystem.move(staging_path, install_path)

            record = {
                "id": app_id,
                "name": app_name,
                "version": app["version"],
                "language": app["language"],
                "framework": app.get("framework"),
                "entry_point": app["entry_point"],
                "install_path": install_path,
                "file_count": len(files),
            }

            applications[app_id] = record

            self.filesystem.write_text(
                REGISTRY_PATH,
                json.dumps(registry, indent=4) + "\n",
            )

            return dict(record)

        except Exception:
            if self.filesystem._resolve(staging_path).exists():
                self.filesystem.delete(staging_path, recursive=True)

            if self.filesystem._resolve(install_path).exists():
                self.filesystem.delete(install_path, recursive=True)

            raise

    def uninstall_application(self, app_id):
        """Remove a user application without affecting system apps."""
        if not isinstance(app_id, str) or not app_id:
            raise ApplicationManagerError("Invalid application ID.")

        if any(
            str(item.get("id", "")).casefold() == app_id.casefold()
            for item in self.system_apps
        ):
            raise ApplicationManagerError(
                "Protected system applications cannot be uninstalled."
            )

        registry = self._read_registry()
        application = registry["applications"].get(app_id)

        if application is None:
            raise ApplicationManagerError(
                "The requested application is not installed."
            )

        install_path = application.get("install_path")

        if (
            not isinstance(install_path, str)
            or not install_path.startswith(INSTALL_ROOT + "/")
            or "/" in install_path[len(INSTALL_ROOT) + 1:]
        ):
            raise ApplicationManagerError(
                "Application registry contains an unsafe installation path."
            )

        self.filesystem.delete(install_path, recursive=True)
        del registry["applications"][app_id]

        self.filesystem.write_text(
            REGISTRY_PATH,
            json.dumps(registry, indent=4) + "\n",
        )

        return True
