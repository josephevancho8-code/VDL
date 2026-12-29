"""VDL Studio: source editor, build console and device preview."""

import queue
import subprocess
import sys
import threading
import tkinter as tk

from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk


class StudioWindow:
    def __init__(self, root, lifecycle_manager, device):
        self.root = root
        self.manager = lifecycle_manager
        self.device = device

        self.project_root = Path(__file__).resolve().parents[2]
        self.os_root = self.project_root / "workspace" / "os"

        self.current_file = None
        self.output_queue = queue.Queue()
        self.worker_running = False

        self.window = tk.Toplevel(root)
        self.window.title("VDL Studio")
        self.window.geometry("1150x760")
        self.window.minsize(850, 550)
        self.window.configure(bg="#e9edf5")

        self.file_label = tk.StringVar(value="No file selected")
        self.preview_status = tk.StringVar()
        self.preview_specs = tk.StringVar()

        self._build_interface()
        self.refresh_files()
        self._update_preview()
        self._poll_output()

    def _build_interface(self):
        toolbar = tk.Frame(self.window, bg="#e9edf5")
        toolbar.pack(fill="x", padx=12, pady=10)

        tk.Label(
            toolbar,
            text="VDL STUDIO",
            font=("Arial", 16, "bold"),
            bg="#e9edf5",
            fg="#263653",
        ).pack(side="left", padx=(4, 18))

        self._toolbar_button(toolbar, "NEW FILE", self.new_file)
        self._toolbar_button(toolbar, "SAVE", self.save_file)
        self._toolbar_button(toolbar, "BUILD", self.run_build)
        self._toolbar_button(toolbar, "RUN TESTS", self.run_tests)
        self._toolbar_button(toolbar, "REFRESH", self.refresh_files)

        tk.Label(
            self.window,
            textvariable=self.file_label,
            anchor="w",
            bg="#e9edf5",
            fg="#65738a",
            font=("Arial", 9),
        ).pack(fill="x", padx=16, pady=(0, 6))

        main = tk.PanedWindow(
            self.window,
            orient=tk.HORIZONTAL,
            sashwidth=5,
            bg="#d5dce8",
            bd=0,
        )
        main.pack(fill="both", expand=True, padx=12)

        explorer = tk.Frame(main, bg="#f8f9fc", width=190)
        editor_panel = tk.Frame(main, bg="#ffffff")
        preview = tk.Frame(main, bg="#f8f9fc", width=230)

        main.add(explorer, minsize=140, width=190)
        main.add(editor_panel, minsize=300)
        main.add(preview, minsize=180, width=230)

        tk.Label(
            explorer,
            text="SOURCE EXPLORER",
            font=("Arial", 9, "bold"),
            bg="#f8f9fc",
            fg="#65738a",
        ).pack(anchor="w", padx=10, pady=10)

        self.file_list = tk.Listbox(
            explorer,
            font=("Arial", 10),
            bg="#f8f9fc",
            fg="#263653",
            selectbackground="#dce6f7",
            selectforeground="#263653",
            relief="flat",
            activestyle="none",
        )
        self.file_list.pack(fill="both", expand=True, padx=6, pady=4)
        self.file_list.bind("<<ListboxSelect>>", self.open_selected_file)

        tk.Label(
            editor_panel,
            text="CODE EDITOR",
            font=("Arial", 9, "bold"),
            bg="#ffffff",
            fg="#65738a",
        ).pack(anchor="w", padx=10, pady=10)

        self.editor = tk.Text(
            editor_panel,
            wrap="none",
            undo=True,
            font=("DejaVu Sans Mono", 10),
            bg="#ffffff",
            fg="#263653",
            insertbackground="#263653",
            padx=10,
            pady=10,
            relief="flat",
        )
        self.editor.pack(fill="both", expand=True, padx=5, pady=5)

        editor_scroll = ttk.Scrollbar(
            editor_panel,
            orient="vertical",
            command=self.editor.yview,
        )
        editor_scroll.pack(side="right", fill="y")
        self.editor.configure(yscrollcommand=editor_scroll.set)

        tk.Label(
            preview,
            text="DEVICE PREVIEW",
            font=("Arial", 9, "bold"),
            bg="#f8f9fc",
            fg="#65738a",
        ).pack(anchor="w", padx=12, pady=12)

        self.preview_canvas = tk.Canvas(
            preview,
            width=190,
            height=300,
            bg="#dfe5ef",
            highlightthickness=0,
        )
        self.preview_canvas.pack(padx=10, pady=8)

        tk.Label(
            preview,
            textvariable=self.preview_status,
            font=("Arial", 11, "bold"),
            bg="#f8f9fc",
            fg="#398d70",
        ).pack(anchor="w", padx=12, pady=(10, 4))

        tk.Label(
            preview,
            textvariable=self.preview_specs,
            justify="left",
            font=("Arial", 9),
            bg="#f8f9fc",
            fg="#65738a",
        ).pack(anchor="w", padx=12)

        tk.Label(
            preview,
            text="Preview reflects the current simulator state. "
                 "OS deployment is not connected yet.",
            wraplength=195,
            justify="left",
            font=("Arial", 8),
            bg="#f8f9fc",
            fg="#8490a4",
        ).pack(anchor="w", padx=12, pady=12)

        console_frame = tk.Frame(self.window, bg="#202631")
        console_frame.pack(fill="both", padx=12, pady=(10, 12))

        console_header = tk.Frame(console_frame, bg="#202631")
        console_header.pack(fill="x", padx=10, pady=5)

        tk.Label(
            console_header,
            text="BUILD & TEST CONSOLE",
            font=("Arial", 9, "bold"),
            bg="#202631",
            fg="#dce6f7",
        ).pack(side="left")

        self.console = tk.Text(
            console_frame,
            height=9,
            wrap="word",
            state="disabled",
            font=("DejaVu Sans Mono", 9),
            bg="#202631",
            fg="#dce6f7",
            insertbackground="white",
            relief="flat",
            padx=10,
            pady=8,
        )
        self.console.pack(fill="both", expand=True)

    def _toolbar_button(self, parent, label, command):
        tk.Button(
            parent,
            text=label,
            command=command,
            font=("Arial", 8, "bold"),
            bg="#3978d4",
            fg="white",
            activebackground="#2f67b8",
            activeforeground="white",
            relief="flat",
            cursor="hand2",
            padx=12,
            pady=7,
        ).pack(side="left", padx=3)

    def _log(self, message):
        self.console.configure(state="normal")
        self.console.insert("end", message + "\n")
        self.console.see("end")
        self.console.configure(state="disabled")

    def _safe_path(self, path):
        resolved = Path(path).resolve()

        try:
            resolved.relative_to(self.os_root.resolve())
        except ValueError:
            raise ValueError("Files must remain inside workspace/os.")

        return resolved

    def refresh_files(self):
        self.file_list.delete(0, "end")
        self.os_root.mkdir(parents=True, exist_ok=True)

        files = sorted(
            path for path in self.os_root.rglob("*")
            if path.is_file()
            and path.suffix in {".py", ".md", ".json", ".txt"}
            and "__pycache__" not in path.parts
            and not any(part.startswith(".") for part in path.parts)
        )

        self.files = files

        for path in files:
            self.file_list.insert(
                "end",
                str(path.relative_to(self.os_root)),
            )

    def open_selected_file(self, event=None):
        selection = self.file_list.curselection()

        if not selection:
            return

        path = self.files[selection[0]]

        try:
            path = self._safe_path(path)
            content = path.read_text(encoding="utf-8")
        except (OSError, UnicodeError, ValueError) as error:
            messagebox.showerror("Open failed", str(error))
            return

        self.current_file = path
        self.file_label.set(str(path.relative_to(self.project_root)))

        self.editor.delete("1.0", "end")
        self.editor.insert("1.0", content)

    def new_file(self):
        name = simpledialog.askstring(
            "New source file",
            "Enter a filename (example: apps.py):",
            parent=self.window,
        )

        if not name:
            return

        if Path(name).name != name or name.startswith("."):
            messagebox.showerror(
                "Invalid filename",
                "Enter a filename without directory paths.",
            )
            return

        if not name.endswith((".py", ".md", ".json", ".txt")):
            messagebox.showerror(
                "Unsupported file",
                "Supported extensions: .py, .md, .json, .txt",
            )
            return

        target = self._safe_path(self.os_root / name)

        if target.exists():
            messagebox.showerror(
                "File exists",
                "That file already exists.",
            )
            return

        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("", encoding="utf-8")

        self.current_file = target
        self.file_label.set(str(target.relative_to(self.project_root)))
        self.editor.delete("1.0", "end")
        self.refresh_files()
        self._log(f"Created: {target.name}")

    def save_file(self):
        if self.current_file is None:
            messagebox.showinfo(
                "No file selected",
                "Create or open a source file first.",
            )
            return

        try:
            target = self._safe_path(self.current_file)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(
                self.editor.get("1.0", "end-1c"),
                encoding="utf-8",
            )
        except (OSError, UnicodeError, ValueError) as error:
            messagebox.showerror("Save failed", str(error))
            return

        self._log(f"Saved: {target.name}")
        self.refresh_files()

    def _run_command(self, title, command):
        if self.worker_running:
            self._log("A build or test operation is already running.")
            return

        self.worker_running = True
        self._log("")
        self._log(f"===== {title} =====")

        def worker():
            try:
                result = subprocess.run(
                    command,
                    cwd=self.project_root,
                    capture_output=True,
                    text=True,
                    timeout=180,
                    check=False,
                )

                output = result.stdout + result.stderr
                if output:
                    self.output_queue.put(output.rstrip())

                self.output_queue.put(
                    f"{title} {'PASSED' if result.returncode == 0 else 'FAILED'} "
                    f"(exit code {result.returncode})"
                )

            except subprocess.TimeoutExpired:
                self.output_queue.put(f"{title} timed out.")
            except OSError as error:
                self.output_queue.put(f"{title} could not start: {error}")
            finally:
                self.output_queue.put("__VDL_TASK_FINISHED__")

        threading.Thread(target=worker, daemon=True).start()

    def run_build(self):
        self.save_file_if_needed()

        self._run_command(
            "VIRTUAL OS BUILD CHECK",
            [
                sys.executable,
                "-m",
                "compileall",
                "-q",
                "workspace/os",
            ],
        )

    def run_tests(self):
        self.save_file_if_needed()

        self._run_command(
            "VDL AUTOMATED TESTS",
            [
                sys.executable,
                "-m",
                "unittest",
                "discover",
                "-v",
            ],
        )

    def save_file_if_needed(self):
        if self.current_file is not None:
            self.save_file()

    def _poll_output(self):
        try:
            while True:
                message = self.output_queue.get_nowait()

                if message == "__VDL_TASK_FINISHED__":
                    self.worker_running = False
                else:
                    self._log(message)

        except queue.Empty:
            pass

        if self.window.winfo_exists():
            self.window.after(150, self._poll_output)

    def _update_preview(self):
        if not self.window.winfo_exists():
            return

        self.preview_canvas.delete("all")

        state = self.device.state.value.upper()
        color = {
            "RUNNING": "#398d70",
            "PAUSED": "#d49a36",
            "STOPPED": "#c45b61",
        }.get(state, "#65738a")

        self.preview_canvas.create_rectangle(
            48, 12, 142, 285,
            fill="#202631",
            outline="#111722",
            width=2,
        )

        self.preview_canvas.create_rectangle(
            56, 32, 134, 265,
            fill="#f4f7fc",
            outline="",
        )

        self.preview_canvas.create_text(
            95, 140,
            text=state,
            fill=color,
            font=("Arial", 12, "bold"),
        )

        self.preview_canvas.create_text(
            95, 158,
            text="VDL DEVICE",
            fill="#65738a",
            font=("Arial", 7),
        )

        self.preview_status.set(f"DEVICE {state}")

        profile = self.device.profile
        self.preview_specs.set(
            f"{profile.name}\n"
            f"{profile.screen_width} × {profile.screen_height}\n"
            f"Budget: {profile.ram_mb} MB RAM\n"
            f"CPU: {profile.cpu_cores} cores"
        )

        self.window.after(1000, self._update_preview)
