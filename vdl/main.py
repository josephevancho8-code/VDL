"""Launch the VDL virtual device laboratory."""

import sys

if __name__ == "__main__":
    from multiprocessing import freeze_support

    freeze_support()

    if len(sys.argv) > 1 and sys.argv[1] == "--vdl-task":
        from vdl.runtime.task_runner import run_task

        raise SystemExit(run_task(sys.argv[2:]))

import tkinter as tk

from vdl.display.window import DeviceWindow
from vdl.session import create_session


def main():
    import sys

    if "--qt" in sys.argv or (
        getattr(sys, "frozen", False)
        and sys.platform == "darwin"
        and "--tk" not in sys.argv
    ):
        from vdl.display.qt_window import run_qt
        run_qt()
        return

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
