"""Sandboxed virtual filesystem for VDL guest devices."""

import os
import shutil
import tempfile
from pathlib import Path, PurePosixPath


class VirtualFilesystemError(Exception):
    """Base error for virtual filesystem operations."""


class StorageLimitError(VirtualFilesystemError):
    """Raised when a write exceeds virtual storage capacity."""


class VirtualFilesystem:
    """A capacity-limited filesystem isolated to one virtual device."""

    DEFAULT_FOLDERS = (
        "Documents",
        "Downloads",
        "Pictures",
        "Music",
    )

    def __init__(self, storage_root, capacity_mb):
        if (
            not isinstance(capacity_mb, int)
            or isinstance(capacity_mb, bool)
            or capacity_mb <= 0
        ):
            raise ValueError("Storage capacity must be a positive integer.")

        self.root = Path(storage_root).expanduser().resolve()
        self.capacity_bytes = capacity_mb * 1024 * 1024

        self.root.mkdir(parents=True, exist_ok=True)

        for folder in self.DEFAULT_FOLDERS:
            self.create_folder(folder)

    def _resolve(self, virtual_path):
        """Resolve a guest path while preventing traversal and symlink escapes."""
        if not isinstance(virtual_path, str):
            raise ValueError("Virtual path must be a string.")

        if "\x00" in virtual_path or "\\" in virtual_path:
            raise ValueError("Invalid virtual path.")

        path = PurePosixPath(virtual_path)

        if path.is_absolute() or ".." in path.parts:
            raise ValueError("Path escapes virtual storage.")

        target = self.root.joinpath(*path.parts)

        current = self.root
        for part in path.parts:
            current = current / part
            if current.is_symlink():
                raise VirtualFilesystemError("Symbolic links are not allowed.")

        resolved = target.resolve()

        if not resolved.is_relative_to(self.root):
            raise ValueError("Path escapes virtual storage.")

        return resolved

    def _used_bytes(self):
        """Calculate storage used by regular files only."""
        total = 0

        for directory, dirs, files in os.walk(self.root, followlinks=False):
            dirs[:] = [
                name for name in dirs
                if not (Path(directory) / name).is_symlink()
            ]

            for name in files:
                file_path = Path(directory) / name

                if file_path.is_symlink():
                    continue

                if file_path.is_file():
                    total += file_path.stat().st_size

        return total

    def storage_information(self):
        used = self._used_bytes()
        available = max(0, self.capacity_bytes - used)

        return {
            "capacity_bytes": self.capacity_bytes,
            "used_bytes": used,
            "available_bytes": available,
            "capacity_mb": self.capacity_bytes / (1024 * 1024),
            "used_mb": used / (1024 * 1024),
            "available_mb": available / (1024 * 1024),
            "usage_percent": (
                used / self.capacity_bytes * 100
            ),
        }

    def create_folder(self, virtual_path):
        target = self._resolve(virtual_path)
        target.mkdir(parents=True, exist_ok=True)
        return target

    def list_directory(self, virtual_path=""):
        target = self._resolve(virtual_path)

        if not target.is_dir():
            raise NotADirectoryError(str(virtual_path))

        entries = []

        for item in sorted(target.iterdir(), key=lambda value: value.name.lower()):
            if item.is_symlink():
                kind = "link"
                size = 0
            elif item.is_dir():
                kind = "folder"
                size = 0
            else:
                kind = "file"
                size = item.stat().st_size

            entries.append({
                "name": item.name,
                "type": kind,
                "size_bytes": size,
            })

        return entries

    def write_text(self, virtual_path, content, encoding="utf-8"):
        if not isinstance(content, str):
            raise TypeError("File content must be text.")

        target = self._resolve(virtual_path)

        if target == self.root:
            raise ValueError("A filename is required.")

        if not target.parent.is_dir():
            raise FileNotFoundError("Parent directory does not exist.")

        if target.is_dir():
            raise IsADirectoryError(str(virtual_path))

        data = content.encode(encoding)
        existing_size = target.stat().st_size if target.is_file() else 0
        projected_usage = self._used_bytes() - existing_size + len(data)

        if projected_usage > self.capacity_bytes:
            raise StorageLimitError("Virtual storage capacity exceeded.")

        fd, temporary_name = tempfile.mkstemp(
            prefix=".vdl-write-",
            dir=target.parent,
        )

        try:
            with os.fdopen(fd, "wb") as file:
                file.write(data)

            os.replace(temporary_name, target)

        except Exception:
            Path(temporary_name).unlink(missing_ok=True)
            raise

        return target

    def write_bytes(self, virtual_path, content):
        """Atomically write binary data within virtual storage limits."""
        if not isinstance(content, bytes):
            raise TypeError("File content must be bytes.")

        target = self._resolve(virtual_path)

        if target == self.root:
            raise ValueError("A filename is required.")

        if not target.parent.is_dir():
            raise FileNotFoundError("Parent directory does not exist.")

        if target.is_dir():
            raise IsADirectoryError(str(virtual_path))

        existing_size = target.stat().st_size if target.is_file() else 0
        projected_usage = self._used_bytes() - existing_size + len(content)

        if projected_usage > self.capacity_bytes:
            raise StorageLimitError("Virtual storage capacity exceeded.")

        fd, temporary_name = tempfile.mkstemp(
            prefix=".vdl-write-",
            dir=target.parent,
        )

        try:
            with os.fdopen(fd, "wb") as file:
                file.write(content)

            os.replace(temporary_name, target)

        except Exception:
            Path(temporary_name).unlink(missing_ok=True)
            raise

        return target

    def read_bytes(self, virtual_path):
        """Read binary data from a regular file in virtual storage."""
        target = self._resolve(virtual_path)

        if not target.is_file():
            raise FileNotFoundError(str(virtual_path))

        return target.read_bytes()

    def read_text(self, virtual_path, encoding="utf-8"):
        target = self._resolve(virtual_path)

        if not target.is_file():
            raise FileNotFoundError(str(virtual_path))

        return target.read_text(encoding=encoding)

    def copy(self, source_path, destination_path):
        """Copy a file or folder to a full virtual destination path."""
        source = self._resolve(source_path)
        destination = self._resolve(destination_path)

        if source == self.root:
            raise ValueError("Cannot copy the virtual storage root.")
        if not source.exists():
            raise FileNotFoundError(str(source_path))
        if destination == self.root:
            raise ValueError("A destination filename is required.")
        if not destination.parent.is_dir():
            raise FileNotFoundError("Destination parent directory does not exist.")
        if destination.exists():
            raise FileExistsError(
                f"An item named '{destination.name}' already exists."
            )
        if source.is_dir() and destination.is_relative_to(source):
            raise ValueError("A folder cannot be copied inside itself.")

        if source.is_file():
            copy_size = source.stat().st_size
        elif source.is_dir():
            copy_size = 0
            for directory, dirs, files in os.walk(source, followlinks=False):
                parent = Path(directory)
                for name in dirs:
                    if (parent / name).is_symlink():
                        raise VirtualFilesystemError(
                            "Folders containing symbolic links cannot be copied."
                        )
                for name in files:
                    item = parent / name
                    if item.is_symlink():
                        raise VirtualFilesystemError(
                            "Folders containing symbolic links cannot be copied."
                        )
                    if item.is_file():
                        copy_size += item.stat().st_size
        else:
            raise VirtualFilesystemError(
                "Only regular files and folders can be copied."
            )

        if self._used_bytes() + copy_size > self.capacity_bytes:
            raise StorageLimitError("Virtual storage capacity exceeded.")

        staging = Path(
            tempfile.mkdtemp(prefix=".vdl-copy-", dir=destination.parent)
        )
        staged_item = staging / source.name

        try:
            if source.is_dir():
                shutil.copytree(source, staged_item)
            else:
                shutil.copy2(source, staged_item)

            if destination.exists():
                raise FileExistsError(
                    f"An item named '{destination.name}' already exists."
                )

            os.rename(staged_item, destination)
        finally:
            shutil.rmtree(staging, ignore_errors=True)

        return destination

    def move(self, source_path, destination_path):
        """Move a file or folder without overwriting existing items."""
        source = self._resolve(source_path)
        destination = self._resolve(destination_path)

        if source == self.root:
            raise ValueError("Cannot move the virtual storage root.")

        if not source.exists():
            raise FileNotFoundError(str(source_path))

        if destination == self.root:
            raise ValueError("A destination filename is required.")

        if not destination.parent.is_dir():
            raise FileNotFoundError(
                "Destination parent directory does not exist."
            )

        if source == destination:
            return source

        if destination.exists():
            raise FileExistsError(
                f"An item named '{destination.name}' already exists."
            )

        if source.is_dir() and destination.is_relative_to(source):
            raise ValueError("A folder cannot be moved inside itself.")

        if source.is_symlink() or not (
            source.is_file() or source.is_dir()
        ):
            raise VirtualFilesystemError(
                "Only regular files and folders can be moved."
            )

        source.rename(destination)
        return destination

    def rename(self, virtual_path, new_name):
        """Rename a file or folder without allowing overwrites."""
        source = self._resolve(virtual_path)

        if source == self.root:
            raise ValueError("Cannot rename the virtual storage root.")

        if not source.exists():
            raise FileNotFoundError(str(virtual_path))

        if (
            not isinstance(new_name, str)
            or not new_name.strip()
            or new_name in {".", ".."}
            or "/" in new_name
            or "\\\\" in new_name
            or "\\x00" in new_name
        ):
            raise ValueError("Invalid new name.")

        new_name = new_name.strip()
        destination = self._resolve(
            str(PurePosixPath(virtual_path).parent / new_name)
            if str(PurePosixPath(virtual_path).parent) != "."
            else new_name
        )

        if destination == source:
            return source

        if destination.exists():
            raise FileExistsError(f"An item named '{new_name}' already exists.")

        if source.is_dir() and destination.is_relative_to(source):
            raise ValueError("A folder cannot be moved inside itself.")

        source.rename(destination)
        return destination

    def delete(self, virtual_path, recursive=False):
        target = self._resolve(virtual_path)

        if target == self.root:
            raise ValueError("Cannot delete the virtual storage root.")

        if not target.exists():
            raise FileNotFoundError(str(virtual_path))

        if target.is_dir():
            if recursive:
                shutil.rmtree(target)
            else:
                target.rmdir()
        else:
            target.unlink()

        return True
