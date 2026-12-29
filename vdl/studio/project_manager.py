"""Project creation, discovery and validation for VDL Studio."""

import json
import uuid

from dataclasses import dataclass
from pathlib import Path


PROJECT_MANIFEST = "vdl-project.json"
PROJECT_SCHEMA_VERSION = 1


class ProjectManagerError(Exception):
    """Raised when a VDL project cannot be created or opened."""


@dataclass(frozen=True)
class ProjectInfo:
    project_id: str
    name: str
    project_type: str
    language: str
    framework: str | None
    version: str
    entry_point: str
    root: Path


class ProjectManager:
    def _validate_text(self, value, field):
        if not isinstance(value, str) or not value.strip():
            raise ProjectManagerError(f"Project {field} must be a non-empty string.")
        return value.strip()

    def _validate_entry_point(self, entry_point):
        entry_point = self._validate_text(entry_point, "entry point")

        path = Path(entry_point)

        if (
            path.is_absolute()
            or "\\" in entry_point
            or "\x00" in entry_point
            or ".." in path.parts
            or entry_point.startswith(".")
        ):
            raise ProjectManagerError("Project entry point must be a safe relative path.")

        return path

    def create_project(
        self,
        directory,
        name,
        project_type="application",
        language="python",
        framework=None,
        entry_point="main.py",
    ):
        root = Path(directory).expanduser().resolve()

        name = self._validate_text(name, "name")
        project_type = self._validate_text(project_type, "type")
        language = self._validate_text(language, "language")
        entry_path = self._validate_entry_point(entry_point)

        if framework is not None:
            framework = self._validate_text(framework, "framework")

        if root.exists():
            if not root.is_dir():
                raise ProjectManagerError("The selected project location is not a directory.")

            if any(root.iterdir()):
                raise ProjectManagerError("The selected project directory is not empty.")
        else:
            root.mkdir(parents=True, exist_ok=False)

        manifest_path = root / PROJECT_MANIFEST
        source_path = root / entry_path

        if manifest_path.exists() or source_path.exists():
            raise ProjectManagerError("A project file already exists at the selected location.")

        project_id = str(uuid.uuid4())

        manifest = {
            "schema_version": PROJECT_SCHEMA_VERSION,
            "project_id": project_id,
            "name": name,
            "project_type": project_type,
            "language": language,
            "framework": framework,
            "version": "0.1.0",
            "entry_point": entry_path.as_posix(),
        }

        try:
            source_path.parent.mkdir(parents=True, exist_ok=True)
            source_path.write_text(
                '"""Your VDL project starts here."""\n\n'
                'def main():\n'
                '    print("Hello from VDL!")\n\n\n'
                'if __name__ == "__main__":\n'
                '    main()\n',
                encoding="utf-8",
            )

            manifest_path.write_text(
                json.dumps(manifest, indent=4) + "\n",
                encoding="utf-8",
            )
        except OSError as error:
            raise ProjectManagerError(f"Could not create project: {error}") from error

        return self.open_project(root)

    def open_project(self, directory):
        root = Path(directory).expanduser().resolve()

        if not root.exists() or not root.is_dir():
            raise ProjectManagerError("Project directory does not exist.")

        manifest_path = root / PROJECT_MANIFEST

        if not manifest_path.is_file():
            raise ProjectManagerError(
                f"Missing {PROJECT_MANIFEST}. This directory is not a VDL project."
            )

        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as error:
            raise ProjectManagerError(f"Could not read project manifest: {error}") from error

        if not isinstance(manifest, dict):
            raise ProjectManagerError("Project manifest must contain a JSON object.")

        schema_version = manifest.get("schema_version")

        if schema_version != PROJECT_SCHEMA_VERSION:
            raise ProjectManagerError(
                f"Unsupported project schema version: {schema_version!r}"
            )

        project_id = self._validate_text(manifest.get("project_id"), "ID")
        name = self._validate_text(manifest.get("name"), "name")
        project_type = self._validate_text(
            manifest.get("project_type"), "type"
        )
        language = self._validate_text(manifest.get("language"), "language")
        version = self._validate_text(manifest.get("version"), "version")
        entry_point = self._validate_entry_point(manifest.get("entry_point"))

        framework = manifest.get("framework")

        if framework is not None:
            framework = self._validate_text(framework, "framework")

        source_path = (root / entry_point).resolve()

        try:
            source_path.relative_to(root)
        except ValueError as error:
            raise ProjectManagerError(
                "Project entry point escapes the project directory."
            ) from error

        if not source_path.is_file():
            raise ProjectManagerError(
                f"Project entry point does not exist: {entry_point.as_posix()}"
            )

        return ProjectInfo(
            project_id=project_id,
            name=name,
            project_type=project_type,
            language=language,
            framework=framework,
            version=version,
            entry_point=entry_point.as_posix(),
            root=root,
        )
