"""Managed dependency installation for VDL."""

import hashlib
import os
import shutil
import tempfile
from pathlib import Path

from vdl.runtime.packages import resolve_package


class DependencyInstaller:

    def __init__(self, directory, repository, registry):
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=True)
        self.repository = repository
        self.registry = registry

    def install(self, catalog, name, version, platform, architecture):
        source = resolve_package(
            self.repository, catalog, name, version,
            platform, architecture
        )

        identity = hashlib.sha256(
            f"{name}:{version}".encode()
        ).hexdigest()

        target = self.directory / identity
        fd, temporary = tempfile.mkstemp(dir=self.directory)
        os.close(fd)

        try:
            shutil.copyfile(source, temporary)

            if self.repository.checksum(temporary) != source.name:
                raise ValueError("Installation integrity check failed.")

            os.replace(temporary, target)
            self.registry.register(name, version)
            return target
        finally:
            Path(temporary).unlink(missing_ok=True)

    def locate(self, name, version, checksum):
        if self.registry.installed().get(name) != version:
            raise ValueError("Dependency is not registered.")

        identity = hashlib.sha256(
            f"{name}:{version}".encode()
        ).hexdigest()

        target = self.directory / identity

        if not target.is_file():
            raise ValueError("Installed dependency is missing.")

        if self.repository.checksum(target) != checksum:
            raise ValueError("Installed dependency is corrupted.")

        return target
