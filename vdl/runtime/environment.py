"""Managed portable runtime environment for VDL."""

import platform
from pathlib import Path

from vdl.host import HostInterface
from vdl.runtime.repository import PackageRepository
from vdl.runtime.registry import DependencyRegistry
from vdl.runtime.installer import DependencyInstaller


class RuntimeEnvironment:

    def __init__(self, root=None):
        self.root = Path(
            root or HostInterface.data_directory() / "runtime"
        )

        self.platform = HostInterface.platform()

        machine = platform.machine().lower()
        self.architecture = {
            "amd64": "x86_64",
            "aarch64": "arm64",
        }.get(machine, machine)

        self.host_root = (
            self.root / "hosts"
            / self.platform / self.architecture
        )

        self.repository = PackageRepository(
            self.root / "repository"
        )

        self.registry = DependencyRegistry(
            self.host_root / "registry"
        )

        self.installer = DependencyInstaller(
            self.host_root / "installed",
            self.repository,
            self.registry
        )
