import tempfile
import unittest
from pathlib import Path

from vdl.studio.terminal import ControlledTerminal


class ControlledTerminalTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        (self.root / "hello.txt").write_text("Hello VDL", encoding="utf-8")
        (self.root / "folder").mkdir()
        self.terminal = ControlledTerminal(self.root)

    def tearDown(self):
        self.temp.cleanup()

    def test_help_and_pwd(self):
        self.assertIn("Available commands", self.terminal.execute("help"))
        self.assertEqual(self.terminal.execute("pwd"), "/")

    def test_list_and_navigation(self):
        self.assertIn("hello.txt", self.terminal.execute("ls"))
        self.assertEqual(self.terminal.execute("cd folder"), "/folder")
        self.assertEqual(self.terminal.execute("cd .."), "/")

    def test_cannot_escape_project(self):
        result = self.terminal.execute("cd ../../")
        self.assertIn("Access denied", result)
        self.assertEqual(self.terminal.execute("pwd"), "/")

    def test_cat_and_file_creation(self):
        self.assertEqual(self.terminal.execute("cat hello.txt"), "Hello VDL")
        self.assertIn("Created directory", self.terminal.execute("mkdir newdir"))
        self.assertIn(
            "Created file",
            self.terminal.execute("touch newdir/new.txt"),
        )
        self.assertTrue((self.root / "newdir/new.txt").exists())

    def test_touch_does_not_overwrite(self):
        self.assertIn("already exists", self.terminal.execute("touch hello.txt"))
        self.assertEqual((self.root / "hello.txt").read_text(), "Hello VDL")

    def test_host_commands_are_rejected(self):
        self.assertIn("not permitted", self.terminal.execute("sudo"))
        self.assertIn(
            "not permitted",
            self.terminal.execute("python -c 'print(1)'"),
        )

    def test_shell_chaining_is_not_executed(self):
        result = self.terminal.execute("help; touch escaped.txt")
        self.assertIn("not permitted", result)
        self.assertFalse((self.root / "escaped.txt").exists())


if __name__ == "__main__":
    unittest.main()
