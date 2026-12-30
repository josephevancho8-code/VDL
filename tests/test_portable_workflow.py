"""End-to-end portable project workflow."""

import json
import tempfile
import unittest
from pathlib import Path

from vdl.runtime.environment import RuntimeEnvironment
from vdl.runtime.bundle import bundle_dependencies, restore_dependencies
from vdl.runtime.transfer import export_project, import_project
from vdl.runtime.engine import OSRuntime, OSRuntimeError


class PortableWorkflowTests(unittest.TestCase):

    def test_complete_offline_transfer(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)

            original = RuntimeEnvironment(root / "original")
            receiving = RuntimeEnvironment(root / "receiving")

            project = root / "project"
            project.mkdir()

            manifest = json.loads(
                Path("workspace/os/manifest.json").read_text()
            )

            required = {"example": "1.0.0"}

            manifest["runtime_requirements"] = {
                "runtime_id": "vdl",
                "contract_version": 1,
                "capabilities": [],
                "dependencies": required,
            }

            (project / "manifest.json").write_text(json.dumps(manifest))
            (project / "vdl-project.json").write_text("{}")

            source = root / "example.pkg"
            source.write_bytes(b"Portable VDL dependency")

            checksum = original.repository.checksum(source)
            original.repository.add(source, checksum)

            catalog = [{
                "name": "example",
                "version": "1.0.0",
                "platform": "any",
                "architecture": "any",
                "checksum": checksum,
            }]

            bundle_dependencies(
                project, original.repository, catalog, required
            )

            package = export_project(project, root / "demo.vdlproject")
            imported = import_project(package, root / "imported")

            with self.assertRaises(OSRuntimeError):
                OSRuntime(imported, runtime_environment=receiving)

            restore_dependencies(imported, receiving, required)
            receiving.installer.locate("example", "1.0.0", checksum)

            runtime = OSRuntime(
                imported, runtime_environment=receiving
            )

            runtime.boot()
            self.assertEqual(runtime.state.value, "home")
