"""Standalone VDL controlled developer terminal."""

import tkinter as tk


class TerminalWindow:
    def __init__(self, studio):
        self.studio = studio
        self.window = tk.Toplevel(studio.window)
        self.window.title("VDL Terminal")
        self.window.geometry("950x620")
        self.window.minsize(650, 420)
        self.window.configure(bg="#202631")
        self.window.protocol("WM_DELETE_WINDOW", self.close)

        self._build_header()
        self._build_output()
        self._build_input()

        self.write("VDL controlled terminal ready.")
        self.write("Type 'help' to see available commands.")
        self.write("Host shell access is disabled.")
        self.window.after(200, self.focus_input)

    def _build_header(self):
        header = tk.Frame(self.window, bg="#202631")
        header.pack(fill="x", padx=16, pady=(14, 5))

        tk.Label(
            header,
            text="VDL TERMINAL",
            bg="#202631",
            fg="#e6edf5",
            font=("Arial", 16, "bold"),
        ).pack(side="left")

        self.project_label = tk.Label(
            header,
            text="",
            bg="#202631",
            fg="#7fc8ff",
            font=("Arial", 9),
        )
        self.project_label.pack(side="right")

        self._update_project_label()

        tk.Label(
            self.window,
            text="PROJECT-SCOPED DEVELOPER CONSOLE",
            bg="#202631",
            fg="#9aa8b8",
            font=("Arial", 9),
        ).pack(anchor="w", padx=17, pady=(0, 8))

    def _build_output(self):
        frame = tk.Frame(self.window, bg="#202631")
        frame.pack(fill="both", expand=True, padx=14, pady=5)

        scrollbar = tk.Scrollbar(frame)
        scrollbar.pack(side="right", fill="y")

        self.output = tk.Text(
            frame,
            bg="#111820",
            fg="#d8e2ed",
            insertbackground="white",
            selectbackground="#315f86",
            selectforeground="white",
            relief="flat",
            wrap="word",
            font=("Courier New", 10),
            padx=12,
            pady=10,
            yscrollcommand=scrollbar.set,
            state="disabled",
        )
        self.output.pack(side="left", fill="both", expand=True)
        scrollbar.configure(command=self.output.yview)

        self.output.bind("<Control-a>", self._select_all_output)
        self.output.bind("<Control-A>", self._select_all_output)
        self._bind_output_menu()

    def _build_input(self):
        prompt = tk.Frame(self.window, bg="#202631")
        prompt.pack(fill="x", padx=14, pady=(8, 14))

        tk.Label(
            prompt,
            text="VDL >",
            bg="#202631",
            fg="#7fc8ff",
            font=("Courier New", 11, "bold"),
        ).pack(side="left", padx=(0, 9))

        self.entry = tk.Entry(
            prompt,
            bg="#111820",
            fg="#ffffff",
            insertbackground="#ffffff",
            selectbackground="#315f86",
            selectforeground="white",
            relief="flat",
            font=("Courier New", 12),
            takefocus=True,
        )
        self.entry.pack(
            side="left",
            fill="x",
            expand=True,
            ipady=10,
        )

        self.entry.bind("<Return>", self.execute)
        self.entry.bind("<Up>", self.history_up)
        self.entry.bind("<Down>", self.history_down)
        self.entry.bind("<Control-a>", self._select_all_entry)
        self.entry.bind("<Control-A>", self._select_all_entry)
        self._bind_entry_menu()

        tk.Button(
            prompt,
            text="RUN",
            command=self.execute,
            bg="#315f86",
            fg="white",
            activebackground="#3978d4",
            relief="flat",
            padx=20,
            pady=7,
        ).pack(side="left", padx=(9, 0))

        tk.Button(
            prompt,
            text="CLEAR",
            command=self.clear_output,
            bg="#394554",
            fg="white",
            activebackground="#526477",
            relief="flat",
            padx=12,
            pady=7,
        ).pack(side="left", padx=(6, 0))

    def _update_project_label(self):
        try:
            name = self.studio.current_project.name
        except AttributeError:
            name = "Active Project"
        self.project_label.configure(text="PROJECT: " + name)

    def focus_input(self):
        try:
            if self.window.winfo_exists():
                self.entry.focus_force()
        except tk.TclError:
            pass

    def write(self, message):
        try:
            text = str(message)
            self.output.configure(state="normal")
            self.output.insert("end", text)
            if not text.endswith("\n"):
                self.output.insert("end", "\n")
            self.output.see("end")
            self.output.configure(state="disabled")
        except tk.TclError:
            pass

    def clear_output(self):
        self.output.configure(state="normal")
        self.output.delete("1.0", "end")
        self.output.configure(state="disabled")
        self.focus_input()

    def execute(self, event=None):
        command = self.entry.get().strip()
        if not command:
            return "break"

        self.entry.delete(0, "end")
        self.write("VDL > " + command)

        try:
            session = self.studio.terminal_session
            result = session.execute(command)

            if result == "\x00CLEAR":
                self.clear_output()
            elif result:
                self.write(result)

            self._update_project_label()

        except Exception as error:
            self.write("Terminal error: " + str(error))

        self.focus_input()
        return "break"

    def history_up(self, event=None):
        history = self.studio.terminal_session.history
        if history:
            index = max(
                0,
                self.studio.terminal_session.history_index - 1,
            )
            self.studio.terminal_session.history_index = index
            self.entry.delete(0, "end")
            self.entry.insert(0, history[index])
            self.entry.icursor("end")
        return "break"

    def history_down(self, event=None):
        session = self.studio.terminal_session
        history = session.history

        if history:
            index = min(len(history), session.history_index + 1)
            session.history_index = index
            self.entry.delete(0, "end")

            if index < len(history):
                self.entry.insert(0, history[index])

        return "break"

    def _select_all_entry(self, event=None):
        self.entry.selection_range(0, "end")
        self.entry.icursor("end")
        return "break"

    def _select_all_output(self, event=None):
        self.output.configure(state="normal")
        self.output.tag_add("sel", "1.0", "end-1c")
        self.output.configure(state="disabled")
        return "break"

    def _bind_entry_menu(self):
        menu = tk.Menu(self.window, tearoff=0)
        menu.add_command(
            label="Cut",
            command=lambda: self.entry.event_generate("<<Cut>>"),
        )
        menu.add_command(
            label="Copy",
            command=lambda: self.entry.event_generate("<<Copy>>"),
        )
        menu.add_command(
            label="Paste",
            command=lambda: self.entry.event_generate("<<Paste>>"),
        )
        menu.add_separator()
        menu.add_command(
            label="Select All",
            command=self._select_all_entry,
        )

        self.entry.bind(
            "<Button-3>",
            lambda event: self._show_menu(menu, event),
        )

    def _bind_output_menu(self):
        menu = tk.Menu(self.window, tearoff=0)
        menu.add_command(
            label="Copy",
            command=self._copy_output_selection,
        )
        menu.add_command(
            label="Select All",
            command=self._select_all_output,
        )

        self.output.bind(
            "<Button-3>",
            lambda event: self._show_menu(menu, event),
        )

    @staticmethod
    def _show_menu(menu, event):
        menu.tk_popup(event.x_root, event.y_root)

    def _copy_output_selection(self):
        try:
            selected = self.output.get("sel.first", "sel.last")
            self.window.clipboard_clear()
            self.window.clipboard_append(selected)
        except tk.TclError:
            pass

    def close(self):
        try:
            self.window.destroy()
        except tk.TclError:
            pass

        if self.studio.terminal_window is self:
            self.studio.terminal_window = None
