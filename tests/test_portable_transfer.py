"""Portable VDL project tests."""

import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from vdl.runtime.transfer import export_project, import_project
from vdl.runtime.engine import OSRuntime


class PortableTransferTests(unittest.TestCase):

    def test_os_transfer_and_boot(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = Path("workspace/os").resolve()
            package = root / "demo.vdlproject"

            export_project(source, package)
            imported = import_project(package, root / "imported")

            self.assertEqual(
                (source / "manifest.json").read_bytes(),
                (imported / "manifest.json").read_bytes()
            )

            runtime = OSRuntime(imported)
            runtime.boot()

            self.assertEqual(runtime.state.value, "home")

    def test_reject_unsafe_archive(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            package = root / "unsafe.vdlproject"

            with ZipFile(package, "w") as archive:
                archive.writestr("../escape.txt", "unsafe")

            with self.assertRaises(ValueError):
                import_project(package, root / "imported")

            self.assertFalse((root / "imported").exists())
            self.assertFalse((root / "escape.txt").exists())
