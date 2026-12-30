"""Launch the VDL virtual device laboratory."""

import tkinter as tk

from vdl.display.window import DeviceWindow
from vdl.session import create_session


def main():
    lifecycle_manager, device, runtime, profile_manager = create_session()

    import sys

    if "--native" in sys.argv:
        from vdl.display.integrated_window import run_native
        run_native(
            lifecycle_manager, device, runtime, profile_manager
        )
        return

    root = tk.Tk()
    DeviceWindow(
        root, lifecycle_manager, device, runtime, profile_manager
    )

    root.mainloop()


if __name__ == "__main__":
    main()
