"""Persistent, cross-platform recent-project registry for VDL Studio."""

import json
import os
import sys
import tempfile

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path


REGISTRY_SCHEMA_VERSION = 1
DEFAULT_MAX_ENTRIES = 20


class RecentProjectsError(Exception):
    """Raised when the recent-project registry cannot be used."""


def get_config_directory(
    app_name="VDL",
    platform=None,
    home=None,
    environ=None,
):
    """Return the platform-appropriate application configuration directory."""

    platform = platform or sys.platform
    home = Path(home or Path.home()).expanduser()
    environ = os.environ if environ is None else environ

    if platform.startswith("win"):
        base = environ.get("APPDATA")
        return Path(base) / app_name if base else home / "AppData" / "Roaming" / app_name

    if platform == "darwin":
        return home / "Library" / "Application Support" / app_name

    base = environ.get("XDG_CONFIG_HOME")
    if base:
        return Path(base).expanduser() / app_name

    return home / ".config" / app_name


@dataclass(frozen=True)
class RecentProject:
    project_id: str
    name: str
    root: Path
    language: str
    project_type: str
    framework: str | None
    last_opened: str
    exists: bool


class RecentProjectsStore:
    """Stores recently opened VDL projects independently of project folders."""

    def __init__(self, registry_path=None, max_entries=DEFAULT_MAX_ENTRIES):
        if not isinstance(max_entries, int) or isinstance(max_entries, bool):
            raise RecentProjectsError("Maximum entries must be an integer.")

        if max_entries < 1:
            raise RecentProjectsError("Maximum entries must be at least one.")

        if registry_path is None:
            registry_path = (
                get_config_directory() / "recent-projects.json"
            )

        self.registry_path = Path(registry_path).expanduser().resolve()
        self.max_entries = max_entries
        self._projects = self._load()

    @staticmethod
    def _normalize_root(root):
        return os.path.normcase(
            str(Path(root).expanduser().resolve(strict=False))
        )

    @staticmethod
    def _validate_record(record):
        required = (
            "project_id",
            "name",
            "root",
            "language",
            "project_type",
            "last_opened",
        )

        if not isinstance(record, dict):
            raise RecentProjectsError("A recent-project record must be an object.")

        for field in required:
            value = record.get(field)
            if not isinstance(value, str) or not value.strip():
                raise RecentProjectsError(
                    f"Recent-project field '{field}' is invalid."
                )

        framework = record.get("framework")
        if framework is not None and not isinstance(framework, str):
            raise RecentProjectsError("Recent-project framework is invalid.")

        return {
            "project_id": record["project_id"].strip(),
            "name": record["name"].strip(),
            "root": str(Path(record["root"]).expanduser().resolve(strict=False)),
            "language": record["language"].strip(),
            "project_type": record["project_type"].strip(),
            "framework": framework,
            "last_opened": record["last_opened"],
        }

    def _load(self):
        if not self.registry_path.exists():
            return []

        try:
            data = json.loads(self.registry_path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as error:
            raise RecentProjectsError(
                f"Could not read recent-project registry: {error}"
            ) from error

        if not isinstance(data, dict):
            raise RecentProjectsError("Recent-project registry must be an object.")

        if data.get("schema_version") != REGISTRY_SCHEMA_VERSION:
            raise RecentProjectsError(
                "Unsupported recent-project registry schema version."
            )

        records = data.get("projects")
        if not isinstance(records, list):
            raise RecentProjectsError("Recent-project list is invalid.")

        projects = [self._validate_record(record) for record in records]

        return projects[:self.max_entries]

    def _save(self):
        data = {
            "schema_version": REGISTRY_SCHEMA_VERSION,
            "projects": self._projects,
        }

        temporary_path = None

        try:
            self.registry_path.parent.mkdir(parents=True, exist_ok=True)

            descriptor, temporary_name = tempfile.mkstemp(
                prefix=self.registry_path.name + ".",
                suffix=".tmp",
                dir=self.registry_path.parent,
            )
            temporary_path = Path(temporary_name)

            with os.fdopen(descriptor, "w", encoding="utf-8") as file:
                json.dump(data, file, indent=4)
                file.write("\n")
                file.flush()
                os.fsync(file.fileno())

            os.replace(temporary_path, self.registry_path)
            temporary_path = None

        except OSError as error:
            raise RecentProjectsError(
                f"Could not save recent-project registry: {error}"
            ) from error

        finally:
            if temporary_path is not None:
                try:
                    temporary_path.unlink(missing_ok=True)
                except OSError:
                    pass

    def add(self, project):
        """Add or update a recently opened ProjectInfo object."""

        try:
            record = self._validate_record({
                "project_id": project.project_id,
                "name": project.name,
                "root": str(project.root),
                "language": project.language,
                "project_type": project.project_type,
                "framework": project.framework,
                "last_opened": datetime.now(timezone.utc).isoformat(),
            })
        except AttributeError as error:
            raise RecentProjectsError(
                "The supplied object is not a valid project."
            ) from error

        new_root = self._normalize_root(record["root"])

        self._projects = [
            existing
            for existing in self._projects
            if existing["project_id"] != record["project_id"]
            and self._normalize_root(existing["root"]) != new_root
        ]

        self._projects.insert(0, record)
        self._projects = self._projects[:self.max_entries]

        self._save()

        return self.list_projects()[0]

    def list_projects(self):
        """Return recent projects, including missing-location indicators."""

        result = []

        for record in self._projects:
            root = Path(record["root"])

            result.append(
                RecentProject(
                    project_id=record["project_id"],
                    name=record["name"],
                    root=root,
                    language=record["language"],
                    project_type=record["project_type"],
                    framework=record["framework"],
                    last_opened=record["last_opened"],
                    exists=root.is_dir(),
                )
            )

        return result

    def remove(self, project_id):
        """Remove a project by its stable project ID."""

        original_count = len(self._projects)

        self._projects = [
            record
            for record in self._projects
            if record["project_id"] != project_id
        ]

        if len(self._projects) != original_count:
            self._save()
            return True

        return False

    def prune_missing(self):
        """Remove records whose project directories no longer exist."""

        original_count = len(self._projects)

        self._projects = [
            record
            for record in self._projects
            if Path(record["root"]).is_dir()
        ]

        removed = original_count - len(self._projects)

        if removed:
            self._save()

        return removed

    def clear(self):
        """Remove all recent-project records."""

        if self._projects:
            self._projects = []
            self._save()
