"""Tests for VDL Studio build artifact management."""

import json
import tempfile
import unittest

from pathlib import Path

from vdl.studio.artifacts import (
    ArtifactManager,
    ArtifactManagerError,
)


class TestArtifactManager(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)
        self.manager = ArtifactManager(self.root)

        self.output = (
            self.manager.build_directory / "demo.vdlapp"
        )
        self.output.write_bytes(b"VDL demo package")

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_initializes_build_directory(self):
        self.assertTrue(self.manager.build_directory.is_dir())
        self.assertEqual(self.manager.list_artifacts(), [])

    def test_registers_build_artifact(self):
        artifact = self.manager.register_artifact(
            self.output,
            "application",
            metadata={"target": "virtual-device"},
        )

        self.assertEqual(artifact["name"], "demo.vdlapp")
        self.assertEqual(artifact["type"], "application")
        self.assertEqual(artifact["path"], "build/demo.vdlapp")
        self.assertEqual(
            artifact["size_bytes"],
            len(b"VDL demo package"),
        )
        self.assertEqual(artifact["build_status"], "succeeded")
        self.assertEqual(len(artifact["sha256"]), 64)
        self.assertEqual(
            artifact["metadata"]["target"],
            "virtual-device",
        )

    def test_registers_relative_build_path(self):
        artifact = self.manager.register_artifact(
            Path("build/demo.vdlapp"),
            "package",
        )
        self.assertEqual(
            artifact["path"],
            "build/demo.vdlapp",
        )

    def test_persists_manifest(self):
        self.manager.register_artifact(
            self.output,
            "application",
        )

        data = json.loads(
            self.manager.manifest_path.read_text(
                encoding="utf-8"
            )
        )

        self.assertEqual(data["schema_version"], 1)
        self.assertEqual(len(data["artifacts"]), 1)

    def test_lists_registered_artifacts(self):
        self.manager.register_artifact(
            self.output,
            "application",
        )
        self.assertEqual(
            len(self.manager.list_artifacts()),
            1,
        )

    def test_gets_artifact_by_id(self):
        created = self.manager.register_artifact(
            self.output,
            "application",
        )

        found = self.manager.get_artifact(
            created["artifact_id"]
        )

        self.assertEqual(
            found["path"],
            created["path"],
        )

    def test_unknown_artifact_id_is_rejected(self):
        with self.assertRaises(ArtifactManagerError):
            self.manager.get_artifact("missing")

    def test_reregistration_updates_existing_path(self):
        first = self.manager.register_artifact(
            self.output,
            "application",
        )

        self.output.write_bytes(b"Updated package")

        second = self.manager.register_artifact(
            self.output,
            "application",
        )

        self.assertEqual(
            first["artifact_id"],
            second["artifact_id"],
        )
        self.assertEqual(
            len(self.manager.list_artifacts()),
            1,
        )
        self.assertNotEqual(
            first["sha256"],
            second["sha256"],
        )

    def test_rejects_file_outside_build_directory(self):
        source = self.root / "main.py"
        source.write_text(
            "print('source')",
            encoding="utf-8",
        )

        with self.assertRaises(ArtifactManagerError):
            self.manager.register_artifact(
                source,
                "application",
            )

    def test_rejects_missing_file(self):
        with self.assertRaises(ArtifactManagerError):
            self.manager.register_artifact(
                self.manager.build_directory / "missing.vdlapp",
                "application",
            )

    def test_rejects_directory(self):
        folder = self.manager.build_directory / "folder"
        folder.mkdir()

        with self.assertRaises(ArtifactManagerError):
            self.manager.register_artifact(
                folder,
                "application",
            )

    def test_rejects_empty_artifact_type(self):
        with self.assertRaises(ArtifactManagerError):
            self.manager.register_artifact(
                self.output,
                " ",
            )

    def test_rejects_non_dictionary_metadata(self):
        with self.assertRaises(ArtifactManagerError):
            self.manager.register_artifact(
                self.output,
                "application",
                metadata=["invalid"],
            )

    def test_rejects_non_json_metadata(self):
        with self.assertRaises(ArtifactManagerError):
            self.manager.register_artifact(
                self.output,
                "application",
                metadata={"value": object()},
            )

    def test_rejects_symbolic_link(self):
        outside = self.root / "outside.vdlapp"
        outside.write_bytes(b"outside")

        link = (
            self.manager.build_directory / "linked.vdlapp"
        )
        link.symlink_to(outside)

        with self.assertRaises(ArtifactManagerError):
            self.manager.register_artifact(
                link,
                "application",
            )

    def test_rejects_corrupt_manifest(self):
        self.manager.manifest_path.write_text(
            "{broken",
            encoding="utf-8",
        )

        with self.assertRaises(ArtifactManagerError):
            self.manager.list_artifacts()

    def test_rejects_unsupported_manifest_schema(self):
        self.manager.manifest_path.write_text(
            json.dumps({
                "schema_version": 999,
                "artifacts": [],
            }),
            encoding="utf-8",
        )

        with self.assertRaises(ArtifactManagerError):
            self.manager.list_artifacts()


if __name__ == "__main__":
    unittest.main()
