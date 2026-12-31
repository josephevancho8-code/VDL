"""Safe, project-scoped command interface for VDL Studio."""
from pathlib import Path
import shlex
import shutil


class TerminalError(Exception):
    """Raised when a controlled terminal operation fails."""


class ControlledTerminal:
    MAX_READ_BYTES = 1_048_576

    def __init__(self, project_root, build_callback=None, test_callback=None, open_callback=None, save_callback=None, refresh_callback=None, run_callback=None):
        self.history = []
        self.history_index = 0
        self.build_callback = build_callback
        self.test_callback = test_callback
        self.open_callback = open_callback
        self.save_callback = save_callback
        self.refresh_callback = refresh_callback
        self.run_callback = run_callback
        self.set_project_root(project_root)
        self.set_repository_root(project_root)

    def set_project_root(self, project_root):
        new_root = Path(project_root).resolve()
        if getattr(self, "project_root", None) != new_root:
            self.project_root = new_root
            self.current_dir = new_root

    def set_repository_root(self, repository_root):
        new_root = Path(repository_root).resolve()
        if getattr(self, "repository_root", None) != new_root:
            self.repository_root = new_root
            self.current_dir = new_root

    def _resolve(self, value):
        if "\x00" in value:
            raise TerminalError("Invalid path.")

        if value.startswith("/"):
            candidate = self.repository_root / value.lstrip("/")
        else:
            candidate = self.current_dir / value

        resolved = candidate.resolve()

        try:
            resolved.relative_to(self.repository_root)
        except ValueError:
            raise TerminalError(
                "Access denied: paths must remain inside the VDL repository."
            )

        return resolved

    def execute(self, command):
        command = command.strip()
        if not command:
            return ""
        if "\x00" in command:
            return "Invalid command."

        try:
            parts = shlex.split(command)
        except ValueError as exc:
            return f"Command syntax error: {exc}"

        if not parts:
            return ""

        self.history.append(command)
        self.history_index = len(self.history)
        name, args = parts[0], parts[1:]

        try:
            if name == "toolchains":
                self._require_count(args, 0, "toolchains")
                tools = {
                    "Python": ("python3",),
                    "C++": ("g++", "clang++"),
                    "C": ("gcc", "clang"),
                    "Dart": ("dart",),
                    "Flutter": ("flutter",),
                }
                lines = ["Detected toolchains:"]
                for label, candidates in tools.items():
                    found = next(
                        (shutil.which(item) for item in candidates
                         if shutil.which(item)),
                        None,
                    )
                    lines.append(f"  {label}: {found or 'NOT FOUND'}")
                return "\n".join(lines)

            if name == "help":
                self._require_count(args, 0, "help")
                return (
                    "Available commands:\n"
                    "  help                 Show this help\n"
                    "  pwd                  Show repository-relative location\n"
                    "  ls [path]            List files and folders\n"
                    "  cd [path]            Change repository directory\n"
                    "  cat <file>           Display a UTF-8 text file\n"
                    "  open <file>          Open a file in the editor\n"
                    "  save                 Save the active editor file\n"
                    "  refresh              Refresh Source Explorer\n"
                    "  ui-init              Create an editable OS UI\n"
                    "  ui-check             Validate the OS UI\n"
                    "  newfile <file>       Create a source file\n"
                    "  mkdir <folder>       Create a folder\n"
                    "  touch <file>         Create an empty file\n"
                    "  build                Run the Studio build check\n"
                    "  test                 Run the VDL test suite\n"
                    "  run <tool> [args]    Run an approved development tool\n"                    "  toolchains            Detect installed compilers and SDKs\n"                    "  clear                Clear terminal output\n\n"
                    "Paths are restricted to the VDL repository. "
                    "Host shell commands are not supported."
                )

            if name in ("ui-init", "ui-check"):
                self._require_count(args, 0, name)

                from vdl.runtime.guest_ui import (
                    initialize_guest_ui,
                    load_guest_ui,
                )

                try:
                    if name == "ui-init":
                        path, created = initialize_guest_ui(
                            self.project_root
                        )

                        if self.refresh_callback:
                            self.refresh_callback()

                        if created:
                            return "Created ui.json. Open it in Studio."

                        return "ui.json already exists; not overwritten."

                    definition = load_guest_ui(self.project_root)

                    if definition is None:
                        return "No UI definition. Use ui-init first."

                    return "PASS: Guest UI definition is valid."

                except Exception as error:
                    raise TerminalError(str(error)) from error

            if name == "clear":
                self._require_count(args, 0, "clear")
                return "\x00CLEAR"

            if name == "pwd":
                self._require_count(args, 0, "pwd")
                rel = self.current_dir.relative_to(self.repository_root)
                return "/" if str(rel) == "." else "/" + rel.as_posix()

            if name == "ls":
                self._require_count(args, 0, "ls", maximum=1)
                target = self._resolve(args[0]) if args else self.current_dir
                if not target.is_dir():
                    raise TerminalError("Not a directory.")
                entries = sorted(
                    target.iterdir(),
                    key=lambda p: (not p.is_dir(), p.name.lower()),
                )
                return "\n".join(
                    p.name + ("/" if p.is_dir() else "") for p in entries
                ) or "(empty)"

            if name == "cd":
                self._require_count(args, 0, "cd", maximum=1)
                target = self._resolve(args[0]) if args else self.repository_root
                if not target.is_dir():
                    raise TerminalError("Directory not found.")
                self.current_dir = target
                rel = target.relative_to(self.repository_root)
                return "/" if str(rel) == "." else "/" + rel.as_posix()

            if name == "cat":
                self._require_count(args, 1, "cat")
                target = self._resolve(args[0])
                if not target.is_file():
                    raise TerminalError("File not found.")
                if target.stat().st_size > self.MAX_READ_BYTES:
                    raise TerminalError("File exceeds the 1 MB display limit.")
                try:
                    return target.read_text(encoding="utf-8")
                except UnicodeDecodeError:
                    raise TerminalError("This is not a UTF-8 text file.")

            if name == "open":
                self._require_count(args, 1, "open")
                if not self.open_callback:
                    raise TerminalError("Studio editor is unavailable.")
                target = self._resolve(args[0])
                relative = target.relative_to(self.repository_root).as_posix()
                return self.open_callback("/" + relative)

            if name == "save":
                self._require_count(args, 0, "save")
                if not self.save_callback:
                    raise TerminalError("Studio save is unavailable.")
                return self.save_callback()

            if name == "refresh":
                self._require_count(args, 0, "refresh")
                if not self.refresh_callback:
                    raise TerminalError("Studio refresh is unavailable.")
                return self.refresh_callback()

            if name == "newfile":
                self._require_count(args, 1, "newfile")
                target = self._resolve(args[0])
                if target.suffix not in {".py", ".md", ".json", ".txt"}:
                    raise TerminalError("Supported extensions: .py, .md, .json, .txt")
                target.parent.mkdir(parents=True, exist_ok=True)
                try:
                    target.open("x", encoding="utf-8").close()
                except FileExistsError:
                    raise TerminalError("File already exists.")
                if self.refresh_callback:
                    self.refresh_callback()
                return "Created file: " + target.relative_to(self.repository_root).as_posix()

            if name == "mkdir":
                self._require_count(args, 1, "mkdir")
                target = self._resolve(args[0])
                target.mkdir()
                if self.refresh_callback:
                    self.refresh_callback()
                return (
                    "Created directory: "
                    + target.relative_to(self.repository_root).as_posix()
                )

            if name == "touch":
                self._require_count(args, 1, "touch")
                target = self._resolve(args[0])
                target.parent.mkdir(parents=True, exist_ok=True)
                try:
                    target.open("x", encoding="utf-8").close()
                    if self.refresh_callback:
                        self.refresh_callback()
                    return (
                        "Created file: "
                        + target.relative_to(self.repository_root).as_posix()
                    )
                except FileExistsError:
                    return "File already exists; it was not changed."

            if name == "run":
                self._require_count(args, 1, "run", maximum=100)
                allowed = {
                    "python", "python3", "python3.12",
                    "g++", "gcc", "clang++", "clang",
                    "dart", "flutter",
                }
                tool = args[0]
                if tool not in allowed:
                    raise TerminalError("Tool is not approved for execution.")
                if not shutil.which(tool):
                    raise TerminalError(f"Tool not found: {tool}")
                if self.run_callback is None:
                    raise TerminalError("Tool execution is not connected to Studio.")
                return self.run_callback([tool, *args[1:]], self.current_dir)

            if name in ("build", "test"):
                self._require_count(args, 0, name)
                callback = (
                    self.build_callback if name == "build"
                    else self.test_callback
                )
                if callback is None:
                    raise TerminalError(f"{name} is not connected to Studio.")
                return callback()

            raise TerminalError(
                f"Command not permitted: {name}. Type 'help' for commands."
            )

        except (OSError, TerminalError) as exc:
            return str(exc)

    @staticmethod
    def _require_count(args, minimum, name, maximum=None):
        maximum = minimum if maximum is None else maximum
        if not minimum <= len(args) <= maximum:
            expected = (
                str(minimum) if minimum == maximum
                else f"{minimum} to {maximum}"
            )
            raise TerminalError(
                f"Usage: {name} (expected {expected} argument(s))."
            )
