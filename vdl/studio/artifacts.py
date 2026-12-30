"""Build artifact registration and discovery for VDL Studio."""

import hashlib
import json
import os
import tempfile
import uuid

from datetime import datetime, timezone
from pathlib import Path

ARTIFACT_SCHEMA_VERSION = 1
ARTIFACT_DIRECTORY = "build"
ARTIFACT_MANIFEST = "artifacts.json"


class ArtifactManagerError(Exception):
    """Raised when an artifact cannot be registered or read."""


class ArtifactManager:
    """Track verified build outputs belonging to one VDL project."""

    def __init__(self, project_root):
        self.project_root = Path(project_root).expanduser().resolve()

        if not self.project_root.is_dir():
            raise ArtifactManagerError("Project directory does not exist.")

        self.build_directory = self.project_root / ARTIFACT_DIRECTORY

        if self.build_directory.is_symlink():
            raise ArtifactManagerError(
                "The build directory cannot be a symbolic link."
            )

        self.build_directory.mkdir(parents=True, exist_ok=True)
        self.manifest_path = self.build_directory / ARTIFACT_MANIFEST

    @staticmethod
    def _validate_text(value, field):
        if not isinstance(value, str) or not value.strip():
            raise ArtifactManagerError(
                f"Artifact {field} must be a non-empty string."
            )
        return value.strip()

    def _resolve_artifact(self, artifact_path):
        try:
            supplied = Path(artifact_path).expanduser()
        except TypeError as error:
            raise ArtifactManagerError(
                "Artifact path must be a path."
            ) from error

        candidate = (
            supplied if supplied.is_absolute()
            else self.project_root / supplied
        )

        try:
            relative = candidate.relative_to(self.project_root)
        except ValueError as error:
            raise ArtifactManagerError(
                "Artifact path must be inside the project."
            ) from error

        current = self.project_root
        for part in relative.parts:
            current = current / part
            if current.is_symlink():
                raise ArtifactManagerError(
                    "Symbolic links are not allowed in artifact paths."
                )

        try:
            resolved = candidate.resolve(strict=True)
            resolved.relative_to(self.build_directory.resolve())
        except (OSError, ValueError) as error:
            raise ArtifactManagerError(
                "Artifacts must be existing files inside the project build directory."
            ) from error

        if resolved == self.manifest_path or not resolved.is_file():
            raise ArtifactManagerError(
                "Artifact path must identify a regular build file."
            )

        return resolved

    def _read_manifest(self):
        if not self.manifest_path.exists():
            return {
                "schema_version": ARTIFACT_SCHEMA_VERSION,
                "artifacts": [],
            }

        try:
            data = json.loads(
                self.manifest_path.read_text(encoding="utf-8")
            )
        except (OSError, UnicodeError, json.JSONDecodeError) as error:
            raise ArtifactManagerError(
                f"Could not read artifact manifest: {error}"
            ) from error

        if (
            not isinstance(data, dict)
            or data.get("schema_version") != ARTIFACT_SCHEMA_VERSION
            or not isinstance(data.get("artifacts"), list)
        ):
            raise ArtifactManagerError(
                "Artifact manifest is invalid or unsupported."
            )

        return data

    def _write_manifest(self, manifest):
        data = json.dumps(manifest, indent=4) + "\n"

        descriptor, temporary_name = tempfile.mkstemp(
            prefix=".vdl-artifacts-",
            dir=self.build_directory,
        )

        try:
            with os.fdopen(
                descriptor, "w", encoding="utf-8"
            ) as stream:
                stream.write(data)

            os.replace(temporary_name, self.manifest_path)

        except Exception:
            Path(temporary_name).unlink(missing_ok=True)
            raise

    def register_artifact(
        self,
        artifact_path,
        artifact_type,
        build_status="succeeded",
        metadata=None,
        name=None,
    ):
        """Register an existing build output and record its integrity hash."""

        artifact_type = self._validate_text(
            artifact_type, "type"
        )
        build_status = self._validate_text(
            build_status, "build status"
        )

        resolved = self._resolve_artifact(artifact_path)

        if metadata is None:
            metadata = {}

        if not isinstance(metadata, dict):
            raise ArtifactManagerError(
                "Artifact metadata must be a dictionary."
            )

        try:
            json.dumps(metadata)
        except (TypeError, ValueError) as error:
            raise ArtifactManagerError(
                "Artifact metadata must be JSON-compatible."
            ) from error

        display_name = self._validate_text(
            name if name is not None else resolved.name,
            "name",
        )

        relative_path = resolved.relative_to(
            self.project_root
        ).as_posix()

        digest = hashlib.sha256(
            resolved.read_bytes()
        ).hexdigest()

        manifest = self._read_manifest()

        existing = next(
            (
                item for item in manifest["artifacts"]
                if item.get("path") == relative_path
            ),
            None,
        )

        now = datetime.now(timezone.utc).isoformat()

        record = {
            "artifact_id": (
                existing.get("artifact_id")
                if existing else str(uuid.uuid4())
            ),
            "name": display_name,
            "type": artifact_type,
            "path": relative_path,
            "size_bytes": resolved.stat().st_size,
            "sha256": digest,
            "build_status": build_status,
            "metadata": metadata,
            "created_at": (
                existing.get("created_at", now)
                if existing else now
            ),
            "updated_at": now,
        }

        if existing:
            manifest["artifacts"] = [
                record if item.get("path") == relative_path else item
                for item in manifest["artifacts"]
            ]
        else:
            manifest["artifacts"].append(record)

        self._write_manifest(manifest)
        return dict(record)

    def list_artifacts(self):
        """Return registered artifacts in registration order."""
        manifest = self._read_manifest()
        return [
            dict(item) for item in manifest["artifacts"]
        ]

    def get_artifact(self, artifact_id):
        """Find one artifact by its unique identifier."""
        artifact_id = self._validate_text(
            artifact_id, "ID"
        )

        for artifact in self.list_artifacts():
            if artifact.get("artifact_id") == artifact_id:
                return artifact

        raise ArtifactManagerError(
            f"Unknown artifact: {artifact_id}"
        )
