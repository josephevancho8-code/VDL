"""Offline dependency repository for VDL."""

import hashlib
import os
import re
import shutil
import tempfile
from pathlib import Path


class PackageRepository:

    def __init__(self, directory):
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def checksum(path):
        digest = hashlib.sha256()

        with open(path, "rb") as file:
            for chunk in iter(lambda: file.read(65536), b""):
                digest.update(chunk)

        return digest.hexdigest()

    def package_path(self, checksum):
        if not re.fullmatch(r"[a-f0-9]{64}", checksum):
            raise ValueError("Invalid package checksum.")

        return self.directory / checksum

    def add(self, source, checksum):
        target = self.package_path(checksum)
        fd, temporary = tempfile.mkstemp(dir=self.directory)
        os.close(fd)

        try:
            shutil.copyfile(source, temporary)

            if self.checksum(temporary) != checksum:
                raise ValueError("Package integrity check failed.")

            os.replace(temporary, target)
            return target
        finally:
            Path(temporary).unlink(missing_ok=True)

    def verify(self, checksum):
        path = self.package_path(checksum)
        return path.is_file() and self.checksum(path) == checksum
