"""Tests for VDL application package creation and validation."""

import json
import tempfile
import unittest
import zipfile

from pathlib import Path

from vdl.studio.package_builder import (
    PackageBuilder,
    PackageBuilderError,
)
from vdl.studio.project_manager import ProjectManager


class TestPackageBuilder(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)

        self.project_root = self.root / "Demo"
        self.project = ProjectManager().create_project(
            self.project_root,
            "Demo Application",
        )

        self.builder = PackageBuilder(self.project_root)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_builds_vdlapp_package(self):
        artifact = self.builder.build_package()

        package = self.project_root / artifact["path"]

        self.assertTrue(package.is_file())
        self.assertEqual(package.suffix, ".vdlapp")
        self.assertEqual(artifact["type"], "application")
        self.assertEqual(artifact["build_status"], "succeeded")

    def test_package_contains_manifest_and_project(self):
        artifact = self.builder.build_package()
        package = self.project_root / artifact["path"]

        with zipfile.ZipFile(package) as archive:
            names = archive.namelist()

        self.assertIn("manifest.json", names)
        self.assertIn("project/vdl-project.json", names)
        self.assertIn("project/main.py", names)

    def test_manifest_contains_project_metadata(self):
        artifact = self.builder.build_package()
        package = self.project_root / artifact["path"]

        with zipfile.ZipFile(package) as archive:
            manifest = json.loads(
                archive.read("manifest.json")
            )

        self.assertEqual(
            manifest["application"]["name"],
            "Demo Application",
        )
        self.assertEqual(
            manifest["application"]["language"],
            "python",
        )
        self.assertEqual(
            manifest["application"]["entry_point"],
            "main.py",
        )

    def test_package_validates_successfully(self):
        artifact = self.builder.build_package()
        package = self.project_root / artifact["path"]

        result = PackageBuilder.validate_package(package)

        self.assertTrue(result["valid"])
        self.assertGreater(result["file_count"], 0)

    def test_package_is_registered(self):
        artifact = self.builder.build_package()

        registered = self.builder.artifact_manager.get_artifact(
            artifact["artifact_id"]
        )

        self.assertEqual(
            registered["metadata"]["package_format"],
            "vdlapp",
        )

    def test_excludes_development_directories(self):
        (self.project_root / ".venv").mkdir()
        (self.project_root / ".venv" / "secret.txt").write_text(
            "not packaged",
            encoding="utf-8",
        )

        (self.project_root / "__pycache__").mkdir()
        (self.project_root / "__pycache__" / "cache.pyc").write_bytes(
            b"cache"
        )

        artifact = self.builder.build_package()
        package = self.project_root / artifact["path"]

        with zipfile.ZipFile(package) as archive:
            names = archive.namelist()

        self.assertFalse(
            any(".venv/" in name for name in names)
        )
        self.assertFalse(
            any("__pycache__/" in name for name in names)
        )
        self.assertFalse(
            any(name.endswith(".pyc") for name in names)
        )

    def test_excludes_previous_build_outputs(self):
        build = self.project_root / "build"
        build.mkdir(exist_ok=True)
        (build / "old-output.bin").write_bytes(b"old")

        artifact = self.builder.build_package()
        package = self.project_root / artifact["path"]

        with zipfile.ZipFile(package) as archive:
            names = archive.namelist()

        self.assertFalse(
            any(name.startswith("project/build/") for name in names)
        )

    def test_original_project_is_not_modified(self):
        source = self.project_root / "main.py"
        original = source.read_bytes()

        self.builder.build_package()

        self.assertEqual(source.read_bytes(), original)

    def test_rejects_existing_package(self):
        self.builder.build_package()

        with self.assertRaises(PackageBuilderError):
            self.builder.build_package()

    def test_rejects_wrong_output_extension(self):
        with self.assertRaises(PackageBuilderError):
            self.builder.build_package("demo.zip")

    def test_rejects_output_outside_build_directory(self):
        with self.assertRaises(PackageBuilderError):
            self.builder.build_package(
                self.root / "outside.vdlapp"
            )

    def test_rejects_project_symbolic_link(self):
        outside = self.root / "outside.txt"
        outside.write_text("outside", encoding="utf-8")

        link = self.project_root / "linked.txt"
        link.symlink_to(outside)

        with self.assertRaises(PackageBuilderError):
            self.builder.build_package()

    def test_rejects_corrupt_package(self):
        package = self.project_root / "broken.vdlapp"
        package.write_bytes(b"not a zip file")

        with self.assertRaises(PackageBuilderError):
            PackageBuilder.validate_package(package)

    def test_rejects_tampered_package_file(self):
        artifact = self.builder.build_package()
        package = self.project_root / artifact["path"]

        tampered = self.project_root / "tampered.vdlapp"

        with zipfile.ZipFile(package, "r") as source:
            entries = {
                name: source.read(name)
                for name in source.namelist()
            }

        entries["project/main.py"] = b"tampered content"

        with zipfile.ZipFile(tampered, "w") as destination:
            for name, data in entries.items():
                destination.writestr(name, data)

        with self.assertRaises(PackageBuilderError):
            PackageBuilder.validate_package(tampered)

    def test_rejects_unsafe_archive_path(self):
        package = self.project_root / "unsafe.vdlapp"

        manifest = {
            "schema_version": 1,
            "package_format": "vdlapp",
            "application": {
                "project_id": "demo",
                "name": "Demo",
                "version": "1.0",
                "project_type": "application",
                "language": "python",
                "framework": None,
                "entry_point": "../main.py",
            },
            "file_count": 1,
            "total_size_bytes": 1,
            "files": [
                {
                    "path": "../main.py",
                    "size_bytes": 1,
                    "sha256": "invalid",
                }
            ],
        }

        with zipfile.ZipFile(package, "w") as archive:
            archive.writestr(
                "manifest.json",
                json.dumps(manifest),
            )
            archive.writestr(
                "project/../main.py",
                b"x",
            )

        with self.assertRaises(PackageBuilderError):
            PackageBuilder.validate_package(package)


if __name__ == "__main__":
    unittest.main()
