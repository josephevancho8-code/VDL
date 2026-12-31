"""Graphical manager for VDL operating system installations."""

import tkinter as tk
from tkinter import ttk, filedialog, messagebox


class OSManagerWindow:

    def __init__(self, parent, runtime, open_source):
        self.runtime = runtime
        self.open_source_callback = open_source
        self.library = runtime.os_library

        self.window = tk.Toplevel(parent)
        self.window.title("VDL Virtual OS Manager")
        self.window.geometry("780x480")
        self.window.minsize(620, 400)

        content = ttk.Frame(self.window, padding=16)
        content.pack(fill="both", expand=True)

        ttk.Label(
            content,
            text="Virtual OS Manager",
            font=("Arial", 18, "bold")
        ).pack(anchor="w")

        self.status = tk.StringVar()

        ttk.Label(
            content,
            textvariable=self.status,
            wraplength=590,
            justify="left"
        ).pack(anchor="w", pady=(8, 16))

        self.show_archived = tk.BooleanVar(value=False)

        ttk.Checkbutton(
            content,
            text="Show archived systems",
            variable=self.show_archived,
            command=self.refresh
        ).pack(anchor="w", pady=(0, 8))

        self.source_button = ttk.Button(
            content,
            text="Open Source in Studio",
            command=self.open_source
        )
        self.source_button.pack(anchor="e", pady=(0, 8))

        listing = ttk.Frame(content)

        self.tree = ttk.Treeview(
            listing,
            columns=("name", "version", "type", "status"),
            show="headings",
            selectmode="browse",
            height=6
        )

        for column, label, width in (
            ("name", "Operating System", 260),
            ("version", "Version", 90),
            ("type", "Installation", 135),
            ("status", "Status", 150),
        ):
            self.tree.heading(column, text=label)
            self.tree.column(
                column, width=width, minwidth=65
            )

        scrollbar = ttk.Scrollbar(
            listing,
            orient="vertical",
            command=self.tree.yview
        )

        self.tree.configure(
            yscrollcommand=scrollbar.set
        )

        self.tree.pack(
            side="left", fill="both", expand=True
        )
        scrollbar.pack(side="right", fill="y")

        self.warning = tk.StringVar()

        warning_label = ttk.Label(
            content,
            textvariable=self.warning,
            wraplength=590,
            foreground="#b45309"
        )

        controls = ttk.Frame(content)
        controls.pack(
            side="bottom", fill="x", pady=(8, 0)
        )

        for column in range(3):
            controls.columnconfigure(column, weight=1)

        warning_label.pack(
            side="bottom", fill="x", pady=4
        )

        self.import_button = ttk.Button(
            controls,
            text="Import OS...",
            command=self.import_system
        )
        self.import_button.grid(row=0, column=0, sticky="ew", padx=4, pady=3)

        self.export_button = ttk.Button(
            controls,
            text="Export OS...",
            command=self.export_system
        )
        self.export_button.grid(row=0, column=1, sticky="ew", padx=4, pady=3)

        self.select_button = ttk.Button(
            controls,
            text="Use Selected OS",
            command=self.select_system
        )
        self.select_button.grid(row=0, column=2, sticky="ew", padx=4, pady=3)

        self.archive_button = ttk.Button(
            controls,
            text="Archive Selected",
            command=self.archive_or_restore
        )
        self.archive_button.grid(row=1, column=0, sticky="ew", padx=4, pady=3)

        ttk.Button(
            controls,
            text="Refresh",
            command=self.refresh
        ).grid(row=1, column=1, sticky="ew", padx=4, pady=3)

        ttk.Button(
            controls,
            text="Close",
            command=self.window.destroy
        ).grid(row=1, column=2, sticky="ew", padx=4, pady=3)

        listing.pack(fill="both", expand=True)

        self.refresh()

    def refresh(self, preferred=None):
        previous = self.tree.selection()

        if preferred is None and previous:
            preferred = previous[0]

        for item in self.tree.get_children():
            self.tree.delete(item)

        archived = self.show_archived.get()

        try:
            if archived:
                systems, errors = self.library.list_archived_systems()
            else:
                systems, errors = self.library.list_systems()
        except Exception as error:
            systems, errors = [], [str(error)]

        state = "disabled" if archived else "normal"

        self.import_button.configure(state=state)
        self.export_button.configure(state=state)
        self.select_button.configure(state=state)
        self.source_button.configure(state=state)

        self.archive_button.configure(
            text="Restore Selected" if archived
            else "Archive Selected"
        )

        try:
            active = self.library.active_id()
        except Exception as error:
            active = None
            errors.append(str(error))

        loaded = self.runtime.os_installation_id
        manifest = self.runtime.manifest

        status = (
            f'Loaded: {manifest["name"]} '
            f'({manifest["version"]})'
        )

        if active != loaded:
            status += "\\nRestart VDL to change operating systems."

        self.status.set(status)

        for system in systems:
            identifier = system.installation_id

            kind = (
                "Default" if identifier == "default"
                else f"Imported {identifier[:8]}"
            )

            states = ["Archived"] if archived else []

            if identifier == loaded:
                states.append("Loaded")

            if identifier == active:
                states.append("Next launch")

            self.tree.insert(
                "",
                "end",
                iid=identifier,
                values=(
                    system.name,
                    system.version,
                    kind,
                    " / ".join(states) or "Available"
                )
            )

        self.warning.set("\\n".join(errors))

        target = preferred or active or loaded

        if target and self.tree.exists(target):
            self.tree.selection_set(target)
            self.tree.see(target)

    def import_system(self):
        filename = filedialog.askopenfilename(
            title="Import Virtual Operating System",
            filetypes=[
                ("VDL Portable Project", "*.vdlproject")
            ],
            parent=self.window
        )

        if not filename:
            return

        if not messagebox.askyesno(
            "Import OS",
            "Import this operating system into an "
            "independent installation?\\n\\n"
            "Only import projects from trusted sources.",
            parent=self.window
        ):
            return

        try:
            self.window.configure(cursor="watch")
            self.window.update_idletasks()

            system = self.library.import_system(filename)

            self.refresh(system.installation_id)

            messagebox.showinfo(
                "OS Imported",
                f"{system.name} {system.version}\\n\\n"
                "The operating system has been imported. "
                "Select it to use it on the next launch.",
                parent=self.window
            )

        except Exception as error:
            messagebox.showerror(
                "Import failed",
                str(error),
                parent=self.window
            )

        finally:
            self.window.configure(cursor="")

    def select_system(self):
        selection = self.tree.selection()

        if not selection:
            return

        identifier = selection[0]

        if not messagebox.askyesno(
            "Select Operating System",
            "Use this operating system the next time "
            "VDL launches?\\n\\n"
            "Your current session will remain unchanged.",
            parent=self.window
        ):
            return

        try:
            system = self.library.select_system(identifier)

            self.refresh(identifier)

            if identifier != self.runtime.os_installation_id:
                messagebox.showinfo(
                    "Restart Required",
                    f"Selected: {system.name} {system.version}\\n\\n"
                    "Close and reopen VDL to switch operating systems.",
                    parent=self.window
                )

        except Exception as error:
            messagebox.showerror(
                "Selection failed",
                str(error),
                parent=self.window
            )

    def export_system(self):
        selection = self.tree.selection()

        if not selection:
            return

        destination = filedialog.asksaveasfilename(
            title="Export Installed Operating System",
            defaultextension=".vdlproject",
            initialfile="virtual-os.vdlproject",
            filetypes=[
                ("VDL Portable Project", "*.vdlproject")
            ],
            parent=self.window
        )

        if not destination:
            return

        try:
            package = self.library.export_system(
                selection[0], destination
            )

            messagebox.showinfo(
                "OS Exported",
                f"Package created:\n{package}\n\n"
                "User storage and recovery history "
                "are not included.",
                parent=self.window
            )

        except Exception as error:
            messagebox.showerror(
                "Export failed",
                str(error),
                parent=self.window
            )

    def archive_or_restore(self):
        selection = self.tree.selection()

        if not selection:
            return

        identifier = selection[0]
        archived = self.show_archived.get()

        action = "Restore" if archived else "Archive"

        if not messagebox.askyesno(
            f"{action} Operating System",
            f"{action} the selected operating system?\\n\\n"
            "Its files and storage will be preserved.",
            parent=self.window
        ):
            return

        try:
            if archived:
                self.library.restore_archived_system(
                    identifier
                )

                self.show_archived.set(False)
                self.refresh(identifier)

            else:
                self.library.archive_system(
                    identifier,
                    loaded_id=self.runtime.os_installation_id
                )

                self.refresh()

        except Exception as error:
            messagebox.showerror(
                f"{action} failed",
                str(error),
                parent=self.window
            )

    def open_source(self):
        selection = self.tree.selection()

        if not selection:
            return

        try:
            self.open_source_callback(selection[0])

        except Exception as error:
            messagebox.showerror(
                "Cannot open OS source",
                str(error),
                parent=self.window
            )
