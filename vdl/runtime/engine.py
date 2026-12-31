"""Virtual OS runtime engine for VDL."""

import json
from vdl.runtime.network import NetworkService
from vdl.runtime.http_service import HTTPService
from vdl.runtime.browser import BrowserService

from vdl.runtime.applications import (
    ApplicationManager,
    ApplicationManagerError,
)

from dataclasses import dataclass
from enum import Enum
from pathlib import Path


class OSState(str, Enum):
    OFF = "off"
    BOOTING = "booting"
    HOME = "home"
    APP = "app"


class OSRuntimeError(RuntimeError):
    """Raised when an invalid OS runtime operation is attempted."""


@dataclass(frozen=True)
class Screen:
    screen_id: str
    title: str
    content: str
    screen_type: str = "system"


class OSRuntime:
    def _get_application_manager(self):
        """Initialize application management only when it is needed."""
        if self.storage_manager is None:
            raise OSRuntimeError(
                "Application management requires virtual storage."
            )

        if self.application_manager is None:
            try:
                self.application_manager = ApplicationManager(
                    self.storage_manager,
                    system_apps=self.manifest["apps"],
                )
            except ApplicationManagerError as error:
                raise OSRuntimeError(
                    f"Application manager initialization failed: {error}"
                ) from error

        return self.application_manager

    """Runs the initial guest operating system inside a VDL device."""

    def __init__(self, os_directory, storage_manager=None, runtime_environment=None):
        self.os_directory = Path(os_directory).resolve()
        self.storage_manager = storage_manager
        self.runtime_environment = runtime_environment
        self.network = NetworkService()
        self.http = HTTPService(self.network)
        self.browser = BrowserService(self.http)
        from vdl.runtime.audio import AudioService
        self.audio = AudioService()
        from vdl.runtime.music import MusicLibrary
        self.music = MusicLibrary(storage_manager, self.audio)
        self.manifest_path = self.os_directory / "manifest.json"

        self.state = OSState.OFF
        self.current_screen = None
        self.current_app = None
        self.boot_log = []
        self.manifest = None

        self._load_manifest()
        self.application_manager = None

    def _load_manifest(self):
        if not self.manifest_path.is_file():
            raise FileNotFoundError(
                f"OS manifest not found: {self.manifest_path}"
            )

        with self.manifest_path.open("r", encoding="utf-8") as file:
            manifest = json.load(file)

        required = {"name", "version", "display_name", "apps"}

        if not isinstance(manifest, dict):
            raise ValueError("OS manifest must contain a JSON object.")

        if not required.issubset(manifest):
            raise ValueError("OS manifest is missing required fields.")

        if not all(
            isinstance(manifest[key], str) and manifest[key].strip()
            for key in ("name", "version", "display_name")
        ):
            raise ValueError("OS identity fields must be non-empty strings.")

        if not isinstance(manifest["apps"], list):
            raise ValueError("OS apps must be a list.")

        for app in manifest["apps"]:
            if (
                not isinstance(app, dict)
                or not isinstance(app.get("id"), str)
                or not isinstance(app.get("name"), str)
                or not app["id"].strip()
                or not app["name"].strip()
            ):
                raise ValueError("Every app needs a valid id and name.")

        if "runtime_requirements" in manifest:
            from vdl.runtime.compatibility import check_compatibility

            requirements = manifest["runtime_requirements"]

            if not isinstance(requirements, dict):
                raise OSRuntimeError("Invalid runtime requirements.")

            result = check_compatibility(requirements)

            if not result["compatible"]:
                raise OSRuntimeError(
                    "; ".join(result["errors"])
                )

            from vdl.runtime.dependencies import check_dependencies

            installed = (
                self.runtime_environment.registry.installed()
                if self.runtime_environment is not None
                else {}
            )

            dependencies = check_dependencies(
                requirements.get("dependencies", {}),
                installed,
            )

            if not dependencies["compatible"]:
                raise OSRuntimeError(
                    "; ".join(dependencies["errors"])
                )

        from vdl.runtime.guest_ui import load_guest_ui

        guest_ui = load_guest_ui(self.os_directory, manifest)

        self.manifest = manifest
        self.guest_ui = guest_ui

    def reload_installed_os(self):
        if self.state != OSState.OFF:
            raise OSRuntimeError(
                "Stop the virtual OS before reloading its installation."
            )

        self._load_manifest()
        self.application_manager = None

    def boot(self):
        if self.state != OSState.OFF:
            raise OSRuntimeError(
                f"Cannot boot OS while state is {self.state.value}."
            )

        self.state = OSState.BOOTING
        self.boot_log = []

        phases = [
            "Initializing virtual hardware",
            "Loading operating system manifest",
            "Starting system services",
            "Preparing user interface",
        ]

        for phase in phases:
            self.boot_log.append(phase)

        self.state = OSState.HOME
        self.current_app = None
        self.current_screen = Screen(
            screen_id="home",
            title=self.manifest["display_name"],
            content="Welcome. Your virtual operating system is running.",
        )

        self.boot_log.append("System ready")
        return self.current_screen

    def open_app(self, app_id):
        if self.state not in (OSState.HOME, OSState.APP):
            raise OSRuntimeError("OS must be running before opening apps.")

        app = next(
            (
                item for item in self.manifest["apps"]
                if item["id"] == app_id
            ),
            None,
        )

        if app is None:
            try:
                installed = self._get_application_manager().get_application(app_id)
            except ApplicationManagerError as error:
                raise OSRuntimeError(str(error)) from error

            if installed is not None:
                app = {
                    "id": app_id,
                    "name": installed.get("name", app_id),
                }

        if app is None:
            raise OSRuntimeError(f"Application not found: {app_id}")

        self.current_app = app_id
        self.state = OSState.APP

        self.current_screen = Screen(
            screen_id=f"app:{app_id}",
            title=app["name"],
            content=f"{app['name']} is running.",
            screen_type="app",
        )

        return self.current_screen
    def go_home(self):
        if self.state not in (OSState.HOME, OSState.APP):
            raise OSRuntimeError("OS home screen is not available.")

        self.state = OSState.HOME
        self.current_app = None

        self.current_screen = Screen(
            screen_id="home",
            title=self.manifest["display_name"],
            content="Welcome. Your virtual operating system is running.",
        )

        return self.current_screen

    def shutdown(self):
        if self.state == OSState.OFF:
            raise OSRuntimeError("OS is already shut down.")

        self.audio.stop()
        self.current_app = None
        self.current_screen = None
        self.state = OSState.OFF

        self.boot_log.append("Operating system shut down")

    def get_device_information(self, profile):
        """Return live OS and virtual hardware information."""
        return {
            "os_name": self.manifest["display_name"],
            "os_version": self.manifest["version"],
            "device_name": profile.name,
            "device_type": profile.device_type.title(),
            "resolution": (
                f"{profile.screen_width} × {profile.screen_height}"
            ),
            "memory": f"{profile.ram_mb} MB",
            "cpu": f"{profile.cpu_cores} cores",
            "storage": f"{profile.storage_mb} MB",
        }

    def get_available_apps(self):
        apps = [dict(app) for app in self.manifest["apps"]]
        known_ids = {app["id"] for app in apps}

        if self.storage_manager is not None:
            try:
                installed_apps = (
                    self._get_application_manager().list_applications()
                )
            except ApplicationManagerError as error:
                raise OSRuntimeError(str(error)) from error

            for application in installed_apps:
                app_id = (
                    application.get("id")
                    or application.get("project_id")
                )

                if not isinstance(app_id, str) or not app_id:
                    continue

                if app_id in known_ids:
                    continue

                apps.append({
                    "id": app_id,
                    "name": application.get("name", app_id),
                    "source": "installed",
                })
                known_ids.add(app_id)

        return apps
    def _require_storage(self):
        if self.storage_manager is None:
            raise OSRuntimeError("Storage is not configured for this device.")

        return self.storage_manager

    def list_files(self, virtual_path=""):
        filesystem = self._require_storage().get_active_filesystem()
        return filesystem.list_directory(virtual_path)

    def create_folder(self, virtual_path):
        filesystem = self._require_storage().get_active_filesystem()
        return filesystem.create_folder(virtual_path)

    def write_file(self, virtual_path, content):
        filesystem = self._require_storage().get_active_filesystem()
        return filesystem.write_text(virtual_path, content)

    def read_file(self, virtual_path):
        filesystem = self._require_storage().get_active_filesystem()
        return filesystem.read_text(virtual_path)

    def write_bytes(self, virtual_path, content):
        filesystem = self._require_storage().get_active_filesystem()
        return filesystem.write_bytes(virtual_path, content)

    def read_bytes(self, virtual_path):
        filesystem = self._require_storage().get_active_filesystem()
        return filesystem.read_bytes(virtual_path)

    def copy_file(self, source_path, destination_path):
        filesystem = self._require_storage().get_active_filesystem()
        return filesystem.copy(source_path, destination_path)

    def move_file(self, source_path, destination_path):
        filesystem = self._require_storage().get_active_filesystem()
        return filesystem.move(source_path, destination_path)

    def rename_file(self, virtual_path, new_name):
        filesystem = self._require_storage().get_active_filesystem()
        return filesystem.rename(virtual_path, new_name)

    def delete_file(self, virtual_path, recursive=False):
        filesystem = self._require_storage().get_active_filesystem()
        return filesystem.delete(virtual_path, recursive=recursive)

    def get_storage_information(self):
        filesystem = self._require_storage().get_active_filesystem()
        return filesystem.storage_information()

    def get_storage_volumes(self):
        return self._require_storage().list_volumes()
    def install_application(self, package_data):
        """Safely install a VDL application package."""
        try:
            return self._get_application_manager().install_package(package_data)
        except ApplicationManagerError as error:
            raise OSRuntimeError(str(error)) from error

    def uninstall_application(self, app_id):
        """Remove an installed user application."""
        try:
            result = self._get_application_manager().uninstall_application(app_id)
        except ApplicationManagerError as error:
            raise OSRuntimeError(str(error)) from error

        if self.current_app == app_id:
            self.go_home()

        return result
