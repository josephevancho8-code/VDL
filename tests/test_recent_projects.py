"""Tests for VDL Studio recent-project storage."""

import json
import tempfile
import unittest

from pathlib import Path

from vdl.studio.project_manager import ProjectManager
from vdl.studio.recent_projects import (
    RecentProjectsError,
    RecentProjectsStore,
    get_config_directory,
)


class TestRecentProjectsStore(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)
        self.registry = self.root / "config" / "recent-projects.json"
        self.projects_dir = self.root / "projects"
        self.projects_dir.mkdir()

        self.manager = ProjectManager()
        self.store = RecentProjectsStore(self.registry)

    def tearDown(self):
        self.temp_dir.cleanup()

    def create_project(self, name):
        return self.manager.create_project(
            self.projects_dir / name,
            name,
        )

    def test_missing_registry_starts_empty(self):
        self.assertEqual(self.store.list_projects(), [])

    def test_add_project(self):
        project = self.create_project("First")
        result = self.store.add(project)

        self.assertEqual(result.project_id, project.project_id)
        self.assertEqual(result.name, "First")
        self.assertTrue(result.exists)
        self.assertTrue(self.registry.is_file())

    def test_registry_persists_between_instances(self):
        project = self.create_project("Persistent")
        self.store.add(project)

        reopened = RecentProjectsStore(self.registry)
        records = reopened.list_projects()

        self.assertEqual(len(records), 1)
        self.assertEqual(records[0].project_id, project.project_id)

    def test_newest_project_appears_first(self):
        first = self.create_project("First")
        second = self.create_project("Second")

        self.store.add(first)
        self.store.add(second)

        records = self.store.list_projects()

        self.assertEqual(
            [record.name for record in records],
            ["Second", "First"],
        )

    def test_adding_same_project_updates_instead_of_duplicating(self):
        project = self.create_project("Duplicate")

        self.store.add(project)
        self.store.add(project)

        self.assertEqual(len(self.store.list_projects()), 1)

    def test_adding_same_path_with_new_identity_replaces_old_record(self):
        project = self.create_project("SamePath")
        self.store.add(project)

        from dataclasses import replace

        updated = replace(project, project_id="new-project-id")
        self.store.add(updated)

        records = self.store.list_projects()

        self.assertEqual(len(records), 1)
        self.assertEqual(records[0].project_id, "new-project-id")

    def test_same_identity_at_new_location_updates_location(self):
        project = self.create_project("Moved")
        self.store.add(project)

        new_root = self.projects_dir / "MovedNewLocation"
        new_root.mkdir()

        from dataclasses import replace

        updated = replace(project, root=new_root)
        self.store.add(updated)

        records = self.store.list_projects()

        self.assertEqual(len(records), 1)
        self.assertEqual(records[0].root, new_root.resolve())

    def test_missing_project_is_reported_without_automatic_deletion(self):
        project = self.create_project("MissingLater")
        self.store.add(project)

        import shutil
        shutil.rmtree(project.root)

        records = self.store.list_projects()

        self.assertEqual(len(records), 1)
        self.assertFalse(records[0].exists)

    def test_prune_missing_removes_missing_projects(self):
        project = self.create_project("RemoveLater")
        self.store.add(project)

        import shutil
        shutil.rmtree(project.root)

        self.assertEqual(self.store.prune_missing(), 1)
        self.assertEqual(self.store.list_projects(), [])

    def test_remove_project(self):
        project = self.create_project("Remove")
        self.store.add(project)

        self.assertTrue(self.store.remove(project.project_id))
        self.assertFalse(self.store.remove(project.project_id))
        self.assertEqual(self.store.list_projects(), [])

    def test_clear_registry(self):
        self.store.add(self.create_project("One"))
        self.store.add(self.create_project("Two"))

        self.store.clear()

        self.assertEqual(self.store.list_projects(), [])

    def test_maximum_entries_is_enforced(self):
        store = RecentProjectsStore(self.registry, max_entries=2)

        store.add(self.create_project("One"))
        store.add(self.create_project("Two"))
        store.add(self.create_project("Three"))

        self.assertEqual(len(store.list_projects()), 2)
        self.assertEqual(store.list_projects()[0].name, "Three")

    def test_invalid_maximum_entries_is_rejected(self):
        with self.assertRaises(RecentProjectsError):
            RecentProjectsStore(self.registry, max_entries=0)

    def test_corrupt_registry_is_not_silently_overwritten(self):
        self.registry.parent.mkdir(parents=True)
        self.registry.write_text("{broken", encoding="utf-8")

        with self.assertRaises(RecentProjectsError):
            RecentProjectsStore(self.registry)

        self.assertEqual(
            self.registry.read_text(encoding="utf-8"),
            "{broken",
        )

    def test_unsupported_registry_schema_is_rejected(self):
        self.registry.parent.mkdir(parents=True)
        self.registry.write_text(
            json.dumps({"schema_version": 999, "projects": []}),
            encoding="utf-8",
        )

        with self.assertRaises(RecentProjectsError):
            RecentProjectsStore(self.registry)

    def test_invalid_project_records_are_rejected(self):
        self.registry.parent.mkdir(parents=True)
        self.registry.write_text(
            json.dumps({
                "schema_version": 1,
                "projects": [{"name": "Missing required fields"}],
            }),
            encoding="utf-8",
        )

        with self.assertRaises(RecentProjectsError):
            RecentProjectsStore(self.registry)


class TestConfigurationDirectories(unittest.TestCase):
    def test_linux_uses_xdg_config_home(self):
        result = get_config_directory(
            platform="linux",
            home="/home/test",
            environ={"XDG_CONFIG_HOME": "/custom/config"},
        )

        self.assertEqual(result, Path("/custom/config/VDL"))

    def test_linux_defaults_to_home_config(self):
        result = get_config_directory(
            platform="linux",
            home="/home/test",
            environ={},
        )

        self.assertEqual(result, Path("/home/test/.config/VDL"))

    def test_windows_uses_appdata(self):
        result = get_config_directory(
            platform="win32",
            home="/home/test",
            environ={"APPDATA": "C:/Users/Test/AppData/Roaming"},
        )

        self.assertEqual(
            result,
            Path("C:/Users/Test/AppData/Roaming/VDL"),
        )

    def test_windows_has_home_fallback(self):
        result = get_config_directory(
            platform="win32",
            home="/home/test",
            environ={},
        )

        self.assertEqual(
            result,
            Path("/home/test/AppData/Roaming/VDL"),
        )

    def test_macos_uses_application_support(self):
        result = get_config_directory(
            platform="darwin",
            home="/Users/test",
            environ={},
        )

        self.assertEqual(
            result,
            Path("/Users/test/Library/Application Support/VDL"),
        )


if __name__ == "__main__":
    unittest.main()
