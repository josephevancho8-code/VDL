"""Simulator-level backup and recovery controls."""

import tkinter as tk

from pathlib import Path
from datetime import datetime
from uuid import uuid4
from tkinter import ttk, filedialog, messagebox

from vdl.paths import DATA_ROOT
from vdl.studio.recent_projects import get_config_directory

from vdl.runtime.backups import (
    BackupError,
    create_backup,
    verify_backup,
    restore_backup,
)


class BackupWindow:

    def __init__(self, root, device):
        self.root = root
        self.device = device

        self.window = tk.Toplevel(root)
        self.window.title("VDL Backup & Recovery")
        self.window.geometry("560x420")
        self.window.minsize(500, 400)

        content = ttk.Frame(self.window, padding=20)
        content.pack(fill="both", expand=True)

        footer = ttk.Frame(content)
        footer.pack(side="bottom", fill="x", pady=(8, 0))

        ttk.Button(
            footer,
            text="Close",
            width=12,
            command=self.window.destroy
        ).pack(side="right")

        ttk.Label(
            content,
            text="Backup & Recovery",
            font=("Arial", 17, "bold")
        ).pack(anchor="w", pady=(0, 12))

        ttk.Label(
            content,
            text=(
                "Before updating VDL, stop the virtual device, "
                "close Studio and create a verified backup."
            ),
            wraplength=480
        ).pack(anchor="w", pady=(0, 12))

        ttk.Label(
            content,
            text=(
                "Backups include VDL-managed projects, virtual "
                "operating systems, storage and Studio configuration. "
                "Projects stored elsewhere require separate backups."
            ),
            wraplength=480
        ).pack(anchor="w", pady=(0, 14))

        for label, command in (
            ("Create Backup", self.create),
            ("Verify Existing Backup", self.verify),
            ("Recover to New Folder", self.recover),
        ):
            ttk.Button(
                content,
                text=label,
                command=command
            ).pack(fill="x", pady=4)

        self.status = tk.StringVar(value="Ready")

        ttk.Label(
            content,
            textvariable=self.status,
            wraplength=480
        ).pack(anchor="w", pady=12)


    def _require_idle(self):
        if self.device.state.value != "stopped":
            raise BackupError(
                "Stop the virtual device before creating a backup."
            )

        for child in self.root.winfo_children():
            if (
                isinstance(child, tk.Toplevel)
                and child != self.window
                and child.winfo_exists()
            ):
                raise BackupError(
                    "Save your work and close Studio and other "
                    "VDL windows before creating a backup."
                )

    def _choose_directory(self, title):
        return filedialog.askdirectory(
            title=title,
            initialdir=str(Path.home()),
            parent=self.window,
            mustexist=True
        )

    def _new_destination(self, parent, prefix):
        return Path(parent) / (
            f"{prefix}-{datetime.now():%Y%m%d-%H%M%S}"
            f"-{uuid4().hex[:6]}"
        )

    def _report(self, title, path):
        self.status.set(f"{title}: {path}")

        messagebox.showinfo(
            title,
            str(path),
            parent=self.window
        )

    def _error(self, error):
        self.status.set("Operation failed")

        messagebox.showerror(
            "Backup & Recovery",
            str(error),
            parent=self.window
        )

    def create(self):
        try:
            self._require_idle()

            folder = self._choose_directory(
                "Choose backup destination"
            )

            if not folder:
                return

            self._require_idle()

            destination = self._new_destination(
                folder, "VDL-backup"
            )

            backup = create_backup(
                DATA_ROOT,
                get_config_directory(),
                destination
            )

            verify_backup(backup)
            self._report("Verified backup created", backup)

        except Exception as error:
            self._error(error)

    def verify(self):
        try:
            folder = self._choose_directory(
                "Select the VDL backup folder"
            )

            if not folder:
                return

            verify_backup(folder)
            self._report("Backup integrity verified", folder)

        except Exception as error:
            self._error(error)

    def recover(self):
        try:
            source = self._choose_directory(
                "Select the backup to recover"
            )

            if not source:
                return

            verify_backup(source)

            folder = self._choose_directory(
                "Choose recovery destination"
            )

            if not folder:
                return

            destination = self._new_destination(
                folder, "VDL-recovered"
            ).resolve()

            protected = (
                DATA_ROOT.resolve(),
                get_config_directory().resolve(),
            )

            if any(
                destination.is_relative_to(root)
                for root in protected
            ):
                raise BackupError(
                    "Choose a recovery location outside live VDL data."
                )

            recovered = restore_backup(source, destination)

            self._report(
                "Recovered without overwriting existing data",
                recovered
            )

        except Exception as error:
            self._error(error)
