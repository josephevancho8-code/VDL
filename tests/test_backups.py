"""VDL backup and recovery tests."""

import tempfile
import unittest

from pathlib import Path

from vdl.runtime.backups import (
    BackupError,
    create_backup,
    verify_backup,
    restore_backup,
)


class BackupTests(unittest.TestCase):

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)

        self.root = Path(temporary.name)
        self.data = self.root / "data"
        self.config = self.root / "config"
        self.snapshot = self.root / "backup"

        self.data.mkdir()
        self.config.mkdir()

        (self.data / "project.txt").write_text("My creation")
        (self.data / "empty-folder").mkdir()
        (self.config / "settings.json").write_text("{}")

    def backup(self):
        return create_backup(
            self.data, self.config, self.snapshot
        )

    def test_backup_creation(self):
        self.backup()
        self.assertTrue((self.snapshot / "backup.json").is_file())

    def test_backup_verification(self):
        self.backup()
        metadata = verify_backup(self.snapshot)
        self.assertIn("data", metadata["inventory"])
        self.assertIn("config", metadata["inventory"])

    def test_restore(self):
        self.backup()

        recovered = restore_backup(
            self.snapshot, self.root / "recovered"
        )

        self.assertEqual(
            (recovered / "data/project.txt").read_text(),
            "My creation"
        )

        self.assertTrue(
            (recovered / "data/empty-folder").is_dir()
        )

    def test_corruption_detection(self):
        self.backup()

        (self.snapshot / "data/project.txt").write_text("Damaged")

        with self.assertRaises(BackupError):
            verify_backup(self.snapshot)

    def test_existing_destination_protected(self):
        self.backup()

        with self.assertRaises(FileExistsError):
            self.backup()

    def test_restore_cannot_overwrite(self):
        self.backup()

        with self.assertRaises(FileExistsError):
            restore_backup(self.snapshot, self.data)

    def test_backup_inside_source_rejected(self):
        with self.assertRaises(BackupError):
            create_backup(
                self.data, self.config, self.data / "backup"
            )

    def test_shared_mac_configuration_directory(self):
        create_backup(self.data, self.data, self.snapshot)

        metadata = verify_backup(self.snapshot)

        self.assertEqual(
            set(metadata["inventory"]), {"data"}
        )
