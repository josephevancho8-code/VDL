"""Virtual OS update workflow tests."""

import json
import tempfile
import unittest
from pathlib import Path

from vdl.runtime.engine import OSRuntime
from vdl.runtime.updates import (
    build_update,
    inspect_update,
    check_update_compatibility,
    stage_update,
)


class OSUpdateTests(unittest.TestCase):

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)

        self.root = Path(self.temporary.name)
        self.project = self.root / "source"
        self.project.mkdir()

        self.current = {
            "name": "VDL Test OS",
            "display_name": "Test OS",
            "version": "1.0.0",
            "apps": [],
        }

        updated = dict(self.current)
        updated["version"] = "1.0.1"

        config = {
            "schema_version": 1,
            "project_id": "test-os",
            "name": "Test OS",
            "project_type": "os",
            "language": "python",
            "version": "1.0.1",
            "entry_point": "main.py",
        }

        (self.project / "main.py").write_text("# Test OS")
        (self.project / "manifest.json").write_text(
            json.dumps(updated)
        )
        (self.project / "vdl-project.json").write_text(
            json.dumps(config)
        )

        self.package = build_update(
            self.project,
            self.root / "update.vdlupdate",
            "1.0.0",
            ["phone", "tablet"]
        )

    def test_compatible_update(self):
        result = check_update_compatibility(
            inspect_update(self.package),
            self.current,
            "phone"
        )

        self.assertTrue(result["compatible"])

    def test_wrong_device_rejected(self):
        result = check_update_compatibility(
            inspect_update(self.package),
            self.current,
            "console"
        )

        self.assertFalse(result["compatible"])

    def test_wrong_version_rejected(self):
        self.current["version"] = "1.0.2"

        result = check_update_compatibility(
            inspect_update(self.package),
            self.current,
            "phone"
        )

        self.assertFalse(result["compatible"])

    def test_wrong_os_rejected(self):
        self.current["name"] = "Different OS"

        result = check_update_compatibility(
            inspect_update(self.package),
            self.current,
            "phone"
        )

        self.assertFalse(result["compatible"])

    def test_update_staging(self):
        staged, metadata = stage_update(
            self.package,
            self.root / "staged",
            self.current,
            "phone"
        )

        runtime = OSRuntime(staged)

        self.assertEqual(
            runtime.manifest["version"], "1.0.1"
        )

        self.assertEqual(
            self.current["version"], "1.0.0"
        )


    def _installed_fixture(self):
        import shutil

        installed = self.root / "installed"

        shutil.copytree(self.project, installed)

        (installed / "manifest.json").write_text(
            json.dumps(self.current)
        )

        return installed

    def test_install_and_rollback(self):
        from vdl.runtime.updates import (
            install_update, rollback_update
        )

        installed = self._installed_fixture()

        metadata, backup = install_update(
            self.package, installed, "phone"
        )

        self.assertEqual(
            OSRuntime(installed).manifest["version"],
            "1.0.1"
        )

        self.assertEqual(
            OSRuntime(backup).manifest["version"],
            "1.0.0"
        )

        newer_backup = rollback_update(installed, backup)

        self.assertEqual(
            OSRuntime(installed).manifest["version"],
            "1.0.0"
        )

        self.assertEqual(
            OSRuntime(newer_backup).manifest["version"],
            "1.0.1"
        )

    def test_incompatible_install_preserves_os(self):
        from vdl.runtime.updates import install_update

        installed = self._installed_fixture()

        with self.assertRaises(ValueError):
            install_update(
                self.package, installed, "console"
            )

        self.assertEqual(
            OSRuntime(installed).manifest["version"],
            "1.0.0"
        )

    def test_interrupted_install_recovery(self):
        from vdl.runtime.os_installation import initialize_installed_os

        installed = self._installed_fixture()

        pending = installed.with_name(".installed-pending")

        installed.rename(pending)

        initialize_installed_os(self.project, installed)

        self.assertEqual(
            OSRuntime(installed).manifest["version"],
            "1.0.0"
        )

        self.assertFalse(pending.exists())

    def test_external_update_delivery(self):
        from vdl.runtime.updates import (
            deliver_update, install_update
        )

        installed = self._installed_fixture()

        delivered, metadata = deliver_update(
            self.package, installed, self.current, "phone"
        )

        self.assertTrue(delivered.is_file())
        self.assertTrue(self.package.is_file())

        self.assertEqual(
            delivered.read_bytes(),
            self.package.read_bytes()
        )

        self.assertEqual(metadata["to_version"], "1.0.1")

        self.assertEqual(
            OSRuntime(installed).manifest["version"],
            "1.0.0"
        )

        install_update(delivered, installed, "phone")

        self.assertEqual(
            OSRuntime(installed).manifest["version"],
            "1.0.1"
        )

    def test_duplicate_delivery_rejected(self):
        from vdl.runtime.updates import deliver_update

        installed = self._installed_fixture()

        delivered, _ = deliver_update(
            self.package, installed, self.current, "phone"
        )

        original = delivered.read_bytes()

        with self.assertRaisesRegex(
            ValueError, "already been delivered"
        ):
            deliver_update(
                self.package, installed,
                self.current, "phone"
            )

        self.assertEqual(delivered.read_bytes(), original)

    def test_incompatible_device_delivery_rejected(self):
        from vdl.runtime.updates import (
            deliver_update, update_inbox
        )

        installed = self._installed_fixture()

        with self.assertRaises(ValueError):
            deliver_update(
                self.package, installed,
                self.current, "console"
            )

        inbox = update_inbox(installed)

        self.assertFalse(list(inbox.glob("*.vdlupdate")))
        self.assertFalse(list(inbox.glob(".delivery-*")))

    def test_incompatible_version_delivery_rejected(self):
        from vdl.runtime.updates import (
            deliver_update, update_inbox
        )

        installed = self._installed_fixture()

        wrong_version = dict(self.current)
        wrong_version["version"] = "1.0.2"

        with self.assertRaises(ValueError):
            deliver_update(
                self.package, installed,
                wrong_version, "phone"
            )

        self.assertFalse(
            list(update_inbox(installed).glob("*.vdlupdate"))
        )

    def test_corrupted_delivery_rejected(self):
        from zipfile import ZipFile
        from vdl.runtime.updates import (
            deliver_update, update_inbox
        )

        installed = self._installed_fixture()
        corrupted = self.root / "corrupted.vdlupdate"

        with ZipFile(self.package) as archive:
            metadata = archive.read("update.json")
            payload = bytearray(
                archive.read("system.vdlproject")
            )

        payload[0] ^= 1

        with ZipFile(corrupted, "w") as archive:
            archive.writestr("update.json", metadata)
            archive.writestr("system.vdlproject", payload)

        with self.assertRaisesRegex(
            ValueError, "integrity verification failed"
        ):
            deliver_update(
                corrupted, installed,
                self.current, "phone"
            )

        inbox = update_inbox(installed)

        self.assertFalse(list(inbox.glob("*.vdlupdate")))
        self.assertFalse(list(inbox.glob(".delivery-*")))

        self.assertEqual(
            OSRuntime(installed).manifest["version"],
            "1.0.0"
        )

    def test_recovery_version_discovery(self):
        from vdl.runtime.updates import (
            install_update,
            rollback_update,
            list_recovery_versions,
        )

        installed = self._installed_fixture()

        self.assertFalse(
            list_recovery_versions(installed)
        )

        _, backup = install_update(
            self.package, installed, "phone"
        )

        self.assertEqual(
            len(list_recovery_versions(installed)), 1
        )

        rollback_update(installed, backup)

        self.assertEqual(
            OSRuntime(installed).manifest["version"],
            "1.0.0"
        )

        self.assertEqual(
            len(list_recovery_versions(installed)), 1
        )
