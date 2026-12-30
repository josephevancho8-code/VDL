"""Independent virtual operating system installations."""

import tempfile
from pathlib import Path

from vdl.runtime.transfer import export_project, import_project
from vdl.runtime.engine import OSRuntime
from vdl.studio.project_manager import ProjectManager


def initialize_installed_os(
    source, destination, runtime_environment=None
):
    source = Path(source).resolve()
    destination = Path(destination).absolute()

    if destination.is_symlink():
        raise ValueError("Invalid OS installation directory.")

    from vdl.runtime.updates import recover_interrupted_install

    recover_interrupted_install(
        destination, runtime_environment
    )

    if destination.exists():
        if not destination.is_dir():
            raise ValueError("Invalid OS installation directory.")

        return destination

    destination.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(
        dir=destination.parent
    ) as folder:

        staging = Path(folder)
        package = staging / "initial.vdlproject"

        export_project(source, package)

        installed = import_project(
            package, staging / "installed"
        )

        ProjectManager().open_project(installed)

        OSRuntime(
            installed,
            runtime_environment=runtime_environment
        )

        if destination.exists() or destination.is_symlink():
            raise FileExistsError("OS installation already exists.")

        installed.rename(destination)

    return destination
