"""VDL Studio: source editor, build console and device preview."""

import queue
import subprocess
import sys
import threading
import tkinter as tk

from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk

from vdl.studio.project_manager import ProjectManager, ProjectManagerError
from vdl.studio.recent_projects import RecentProjectsError, RecentProjectsStore


class StudioWindow:
    def __init__(self, root, lifecycle_manager, device):
        self.root = root
        self.manager = lifecycle_manager
        self.device = device

        self.vdl_root = Path(__file__).resolve().parents[2]
        self.os_root = self.vdl_root / "workspace" / "os"

        self.project_manager = ProjectManager()
        self.recent_projects = None
        self.recent_projects_error = None
        self.recent_project_entries = []
        try:
            self.recent_projects = RecentProjectsStore()
        except RecentProjectsError as error:
            # A damaged registry must not prevent Studio from opening.
            self.recent_projects_error = str(error)
        self.current_project = self.project_manager.open_project(self.os_root)
        self.project_root = self.current_project.root

        self.current_file = None
        self.output_queue = queue.Queue()
        self.worker_running = False

        self.window = tk.Toplevel(root)
        self.window.title("VDL Studio")
        self.window.geometry("1150x760")
        self.window.minsize(850, 550)
        self.window.configure(bg="#e9edf5")

        self.file_label = tk.StringVar(value="No file selected")
        self.active_project_label = tk.StringVar(
            value=f"PROJECT: {self.current_project.name}"
        )
        self.preview_status = tk.StringVar()
        self.preview_specs = tk.StringVar()

        self._build_interface()
        self._remember_project(self.current_project)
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

        self._toolbar_button(toolbar, "NEW PROJECT", self.new_project)
        self._toolbar_button(toolbar, "OPEN PROJECT", self.open_project)
        self._toolbar_button(toolbar, "NEW FILE", self.new_file)
        self._toolbar_button(toolbar, "SAVE", self.save_file)
        self._toolbar_button(toolbar, "BUILD", self.run_build)
        self._toolbar_button(toolbar, "RUN TESTS", self.run_tests)
        self._toolbar_button(toolbar, "REFRESH", self.refresh_files)

        tk.Label(
            self.window,
            textvariable=self.active_project_label,
            anchor="w",
            bg="#e9edf5",
            fg="#3978d4",
            font=("Arial", 9, "bold"),
        ).pack(fill="x", padx=16, pady=(0, 4))

        tk.Label(
            self.window,
            textvariable=self.file_label,
            anchor="w",
            bg="#e9edf5",
            fg="#65738a",
            font=("Arial", 9),
        ).pack(fill="x", padx=16, pady=(0, 6))

        # Main workspace: horizontal columns inside a vertical splitter.
        workspace = tk.PanedWindow(
            self.window,
            orient=tk.VERTICAL,
            sashwidth=7,
            sashrelief="raised",
            bg="#c4cedd",
            bd=0,
        )
        workspace.pack(fill="both", expand=True, padx=12, pady=(0, 8))

        main = tk.PanedWindow(
            workspace,
            orient=tk.HORIZONTAL,
            sashwidth=7,
            sashrelief="raised",
            bg="#d5dce8",
            bd=0,
        )
        workspace.add(main, minsize=250, stretch="always")

        explorer = tk.Frame(main, bg="#f8f9fc", width=190)
        editor_panel = tk.Frame(main, bg="#ffffff")
        preview = tk.Frame(main, bg="#f8f9fc", width=230)

        main.add(explorer, minsize=140, width=190)
        main.add(editor_panel, minsize=300)
        main.add(preview, minsize=180, width=230)

        # Make the complete left sidebar vertically scrollable.
        explorer_canvas = tk.Canvas(
            explorer,
            bg="#f8f9fc",
            highlightthickness=0,
            borderwidth=0,
        )
        explorer_scrollbar = ttk.Scrollbar(
            explorer,
            orient="vertical",
            command=explorer_canvas.yview,
        )
        explorer_canvas.configure(
            yscrollcommand=explorer_scrollbar.set
        )

        explorer_scrollbar.pack(side="right", fill="y")
        explorer_canvas.pack(side="left", fill="both", expand=True)

        explorer_content = tk.Frame(
            explorer_canvas,
            bg="#f8f9fc",
        )
        explorer_window = explorer_canvas.create_window(
            (0, 0),
            window=explorer_content,
            anchor="nw",
        )

        explorer_content.bind(
            "<Configure>",
            lambda event: explorer_canvas.configure(
                scrollregion=explorer_canvas.bbox("all")
            ),
        )
        explorer_canvas.bind(
            "<Configure>",
            lambda event: explorer_canvas.itemconfigure(
                explorer_window,
                width=event.width,
            ),
        )

        def scroll_explorer(event):
            if getattr(event, "num", None) == 4:
                explorer_canvas.yview_scroll(-1, "units")
            elif getattr(event, "num", None) == 5:
                explorer_canvas.yview_scroll(1, "units")
            elif getattr(event, "delta", 0):
                explorer_canvas.yview_scroll(
                    int(-event.delta / 120),
                    "units",
                )
            return "break"

        def enable_explorer_scroll(event=None):
            explorer_canvas.bind_all(
                "<MouseWheel>",
                scroll_explorer,
            )
            explorer_canvas.bind_all(
                "<Button-4>",
                scroll_explorer,
            )
            explorer_canvas.bind_all(
                "<Button-5>",
                scroll_explorer,
            )

        def disable_explorer_scroll(event=None):
            explorer_canvas.unbind_all("<MouseWheel>")
            explorer_canvas.unbind_all("<Button-4>")
            explorer_canvas.unbind_all("<Button-5>")

        explorer_canvas.bind("<Enter>", enable_explorer_scroll)
        explorer_canvas.bind("<Leave>", disable_explorer_scroll)
        explorer_content.bind("<Enter>", enable_explorer_scroll)
        explorer_content.bind("<Leave>", disable_explorer_scroll)

        tk.Label(
            explorer_content,
            text="RECENT PROJECTS",
            font=("Arial", 9, "bold"),
            bg="#f8f9fc",
            fg="#65738a",
        ).pack(anchor="w", padx=10, pady=(8, 4))

        self.recent_project_list = tk.Listbox(
            explorer_content,
            height=5,
            font=("Arial", 9),
            bg="#f8f9fc",
            fg="#263653",
            selectbackground="#dce6f7",
            selectforeground="#263653",
            relief="flat",
            activestyle="none",
        )
        self.recent_project_list.pack(
            fill="x",
            padx=6,
            pady=(0, 8),
        )
        self.recent_project_list.bind(
            "<Double-Button-1>", self.open_selected_recent_project
        )

        tk.Label(
            explorer_content,
            text="SOURCE EXPLORER",
            font=("Arial", 9, "bold"),
            bg="#f8f9fc",
            fg="#65738a",
        ).pack(anchor="w", padx=10, pady=10)

        self.file_list = tk.Listbox(
            explorer_content,
            height=12,
            font=("Arial", 10),
            bg="#f8f9fc",
            fg="#263653",
            selectbackground="#dce6f7",
            selectforeground="#263653",
            relief="flat",
            activestyle="none",
        )
        self.file_list.pack(
            fill="x",
            padx=6,
            pady=4,
        )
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

        # Make the complete right preview panel vertically scrollable.
        preview_canvas = tk.Canvas(
            preview,
            bg="#f8f9fc",
            highlightthickness=0,
            borderwidth=0,
        )
        preview_scrollbar = ttk.Scrollbar(
            preview,
            orient="vertical",
            command=preview_canvas.yview,
        )
        preview_canvas.configure(
            yscrollcommand=preview_scrollbar.set
        )

        preview_scrollbar.pack(side="right", fill="y")
        preview_canvas.pack(side="left", fill="both", expand=True)

        preview_content = tk.Frame(
            preview_canvas,
            bg="#f8f9fc",
        )
        preview_window = preview_canvas.create_window(
            (0, 0),
            window=preview_content,
            anchor="nw",
        )

        preview_content.bind(
            "<Configure>",
            lambda event: preview_canvas.configure(
                scrollregion=preview_canvas.bbox("all")
            ),
        )
        preview_canvas.bind(
            "<Configure>",
            lambda event: preview_canvas.itemconfigure(
                preview_window,
                width=event.width,
            ),
        )

        tk.Label(
            preview_content,
            text="DEVICE PREVIEW",
            font=("Arial", 9, "bold"),
            bg="#f8f9fc",
            fg="#65738a",
        ).pack(anchor="w", padx=12, pady=12)

        self.preview_canvas = tk.Canvas(
            preview_content,
            width=190,
            height=300,
            bg="#dfe5ef",
            highlightthickness=0,
        )
        self.preview_canvas.pack(padx=10, pady=8)

        tk.Label(
            preview_content,
            textvariable=self.preview_status,
            font=("Arial", 11, "bold"),
            bg="#f8f9fc",
            fg="#398d70",
        ).pack(anchor="w", padx=12, pady=(10, 4))

        tk.Label(
            preview_content,
            textvariable=self.preview_specs,
            justify="left",
            font=("Arial", 9),
            bg="#f8f9fc",
            fg="#65738a",
        ).pack(anchor="w", padx=12)

        tk.Label(
            preview_content,
            text="Preview reflects the current simulator state. "
                 "OS deployment is not connected yet.",
            wraplength=195,
            justify="left",
            font=("Arial", 8),
            bg="#f8f9fc",
            fg="#8490a4",
        ).pack(anchor="w", padx=12, pady=12)

        # Tabbed development workspace inspired by Android Studio.
        console_frame = tk.Frame(workspace, bg="#202631")
        workspace.add(
            console_frame,
            minsize=100,
            height=190,
            stretch="never",
        )

        self.tool_notebook = ttk.Notebook(console_frame)
        self.tool_notebook.pack(fill="both", expand=True)

        self.console_tab, self.console = self._create_output_tab(
            self.tool_notebook,
            "Console",
        )
        self.build_tab, self.build_output = self._create_output_tab(
            self.tool_notebook,
            "Build Output",
        )
        self.tests_tab, self.test_results = self._create_output_tab(
            self.tool_notebook,
            "Test Results",
        )

        terminal_tab = tk.Frame(
            self.tool_notebook,
            bg="#202631",
        )
        self.tool_notebook.add(terminal_tab, text="Terminal")

        tk.Label(
            terminal_tab,
            text="VDL CONTROLLED TERMINAL",
            font=("Arial", 10, "bold"),
            bg="#202631",
            fg="#dce6f7",
        ).pack(anchor="w", padx=14, pady=(16, 6))

        tk.Label(
            terminal_tab,
            text=(
                "The integrated terminal is planned. Commands will run "
                "inside a controlled project environment, not through "
                "unrestricted access to your host computer."
            ),
            wraplength=650,
            justify="left",
            font=("Arial", 9),
            bg="#202631",
            fg="#aebbd0",
        ).pack(anchor="w", padx=14, pady=4)

        diagnostics_tab = tk.Frame(
            self.tool_notebook,
            bg="#202631",
        )
        self.tool_notebook.add(diagnostics_tab, text="Diagnostics")

        self.diagnostics_output = tk.Text(
            diagnostics_tab,
            wrap="word",
            state="disabled",
            font=("DejaVu Sans Mono", 9),
            bg="#202631",
            fg="#dce6f7",
            relief="flat",
            padx=10,
            pady=8,
        )
        self.diagnostics_output.pack(
            fill="both",
            expand=True,
        )
        self._append_output(
            self.diagnostics_output,
            "Project diagnostics will appear here as VDL tools are integrated.",
        )

        self.active_output_widget = self.build_output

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

    def _create_output_tab(self, notebook, title):
        frame = tk.Frame(notebook, bg="#202631")
        notebook.add(frame, text=title)

        output = tk.Text(
            frame,
            height=5,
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

        scrollbar = ttk.Scrollbar(
            frame,
            orient="vertical",
            command=output.yview,
        )
        scrollbar.pack(side="right", fill="y")
        output.configure(yscrollcommand=scrollbar.set)
        output.pack(side="left", fill="both", expand=True)

        return frame, output

    def _append_output(self, widget, message):
        widget.configure(state="normal")
        widget.insert("end", message + "\\n")
        widget.see("end")
        widget.configure(state="disabled")

    def _log(self, message):
        self.console.configure(state="normal")
        self.console.insert("end", message + "\n")
        self.console.see("end")
        self.console.configure(state="disabled")

    def _remember_project(self, project):
        if self.recent_projects is None:
            if self.recent_projects_error:
                self._log(
                    "Recent projects unavailable: "
                    + self.recent_projects_error
                )
                self.recent_projects_error = None
            return

        try:
            self.recent_projects.add(project)
            self.refresh_recent_projects()
        except (RecentProjectsError, OSError, ValueError) as error:
            self._log(f"Could not update recent projects: {error}")

    def refresh_recent_projects(self):
        self.recent_project_list.delete(0, "end")
        self.recent_project_entries = []

        if self.recent_projects is None:
            return

        try:
            entries = self.recent_projects.list_projects()
        except (RecentProjectsError, OSError, ValueError) as error:
            self._log(f"Could not load recent projects: {error}")
            return

        self.recent_project_entries = entries
        for entry in entries:
            label = entry.name
            if not entry.exists:
                label = f"[MISSING] {label}"
            self.recent_project_list.insert("end", label)

    def open_selected_recent_project(self, event=None):
        selection = self.recent_project_list.curselection()
        if not selection:
            return

        index = selection[0]
        if index >= len(self.recent_project_entries):
            return

        entry = self.recent_project_entries[index]
        if not entry.exists:
            messagebox.showwarning(
                "Project folder missing",
                f"The project folder could not be found:\n\n{entry.root}",
                parent=self.window,
            )
            self._log(f"Recent project is missing: {entry.root}")
            return

        try:
            project = self.project_manager.open_project(entry.root)
        except (ProjectManagerError, OSError, ValueError) as error:
            self._log(f"Could not reopen recent project: {error}")
            messagebox.showerror(
                "Open recent project failed",
                f"Project: {entry.name}\n\nError:\n{error}",
                parent=self.window,
            )
            return

        self._set_project(project)

    def _set_project(self, project):
        self.current_project = project
        self.project_root = project.root
        self.current_file = None

        self.active_project_label.set(f"PROJECT: {project.name}")
        self.file_label.set("No file selected")
        self.editor.delete("1.0", "end")

        self._remember_project(project)
        self.refresh_files()
        self._log(f"Opened project: {project.name}")
        self._log(f"Project location: {project.root}")

    def _choose_project_template(self):
        """Show a language selector and return the selected project settings."""
        dialog = tk.Toplevel(self.window)
        dialog.title("Choose Project Language")
        dialog.transient(self.window)
        dialog.resizable(False, False)
        dialog.configure(bg="#e9edf5")

        result = {"settings": None}

        tk.Label(
            dialog,
            text="CHOOSE PROJECT TYPE",
            font=("Arial", 13, "bold"),
            bg="#e9edf5",
            fg="#263653",
        ).pack(padx=24, pady=(20, 8))

        tk.Label(
            dialog,
            text="Select the language or framework for your new project:",
            font=("Arial", 9),
            bg="#e9edf5",
            fg="#52617a",
        ).pack(padx=24, pady=(0, 12))

        language = tk.StringVar(value="Python")

        selector = ttk.Combobox(
            dialog,
            textvariable=language,
            values=("Python", "C++", "Dart", "Flutter"),
            state="readonly",
            width=28,
        )
        selector.pack(padx=24, pady=(0, 18))
        selector.focus_set()

        def confirm():
            choices = {
                "Python": {
                    "project_type": "application",
                    "language": "python",
                    "framework": None,
                },
                "C++": {
                    "project_type": "application",
                    "language": "cpp",
                    "framework": None,
                },
                "Dart": {
                    "project_type": "application",
                    "language": "dart",
                    "framework": None,
                },
                "Flutter": {
                    "project_type": "mobile",
                    "language": "dart",
                    "framework": "flutter",
                },
            }
            result["settings"] = choices[language.get()]
            dialog.destroy()

        def cancel():
            dialog.destroy()

        buttons = tk.Frame(dialog, bg="#e9edf5")
        buttons.pack(fill="x", padx=24, pady=(0, 18))

        ttk.Button(
            buttons, text="CANCEL", command=cancel
        ).pack(side="right", padx=(8, 0))

        ttk.Button(
            buttons, text="CONTINUE", command=confirm
        ).pack(side="right")

        dialog.protocol("WM_DELETE_WINDOW", cancel)
        dialog.bind("<Return>", lambda event: confirm())
        dialog.bind("<Escape>", lambda event: cancel())

        dialog.update_idletasks()
        x = self.window.winfo_rootx() + (
            self.window.winfo_width() - dialog.winfo_width()
        ) // 2
        y = self.window.winfo_rooty() + (
            self.window.winfo_height() - dialog.winfo_height()
        ) // 2
        dialog.geometry(f"+{max(0, x)}+{max(0, y)}")

        dialog.grab_set()
        self.window.wait_window(dialog)

        return result["settings"]

    def new_project(self):
        name = simpledialog.askstring(
            "New VDL Project",
            "Enter a project name:",
            parent=self.window,
        )

        if not name:
            return

        name = name.strip()

        if not name or Path(name).name != name or name in {".", ".."}:
            messagebox.showerror(
                "Invalid project name",
                "Enter a project name without directory paths.",
                parent=self.window,
            )
            return

        template_settings = self._choose_project_template()

        if template_settings is None:
            return

        parent = filedialog.askdirectory(
            title="Choose where to create the project",
            mustexist=True,
            parent=self.window,
        )

        if not parent:
            return

        destination = Path(parent) / name

        try:
            project = self.project_manager.create_project(
                destination,
                name,
                **template_settings,
            )
        except (ProjectManagerError, OSError, ValueError) as error:
            messagebox.showerror("Project creation failed", str(error))
            return

        self._set_project(project)

    def open_project(self):
        directory = filedialog.askdirectory(
            title="Select a VDL project folder (select the project itself)",
            initialdir=str(self.project_root.parent),
            mustexist=True,
            parent=self.window,
        )

        if not directory:
            return

        selected_path = Path(directory).expanduser().resolve()
        manifest_path = selected_path / "vdl-project.json"

        self._log(f"OPEN PROJECT selected: {selected_path}")
        self._log(f"Manifest expected at: {manifest_path}")
        self._log(f"Manifest exists: {manifest_path.is_file()}")

        try:
            project = self.project_manager.open_project(selected_path)
        except (ProjectManagerError, OSError, ValueError) as error:
            self._log(f"OPEN PROJECT ERROR: {error}")
            messagebox.showerror(
                "Open project failed",
                f"Selected folder:\n{selected_path}\n\nError:\n{error}",
                parent=self.window,
            )
            return

        self._set_project(project)

    def _safe_path(self, path):
        resolved = Path(path).resolve()

        try:
            resolved.relative_to(self.project_root.resolve())
        except ValueError:
            raise ValueError("Files must remain inside the active project.")

        return resolved

    def refresh_files(self):
        self.file_list.delete(0, "end")

        files = sorted(
            path for path in self.project_root.rglob("*")
            if path.is_file()
            and path.suffix in {".py", ".md", ".json", ".txt"}
            and "__pycache__" not in path.parts
            and not any(part.startswith(".") for part in path.parts)
        )

        self.files = files

        for path in files:
            self.file_list.insert(
                "end",
                str(path.relative_to(self.project_root)),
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

        target = self._safe_path(self.project_root / name)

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

    def _run_command(self, title, command, cwd=None):
        if self.worker_running:
            self._log("A build or test operation is already running.")
            return

        self.worker_running = True

        if "TEST" in title.upper():
            self.active_output_widget = self.test_results
            self.tool_notebook.select(self.tests_tab)
        else:
            self.active_output_widget = self.build_output
            self.tool_notebook.select(self.build_tab)

        self._append_output(self.active_output_widget, "")
        self._append_output(
            self.active_output_widget,
            f"===== {title} =====",
        )
        self._log(f"Started: {title}")

        def worker():
            try:
                result = subprocess.run(
                    command,
                    cwd=cwd or self.project_root,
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
            f"PROJECT BUILD CHECK: {self.current_project.name}",
            [
                sys.executable,
                "-m",
                "compileall",
                "-q",
                str(self.project_root),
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
            cwd=self.vdl_root,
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
                    self._append_output(
                        self.active_output_widget,
                        message,
                    )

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
