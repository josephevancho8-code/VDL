"""Management of independent virtual OS installations."""

import json
import os
import re
import tempfile
import uuid

from dataclasses import dataclass
from pathlib import Path

from vdl.runtime.engine import OSRuntime
from vdl.runtime.os_installation import initialize_installed_os
from vdl.runtime.transfer import import_project
from vdl.runtime.updates import recover_interrupted_install
from vdl.studio.project_manager import ProjectManager


DEFAULT_OS_ID = "default"


@dataclass(frozen=True)
class InstalledOS:
    installation_id: str
    os_directory: Path
    storage_directory: Path
    name: str
    version: str


class VirtualOSLibrary:

    def __init__(
        self, directory, default_storage,
        runtime_environment=None
    ):
        self.root = Path(directory).absolute()
        self.default_storage = Path(default_storage).absolute()
        self.environment = runtime_environment

        self.systems = self.root / "systems"
        self.selection_file = self.root / "active.json"

        if self.root.is_symlink() or self.systems.is_symlink():
            raise ValueError("Invalid OS library directory.")

        self.systems.mkdir(parents=True, exist_ok=True)

    def _locations(self, installation_id):
        if installation_id == DEFAULT_OS_ID:
            return (
                self.root / "installed",
                self.default_storage
            )

        if not isinstance(installation_id, str) or not re.fullmatch(
            r"[0-9a-f]{32}", installation_id
        ):
            raise ValueError("Invalid OS installation ID.")

        directory = self.systems / installation_id

        if directory.is_symlink():
            raise ValueError("Invalid OS directory.")

        return (
            directory / "installed",
            directory / "storage"
        )

    def _validate_os(self, directory):
        project = ProjectManager().open_project(directory)

        if project.project_type not in ("os", "virtual_os"):
            raise ValueError(
                "This project is not a virtual operating system."
            )

        return OSRuntime(
            directory,
            runtime_environment=self.environment
        ).manifest

    def initialize_default(self, source):
        installed, _ = self._locations(DEFAULT_OS_ID)

        initialize_installed_os(
            source, installed,
            runtime_environment=self.environment
        )

        return self.get_system(DEFAULT_OS_ID)

    def get_system(self, installation_id):
        directory, storage = self._locations(installation_id)

        if directory.is_symlink() or storage.is_symlink():
            raise ValueError("Invalid OS installation paths.")

        if not directory.parent.is_dir():
            raise FileNotFoundError("OS installation not found.")

        recover_interrupted_install(
            directory, self.environment
        )

        if not directory.is_dir():
            raise FileNotFoundError("Installed OS not found.")

        if storage.exists() and not storage.is_dir():
            raise ValueError("Invalid OS storage directory.")

        manifest = self._validate_os(directory)

        return InstalledOS(
            installation_id=installation_id,
            os_directory=directory,
            storage_directory=storage,
            name=manifest["name"],
            version=manifest["version"]
        )

    def list_systems(self):
        systems = []
        errors = []

        identifiers = [DEFAULT_OS_ID]

        identifiers.extend(
            entry.name
            for entry in sorted(self.systems.iterdir())
            if re.fullmatch(r"[0-9a-f]{32}", entry.name)
        )

        for identifier in identifiers:
            try:
                systems.append(self.get_system(identifier))
            except Exception as error:
                errors.append(
                    f"{identifier}: {error}"
                )

        return systems, errors

    def import_system(self, package):
        package = Path(package)

        if package.suffix != ".vdlproject":
            raise ValueError(
                "Select a VDL portable project package."
            )

        identifier = uuid.uuid4().hex
        destination = self.systems / identifier

        with tempfile.TemporaryDirectory(
            prefix=".import-", dir=self.systems
        ) as temporary:

            entry = Path(temporary) / "system"
            entry.mkdir()

            installed = import_project(
                package, entry / "installed"
            )

            self._validate_os(installed)

            (entry / "storage").mkdir()

            if destination.exists() or destination.is_symlink():
                raise FileExistsError(
                    "OS installation already exists."
                )

            entry.rename(destination)

        return self.get_system(identifier)

    def active_id(self):
        if self.selection_file.is_symlink():
            raise ValueError("Invalid OS selection file.")

        if not self.selection_file.exists():
            return DEFAULT_OS_ID

        data = json.loads(
            self.selection_file.read_text(encoding="utf-8")
        )

        if not isinstance(data, dict):
            raise ValueError("Invalid OS selection.")

        identifier = data.get("active_id")

        self._locations(identifier)

        return identifier

    def active_system(self):
        return self.get_system(self.active_id())

    def select_system(self, installation_id):
        system = self.get_system(installation_id)

        if self.selection_file.is_symlink():
            raise ValueError("Invalid OS selection file.")

        with tempfile.TemporaryDirectory(
            prefix=".selection-", dir=self.root
        ) as temporary:

            staged = Path(temporary) / "active.json"

            with staged.open("x", encoding="utf-8") as writer:
                json.dump(
                    {"active_id": installation_id},
                    writer,
                    indent=2
                )
                writer.flush()
                os.fsync(writer.fileno())

            os.replace(staged, self.selection_file)

        return system

    def export_system(self, installation_id, destination):
        from vdl.runtime.transfer import export_project

        system = self.get_system(installation_id)
        destination = Path(destination).expanduser().absolute()

        if destination.suffix != ".vdlproject":
            raise ValueError("Invalid portable project extension.")

        resolved = destination.resolve()

        for protected in (self.root, self.default_storage):
            if resolved.is_relative_to(protected.resolve()):
                raise ValueError(
                    "Export outside the OS library and device storage."
                )

        if destination.exists() or destination.is_symlink():
            raise FileExistsError(
                "An export already exists at this location."
            )

        return export_project(
            system.os_directory, destination
        )

    def _archive_root(self):
        directory = self.root / "archived"

        if directory.is_symlink():
            raise ValueError("Invalid OS archive directory.")

        directory.mkdir(exist_ok=True)
        return directory

    def archive_system(self, installation_id, *, loaded_id):
        if installation_id == DEFAULT_OS_ID:
            raise ValueError(
                "The default operating system cannot be archived."
            )

        if installation_id == loaded_id:
            raise ValueError(
                "The loaded operating system cannot be archived."
            )

        if installation_id == self.active_id():
            raise ValueError(
                "Select another OS before archiving this system."
            )

        system = self.get_system(installation_id)

        destination = self._archive_root() / installation_id

        if destination.exists() or destination.is_symlink():
            raise FileExistsError(
                "An archive already exists for this system."
            )

        system.os_directory.parent.rename(destination)

        return destination

    def _get_archived_system(self, installation_id):
        if not isinstance(installation_id, str) or not re.fullmatch(
            r"[0-9a-f]{32}", installation_id
        ):
            raise ValueError("Invalid archived OS ID.")

        entry = self._archive_root() / installation_id
        directory = entry / "installed"
        storage = entry / "storage"

        if (
            entry.is_symlink()
            or directory.is_symlink()
            or storage.is_symlink()
            or not directory.is_dir()
            or not storage.is_dir()
        ):
            raise ValueError("Invalid archived installation.")

        manifest = self._validate_os(directory)

        return InstalledOS(
            installation_id=installation_id,
            os_directory=directory,
            storage_directory=storage,
            name=manifest["name"],
            version=manifest["version"]
        )

    def list_archived_systems(self):
        systems = []
        errors = []

        for entry in sorted(self._archive_root().iterdir()):
            if not re.fullmatch(r"[0-9a-f]{32}", entry.name):
                continue

            try:
                systems.append(
                    self._get_archived_system(entry.name)
                )
            except Exception as error:
                errors.append(f"{entry.name}: {error}")

        return systems, errors

    def restore_archived_system(self, installation_id):
        system = self._get_archived_system(installation_id)

        destination = self.systems / installation_id

        if destination.exists() or destination.is_symlink():
            raise FileExistsError(
                "This operating system is already installed."
            )

        system.os_directory.parent.rename(destination)

        return self.get_system(installation_id)

    def source_workspace(self, installation_id, workspace_root):
        """Create or reopen an independent editable OS project."""

        from vdl.runtime.transfer import export_project

        system = self.get_system(installation_id)
        workspace = Path(workspace_root).absolute()

        if installation_id == DEFAULT_OS_ID:
            destination = workspace / "os"
        else:
            destination = (
                workspace / "os-projects" / installation_id
            )

        if (
            workspace.is_symlink()
            or destination.parent.is_symlink()
            or destination.is_symlink()
        ):
            raise ValueError("Invalid OS source workspace path.")

        if destination.exists():
            project = ProjectManager().open_project(destination)

            if project.project_type not in ("os", "virtual_os"):
                raise ValueError(
                    "The existing workspace is not an OS project."
                )

            return destination

        destination.parent.mkdir(parents=True, exist_ok=True)

        with tempfile.TemporaryDirectory(
            prefix=".source-", dir=destination.parent
        ) as temporary:

            staging = Path(temporary)

            package = export_project(
                system.os_directory,
                staging / "source.vdlproject"
            )

            editable = import_project(
                package, staging / "editable"
            )

            self._validate_os(editable)

            if destination.exists() or destination.is_symlink():
                raise FileExistsError(
                    "The source workspace already exists."
                )

            editable.rename(destination)

        return destination
