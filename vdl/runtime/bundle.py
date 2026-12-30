"""Portable dependency bundles for VDL projects."""

import json
import tempfile
from pathlib import Path

from vdl.runtime.repository import PackageRepository


def bundle_dependencies(project, repository, catalog, required):
    project = Path(project).resolve()
    destination = project / ".vdl-dependencies"

    if not (project / "vdl-project.json").is_file():
        raise ValueError("Invalid VDL project.")

    if destination.exists() or destination.is_symlink():
        raise FileExistsError("Dependency bundle already exists.")

    selected = [
        package for package in catalog
        if required.get(package["name"]) == package["version"]
    ]

    for name, version in required.items():
        if not any(
            p["name"] == name and p["version"] == version
            for p in selected
        ):
            raise ValueError(f"Missing package: {name}")

    with tempfile.TemporaryDirectory(dir=project) as folder:
        staging = Path(folder) / "bundle"
        bundled = PackageRepository(staging / "packages")

        for package in selected:
            checksum = package["checksum"]

            if not repository.verify(checksum):
                raise ValueError("Missing or corrupted package.")

            bundled.add(
                repository.package_path(checksum),
                checksum
            )

        (staging / "catalog.json").write_text(
            json.dumps(selected, indent=4),
            encoding="utf-8"
        )

        staging.rename(destination)

    return destination


def restore_dependencies(project, environment, required):
    bundle = Path(project) / ".vdl-dependencies"

    catalog = json.loads(
        (bundle / "catalog.json").read_text(encoding="utf-8")
    )

    repository = PackageRepository(bundle / "packages")

    from vdl.runtime.packages import resolve_package

    selected = []

    for name, version in required.items():
        source = resolve_package(
            repository, catalog, name, version,
            environment.platform, environment.architecture
        )
        selected.append((name, version, source))

    restored = {}

    for name, version, source in selected:
        environment.repository.add(source, source.name)

        restored[name] = environment.installer.install(
            catalog, name, version,
            environment.platform, environment.architecture
        )

    return restored
