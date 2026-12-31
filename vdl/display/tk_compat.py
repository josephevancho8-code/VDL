"""Compatibility adjustments for VDL's existing Tk dialogs."""

import tkinter as tk
from tkinter import simpledialog


def install_dialog_compatibility(root):
    if root.tk.call("tk", "windowingsystem") != "aqua":
        return

    if root.tk.call(
        "info", "commands",
        "::tk::unsupported::MacWindowStyle"
    ):
        return

    original = simpledialog._setup_dialog

    if getattr(original, "_vdl_compatible", False):
        return

    def setup_dialog(window):
        try:
            return original(window)

        except tk.TclError as error:
            if (
                window.tk.call("tk", "windowingsystem") == "aqua"
                and 'invalid command name "::tk::unsupported::MacWindowStyle"'
                in str(error)
            ):
                # Only the obsolete optional window styling
                # operation is skipped.
                return

            raise

    setup_dialog._vdl_compatible = True
    simpledialog._setup_dialog = setup_dialog
