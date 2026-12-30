"""Portable project transfer for VDL."""

from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED


EXCLUDED = {
    ".git", ".venv", "__pycache__", "build", ".dart_tool"
}


def export_project(project, destination):
    project = Path(project).resolve()
    destination = Path(destination).resolve()

    if not (project / "vdl-project.json").is_file():
        raise ValueError("Invalid VDL project.")

    if destination.suffix != ".vdlproject":
        raise ValueError("Expected a .vdlproject destination.")

    if destination.is_relative_to(project):
        raise ValueError("Export must be outside the project.")

    files = []

    for path in sorted(project.rglob("*")):
        relative = path.relative_to(project)

        if EXCLUDED.intersection(relative.parts):
            continue

        if path.is_symlink():
            raise ValueError(f"Symbolic link rejected: {relative}")

        if path.is_file():
            files.append((path, relative.as_posix()))

    with ZipFile(destination, "x", ZIP_DEFLATED) as archive:
        for path, name in files:
            archive.write(path, name)

    return destination


def import_project(source, destination):
    import shutil
    import stat
    import tempfile
    from pathlib import PureWindowsPath

    source = Path(source)
    destination = Path(destination).absolute()

    if source.suffix != ".vdlproject":
        raise ValueError("Invalid portable project extension.")

    if destination.exists() or destination.is_symlink():
        raise FileExistsError("Destination already exists.")

    destination.parent.mkdir(parents=True, exist_ok=True)

    with ZipFile(source) as archive:
        entries = archive.infolist()

        if len(entries) > 10000:
            raise ValueError("Too many project files.")

        if sum(e.file_size for e in entries) > 512 * 1024 * 1024:
            raise ValueError("Project exceeds import size limit.")

        seen = set()

        with tempfile.TemporaryDirectory(
            dir=destination.parent
        ) as folder:
            staging = Path(folder) / "project"
            staging.mkdir()

            for entry in entries:
                name = entry.filename
                parts = name.split("/")
                mode = (entry.external_attr >> 16) & 0o170000

                if (
                    mode not in (0, stat.S_IFREG)
                    or entry.is_dir()
                    or any(
                        part in ("", ".", "..")
                        or any(c in part for c in '<>:"|?*')
                        or part.endswith((" ", "."))
                        or PureWindowsPath(part).is_reserved()
                        for part in parts
                    )
                    or chr(92) in name
                    or any(ord(c) < 32 for c in name)
                    or name.casefold() in seen
                ):
                    raise ValueError("Unsafe project archive entry.")

                seen.add(name.casefold())
                target = staging.joinpath(*parts)
                target.parent.mkdir(parents=True, exist_ok=True)

                with archive.open(entry) as src:
                    with target.open("xb") as dst:
                        shutil.copyfileobj(src, dst)

            if not (staging / "vdl-project.json").is_file():
                raise ValueError("Project manifest missing.")

            if destination.exists() or destination.is_symlink():
                raise FileExistsError("Destination already exists.")

            staging.rename(destination)

    return destination
