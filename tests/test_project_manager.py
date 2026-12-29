"""Tests for VDL Studio project management."""

import json
import tempfile
import unittest

from pathlib import Path

from vdl.studio.project_manager import (
    PROJECT_MANIFEST,
    ProjectManager,
    ProjectManagerError,
)


class TestProjectManager(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)
        self.manager = ProjectManager()

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_create_python_project(self):
        project_path = self.root / "MyProject"

        project = self.manager.create_project(
            project_path,
            "My Project",
        )

        self.assertEqual(project.name, "My Project")
        self.assertEqual(project.language, "python")
        self.assertEqual(project.project_type, "application")
        self.assertEqual(project.entry_point, "main.py")
        self.assertTrue((project_path / "main.py").is_file())
        self.assertTrue((project_path / PROJECT_MANIFEST).is_file())

    def test_create_project_with_custom_configuration(self):
        project = self.manager.create_project(
            self.root / "FlutterProject",
            "Flutter Project",
            project_type="mobile",
            language="dart",
            framework="flutter",
            entry_point="lib/main.dart",
        )

        self.assertEqual(project.project_type, "mobile")
        self.assertEqual(project.language, "dart")
        self.assertEqual(project.framework, "flutter")
        self.assertEqual(project.entry_point, "lib/main.dart")
        self.assertTrue((project.root / "lib" / "main.dart").is_file())

    def test_open_existing_project(self):
        path = self.root / "Existing"
        created = self.manager.create_project(path, "Existing Project")

        opened = self.manager.open_project(path)

        self.assertEqual(opened.project_id, created.project_id)
        self.assertEqual(opened.root, path.resolve())

    def test_create_project_in_existing_empty_directory(self):
        path = self.root / "Empty"
        path.mkdir()

        project = self.manager.create_project(path, "Empty Project")

        self.assertEqual(project.name, "Empty Project")

    def test_reject_nonempty_directory(self):
        path = self.root / "Occupied"
        path.mkdir()
        (path / "important.txt").write_text("Keep this file.", encoding="utf-8")

        with self.assertRaises(ProjectManagerError):
            self.manager.create_project(path, "Occupied")

        self.assertEqual(
            (path / "important.txt").read_text(encoding="utf-8"),
            "Keep this file.",
        )

    def test_reject_missing_project_manifest(self):
        path = self.root / "NotAProject"
        path.mkdir()

        with self.assertRaises(ProjectManagerError):
            self.manager.open_project(path)

    def test_reject_missing_project_directory(self):
        with self.assertRaises(ProjectManagerError):
            self.manager.open_project(self.root / "Missing")

    def test_reject_invalid_json_manifest(self):
        path = self.root / "Broken"
        path.mkdir()
        (path / PROJECT_MANIFEST).write_text("{broken", encoding="utf-8")

        with self.assertRaises(ProjectManagerError):
            self.manager.open_project(path)

    def test_reject_unsupported_schema_version(self):
        path = self.root / "Future"
        path.mkdir()

        manifest = {
            "schema_version": 999,
            "project_id": "test",
            "name": "Future",
            "project_type": "application",
            "language": "python",
            "framework": None,
            "version": "1.0",
            "entry_point": "main.py",
        }

        (path / PROJECT_MANIFEST).write_text(
            json.dumps(manifest), encoding="utf-8"
        )
        (path / "main.py").write_text("print('hello')", encoding="utf-8")

        with self.assertRaises(ProjectManagerError):
            self.manager.open_project(path)

    def test_reject_missing_entry_point(self):
        path = self.root / "MissingEntry"
        path.mkdir()

        manifest = {
            "schema_version": 1,
            "project_id": "test",
            "name": "Missing Entry",
            "project_type": "application",
            "language": "python",
            "framework": None,
            "version": "0.1.0",
            "entry_point": "main.py",
        }

        (path / PROJECT_MANIFEST).write_text(
            json.dumps(manifest), encoding="utf-8"
        )

        with self.assertRaises(ProjectManagerError):
            self.manager.open_project(path)

    def test_reject_unsafe_entry_point(self):
        path = self.root / "Unsafe"
        path.mkdir()

        manifest = {
            "schema_version": 1,
            "project_id": "test",
            "name": "Unsafe",
            "project_type": "application",
            "language": "python",
            "framework": None,
            "version": "0.1.0",
            "entry_point": "../outside.py",
        }

        (path / PROJECT_MANIFEST).write_text(
            json.dumps(manifest), encoding="utf-8"
        )

        with self.assertRaises(ProjectManagerError):
            self.manager.open_project(path)

    def test_reject_empty_project_name(self):
        with self.assertRaises(ProjectManagerError):
            self.manager.create_project(self.root / "Invalid", " ")

    def test_reject_empty_language(self):
        with self.assertRaises(ProjectManagerError):
            self.manager.create_project(
                self.root / "Invalid",
                "Invalid",
                language=" ",
            )

    def test_reject_absolute_entry_point(self):
        with self.assertRaises(ProjectManagerError):
            self.manager.create_project(
                self.root / "Invalid",
                "Invalid",
                entry_point="/tmp/main.py",
            )

    def test_reject_existing_file_as_project_location(self):
        path = self.root / "not-a-directory"
        path.write_text("file", encoding="utf-8")

        with self.assertRaises(ProjectManagerError):
            self.manager.create_project(path, "Invalid")


    def test_create_cpp_project_template(self):
        path = self.root / "CppProject"
        project = self.manager.create_project(
            path, "C++ Project", language="cpp"
        )

        self.assertEqual(project.language, "cpp")
        self.assertEqual(project.entry_point, "src/main.cpp")
        self.assertTrue((path / "src" / "main.cpp").is_file())
        self.assertTrue((path / "include").is_dir())
        self.assertTrue((path / "CMakeLists.txt").is_file())

        source = (path / "src" / "main.cpp").read_text(encoding="utf-8")
        self.assertIn("Hello from VDL!", source)

    def test_create_dart_project_template(self):
        path = self.root / "DartProject"
        project = self.manager.create_project(
            path, "Dart Project", language="dart"
        )

        self.assertEqual(project.language, "dart")
        self.assertIsNone(project.framework)
        self.assertEqual(project.entry_point, "bin/main.dart")
        self.assertTrue((path / "bin" / "main.dart").is_file())
        self.assertTrue((path / "pubspec.yaml").is_file())

    def test_create_flutter_project_template(self):
        path = self.root / "FlutterProject"
        project = self.manager.create_project(
            path, "Flutter Project",
            project_type="mobile",
            language="dart",
            framework="flutter",
        )

        self.assertEqual(project.language, "dart")
        self.assertEqual(project.framework, "flutter")
        self.assertEqual(project.entry_point, "lib/main.dart")

        source = (path / "lib" / "main.dart").read_text(encoding="utf-8")
        pubspec = (path / "pubspec.yaml").read_text(encoding="utf-8")

        self.assertIn("MaterialApp", source)
        self.assertIn("flutter:", pubspec)

    def test_cpp_language_alias(self):
        project = self.manager.create_project(
            self.root / "CppAlias", "C++ Alias", language="C++"
        )

        self.assertEqual(project.language, "cpp")
        self.assertEqual(project.entry_point, "src/main.cpp")

    def test_flutter_language_alias(self):
        project = self.manager.create_project(
            self.root / "FlutterAlias", "Flutter Alias",
            language="flutter",
        )

        self.assertEqual(project.language, "dart")
        self.assertEqual(project.framework, "flutter")
        self.assertEqual(project.entry_point, "lib/main.dart")

    def test_custom_entry_point_preserves_dart_template(self):
        path = self.root / "CustomDart"
        project = self.manager.create_project(
            path, "Custom Dart",
            language="dart",
            entry_point="app/start.dart",
        )

        self.assertEqual(project.entry_point, "app/start.dart")
        self.assertTrue((path / "app" / "start.dart").is_file())
        self.assertTrue((path / "pubspec.yaml").is_file())

        source = (path / "app" / "start.dart").read_text(encoding="utf-8")
        self.assertIn("void main()", source)

    def test_reject_unsupported_project_language(self):
        with self.assertRaises(ProjectManagerError):
            self.manager.create_project(
                self.root / "Unsupported", "Unsupported",
                language="unknown-language",
            )

    def test_reject_unsupported_project_framework(self):
        with self.assertRaises(ProjectManagerError):
            self.manager.create_project(
                self.root / "UnsupportedFramework", "Unsupported Framework",
                language="python",
                framework="unknown-framework",
            )


if __name__ == "__main__":
    unittest.main()
