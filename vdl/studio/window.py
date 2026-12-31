"""VDL Studio: source editor, build console and device preview."""

import queue
import re
import subprocess
import sys
import threading
import tkinter as tk

from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk

from vdl.studio.project_manager import ProjectManager, ProjectManagerError
from vdl.studio.recent_projects import RecentProjectsError, RecentProjectsStore
from vdl.studio.artifacts import ArtifactManager, ArtifactManagerError
from vdl.studio.package_builder import PackageBuilder
from vdl.studio.terminal_window import TerminalWindow
from vdl.paths import APP_ROOT, WORKSPACE_ROOT
from vdl.runtime.task_runner import module_command


class StudioWindow:
    def __init__(
        self, root, lifecycle_manager, device,
        device_window=None, initial_project=None
    ):
        self.root = root
        self.manager = lifecycle_manager
        self.device = device
        self.device_window = device_window

        self.app_root = APP_ROOT
        self.vdl_root = WORKSPACE_ROOT
        self.os_root = WORKSPACE_ROOT / "os"

        self.project_manager = ProjectManager()
        self.recent_projects = None
        self.recent_projects_error = None
        self.recent_project_entries = []
        try:
            self.recent_projects = RecentProjectsStore()
        except RecentProjectsError as error:
            # A damaged registry must not prevent Studio from opening.
            self.recent_projects_error = str(error)
        self.current_project = self.project_manager.open_project(
            initial_project if initial_project is not None
            else self.os_root
        )
        self.project_root = self.current_project.root

        self.current_file = None
        self.output_queue = queue.Queue()
        self.worker_running = False
        self.terminal_window = None
        self.diagnostic_entries = set()
        self.activity_status = tk.StringVar(value="Idle")

        self.window = tk.Toplevel(root)
        self.window.title("VDL Studio")
        self.window.geometry("1150x760")
        self.window.minsize(850, 550)
        self.window.configure(bg="#171c25")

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

        menubar = tk.Menu(self.window)
        transfer_menu = tk.Menu(menubar, tearoff=False)

        transfer_menu.add_command(
            label="Export Portable Project",
            command=self.export_portable_project
        )

        transfer_menu.add_command(
            label="Import Portable Project",
            command=self.import_portable_project
        )

        transfer_menu.add_command(
            label="Check Compatibility",
            command=self.check_project_compatibility
        )

        transfer_menu.add_command(
            label="Manage Dependencies",
            command=self.manage_dependencies
        )

        transfer_menu.add_command(
            label="Restore Dependencies",
            command=self.restore_project_dependencies
        )

        menubar.add_cascade(
            label="Project Transfer",
            menu=transfer_menu
        )

        updates_menu = tk.Menu(menubar, tearoff=False)

        updates_menu.add_command(
            label="Build OS Update",
            command=self.build_os_update
        )

        updates_menu.add_command(
            label="Push OS Update",
            command=self.push_os_update
        )

        menubar.add_cascade(
            label="OS Updates",
            menu=updates_menu
        )

        self.window.configure(menu=menubar)

        controls = tk.Frame(
            self.window,
            bg="#202938",
            highlightthickness=1,
            highlightbackground="#303c50"
        )

        controls.pack(fill="x", padx=12, pady=(8, 0))

        groups = (
            ("Project Transfer", (
                ("Export Project", self.export_portable_project),
                ("Import Project", self.import_portable_project),
                ("Compatibility", self.check_project_compatibility),
                ("Manage Deps", self.manage_dependencies),
                ("Restore Deps", self.restore_project_dependencies),
            )),
            ("OS Updates", (
                ("Build OS Update", self.build_os_update),
                ("Push OS Update", self.push_os_update),
            )),
        )

        for label, entries in groups:
            row = tk.Frame(controls, bg="#202938")
            row.pack(fill="x", padx=6, pady=4)

            tk.Label(
                row,
                text=label,
                width=16,
                anchor="w",
                bg="#202938",
                fg="#8ebcff",
                font=("Arial", 10, "bold")
            ).pack(side="left", padx=(4, 8))

            for title, command in entries:
                ttk.Button(
                    row,
                    text=title,
                    command=command
                ).pack(side="left", padx=3)

        toolbar = tk.Frame(self.window, bg="#202938", highlightthickness=1,
                           highlightbackground="#303c50")
        toolbar.pack(fill="x", padx=12, pady=10)

        tk.Label(
            toolbar,
            text="VDL STUDIO",
            font=("Arial", 16, "bold"),
            bg="#202938",
            fg="#8ebcff",
        ).pack(side="left", padx=(4, 18))

        self._toolbar_button(toolbar, "NEW PROJECT", self.new_project)
        self._toolbar_button(toolbar, "OPEN PROJECT", self.open_project)
        self._toolbar_button(toolbar, "NEW FILE", self.new_file)
        self._toolbar_button(toolbar, "SAVE", self.save_file)
        self._toolbar_button(toolbar, "BUILD", self.run_build)
        self._toolbar_button(toolbar, "BUILD PACKAGE", self.build_package)
        self._toolbar_button(toolbar, "RUN TESTS", self.run_tests)
        self._toolbar_button(toolbar, "REFRESH", self.refresh_files)
        self._toolbar_button(toolbar, "OPEN TERMINAL WINDOW", self.open_terminal_window)

        tk.Label(
            self.window,
            textvariable=self.active_project_label,
            anchor="w",
            bg="#171c25",
            fg="#8ebcff",
            font=("Arial", 9, "bold"),
        ).pack(fill="x", padx=16, pady=(0, 4))

        tk.Label(
            self.window,
            textvariable=self.file_label,
            anchor="w",
            bg="#171c25",
            fg="#91a0b5",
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

        explorer = tk.Frame(main, bg="#202938", width=190)
        editor_panel = tk.Frame(main, bg="#1b2330")
        preview = tk.Frame(main, bg="#202938", width=230)

        main.add(explorer, minsize=140, width=190)
        main.add(editor_panel, minsize=300)
        main.add(preview, minsize=180, width=230)

        # Make the complete left sidebar vertically scrollable.
        explorer_canvas = tk.Canvas(
            explorer,
            bg="#202938",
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
            bg="#202938",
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
            bg="#202938",
            fg="#91a0b5",
        ).pack(anchor="w", padx=10, pady=(8, 4))

        self.recent_project_list = tk.Listbox(
            explorer_content,
            height=5,
            font=("Arial", 9),
            bg="#202938",
            fg="#dce6f5",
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
            bg="#202938",
            fg="#91a0b5",
        ).pack(anchor="w", padx=10, pady=10)

        self.file_list = tk.Listbox(
            explorer_content,
            height=12,
            font=("Arial", 10),
            bg="#202938",
            fg="#dce6f5",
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
            explorer_content,
            text="BUILD ARTIFACTS",
            font=("Arial", 9, "bold"),
            bg="#202938",
            fg="#91a0b5",
        ).pack(anchor="w", padx=10, pady=(14, 5))

        self.artifact_list = tk.Listbox(
            explorer_content,
            height=5,
            font=("Arial", 9),
            bg="#202938",
            fg="#dce6f5",
            selectbackground="#dce6f7",
            selectforeground="#263653",
            relief="flat",
            activestyle="none",
        )
        self.artifact_list.pack(
            fill="x",
            padx=6,
            pady=4,
        )
        self.artifact_list.bind(
            "<<ListboxSelect>>",
            self.show_selected_artifact,
        )

        self.artifact_details = tk.StringVar(
            value="No build artifacts yet."
        )
        tk.Label(
            explorer_content,
            textvariable=self.artifact_details,
            justify="left",
            wraplength=205,
            font=("Arial", 8),
            bg="#202938",
            fg="#91a0b5",
        ).pack(anchor="w", padx=10, pady=(4, 6))

        tk.Button(
            explorer_content,
            text="REFRESH ARTIFACTS",
            command=self.refresh_artifacts,
            font=("Arial", 8, "bold"),
            bg="#e2e9f4",
            fg="#dce6f5",
            relief="flat",
            cursor="hand2",
        ).pack(anchor="w", padx=7, pady=(0, 5))

        tk.Button(
            explorer_content,
            text="LOAD INTO SIMULATOR",
            command=self.load_selected_artifact,
            font=("Arial", 8, "bold"),
            bg="#dce8fa",
            fg="#244d82",
            relief="flat",
            cursor="hand2",
        ).pack(anchor="w", padx=7, pady=(0, 10))

        tk.Label(
            editor_panel,
            text="CODE EDITOR",
            font=("Arial", 9, "bold"),
            bg="#1b2330",
            fg="#91a0b5",
        ).pack(anchor="w", padx=10, pady=10)

        self.editor = tk.Text(
            editor_panel,
            wrap="none",
            undo=True,
            font=("DejaVu Sans Mono", 10),
            bg="#1b2330",
            fg="#dce6f5",
            insertbackground="#263653",
            padx=10,
            pady=10,
            relief="flat",
        )
        self.editor.pack(fill="both", expand=True, padx=5, pady=5)
        self._bind_text_context_menu(self.editor, editable=True)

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
            bg="#202938",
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
            bg="#202938",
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
            bg="#202938",
            fg="#91a0b5",
        ).pack(anchor="w", padx=12, pady=12)

        self.preview_canvas = tk.Canvas(
            preview_content,
            width=190,
            height=300,
            bg="#111923",
            highlightthickness=0,
        )
        self.preview_canvas.pack(padx=10, pady=8)

        tk.Label(
            preview_content,
            textvariable=self.preview_status,
            font=("Arial", 11, "bold"),
            bg="#202938",
            fg="#398d70",
        ).pack(anchor="w", padx=12, pady=(10, 4))

        tk.Label(
            preview_content,
            textvariable=self.preview_specs,
            justify="left",
            font=("Arial", 9),
            bg="#202938",
            fg="#91a0b5",
        ).pack(anchor="w", padx=12)

        tk.Label(
            preview_content,
            text="Preview reflects the current simulator state. "
                 "OS deployment is not connected yet.",
            wraplength=195,
            justify="left",
            font=("Arial", 8),
            bg="#202938",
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

        activity_bar = tk.Frame(console_frame, bg="#202631")
        activity_bar.pack(fill="x", padx=10, pady=(7, 3))

        tk.Label(
            activity_bar,
            textvariable=self.activity_status,
            font=("Arial", 9, "bold"),
            bg="#202631",
            fg="#dce6f7",
        ).pack(side="left")

        self.activity_progress = ttk.Progressbar(
            activity_bar,
            mode="indeterminate",
            length=130,
        )
        self.activity_progress.pack(side="right", padx=5)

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

        self.diagnostics_tab, self.diagnostics_output = self._create_output_tab(
            self.tool_notebook,
            "Diagnostics",
        )

        terminal_tab = tk.Frame(self.tool_notebook, bg="#202631")
        self.terminal_tab = terminal_tab
        self.tool_notebook.add(terminal_tab, text="Terminal")
        tk.Label(
            terminal_tab, text="VDL CONTROLLED TERMINAL",
            bg="#202631", fg="#e6edf5", font=("Arial", 10, "bold")
        ).pack(anchor="w", padx=12, pady=(10, 2))
        tk.Label(
            terminal_tab,
            text="Project-scoped commands only. No unrestricted host shell.",
            bg="#202631", fg="#9aa8b8", font=("Arial", 9)
        ).pack(anchor="w", padx=12, pady=(0, 8))

        terminal_output_frame = tk.Frame(terminal_tab, bg="#202631")
        terminal_output_frame.pack(fill="both", expand=True, padx=10, pady=(0, 8))
        terminal_scroll = tk.Scrollbar(terminal_output_frame)
        terminal_scroll.pack(side="right", fill="y")
        self.terminal_output = tk.Text(
            terminal_output_frame, bg="#111820", fg="#d8e2ed",
            insertbackground="#ffffff", relief="flat", wrap="word",
            font=("Courier New", 9), yscrollcommand=terminal_scroll.set,
            state="disabled"
        )
        self.terminal_output.pack(side="left", fill="both", expand=True)
        terminal_scroll.config(command=self.terminal_output.yview)
        self._bind_text_context_menu(self.terminal_output, editable=False)

        terminal_prompt = tk.Frame(terminal_tab, bg="#202631")
        terminal_prompt.pack(fill="x", padx=10, pady=(0, 10))
        tk.Label(
            terminal_prompt, text="VDL >", bg="#202631", fg="#7fc8ff",
            font=("Courier New", 10, "bold")
        ).pack(side="left", padx=(0, 8))
        self.terminal_input = tk.Entry(
            terminal_prompt, bg="#111820", fg="#e6edf5",
            insertbackground="#ffffff", relief="flat",
            font=("Courier New", 10)
        )
        self.terminal_input.pack(side="left", fill="x", expand=True, ipady=7)
        self.terminal_input.configure(
            state="normal",
            takefocus=True,
            insertwidth=2,
        )
        self._bind_entry_context_menu(self.terminal_input)
        self.terminal_input.bind(
            "<Button-1>",
            lambda event: self._activate_terminal_input(),
            add="+",
        )
        self.terminal_input.bind("<Return>", self._execute_terminal_command)
        self.terminal_input.bind("<Up>", self._terminal_history_up)
        self.terminal_input.bind("<Down>", self._terminal_history_down)
        self.terminal_input.bind("<FocusIn>", self._debug_terminal_input_event, add="+")
        self.terminal_input.bind("<FocusOut>", self._debug_terminal_input_event, add="+")
        self.terminal_input.bind("<KeyPress>", self._debug_terminal_input_event, add="+")
        tk.Button(
            terminal_prompt, text="RUN",
            command=self._execute_terminal_command,
            bg="#315f86", fg="white", relief="flat", padx=14
        ).pack(side="left", padx=(8, 0))

        from vdl.studio.terminal import ControlledTerminal
        self.terminal_session = ControlledTerminal(
            self.project_root,
            build_callback=self._terminal_build,
            test_callback=self._terminal_test,
            open_callback=self._terminal_open,
            save_callback=self._terminal_save,
            refresh_callback=self._terminal_refresh,
            run_callback=self._terminal_run_tool,
        )
        self.terminal_session.set_repository_root(self.vdl_root)
        self._terminal_write(
            "VDL Studio controlled terminal ready. "
            "Type 'help' to see available commands.\n"
        )
        self.active_output_widget = self.build_output
        self.tool_notebook.bind(
            "<<NotebookTabChanged>>",
            self._focus_terminal_on_tab,
            add="+",
        )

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
        self._bind_text_context_menu(output, editable=False)

        return frame, output

    def _bind_text_context_menu(self, widget, editable=False):
        """Add standard keyboard shortcuts and a safe text context menu."""
        widget.bind(
            "<Control-a>",
            lambda event: self._select_all_text(event.widget),
        )
        widget.bind(
            "<Control-A>",
            lambda event: self._select_all_text(event.widget),
        )

        menu = tk.Menu(widget, tearoff=0)

        if editable:
            menu.add_command(
                label="Cut",
                command=lambda: widget.event_generate("<<Cut>>"),
            )

        menu.add_command(
            label="Copy",
            command=lambda: widget.event_generate("<<Copy>>"),
        )

        if editable:
            menu.add_command(
                label="Paste",
                command=lambda: widget.event_generate("<<Paste>>"),
            )

        menu.add_separator()
        menu.add_command(
            label="Select All",
            command=lambda: self._select_all_text(widget),
        )

        def show_menu(event):
            try:
                menu.tk_popup(event.x_root, event.y_root)
            finally:
                menu.grab_release()
            return "break"

        widget.bind("<Button-3>", show_menu)
        widget.bind("<Button-2>", show_menu)

    @staticmethod
    def _select_all_text(widget):
        """Select all text without changing a read-only widget's state."""
        widget.tag_add("sel", "1.0", "end-1c")
        widget.mark_set("insert", "1.0")
        widget.see("insert")
        return "break"

    def _append_output(self, widget, message):
        widget.configure(state="normal")
        widget.insert("end", message + "\\n")
        widget.see("end")
        widget.configure(state="disabled")

    def _collect_diagnostics(self, message):
        for line in message.splitlines():
            stripped = line.strip()
            if not stripped:
                continue

            is_diagnostic = bool(
                re.search(
                    r"\\b(error|warning|syntaxerror|traceback)\\b",
                    stripped,
                    re.IGNORECASE,
                )
            )

            is_source_location = bool(
                re.search(
                    r'File "([^"]+)", line \\d+',
                    stripped,
                )
                or re.search(
                    r":\\d+(?::\\d+)?:\\s*(error|warning):",
                    stripped,
                    re.IGNORECASE,
                )
            )

            if is_diagnostic or is_source_location:
                if stripped not in self.diagnostic_entries:
                    self.diagnostic_entries.add(stripped)
                    self._append_output(
                        self.diagnostics_output,
                        stripped,
                    )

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
        dialog.configure(bg="#171c25")

        result = {"settings": None}

        tk.Label(
            dialog,
            text="CHOOSE PROJECT TYPE",
            font=("Arial", 13, "bold"),
            bg="#171c25",
            fg="#dce6f5",
        ).pack(padx=24, pady=(20, 8))

        tk.Label(
            dialog,
            text="Select the language or framework for your new project:",
            font=("Arial", 9),
            bg="#171c25",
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

        buttons = tk.Frame(dialog, bg="#171c25")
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


    def export_portable_project(self):
        from vdl.runtime.transfer import export_project

        try:
            if self.worker_running:
                raise ValueError("Wait for the current build to finish.")

            if self.current_file is not None:
                path = self._safe_path(
                    self.project_root / self.current_file
                )

                if self.editor.get("1.0", "end-1c") != path.read_text(
                    encoding="utf-8"
                ):
                    raise ValueError("Save your editor changes first.")

            destination = filedialog.asksaveasfilename(
                title="Export Portable Project",
                defaultextension=".vdlproject",
                filetypes=[("VDL Project", "*.vdlproject")],
                parent=self.window
            )

            if not destination:
                return

            result = export_project(
                self.project_root, destination
            )

            self._log(f"Portable project exported: {result}")

            messagebox.showinfo(
                "Export complete", str(result),
                parent=self.window
            )

        except (OSError, ValueError, RuntimeError) as error:
            messagebox.showerror(
                "Export failed", str(error),
                parent=self.window
            )


    def import_portable_project(self):
        import tempfile
        from pathlib import PureWindowsPath
        from zipfile import BadZipFile
        from vdl.runtime.transfer import import_project

        try:
            if self.worker_running:
                raise ValueError("Wait for the current build to finish.")

            if self.current_file is not None:
                path = self._safe_path(
                    self.project_root / self.current_file
                )

                if self.editor.get("1.0", "end-1c") != path.read_text(
                    encoding="utf-8"
                ):
                    raise ValueError("Save your editor changes first.")

            source = filedialog.askopenfilename(
                title="Import Portable Project",
                filetypes=[("VDL Project", "*.vdlproject")],
                parent=self.window
            )

            if not source:
                return

            parent = filedialog.askdirectory(
                title="Choose project storage location",
                initialdir=str(self.vdl_root),
                mustexist=True,
                parent=self.window
            )

            if not parent:
                return

            name = simpledialog.askstring(
                "Import Project",
                "Project folder name:",
                initialvalue=Path(source).stem,
                parent=self.window
            )

            if not name:
                return

            if (
                not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", name)
                or PureWindowsPath(name).is_reserved()
            ):
                raise ValueError("Invalid project folder name.")

            destination = Path(parent) / name

            if destination.exists() or destination.is_symlink():
                raise FileExistsError("Project folder already exists.")

            with tempfile.TemporaryDirectory(dir=parent) as folder:
                staged = import_project(
                    source, Path(folder) / "project"
                )

                self.project_manager.open_project(staged)

                if destination.exists() or destination.is_symlink():
                    raise FileExistsError("Project folder already exists.")

                staged.rename(destination)

            project = self.project_manager.open_project(destination)
            self._set_project(project)

            messagebox.showinfo(
                "Import complete", str(destination),
                parent=self.window
            )

        except (OSError, ValueError, RuntimeError,
                ProjectManagerError, BadZipFile) as error:
            messagebox.showerror(
                "Import failed", str(error),
                parent=self.window
            )


    def check_project_compatibility(self):
        import json
        from vdl.runtime.environment import RuntimeEnvironment
        from vdl.runtime.compatibility import check_compatibility
        from vdl.runtime.dependencies import check_dependencies

        try:
            env = RuntimeEnvironment()

            lines = [
                f"Project: {self.current_project.name}",
                f"Host: {env.platform}",
                f"Architecture: {env.architecture}",
                "",
            ]

            declared = False

            for name in ("vdl-project.json", "manifest.json"):
                path = self._safe_path(self.project_root / name)

                if not path.is_file():
                    continue

                manifest = json.loads(path.read_text(encoding="utf-8"))

                if not isinstance(manifest, dict):
                    raise ValueError("Invalid manifest.")

                if "runtime_requirements" not in manifest:
                    continue

                declared = True
                requirements = manifest["runtime_requirements"]

                if not isinstance(requirements, dict):
                    raise ValueError("Invalid runtime requirements.")

                runtime = check_compatibility(requirements)
                dependencies = check_dependencies(
                    requirements.get("dependencies", {}),
                    env.registry.installed()
                )

                errors = runtime["errors"] + dependencies["errors"]

                lines.append(name)
                lines.extend(errors or ["Requirements satisfied."])

            if not declared:
                lines.append("Legacy project: No runtime requirements declared.")

            lines.append("")
            lines.append("Checks saved manifests and registered versions only.")

            messagebox.showinfo(
                "Project Compatibility",
                chr(10).join(lines),
                parent=self.window
            )

        except (OSError, ValueError, RuntimeError) as error:
            messagebox.showerror(
                "Compatibility check failed",
                str(error),
                parent=self.window
            )


    def manage_dependencies(self):
        import json
        from vdl.runtime.environment import RuntimeEnvironment

        try:
            env = RuntimeEnvironment()
            installed = env.registry.installed()

            lines = [
                f"Project: {self.current_project.name}",
                f"Platform: {env.platform}",
                f"Architecture: {env.architecture}",
                "",
                "REGISTERED DEPENDENCIES",
            ]

            for name, version in sorted(installed.items()):
                lines.append(f"{name}: {version}")

            if not installed:
                lines.append("No dependencies registered.")

            lines.extend(["", "PROJECT REQUIREMENTS"])

            found = False

            for filename in ("vdl-project.json", "manifest.json"):
                path = self._safe_path(self.project_root / filename)

                if not path.is_file():
                    continue

                manifest = json.loads(path.read_text(encoding="utf-8"))
                required = manifest.get(
                    "runtime_requirements", {}
                ).get("dependencies", {})

                for name, version in sorted(required.items()):
                    found = True

                    if name not in installed:
                        status = "Missing"
                    elif installed[name] != version:
                        status = "Version mismatch"
                    else:
                        status = "Registered"

                    lines.append(f"{name} {version}: {status}")

            if not found:
                lines.append("No dependencies declared.")

            bundle = self.project_root / ".vdl-dependencies"

            lines.extend([
                "",
                "OFFLINE PACKAGE BUNDLE",
                "Available (not verified)" if
                (bundle / "catalog.json").is_file()
                else "Not available",
                "",
                "RUNTIME DIRECTORY",
                str(env.root),
            ])

            messagebox.showinfo(
                "VDL Dependency Manager",
                chr(10).join(lines),
                parent=self.window
            )

        except (OSError, ValueError, RuntimeError,
                AttributeError, TypeError) as error:
            messagebox.showerror(
                "Dependency manager error",
                str(error),
                parent=self.window
            )


    def restore_project_dependencies(self):
        import json
        from vdl.runtime.environment import RuntimeEnvironment
        from vdl.runtime.bundle import restore_dependencies

        try:
            if self.worker_running:
                raise ValueError("Wait for the current build to finish.")

            required = {}

            for filename in ("vdl-project.json", "manifest.json"):
                path = self._safe_path(self.project_root / filename)

                if not path.is_file():
                    continue

                manifest = json.loads(path.read_text(encoding="utf-8"))
                dependencies = manifest.get(
                    "runtime_requirements", {}
                ).get("dependencies", {})

                if not isinstance(dependencies, dict):
                    raise ValueError("Invalid dependency requirements.")

                for name, version in dependencies.items():
                    if not isinstance(version, str) or not version.strip():
                        raise ValueError("Invalid dependency version.")

                    if name in required and required[name] != version:
                        raise ValueError(f"Conflicting versions: {name}")

                    required[name] = version

            if not required:
                messagebox.showinfo(
                    "Restore Dependencies",
                    "No dependencies declared.",
                    parent=self.window
                )
                return

            env = RuntimeEnvironment()
            installed = env.registry.installed()

            for name, version in required.items():
                if name in installed and installed[name] != version:
                    raise ValueError(
                        f"Installed version conflict: {name}"
                    )

            approved = messagebox.askyesno(
                "Restore Dependencies",
                "Restore bundled dependencies into VDL's runtime?"
                + chr(10) + chr(10)
                + chr(10).join(
                    f"{name}: {version}"
                    for name, version in sorted(required.items())
                )
                + chr(10) + chr(10)
                + "Only restore packages from sources you trust.",
                parent=self.window
            )

            if not approved:
                return

            restored = restore_dependencies(
                self.project_root, env, required
            )

            self._log(f"Restored {len(restored)} dependencies.")

            messagebox.showinfo(
                "Restoration complete",
                f"Restored {len(restored)} dependencies.",
                parent=self.window
            )

        except (OSError, ValueError, RuntimeError,
                KeyError, AttributeError, TypeError) as error:
            messagebox.showerror(
                "Restoration failed",
                str(error),
                parent=self.window
            )


    def build_os_update(self):
        import json

        from vdl.devices.profiles import DEVICE_TYPES

        from vdl.runtime.updates import (
            build_update,
            update_inbox,
            version_parts,
        )

        try:
            if self.worker_running:
                raise ValueError("Wait for the current build to finish.")

            if self.device_window is None:
                raise ValueError("No virtual device connected.")

            if self.current_file is not None:
                path = self._safe_path(
                    self.project_root / self.current_file
                )

                if self.editor.get("1.0", "end-1c") != path.read_text(
                    encoding="utf-8"
                ):
                    raise ValueError("Save your editor changes first.")

            runtime = self.device_window.runtime

            source_manifest = json.loads(
                self._safe_path(
                    self.project_root / "manifest.json"
                ).read_text(encoding="utf-8")
            )

            if source_manifest["name"] != runtime.manifest["name"]:
                raise ValueError(
                    "Source project does not match the installed OS."
                )

            current_version = runtime.manifest["version"]
            new_version = source_manifest["version"]

            if version_parts(new_version) <= version_parts(current_version):
                raise ValueError(
                    f"Installed version: {current_version}\n"
                    f"Source version: {new_version}\n\n"
                    "Increase the OS version in manifest.json first."
                )

            targets = simpledialog.askstring(
                "Target Devices",
                "Enter compatible device types, separated by commas:\n"
                "phone, tablet, laptop, workstation, television, console",
                initialvalue=self.device.profile.device_type,
                parent=self.window
            )

            if targets is None:
                return

            devices = sorted(set(
                item.strip().lower()
                for item in targets.split(",")
                if item.strip()
            ))

            if not devices or any(
                kind not in DEVICE_TYPES for kind in devices
            ):
                raise ValueError("Invalid target device types.")

            notes = simpledialog.askstring(
                "Release Notes",
                "Describe the changes in this update:",
                parent=self.window
            )

            if notes is None:
                return

            inbox = update_inbox(runtime.os_directory)

            destination = inbox / (
                f"update-{current_version}-to-{new_version}-"
                + "-".join(devices)
                + ".vdlupdate"
            )

            package = build_update(
                self.project_root,
                destination,
                current_version,
                devices,
                notes
            )

            self._log(f"OS update built: {package}")
            self._log("Update delivered to virtual device inbox.")

            messagebox.showinfo(
                "OS Update Ready",
                f"Update {new_version} built successfully.\n\n"
                f"Targets: {', '.join(devices)}\n\n"
                f"Package:\n{package}\n\n"
                "The installed OS has not been changed.",
                parent=self.window
            )

        except (
            OSError, ValueError, KeyError,
            RuntimeError, ProjectManagerError
        ) as error:
            messagebox.showerror(
                "Update build failed",
                str(error),
                parent=self.window
            )

    def push_os_update(self):
        """Deliver an external update to the connected device."""

        from vdl.runtime.updates import (
            deliver_update,
            update_inbox,
        )

        try:
            if self.worker_running:
                raise ValueError(
                    "Wait for the current operation to finish."
                )

            if self.device_window is None:
                raise ValueError(
                    "No virtual device connected."
                )

            runtime = self.device_window.runtime
            inbox = update_inbox(runtime.os_directory)

            initial = inbox / "applied"

            if not initial.is_dir():
                initial = inbox

            filename = filedialog.askopenfilename(
                title="Select OS Update Package",
                initialdir=str(initial),
                filetypes=[
                    ("VDL OS Update", "*.vdlupdate")
                ],
                parent=self.window
            )

            if not filename:
                return

            if not messagebox.askyesno(
                "Push OS Update",
                "Deliver this package to the virtual device?\n\n"
                "Only use packages from trusted developers.\n"
                "The update will not install automatically.",
                parent=self.window
            ):
                return

            destination, metadata = deliver_update(
                filename,
                runtime.os_directory,
                runtime.manifest,
                self.device.profile.device_type
            )

            self._log(
                f"External OS update delivered: {destination}"
            )

            messagebox.showinfo(
                "Update Delivered",
                f'Version {metadata["to_version"]} is ready.\n\n'
                "Open the virtual device's Settings and "
                "check for system updates.",
                parent=self.window
            )

        except Exception as error:
            messagebox.showerror(
                "Update delivery failed",
                str(error),
                parent=self.window
            )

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
            and path.relative_to(self.project_root).parts[0] != "build"
            and "__pycache__" not in path.parts
            and not any(
                part.startswith(".")
                for part in path.relative_to(self.project_root).parts
            )
        )

        self.files = files

        for path in files:
            self.file_list.insert(
                "end",
                str(path.relative_to(self.project_root)),
            )

        self.refresh_artifacts()

    def refresh_artifacts(self):
        """Refresh the active project's registered build artifacts."""
        self.artifact_list.delete(0, "end")
        self.artifacts = []

        try:
            manager = ArtifactManager(self.project_root)
            self.artifacts = manager.list_artifacts()
        except (ArtifactManagerError, OSError) as error:
            self.artifact_details.set(
                f"Could not load artifacts: {error}"
            )
            return

        if not self.artifacts:
            self.artifact_details.set(
                "No build artifacts yet. Use BUILD PACKAGE to create one."
            )
            return

        for artifact in self.artifacts:
            name = artifact.get("name", "Unnamed artifact")
            status = artifact.get("build_status", "unknown")
            self.artifact_list.insert(
                "end",
                f"{name}  [{status}]",
            )

        self.artifact_details.set(
            f"{len(self.artifacts)} artifact(s) registered."
        )

    def show_selected_artifact(self, event=None):
        """Show details for the selected build artifact."""
        selection = self.artifact_list.curselection()

        if not selection:
            return

        artifact = self.artifacts[selection[0]]
        artifact_path = self.project_root / artifact["path"]

        size = artifact.get("size_bytes", 0)
        if size >= 1024 * 1024:
            size_text = f"{size / (1024 * 1024):.2f} MB"
        elif size >= 1024:
            size_text = f"{size / 1024:.2f} KB"
        else:
            size_text = f"{size} bytes"

        self.artifact_details.set(
            f"Name: {artifact.get('name', 'Unknown')}\n"
            f"Type: {artifact.get('type', 'Unknown')}\n"
            f"Status: {artifact.get('build_status', 'Unknown')}\n"
            f"Size: {size_text}\n"
            f"Path: {artifact_path}"
        )

    def load_selected_artifact(self):
        """Validate, transfer, and install an application package."""
        if self.worker_running:
            messagebox.showwarning(
                "Operation in progress",
                "Wait for the current build or test operation to finish.",
                parent=self.window,
            )
            return

        if self.device_window is None:
            messagebox.showerror(
                "Simulator unavailable",
                "Studio was not connected to a simulator window.",
                parent=self.window,
            )
            return

        selection = self.artifact_list.curselection()
        if not selection:
            messagebox.showwarning(
                "No artifact selected",
                "Select an application package first.",
                parent=self.window,
            )
            return

        artifact = self.artifacts[selection[0]]
        if (
            artifact.get("type") != "application"
            or not str(artifact.get("name", "")).lower().endswith(".vdlapp")
        ):
            messagebox.showerror(
                "Unsupported artifact",
                "Only .vdlapp application packages can be installed.",
                parent=self.window,
            )
            return

        try:
            root = self.project_root.resolve()
            package_path = (root / artifact["path"]).resolve()
            package_path.relative_to(root)

            if not package_path.is_file():
                raise FileNotFoundError("Package file no longer exists.")

            validation = PackageBuilder.validate_package(package_path)
            if not validation.get("valid"):
                raise ValueError("Package validation failed.")

            package_bytes = package_path.read_bytes()
            package_name = package_path.name
            runtime = self.device_window.runtime

            runtime.create_folder("Applications")

            if any(
                item["name"] == package_name
                for item in runtime.list_files("Applications")
            ):
                raise FileExistsError(
                    f"Applications/{package_name} already exists."
                )

        except Exception as error:
            messagebox.showerror(
                "Package validation failed",
                str(error),
                parent=self.window,
            )
            self._log(f"Installation rejected: {error}")
            return

        if not messagebox.askyesno(
            "Install application",
            f"Install {package_name} into the virtual device?",
            parent=self.window,
        ):
            return

        try:
            application = runtime.install_application(package_bytes)

            runtime.write_bytes(
                f"Applications/{package_name}",
                package_bytes,
            )

            if runtime.read_bytes(
                f"Applications/{package_name}"
            ) != package_bytes:
                raise IOError("Stored package verification failed.")

            app_name = (
                application.get("name", package_name)
                if isinstance(application, dict)
                else package_name
            )

            self._append_output(
                self.build_output,
                "===== SIMULATOR INSTALLATION =====",
            )
            self._append_output(
                self.build_output,
                f"INSTALLATION PASSED: {app_name}",
            )
            self._append_output(
                self.build_output,
                f"Package: Applications/{package_name}",
            )

            self._log(f"Installed {app_name} into simulator.")

            if runtime.current_app == "files":
                self.device_window.files_current_path = "Applications"
                self.device_window.files_scroll_offset = 0
                self.device_window.files_search_query = ""
                self.device_window.files_filter_mode = "all"
                self.device_window.files_filter_extension = None

            self.device_window._draw_device()

            messagebox.showinfo(
                "Application installed",
                f"{app_name} was installed and registered successfully.",
                parent=self.window,
            )

        except Exception as error:
            self._append_output(
                self.build_output,
                f"INSTALLATION ERROR: {error}",
            )
            self._log(f"Installation error: {error}")
            messagebox.showerror(
                "Installation error",
                str(error),
                parent=self.window,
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

        is_test = "TEST" in title.upper()

        if is_test:
            self.active_output_widget = self.test_results
            self.tool_notebook.select(self.tests_tab)
            activity = "Testing"
        else:
            self.active_output_widget = self.build_output
            self.tool_notebook.select(self.build_tab)
            activity = "Building"

        self.activity_status.set(activity)
        self.activity_progress.start(12)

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
                    ("finished", result.returncode, title)
                )

            except subprocess.TimeoutExpired:
                self.output_queue.put(f"{title} timed out.")
                self.output_queue.put(("finished", -1, title))

            except OSError as error:
                self.output_queue.put(
                    f"{title} could not start: {error}"
                )
                self.output_queue.put(("finished", -1, title))

        threading.Thread(target=worker, daemon=True).start()

    def run_build(self):
        self.save_file_if_needed()

        self._run_command(
            f"PROJECT BUILD CHECK: {self.current_project.name}",
            [
                *module_command("compileall"),
                "-q",
                str(self.project_root),
            ],
        )

    def build_package(self):
        """Build and register a validated .vdlapp package."""
        if self.worker_running:
            self._log(
                "A build or test operation is already running."
            )
            return

        self.save_file_if_needed()

        self.worker_running = True
        self.active_output_widget = self.build_output
        self.tool_notebook.select(self.build_tab)
        self.activity_status.set("Packaging")
        self.activity_progress.start(12)

        self._append_output(self.build_output, "")
        self._append_output(
            self.build_output,
            f"===== APPLICATION PACKAGE: {self.current_project.name} =====",
        )
        self._log(
            f"Started application package build: "
            f"{self.current_project.name}"
        )

        project_root = self.project_root

        def worker():
            try:
                builder = PackageBuilder(project_root)
                artifact = builder.build_package()
                self.output_queue.put(
                    ("package_finished", artifact)
                )
            except Exception as error:
                self.output_queue.put(
                    ("package_failed", str(error))
                )

        threading.Thread(
            target=worker,
            daemon=True,
        ).start()

    def run_tests(self):
        self.save_file_if_needed()

        self._run_command(
            "VDL AUTOMATED TESTS",
            [
                *module_command("unittest"),
                "discover",
                "-s", "tests",
                "-v",
            ],
            cwd=self.app_root,
        )

    def save_file_if_needed(self):
        if self.current_file is not None:
            self.save_file()

    def _bind_entry_context_menu(self, widget):
        """Add clipboard controls to the Terminal input."""
        menu = tk.Menu(widget, tearoff=0)
        menu.add_command(label="Cut", command=lambda: widget.event_generate("<<Cut>>"))
        menu.add_command(label="Copy", command=lambda: widget.event_generate("<<Copy>>"))
        menu.add_command(label="Paste", command=lambda: widget.event_generate("<<Paste>>"))
        menu.add_separator()
        menu.add_command(label="Select All", command=lambda: (
            widget.selection_range(0, "end"), widget.icursor("end")
        ))
        menu.add_separator()
        menu.add_command(label="Cancel", command=menu.unpost)
        menu.bind("<Escape>", lambda event: menu.unpost())

        widget.bind("<Control-a>", lambda e: (
            widget.selection_range(0, "end"), widget.icursor("end"), "break"
        ))
        widget.bind("<Control-A>", lambda e: (
            widget.selection_range(0, "end"), widget.icursor("end"), "break"
        ))

        def show_menu(event):
            widget.focus_set()
            menu.tk_popup(event.x_root, event.y_root)
            return "break"

        widget.bind("<Button-3>", show_menu)
        widget.bind("<Button-2>", show_menu)

    def _debug_terminal_input_event(self, event):
        """Temporary diagnostic for Terminal keyboard focus and event delivery."""
        try:
            focus = self.root.focus_get()
            grab = self.root.grab_current()
            print(
                "[VDL INPUT DIAGNOSTIC]"
                f" event={event.type}"
                f" key={getattr(event, 'keysym', '')!r}"
                f" focus={focus!r}"
                f" grab={grab!r}"
                f" state={self.terminal_input.cget('state')!r}"
                f" mapped={self.terminal_input.winfo_ismapped()}"
                f" viewable={self.terminal_input.winfo_viewable()}",
                flush=True,
            )
        except tk.TclError as error:
            print(f"[VDL INPUT DIAGNOSTIC] TclError: {error}", flush=True)

    def open_terminal_window(self):
        """Open or raise the standalone controlled terminal."""
        try:
            if (
                self.terminal_window is not None
                and self.terminal_window.window.winfo_exists()
            ):
                self.terminal_window.window.deiconify()
                self.terminal_window.window.lift()
                self.terminal_window.entry.focus_force()
                return

            self.terminal_window = TerminalWindow(self)

        except tk.TclError as error:
            messagebox.showerror(
                "VDL Terminal",
                f"Could not open terminal window: {error}",
                parent=self.window,
            )

    def _activate_terminal_input(self):
        try:
            self.window.lift()
            self.window.focus_force()
            self.terminal_input.focus_force()
        except tk.TclError:
            pass

    def _focus_terminal_on_tab(self, event=None):
        try:
            if self.tool_notebook.select() == str(self.terminal_tab):
                self.window.after_idle(self.terminal_input.focus_force)
        except (tk.TclError, AttributeError):
            pass

    def _terminal_write(self, message):
        self.terminal_output.configure(state="normal")
        self.terminal_output.insert("end", str(message))
        if not str(message).endswith("\\n"):
            self.terminal_output.insert("end", "\\n")
        self.terminal_output.see("end")
        self.terminal_output.configure(state="disabled")

    def _terminal_open(self, relative_path):
        try:
            target = self.terminal_session._resolve(relative_path)
            if not target.is_file():
                return "File not found."
            content = target.read_text(encoding="utf-8")
            self.current_file = target
            relative = target.relative_to(self.vdl_root)
            self.file_label.set(relative.as_posix())
            self.editor.delete("1.0", "end")
            self.editor.insert("1.0", content)
            self._log("Opened from Terminal: " + target.name)
            return "Opened in editor: " + relative.as_posix()
        except (OSError, UnicodeError, ValueError) as error:
            return "Open failed: " + str(error)

    def _terminal_save(self):
        if self.current_file is None:
            return "No editor file is open. Use 'open <file>' first."
        try:
            target = Path(self.current_file).resolve()
            try:
                relative = target.relative_to(self.vdl_root.resolve())
            except ValueError:
                return "Save denied: file is outside the VDL repository."

            target.write_text(self.editor.get("1.0", "end-1c"), encoding="utf-8")
            self.refresh_files()
            self._log("Saved from Terminal: " + target.name)
            return "Saved: " + relative.as_posix()
        except (OSError, UnicodeError, ValueError) as error:
            return "Save failed: " + str(error)

    def _terminal_refresh(self):
        self.refresh_files()
        self._log("Source Explorer refreshed.")
        return "Source Explorer refreshed."

    def _terminal_run_tool(self, command, cwd):
        if self.worker_running:
            return "A build, test, or tool operation is already running."

        try:
            cwd = Path(cwd).resolve()
            cwd.relative_to(self.vdl_root.resolve())
        except (ValueError, OSError):
            return "Execution denied: working directory must remain inside VDL."

        self.worker_running = True
        self.active_output_widget = self.terminal_output
        self.activity_status.set("Running tool")
        self.activity_progress.start(12)
        self._terminal_write("Starting: " + " ".join(command))

        def worker():
            process = None
            try:
                process = subprocess.Popen(
                    command,
                    cwd=str(cwd),
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    bufsize=1,
                    shell=False,
                )

                def read_output():
                    for line in process.stdout:
                        self.output_queue.put(
                            ("terminal_output", line.rstrip("\\r\\n"))
                        )

                reader = threading.Thread(target=read_output, daemon=True)
                reader.start()

                try:
                    return_code = process.wait(timeout=180)
                except subprocess.TimeoutExpired:
                    process.kill()
                    return_code = process.wait()
                    self.output_queue.put(
                        ("terminal_output", "Process timed out after 180 seconds.")
                    )

                reader.join()
                self.output_queue.put(
                    ("terminal_finished", return_code, command[0])
                )

            except OSError as error:
                self.output_queue.put(
                    ("terminal_output", "Could not start tool: " + str(error))
                )
                self.output_queue.put(
                    ("terminal_finished", -1, command[0])
                )

        threading.Thread(target=worker, daemon=True).start()
        return "Tool started; output will appear below."

    def _terminal_build(self):
        if self.worker_running:
            return "A build or test operation is already running."
        self.active_output_widget = self.terminal_output
        self.run_build()
        return "Build started; output will appear here."

    def _terminal_test(self):
        if self.worker_running:
            return "A build or test operation is already running."
        self.active_output_widget = self.terminal_output
        self.run_tests()
        return "Test run started; output will appear here."

    def _execute_terminal_command(self, event=None):
        command = self.terminal_input.get().strip()
        if not command:
            return "break"
        self.terminal_input.delete(0, "end")
        self._terminal_write("VDL > " + command)
        result = self.terminal_session.execute(command)
        if result == "\\x00CLEAR":
            self.terminal_output.configure(state="normal")
            self.terminal_output.delete("1.0", "end")
            self.terminal_output.configure(state="disabled")
        elif result:
            self._terminal_write(result)
        self.terminal_input.focus_set()
        return "break"

    def _terminal_history_up(self, event=None):
        history = self.terminal_session.history
        if history:
            self.terminal_session.history_index = max(
                0, self.terminal_session.history_index - 1
            )
            self.terminal_input.delete(0, "end")
            self.terminal_input.insert(
                0, history[self.terminal_session.history_index]
            )
        return "break"

    def _terminal_history_down(self, event=None):
        history = self.terminal_session.history
        if history:
            self.terminal_session.history_index = min(
                len(history), self.terminal_session.history_index + 1
            )
            self.terminal_input.delete(0, "end")
            if self.terminal_session.history_index < len(history):
                self.terminal_input.insert(
                    0, history[self.terminal_session.history_index]
                )
        return "break"

    def _poll_output(self):
        try:
            while True:
                message = self.output_queue.get_nowait()

                if (
                    isinstance(message, tuple)
                    and message[0] == "terminal_output"
                ):
                    line = message[1]
                    self._terminal_write(line)

                    if self.terminal_window is not None:
                        try:
                            if self.terminal_window.window.winfo_exists():
                                self.terminal_window.write(line)
                        except tk.TclError:
                            pass

                elif (
                    isinstance(message, tuple)
                    and message[0] == "terminal_finished"
                ):
                    _, return_code, tool = message
                    self.worker_running = False
                    self.activity_progress.stop()

                    if return_code == 0:
                        status = "Passed"
                        result = f"{tool} finished successfully."
                    else:
                        status = "Failed"
                        result = f"{tool} exited with code {return_code}."

                    self.activity_status.set(status)
                    self._terminal_write(result)

                    if self.terminal_window is not None:
                        try:
                            if self.terminal_window.window.winfo_exists():
                                self.terminal_window.write(result)
                        except tk.TclError:
                            pass

                elif (
                    isinstance(message, tuple)
                    and message[0] == "package_finished"
                ):
                    artifact = message[1]
                    self.worker_running = False
                    self.activity_progress.stop()
                    self.activity_status.set("Passed")

                    self._append_output(
                        self.build_output,
                        "PACKAGE BUILD PASSED",
                    )
                    self._append_output(
                        self.build_output,
                        f"Created: {artifact['name']}",
                    )
                    self._append_output(
                        self.build_output,
                        f"Project path: "
                        f"{self.project_root / artifact['path']}",
                    )
                    self._append_output(
                        self.build_output,
                        f"Size: {artifact['size_bytes']:,} bytes",
                    )
                    self._append_output(
                        self.build_output,
                        f"SHA-256: {artifact['sha256']}",
                    )
                    self._log(
                        f"Package created: {artifact['name']}"
                    )
                    self.refresh_artifacts()

                elif (
                    isinstance(message, tuple)
                    and message[0] == "package_failed"
                ):
                    error = message[1]
                    self.worker_running = False
                    self.activity_progress.stop()
                    self.activity_status.set("Failed")

                    self._append_output(
                        self.build_output,
                        f"PACKAGE BUILD FAILED: {error}",
                    )
                    self._log(
                        f"Package build failed: {error}"
                    )

                elif (
                    isinstance(message, tuple)
                    and message[0] == "finished"
                ):
                    _, return_code, title = message

                    self.worker_running = False
                    self.activity_progress.stop()

                    if return_code == 0:
                        status = "Passed"
                        result_text = f"{title} PASSED"
                    else:
                        status = "Failed"
                        result_text = (
                            f"{title} FAILED (exit code {return_code})"
                        )

                    self.activity_status.set(status)
                    self._append_output(
                        self.active_output_widget,
                        result_text,
                    )
                    self._log(result_text)

                else:
                    self._append_output(
                        self.active_output_widget,
                        message,
                    )
                    self._collect_diagnostics(message)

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
