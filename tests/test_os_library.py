"""Virtual operating system library tests."""

import json
import tempfile
import unittest

from pathlib import Path

from vdl.runtime.os_library import VirtualOSLibrary
from vdl.runtime.transfer import export_project


class VirtualOSLibraryTests(unittest.TestCase):

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)

        self.root = Path(self.temporary.name)
        self.source = self.root / "source"
        self.source.mkdir()

        self.manifest = {
            "name": "VDL Test OS",
            "display_name": "Test OS",
            "version": "1.0.0",
            "apps": [],
        }

        self.project = {
            "schema_version": 1,
            "project_id": "test-os",
            "project_type": "os",
            "name": "Test OS",
            "language": "python",
            "version": "1.0.0",
            "entry_point": "main.py",
        }

        (self.source / "main.py").write_text("# Test OS")
        (self.source / "manifest.json").write_text(
            json.dumps(self.manifest)
        )
        (self.source / "vdl-project.json").write_text(
            json.dumps(self.project)
        )

        self.library = VirtualOSLibrary(
            self.root / "library",
            self.root / "default-storage"
        )

        self.library.initialize_default(self.source)

    def _package(self):
        return export_project(
            self.source,
            self.root / "portable.vdlproject"
        )

    def test_default_installation_preserved(self):
        self.manifest["version"] = "2.0.0"

        (self.source / "manifest.json").write_text(
            json.dumps(self.manifest)
        )

        system = self.library.initialize_default(self.source)

        self.assertEqual(system.version, "1.0.0")
        self.assertEqual(
            self.library.active_id(), "default"
        )

    def test_imported_systems_are_independent(self):
        package = self._package()

        first = self.library.import_system(package)
        second = self.library.import_system(package)

        self.assertNotEqual(
            first.installation_id, second.installation_id
        )

        self.assertNotEqual(
            first.os_directory, second.os_directory
        )

        self.assertNotEqual(
            first.storage_directory, second.storage_directory
        )

        (first.storage_directory / "test.txt").write_text(
            "First system only."
        )

        self.assertFalse(
            (second.storage_directory / "test.txt").exists()
        )

        systems, errors = self.library.list_systems()

        self.assertEqual(len(systems), 3)
        self.assertEqual(errors, [])

    def test_selection_persists(self):
        system = self.library.import_system(self._package())

        self.library.select_system(system.installation_id)

        reopened = VirtualOSLibrary(
            self.root / "library",
            self.root / "default-storage"
        )

        self.assertEqual(
            reopened.active_system().installation_id,
            system.installation_id
        )

        reopened.select_system("default")

        self.assertEqual(
            reopened.active_system().installation_id,
            "default"
        )

    def test_non_os_project_rejected(self):
        self.project["project_type"] = "application"

        (self.source / "vdl-project.json").write_text(
            json.dumps(self.project)
        )

        package = self._package()

        with self.assertRaises(ValueError):
            self.library.import_system(package)

        self.assertEqual(
            list(self.library.systems.iterdir()), []
        )

    def test_invalid_selection_preserves_active_os(self):
        with self.assertRaises(ValueError):
            self.library.select_system("../outside")

        self.assertEqual(
            self.library.active_system().installation_id,
            "default"
        )

    def test_legacy_virtual_os_supported(self):
        self.project["project_type"] = "virtual_os"

        (self.source / "vdl-project.json").write_text(
            json.dumps(self.project)
        )

        legacy_library = VirtualOSLibrary(
            self.root / "legacy-library",
            self.root / "legacy-storage"
        )

        default = legacy_library.initialize_default(
            self.source
        )

        self.assertEqual(default.version, "1.0.0")

        imported = legacy_library.import_system(
            self._package()
        )

        self.assertEqual(imported.name, "VDL Test OS")
        self.assertEqual(imported.version, "1.0.0")

    def test_os_export_excludes_storage(self):
        imported = self.library.import_system(
            self._package()
        )

        marker = imported.storage_directory / "private.txt"
        marker.write_text("Private device data")

        exported = self.library.export_system(
            imported.installation_id,
            self.root / "exported.vdlproject"
        )

        restored = self.library.import_system(exported)

        self.assertEqual(restored.name, imported.name)
        self.assertEqual(restored.version, imported.version)

        self.assertFalse(
            (restored.storage_directory / "private.txt").exists()
        )

        self.assertTrue(marker.exists())

    def test_export_cannot_overwrite_existing_file(self):
        destination = self.root / "existing.vdlproject"
        destination.write_text("Existing content")

        with self.assertRaises(FileExistsError):
            self.library.export_system(
                "default", destination
            )

        self.assertEqual(
            destination.read_text(), "Existing content"
        )

    def test_archive_and_restore_preserves_data(self):
        system = self.library.import_system(self._package())

        (system.storage_directory / "saved.txt").write_text(
            "Preserved user data"
        )

        updates = system.os_directory.parent / "updates"
        updates.mkdir()

        (updates / "marker.txt").write_text(
            "Preserved update history"
        )

        self.library.archive_system(
            system.installation_id,
            loaded_id="default"
        )

        self.assertFalse(system.os_directory.exists())

        archived, errors = self.library.list_archived_systems()

        self.assertEqual(len(archived), 1)
        self.assertEqual(errors, [])

        restored = self.library.restore_archived_system(
            system.installation_id
        )

        self.assertEqual(
            (restored.storage_directory / "saved.txt").read_text(),
            "Preserved user data"
        )

        self.assertEqual(
            (restored.os_directory.parent /
             "updates" / "marker.txt").read_text(),
            "Preserved update history"
        )

    def test_default_os_cannot_be_archived(self):
        with self.assertRaises(ValueError):
            self.library.archive_system(
                "default", loaded_id="default"
            )

    def test_loaded_os_cannot_be_archived(self):
        system = self.library.import_system(self._package())

        with self.assertRaises(ValueError):
            self.library.archive_system(
                system.installation_id,
                loaded_id=system.installation_id
            )

    def test_selected_os_cannot_be_archived(self):
        system = self.library.import_system(self._package())

        self.library.select_system(system.installation_id)

        with self.assertRaises(ValueError):
            self.library.archive_system(
                system.installation_id,
                loaded_id="default"
            )
