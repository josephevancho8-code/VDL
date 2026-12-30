"""Tkinter display for VDL virtual devices."""

import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
from datetime import datetime
from dataclasses import replace

from vdl.monitor.system_monitor import SystemMonitor
from vdl.display.layouts import get_form_factor_layout
from vdl.studio.window import StudioWindow


class DeviceWindow:
    def __init__(self, root, lifecycle_manager, device, runtime, profile_manager):
        self.root = root
        self.manager = lifecycle_manager
        self.device = device
        self.runtime = runtime
        self.profile_manager = profile_manager

        self.files_current_path = ""
        self.files_scroll_offset = 0
        self.files_clipboard_path = None
        self.files_clipboard_mode = None
        self.files_clipboard_paths = []
        self.files_selection_mode = False
        self.files_selected_paths = set()
        self.files_search_query = ""
        self.files_filter_mode = "all"
        self.files_filter_extension = None

        self.device_name_text = tk.StringVar(value=device.name)
        self.device_type_text = tk.StringVar(
            value=device.profile.device_type.title()
        )
        self.device_specs_text = tk.StringVar(
            value=self._format_device_specs()
        )

        self.root.title("VDL - Virtual Device Lab")
        self.root.geometry("950x760")
        self.root.minsize(760, 600)

        self.status_text = tk.StringVar()
        self.clock_text = tk.StringVar()
        self.host_cpu_text = tk.StringVar(value='Measuring...')
        self.host_memory_text = tk.StringVar(value='Measuring...')
        self.monitor = SystemMonitor()

        self._build_interface()
        self._update_status()
        self._draw_device()
        self._update_clock()
        self._update_resources()

    def _build_interface(self):
        self.root.configure(bg="#e9edf5")

        header = tk.Frame(self.root, bg="#e9edf5")
        header.pack(fill="x", padx=20, pady=(16, 8))

        tk.Label(
            header,
            text="VDL",
            font=("Arial", 22, "bold"),
            bg="#e9edf5",
            fg="#263653",
        ).pack(side="left")

        tk.Label(
            header,
            text="VIRTUAL DEVICE LAB",
            font=("Arial", 10),
            bg="#e9edf5",
            fg="#65738a",
        ).pack(side="left", padx=12, pady=(8, 0))

        tk.Button(
            header,
            text="OPEN STUDIO",
            command=self._open_studio,
            font=("Arial", 9, "bold"),
            bg="#3978d4",
            fg="white",
            activebackground="#2f67b8",
            activeforeground="white",
            relief="flat",
            cursor="hand2",
            padx=14,
            pady=8,
        ).pack(side="right", padx=5)

        content = tk.Frame(self.root, bg="#e9edf5")
        content.pack(fill="both", expand=True, padx=20, pady=12)

        self.display_canvas = tk.Canvas(
            content,
            bg="#dfe5ef",
            highlightthickness=0,
        )
        self.display_canvas.pack(
            side="left",
            fill="both",
            expand=True,
        )
        self.display_canvas.bind(
            "<Configure>",
            lambda event: self._draw_device(),
        )
        self.display_canvas.bind(
            "<Button-1>", self._on_screen_tap
        )

        # Scrollable device information panel.
        panel_container = tk.Frame(
            content,
            bg="#f8f9fc",
            width=238,
        )
        panel_container.pack(
            side="right",
            fill="y",
            padx=(14, 0),
        )
        panel_container.pack_propagate(False)

        panel_canvas = tk.Canvas(
            panel_container,
            bg="#f8f9fc",
            width=220,
            highlightthickness=0,
        )

        panel_scrollbar = ttk.Scrollbar(
            panel_container,
            orient="vertical",
            command=panel_canvas.yview,
        )

        panel_canvas.configure(
            yscrollcommand=panel_scrollbar.set
        )

        panel_scrollbar.pack(side="right", fill="y")
        panel_canvas.pack(side="left", fill="both", expand=True)

        panel = tk.Frame(
            panel_canvas,
            bg="#f8f9fc",
            padx=16,
            pady=18,
        )

        panel_window = panel_canvas.create_window(
            (0, 0),
            window=panel,
            anchor="nw",
        )

        def update_panel_scroll(event=None):
            panel_canvas.configure(
                scrollregion=panel_canvas.bbox("all")
            )

        def resize_panel(event):
            panel_canvas.itemconfigure(
                panel_window,
                width=event.width,
            )

        def scroll_panel(event):
            if event.num == 4:
                panel_canvas.yview_scroll(-1, "units")
            elif event.num == 5:
                panel_canvas.yview_scroll(1, "units")
            elif event.delta:
                panel_canvas.yview_scroll(
                    int(-event.delta / 120),
                    "units",
                )

        panel.bind("<Configure>", update_panel_scroll)
        panel_canvas.bind("<Configure>", resize_panel)

        for widget in (panel, panel_canvas):
            widget.bind("<Button-4>", scroll_panel)
            widget.bind("<Button-5>", scroll_panel)
            widget.bind("<MouseWheel>", scroll_panel)

        tk.Label(
            panel,
            text="DEVICE",
            font=("Arial", 9, "bold"),
            bg="#f8f9fc",
            fg="#77839a",
        ).pack(anchor="w")

        tk.Label(
            panel,
            textvariable=self.device_name_text,
            font=("Arial", 15, "bold"),
            bg="#f8f9fc",
            fg="#263653",
            wraplength=185,
        ).pack(anchor="w", pady=(5, 2))

        tk.Label(
            panel,
            textvariable=self.device_type_text,
            font=("Arial", 10),
            bg="#f8f9fc",
            fg="#65738a",
        ).pack(anchor="w")

        ttk.Separator(panel).pack(fill="x", pady=18)

        tk.Label(
            panel,
            text="DEVICE STATUS",
            font=("Arial", 9, "bold"),
            bg="#f8f9fc",
            fg="#77839a",
        ).pack(anchor="w")

        self.status_label = tk.Label(
            panel,
            textvariable=self.status_text,
            font=("Arial", 13, "bold"),
            bg="#f8f9fc",
            fg="#65738a",
        )
        self.status_label.pack(anchor="w", pady=(6, 16))

        self._add_button(panel, "START", self._start, "#3978d4")
        self._add_button(panel, "PAUSE", self._pause, "#d49a36")
        self._add_button(panel, "RESUME", self._resume, "#398d70")
        self._add_button(panel, "STOP", self._stop, "#c45b61")

        ttk.Separator(panel).pack(fill="x", pady=18)

        ttk.Separator(panel).pack(fill="x", pady=16)

        ttk.Separator(panel).pack(fill="x", pady=16)

        tk.Label(
            panel,
            text="DEVICE INFORMATION",
            font=("Arial", 9, "bold"),
            bg="#f8f9fc",
            fg="#77839a",
        ).pack(anchor="w", pady=(0, 8))

        tk.Label(
            panel,
            textvariable=self.device_specs_text,
            justify="left",
            font=("Arial", 9),
            bg="#f8f9fc",
            fg="#263653",
            wraplength=185,
        ).pack(anchor="w", pady=(0, 12))

        ttk.Separator(panel).pack(fill="x", pady=12)

        tk.Label(
            panel,
            text="HOST RESOURCES",
            font=("Arial", 9, "bold"),
            bg="#f8f9fc",
            fg="#77839a",
        ).pack(anchor="w", pady=(0, 8))

        tk.Label(
            panel,
            textvariable=self.host_cpu_text,
            justify="left",
            font=("Arial", 9),
            bg="#f8f9fc",
            fg="#263653",
        ).pack(anchor="w", pady=3)

        tk.Label(
            panel,
            textvariable=self.host_memory_text,
            justify="left",
            font=("Arial", 9),
            bg="#f8f9fc",
            fg="#263653",
            wraplength=185,
        ).pack(anchor="w", pady=3)

        footer = tk.Label(
            self.root,
            text="VDL Development Build • Virtual device simulation",
            font=("Arial", 9),
            bg="#e9edf5",
            fg="#8490a4",
        )
        footer.pack(pady=(0, 12))

    def _open_studio(self):
        StudioWindow(
            self.root,
            self.manager,
            self.device,
            device_window=self,
        )

    def _add_button(self, parent, label, command, color):
        button = tk.Button(
            parent,
            text=label,
            command=command,
            font=("Arial", 9, "bold"),
            bg=color,
            fg="white",
            activebackground=color,
            activeforeground="white",
            relief="flat",
            cursor="hand2",
            padx=10,
            pady=9,
        )
        button.pack(fill="x", pady=4)

    def _run_action(self, action):
        try:
            action(self.device.device_id)

            if action.__name__ == "start":
                if self.runtime.state.value == "off":
                    self.runtime.boot()

            elif action.__name__ == "stop":
                if self.runtime.state.value != "off":
                    self.runtime.shutdown()

            # Pausing and resuming the device deliberately preserve
            # the guest OS state and its current screen.
            self._update_status()
            self._draw_device()
        except Exception as error:
            messagebox.showerror(
                "Device operation failed",
                str(error),
                parent=self.root,
            )

    def _start(self):
        self._run_action(self.manager.start)

    def _pause(self):
        self._run_action(self.manager.pause)

    def _resume(self):
        self._run_action(self.manager.resume)

    def _stop(self):
        self._run_action(self.manager.stop)

    def _update_status(self):
        state = self.device.state.value
        self.status_text.set(state.upper())

        colors = {
            "running": "#398d70",
            "paused": "#d49a36",
            "stopped": "#c45b61",
        }
        self.status_label.configure(
            fg=colors.get(state, "#65738a")
        )

    def _update_clock(self):
        self.clock_text.set(datetime.now().strftime("%H:%M"))
        self._draw_device()
        self.root.after(1000, self._update_clock)

    def _update_resources(self):
        try:
            snapshot = self.monitor.sample()

            if snapshot.cpu_percent is None:
                cpu = "CPU: Measuring..."
            else:
                cpu = f"CPU: {snapshot.cpu_percent:.1f}%"

            memory = (
                f"RAM: {snapshot.memory_used_mb} / "
                f"{snapshot.memory_total_mb} MB\\n"
                f"Available: {snapshot.memory_available_mb} MB "
                f"({100 - snapshot.memory_percent:.1f}%)"
            )

            self.host_cpu_text.set(cpu)
            self.host_memory_text.set(memory)

        except (OSError, ValueError, RuntimeError) as error:
            self.host_cpu_text.set("CPU: Unavailable")
            self.host_memory_text.set("RAM: Unavailable")
            print(f"VDL resource monitor error: {error}")

        self.root.after(2000, self._update_resources)

    def _draw_device(self):
        self._refresh_device_information()

        canvas = self.display_canvas
        canvas.delete("all")

        width = canvas.winfo_width()
        height = canvas.winfo_height()

        if width < 10 or height < 10:
            return

        profile = self.device.profile
        self.form_factor_layout = get_form_factor_layout(
            profile.device_type
        )

        # Virtual screen geometry follows the selected form factor.
        layout = self.form_factor_layout

        screen_width = layout.frame_width - (layout.screen_inset_x * 2)
        screen_height = screen_width / layout.aspect_ratio

        frame_width = layout.frame_width
        frame_height = screen_height + layout.frame_padding

        scale = min(
            (width - 40) / frame_width,
            (height - 40) / frame_height,
        )
        scale = max(0.1, scale)

        scaled_frame_width = frame_width * scale
        scaled_frame_height = frame_height * scale

        left = (width - scaled_frame_width) / 2
        top = (height - scaled_frame_height) / 2

        screen_left = layout.screen_inset_x
        screen_top = layout.screen_inset_y
        self._device_layout = (
            left, top, scale, screen_height,
            screen_left, screen_top, screen_width,
        )

        def box(x, y, w, h):
            return (
                left + x * scale,
                top + y * scale,
                left + (x + w) * scale,
                top + (y + h) * scale,
            )

        # Soft shadow and outer device frame.
        canvas.create_rectangle(
            left + 7 * scale,
            top + 9 * scale,
            left + scaled_frame_width + 7 * scale,
            top + scaled_frame_height + 9 * scale,
            fill="#cbd3e0",
            outline="",
        )

        canvas.create_rectangle(
            *box(0, 0, layout.frame_width, frame_height),
            fill="#202631",
            outline="#111722",
            width=max(1, int(2 * scale)),
        )

        # Screen surface follows the selected form factor.
        canvas.create_rectangle(
            *box(screen_left, screen_top, screen_width, screen_height),
            fill="#f4f7fc",
            outline="",
        )

        if self.device.state.value == "running":
            if self.runtime.state.value == "app":
                self._draw_app_screen(
                    canvas, box, scale, screen_height
                )
            else:
                if self.form_factor_layout.device_type == "phone":
                    self._draw_home_screen(
                        canvas, box, scale, screen_height
                    )
                else:
                    self._draw_alternative_home_screen(
                        canvas, box, scale, screen_height
                    )
        elif self.device.state.value == "paused":
            self._draw_paused_screen(canvas, box, scale, screen_height)
        else:
            self._draw_stopped_screen(canvas, box, scale, screen_height)

        # Phone-only physical details.
        if layout.device_type == "phone":
            canvas.create_rectangle(
                *box(145, 17, 70, 5),
                fill="#080b10",
                outline="",
            )
            canvas.create_oval(
                *box(224, 15, 9, 9),
                fill="#39475b",
                outline="",
            )
            canvas.create_rectangle(
                *box(145, screen_top + screen_height + 12, 70, 4),
                fill="#8993a4",
                outline="",
            )

    def _draw_status_bar(self, canvas, box, scale):
        canvas.create_rectangle(
            *box(24, 48, 312, 29),
            fill="#f4f7fc",
            outline="",
        )

        canvas.create_text(
            box(38, 53, 45, 20)[0],
            box(38, 53, 45, 20)[1],
            text=self.clock_text.get(),
            anchor="nw",
            fill="#263653",
            font=("Arial", max(7, int(10 * scale)), "bold"),
        )

        canvas.create_text(
            box(300, 53, 28, 20)[0],
            box(300, 53, 28, 20)[1],
            text="●  ▰",
            anchor="nw",
            fill="#263653",
            font=("Arial", max(6, int(8 * scale))),
        )

    def _home_app_grid_position(self, index, screen_height):
        """Return consistent icon coordinates for the home-screen grid."""
        column = index % 3
        row = index // 3

        icon_x = 52 + column * 104
        icon_y = 48 + screen_height * 0.46 + row * 82

        return icon_x, icon_y

    def _draw_home_screen(self, canvas, box, scale, screen_height):
        """Draw the guest operating system home screen and its apps."""
        self._draw_status_bar(canvas, box, scale)

        screen = self.runtime.current_screen
        title = screen.title if screen else self.runtime.manifest["display_name"]

        center_y = 48 + screen_height * 0.32

        canvas.create_text(
            *box(180, center_y, 0, 0)[:2],
            text=title,
            fill="#263653",
            font=("Arial", max(15, int(23 * scale)), "bold"),
        )

        canvas.create_text(
            *box(180, center_y + 34, 0, 0)[:2],
            text="Your operating system is ready",
            fill="#65738a",
            font=("Arial", max(7, int(9 * scale))),
        )

        apps = self.runtime.get_available_apps()

        for index, app in enumerate(apps):
            icon_x, icon_y = self._home_app_grid_position(
                index, screen_height
            )

            canvas.create_rectangle(
                *box(icon_x, icon_y, 48, 48),
                fill="#dce6f7",
                outline="",
            )

            canvas.create_text(
                *box(icon_x + 24, icon_y + 24, 0, 0)[:2],
                text=app["name"][:1].upper(),
                fill="#4977bd",
                font=("Arial", max(10, int(15 * scale)), "bold"),
            )

            canvas.create_text(
                *box(icon_x + 24, icon_y + 59, 0, 0)[:2],
                text=app["name"],
                width=96 * scale,
                fill="#263653",
                font=("Arial", max(6, int(8 * scale))),
            )

    def _draw_alternative_home_screen(self, canvas, box, scale, screen_height):
        """Draw a form-factor-specific home screen outside the phone layout."""
        layout = self.form_factor_layout
        device_type = layout.device_type
        screen_width = layout.frame_width - (layout.screen_inset_x * 2)
        screen_left = layout.screen_inset_x
        screen_top = layout.screen_inset_y
        screen_right = screen_left + screen_width

        canvas.create_rectangle(
            *box(screen_left, screen_top, screen_width, screen_height),
            fill="#edf2f9",
            outline="",
        )

        apps = self.runtime.get_available_apps()
        screen = self.runtime.current_screen
        title = screen.title if screen else self.runtime.manifest["display_name"]

        if device_type == "tablet":
            background = "#e9eff8"
            columns = 4
            tile_size = 58
            tile_gap = 24
            heading = "Tablet Home"
        elif device_type in ("laptop", "workstation"):
            background = "#dce6f3" if device_type == "laptop" else "#d8e0ec"
            columns = 5 if device_type == "workstation" else 4
            tile_size = 58
            tile_gap = 28
            heading = "Desktop Workspace"
        elif device_type == "television":
            background = "#151d2c"
            columns = 3
            tile_size = 76
            tile_gap = 24
            heading = "Entertainment"
        else:
            background = "#171d2b"
            columns = 3
            tile_size = 76
            tile_gap = 24
            heading = "Game Hub"

        canvas.create_rectangle(
            *box(screen_left, screen_top, screen_width, screen_height),
            fill=background,
            outline="",
        )

        dark = device_type in ("television", "console")
        foreground = "#ffffff" if dark else "#263653"
        secondary = "#c3ccda" if dark else "#65738a"

        canvas.create_text(
            *box(screen_left + 24, screen_top + 22, 0, 0)[:2],
            text=heading,
            anchor="nw",
            fill=foreground,
            font=("Arial", max(12, int(19 * scale)), "bold"),
        )

        canvas.create_text(
            *box(screen_right - 18, screen_top + 25, 0, 0)[:2],
            text=self.clock_text.get(),
            anchor="ne",
            fill=secondary,
            font=("Arial", max(7, int(10 * scale))),
        )

        canvas.create_text(
            *box(screen_left + 24, screen_top + 55, 0, 0)[:2],
            text=title,
            anchor="nw",
            fill=secondary,
            font=("Arial", max(8, int(11 * scale))),
        )

        available_width = screen_width - 48
        total_width = columns * tile_size + (columns - 1) * tile_gap
        start_x = screen_left + max(12, (available_width - total_width) / 2)
        start_y = screen_top + 100

        for index, app in enumerate(apps):
            column = index % columns
            row = index // columns
            x = start_x + column * (tile_size + tile_gap)
            y = start_y + row * (tile_size + 42)

            tile_fill = "#34435c" if dark else "#d5e2f5"
            accent = "#83b6ff" if dark else "#4977bd"

            canvas.create_rectangle(
                *box(x, y, tile_size, tile_size),
                fill=tile_fill,
                outline="",
            )

            canvas.create_text(
                *box(x + tile_size / 2, y + tile_size / 2, 0, 0)[:2],
                text=app["name"][:1].upper(),
                fill=accent,
                font=("Arial", max(14, int(22 * scale)), "bold"),
            )

            canvas.create_text(
                *box(x + tile_size / 2, y + tile_size + 14, 0, 0)[:2],
                text=app["name"],
                fill=foreground,
                font=("Arial", max(7, int(9 * scale))),
            )

        if device_type in ("laptop", "workstation"):
            bar_height = 28
            bar_y = screen_top + screen_height - bar_height
            canvas.create_rectangle(
                *box(screen_left, bar_y, screen_width, bar_height),
                fill="#25334a",
                outline="",
            )
            canvas.create_text(
                *box(screen_left + 14, bar_y + 7, 0, 0)[:2],
                text="VDL  |  Applications  |  Workspace",
                anchor="nw",
                fill="#ffffff",
                font=("Arial", max(7, int(9 * scale))),
            )


    def _alternative_home_app_position(self, index, screen_height):
        """Return the center-independent app tile origin for alternative layouts."""
        layout = self.form_factor_layout
        device_type = layout.device_type
        screen_width = layout.frame_width - (layout.screen_inset_x * 2)
        columns = 4 if device_type in ("tablet", "laptop") else (
            5 if device_type == "workstation" else 3
        )
        tile_size = 58 if device_type in (
            "tablet", "laptop", "workstation"
        ) else 76
        tile_gap = 28 if tile_size == 58 else 24
        total_width = columns * tile_size + (columns - 1) * tile_gap
        start_x = layout.screen_inset_x + max(
            12, (screen_width - 48 - total_width) / 2
        )
        start_y = layout.screen_inset_y + 100
        column = index % columns
        row = index // columns
        return (
            start_x + column * (tile_size + tile_gap),
            start_y + row * (tile_size + 42),
            tile_size,
        )

    def _draw_app_screen(self, canvas, box, scale, screen_height):
        """Draw the currently open guest application."""
        self._draw_status_bar(canvas, box, scale)

        screen = self.runtime.current_screen
        if screen is None:
            return

        if self.runtime.current_app == "settings":
            if self.form_factor_layout.device_type == "phone":
                self._draw_settings_screen(
                    canvas, box, scale, screen_height
                )
            else:
                self._draw_alternative_settings_screen(
                    canvas, box, scale, screen_height
                )
            return

        if self.runtime.current_app == "files":
            if self.form_factor_layout.device_type == "phone":
                self._draw_files_screen(
                    canvas, box, scale, screen_height
                )
            else:
                self._draw_alternative_files_screen(
                    canvas, box, scale, screen_height
                )
            return

        canvas.create_text(
            *box(180, 48 + screen_height * 0.25, 0, 0)[:2],
            text=screen.title,
            fill="#263653",
            font=("Arial", max(16, int(23 * scale)), "bold"),
        )

        canvas.create_text(
            *box(180, 48 + screen_height * 0.40, 0, 0)[:2],
            text=screen.content,
            width=260 * scale,
            justify="center",
            fill="#65738a",
            font=("Arial", max(8, int(11 * scale))),
        )

        self._draw_home_button(canvas, box, scale, screen_height)

    def _draw_alternative_files_screen(
        self, canvas, box, scale, screen_height
    ):
        """Draw Files with a compact layout for non-phone devices."""
        (
            _left, _top, _scale, _height,
            screen_left, screen_top, screen_width,
        ) = self._device_layout

        x0 = screen_left
        width = screen_width
        pad = 8
        gap = 5

        def button(x, y, w, h, label, danger=False):
            canvas.create_rectangle(
                *box(x, y, w, h),
                fill="#f7e9eb" if danger else "#e8eef8",
                outline="#c98d96" if danger else "#cbd6e8",
            )
            canvas.create_text(
                *box(x + w / 2, y + h / 2, 0, 0)[:2],
                text=label,
                fill="#a34e58" if danger else "#29466f",
                font=("Arial", max(6, int(7 * scale)), "bold"),
            )

        canvas.create_text(
            *box(x0 + pad, screen_top + 25, 0, 0)[:2],
            text="Files",
            anchor="w",
            fill="#263653",
            font=("Arial", max(13, int(18 * scale)), "bold"),
        )

        path_label = self.files_current_path or "/"
        max_path = max(18, int(width / 8))
        if len(path_label) > max_path:
            path_label = "..." + path_label[-(max_path - 3):]

        canvas.create_text(
            *box(x0 + pad, screen_top + 45, 0, 0)[:2],
            text=path_label,
            anchor="w",
            fill="#65738a",
            font=("Arial", max(6, int(8 * scale))),
        )

        # Navigation and creation row.
        row_y = screen_top + 56
        usable = width - 2 * pad - 2 * gap
        up_w = usable * 0.18
        other_w = (usable - up_w) / 2

        button(x0 + pad, row_y, up_w, 25, "UP")
        folder_x = x0 + pad + up_w + gap
        button(folder_x, row_y, other_w, 25, "NEW FOLDER")
        file_x = folder_x + other_w + gap
        button(file_x, row_y, other_w, 25, "NEW FILE")

        # Clipboard and selection row.
        row_y = screen_top + 85
        control_w = (usable - 2 * gap) / 3

        if self.files_selection_mode:
            labels = [
                ("COPY", self._files_queue_selection),
                ("CUT", self._files_queue_selection),
                ("DELETE", self._files_delete_selection),
                ("CANCEL", None),
            ]
            item_w = (usable - 3 * gap) / 4
            for index, (label, _action) in enumerate(labels):
                button(
                    x0 + pad + index * (item_w + gap),
                    row_y, item_w, 24, label,
                    danger=(label == "DELETE"),
                )
        else:
            labels = ["PASTE", "CLEAR", "SELECT"]
            for index, label in enumerate(labels):
                button(
                    x0 + pad + index * (control_w + gap),
                    row_y, control_w, 24, label,
                    danger=(label == "CLEAR"),
                )

        # Search and filter row.
        row_y = screen_top + 114
        search_w = usable * 0.58
        clear_w = max(25, usable * 0.08)
        filter_w = usable - search_w - clear_w - 2 * gap

        search_label = (
            "SEARCH: " + self.files_search_query[:14]
            if self.files_search_query else "SEARCH FILES"
        )
        button(x0 + pad, row_y, search_w, 24, search_label)
        clear_x = x0 + pad + search_w + gap
        button(clear_x, row_y, clear_w, 24, "X", danger=True)
        filter_x = clear_x + clear_w + gap
        button(
            filter_x, row_y, filter_w, 24,
            self._files_filter_label(),
        )

        # Storage summary.
        try:
            storage = self.runtime.get_storage_information()
            used_mb = storage["used_bytes"] / (1024 * 1024)
            capacity_mb = storage["capacity_bytes"] / (1024 * 1024)
            percent = storage["usage_percent"]
            storage_text = (
                f"{used_mb:.0f} / {capacity_mb:.0f} MB used "
                f"({percent:.0f}%)"
            )
        except Exception:
            storage_text = "Storage information unavailable"

        list_start = screen_top + 166
        canvas.create_text(
            *box(x0 + pad, list_start - 10, 0, 0)[:2],
            text=storage_text,
            anchor="w",
            fill="#65738a",
            font=("Arial", max(5, int(7 * scale))),
        )

        home_y = screen_top + screen_height - 31
        pager_y = home_y - 25
        available_height = max(28, pager_y - list_start - 4)

        entries = self._files_get_visible_entries()
        visible_count = max(
            1, min(4, int(available_height // 34))
        )
        row_height = max(
            27, min(36, int(available_height / visible_count))
        )

        total_pages = max(
            1, (len(entries) + visible_count - 1) // visible_count
        )
        current_page = min(
            total_pages,
            self.files_scroll_offset // visible_count + 1,
        )

        page_entries = entries[
            self.files_scroll_offset:
            self.files_scroll_offset + visible_count
        ]

        action_width = min(184, usable * 0.43)
        action_start = x0 + width - pad - action_width
        action_button_width = action_width / 4

        if not entries:
            canvas.create_text(
                *box(x0 + width / 2, list_start + 20, 0, 0)[:2],
                text="This folder is empty.",
                fill="#8793a8",
                font=("Arial", max(7, int(9 * scale))),
            )

        for index, entry in enumerate(page_entries):
            row_y = list_start + index * row_height
            child_path = self._files_child_path(entry["name"])
            selected = child_path in self.files_selected_paths

            canvas.create_rectangle(
                *box(x0 + pad, row_y, usable, row_height - 3),
                fill="#dce8fa" if selected else (
                    "#f0f3f9" if index % 2 == 0 else "#f8f9fc"
                ),
                outline="#819bd2" if selected else "",
            )

            symbol = "▰" if entry["type"] == "folder" else "▤"
            canvas.create_text(
                *box(x0 + pad + 9, row_y + (row_height - 3) / 2, 0, 0)[:2],
                text=symbol,
                fill="#819bd2",
                font=("Arial", max(8, int(10 * scale)), "bold"),
            )

            name = entry["name"]
            max_chars = max(8, int((action_start - x0 - 38) / 7))
            if len(name) > max_chars:
                name = name[:max_chars - 3] + "..."

            canvas.create_text(
                *box(x0 + pad + 23, row_y + (row_height - 3) / 2, 0, 0)[:2],
                text=name,
                anchor="w",
                fill="#263653",
                font=("Arial", max(6, int(8 * scale))),
            )

            if entry["type"] in ("file", "folder"):
                for action_index, label in enumerate(
                    ("CUT", "COPY", "REN", "DEL")
                ):
                    bx = action_start + action_index * action_button_width
                    button(
                        bx, row_y + 3,
                        action_button_width - 2, row_height - 9,
                        label, danger=(label == "DEL"),
                    )

        if total_pages > 1:
            pager_button_width = min(76, width * 0.27)
            pager_button_height = 20
            pager_gap = 8
            pager_total_width = pager_button_width * 2 + pager_gap
            pager_start_x = x0 + (width - pager_total_width) / 2

            button(
                pager_start_x, pager_y,
                pager_button_width, pager_button_height,
                "< PREV",
            )
            button(
                pager_start_x + pager_button_width + pager_gap,
                pager_y,
                pager_button_width, pager_button_height,
                "NEXT >",
            )
            canvas.create_text(
                *box(x0 + width / 2, pager_y - 5, 0, 0)[:2],
                text=f"{current_page}/{total_pages}",
                fill="#526d9f",
                font=("Arial", max(6, int(7 * scale)), "bold"),
            )

        button(
            x0 + width * 0.35, home_y,
            width * 0.30, 23, "HOME",
        )

    def _handle_alternative_files_tap(
        self, x, y, screen_height
    ):
        """Handle Files actions using the non-phone layout."""
        (
            _left, _top, _scale, _height,
            screen_left, screen_top, screen_width,
        ) = self._device_layout

        pad = 8
        gap = 5
        width = screen_width
        usable = width - 2 * pad - 2 * gap

        home_y = screen_top + screen_height - 31
        if (
            screen_left + width * 0.35 <= x
            <= screen_left + width * 0.65
            and home_y <= y <= home_y + 23
        ):
            self.runtime.go_home()
            self._draw_device()
            return

        # Navigation and creation row.
        row_y = screen_top + 56
        up_w = usable * 0.18
        other_w = (usable - up_w) / 2

        if row_y <= y <= row_y + 25:
            if screen_left + pad <= x <= screen_left + pad + up_w:
                if self.files_current_path:
                    parts = self.files_current_path.split("/")
                    self.files_current_path = "/".join(parts[:-1])
                    self.files_search_query = ""
                    self.files_scroll_offset = 0
                    self._draw_device()
                return

            folder_x = screen_left + pad + up_w + gap
            if folder_x <= x <= folder_x + other_w:
                self._files_create_folder()
                return

            file_x = folder_x + other_w + gap
            if file_x <= x <= file_x + other_w:
                self._files_create_file()
                return

        # Clipboard / selection row.
        row_y = screen_top + 85
        if row_y <= y <= row_y + 24:
            if self.files_selection_mode:
                item_w = (usable - 3 * gap) / 4
                index = int(
                    (x - (screen_left + pad)) // (item_w + gap)
                )
                if index == 0:
                    self._files_queue_selection("copy")
                elif index == 1:
                    self._files_queue_selection("cut")
                elif index == 2:
                    self._files_delete_selection()
                elif index == 3:
                    self.files_selection_mode = False
                    self.files_selected_paths.clear()
                    self._draw_device()
                return

            item_w = (usable - 2 * gap) / 3
            index = int(
                (x - (screen_left + pad)) // (item_w + gap)
            )
            if index == 0:
                self._files_paste()
            elif index == 1:
                self._files_clear_clipboard()
            elif index == 2:
                self._files_toggle_selection_mode()
            return

        # Search and filter row.
        row_y = screen_top + 114
        if row_y <= y <= row_y + 24:
            search_w = usable * 0.58
            clear_w = max(25, usable * 0.08)
            if x <= screen_left + pad + search_w:
                self._files_search()
            elif x <= screen_left + pad + search_w + gap + clear_w:
                self._files_clear_search()
            else:
                self._files_cycle_filter()
            return

        list_start = screen_top + 166
        pager_y = home_y - 25
        available_height = max(28, pager_y - list_start - 4)

        entries = self._files_get_visible_entries()
        visible_count = max(
            1, min(4, int(available_height // 34))
        )
        row_height = max(
            27, min(36, int(available_height / visible_count))
        )
        total_pages = max(
            1, (len(entries) + visible_count - 1) // visible_count
        )

        if pager_y <= y <= pager_y + 20 and total_pages > 1:
            pager_button_width = min(76, width * 0.27)
            pager_gap = 8
            pager_total_width = pager_button_width * 2 + pager_gap
            pager_start_x = screen_left + (
                width - pager_total_width
            ) / 2

            prev_start = pager_start_x
            prev_end = prev_start + pager_button_width
            next_start = prev_end + pager_gap
            next_end = next_start + pager_button_width

            if prev_start <= x <= prev_end:
                self.files_scroll_offset = max(
                    0, self.files_scroll_offset - visible_count
                )
                self._draw_device()
                return

            if next_start <= x <= next_end:
                self.files_scroll_offset = min(
                    (total_pages - 1) * visible_count,
                    self.files_scroll_offset + visible_count,
                )
                self._draw_device()
                return

            return

        row_index = int((y - list_start) // row_height)
        if row_index < 0 or y < list_start:
            return

        entry_index = self.files_scroll_offset + row_index
        if entry_index >= len(entries):
            return

        entry = entries[entry_index]
        child_path = self._files_child_path(entry["name"])

        if self.files_selection_mode:
            self._files_toggle_selection(child_path)
            return

        action_width = min(184, usable * 0.43)
        action_start = screen_left + width - pad - action_width

        if x >= action_start and entry["type"] in ("file", "folder"):
            action_width_each = action_width / 4
            action_index = min(
                3, int((x - action_start) // action_width_each)
            )

            if action_index == 0:
                self._files_cut_entry(child_path)
            elif action_index == 1:
                self._files_copy_entry(child_path)
            elif action_index == 2:
                self._files_rename_entry(entry, child_path)
            else:
                if messagebox.askyesno(
                    "Delete",
                    f"Delete '{entry['name']}'?",
                    parent=self.root,
                ):
                    try:
                        self.runtime.delete_file(child_path)
                        self._draw_device()
                    except Exception as error:
                        messagebox.showerror(
                            "Delete failed", str(error), parent=self.root
                        )
            return

        if entry["type"] == "folder":
            self.files_current_path = child_path
            self.files_search_query = ""
            self.files_scroll_offset = 0
            self._draw_device()
        elif entry["type"] == "file":
            if child_path.lower().endswith(".vdlapp"):
                self._open_application_package(child_path)
            else:
                self._open_files_editor(child_path)

    def _draw_files_screen(self, canvas, box, scale, screen_height):
        """Draw the guest OS Files application."""
        canvas.create_text(
            *box(180, 82, 0, 0)[:2],
            text="Files",
            fill="#263653",
            font=("Arial", max(17, int(22 * scale)), "bold"),
        )

        path_label = self.files_current_path or "/"
        if len(path_label) > 30:
            path_label = "..." + path_label[-27:]

        canvas.create_text(
            *box(103, 107, 0, 0)[:2],
            text=path_label,
            anchor="w",
            fill="#65738a",
            font=("Arial", max(7, int(9 * scale))),
        )

        # Navigation and creation controls.
        controls = [
            (39, 120, 50, 31, "UP"),
            (96, 120, 108, 31, "NEW FOLDER"),
            (210, 120, 111, 31, "NEW FILE"),
        ]

        for x, y, width, height, label in controls:
            canvas.create_rectangle(
                *box(x, y, width, height),
                fill="#eaf0f9",
                outline="#d7e0ef",
            )
            canvas.create_text(
                *box(x + width / 2, y + height / 2, 0, 0)[:2],
                text=label,
                fill="#263653",
                font=("Arial", max(6, int(7 * scale)), "bold"),
            )

        # Clipboard and selection controls.
        if self.files_selection_mode:
            selection_controls = [
                (39, 156, 52, 28, "COPY"),
                (96, 156, 52, 28, "CUT"),
                (153, 156, 58, 28, "DELETE"),
                (216, 156, 58, 28, "CANCEL"),
            ]

            for x, y, width, height, label in selection_controls:
                canvas.create_rectangle(
                    *box(x, y, width, height),
                    fill="#f3e8e9" if label == "DELETE"
                    else "#dce8fa",
                    outline="#d7e0ef",
                )
                canvas.create_text(
                    *box(x + width / 2, y + height / 2, 0, 0)[:2],
                    text=label,
                    fill="#a34e58" if label == "DELETE"
                    else "#315d9e",
                    font=("Arial", max(6, int(7 * scale)), "bold"),
                )

            selected_label = f"{len(self.files_selected_paths)} selected"
            canvas.create_text(
                *box(278, 170, 43, 0)[:2],
                text=selected_label,
                anchor="w",
                fill="#5275ad",
                font=("Arial", max(5, int(6 * scale)), "bold"),
            )
        else:
            clipboard_controls = [
                (39, 156, 52, 28, "PASTE"),
                (96, 156, 52, 28, "CLEAR"),
                (153, 156, 58, 28, "SELECT"),
            ]

            for x, y, width, height, label in clipboard_controls:
                canvas.create_rectangle(
                    *box(x, y, width, height),
                    fill="#f3e8e9" if label == "CLEAR"
                    else "#dce8fa",
                    outline="#d7e0ef",
                )
                canvas.create_text(
                    *box(x + width / 2, y + height / 2, 0, 0)[:2],
                    text=label,
                    fill="#a34e58" if label == "CLEAR"
                    else "#315d9e",
                    font=("Arial", max(6, int(7 * scale)), "bold"),
                )

            if self.files_clipboard_paths:
                clipboard_label = (
                    f"{self.files_clipboard_mode.upper()}: "
                    f"{len(self.files_clipboard_paths)} items"
                )
            elif self.files_clipboard_path:
                clipboard_label = (
                    f"{self.files_clipboard_mode.upper()}: "
                    f"{self.files_clipboard_path}"
                )
            else:
                clipboard_label = "Clipboard empty"

            if len(clipboard_label) > 19:
                clipboard_label = "..." + clipboard_label[-16:]

            canvas.create_text(
                *box(213, 170, 108, 0)[:2],
                text=clipboard_label,
                anchor="w",
                fill=(
                    "#a34e58"
                    if self.files_clipboard_mode == "cut"
                    else "#5275ad"
                    if self.files_clipboard_path
                    or self.files_clipboard_paths
                    else "#8793a8"
                ),
                font=("Arial", max(6, int(7 * scale))),
            )

        try:
            storage = self.runtime.get_storage_information()
            used = storage["used_bytes"]
            capacity = storage["capacity_bytes"]
            percent = storage["usage_percent"]

            used_mb = used / (1024 * 1024)
            capacity_mb = capacity / (1024 * 1024)

            storage_text = (
                f"Storage: {used_mb:.1f} MB / "
                f"{capacity_mb:.0f} MB ({percent:.1f}%)"
            )

            canvas.create_text(
                *box(39, 193, 0, 0)[:2],
                text=storage_text,
                anchor="w",
                fill="#65738a",
                font=("Arial", max(6, int(8 * scale))),
            )

            bar_width = 282
            canvas.create_rectangle(
                *box(39, 206, bar_width, 6),
                fill="#e1e7f0",
                outline="",
            )
            canvas.create_rectangle(
                *box(
                    39, 206,
                    bar_width * min(100, max(0, percent)) / 100,
                    6,
                ),
                fill="#819bd2",
                outline="",
            )

            search_label = (
                f"SEARCH: {self.files_search_query[:12]}"
                if self.files_search_query else "SEARCH"
            )

            canvas.create_rectangle(
                *box(39, 224, 105, 27),
                fill="#e8edf7",
                outline="#aab6cc",
            )
            canvas.create_text(
                *box(91, 237, 0, 0)[:2],
                text=search_label,
                fill="#26354d",
                font=("Arial", max(6, int(8 * scale)), "bold"),
            )

            canvas.create_rectangle(
                *box(147, 224, 25, 27),
                fill="#f8e9eb",
                outline="#c98d96",
            )
            canvas.create_text(
                *box(159, 237, 0, 0)[:2],
                text="X",
                fill="#a63f50",
                font=("Arial", max(7, int(9 * scale)), "bold"),
            )

            canvas.create_rectangle(
                *box(180, 224, 141, 27),
                fill="#e8edf7",
                outline="#aab6cc",
            )
            canvas.create_text(
                *box(250, 237, 0, 0)[:2],
                text=self._files_filter_label(),
                fill="#26354d",
                font=("Arial", max(6, int(8 * scale)), "bold"),
            )

            entries = self._files_get_visible_entries()

        except Exception as error:
            canvas.create_text(
                *box(180, 260, 260, 100)[:2],
                text=f"Storage unavailable\\n{error}",
                width=260 * scale,
                justify="center",
                fill="#b34b58",
                font=("Arial", max(7, int(9 * scale))),
            )
            self._draw_home_button(
                canvas, box, scale, screen_height
            )
            return

        start_y = 260
        row_height = 36
        button_y = 48 + screen_height - 85
        pager_y = button_y - 34
        visible_count = max(
            1, int((pager_y - start_y - 5) // row_height)
        )

        total_pages = max(
            1, (len(entries) + visible_count - 1) // visible_count
        )
        current_page = min(
            total_pages,
            self.files_scroll_offset // visible_count + 1,
        )

        page_entries = entries[
            self.files_scroll_offset:
            self.files_scroll_offset + visible_count
        ]

        if not entries:
            canvas.create_text(
                *box(180, 260, 0, 0)[:2],
                text="This folder is empty.",
                fill="#8793a8",
                font=("Arial", max(8, int(10 * scale))),
            )

        for index, entry in enumerate(page_entries):
            y = start_y + index * row_height

            child_path = self._files_child_path(entry["name"])
            is_selected = child_path in self.files_selected_paths

            canvas.create_rectangle(
                *box(39, y, 282, 32),
                fill=(
                    "#dce8fa"
                    if is_selected
                    else "#f0f3f9"
                    if index % 2 == 0
                    else "#f8f9fc"
                ),
                outline="#819bd2" if is_selected else "",
            )

            if is_selected:
                canvas.create_text(
                    *box(57, y + 16, 0, 0)[:2],
                    text="✓",
                    fill="#315d9e",
                    font=("Arial", max(9, int(11 * scale)), "bold"),
                )

            if entry["type"] == "folder":
                symbol = "▰"
            elif entry["type"] == "file":
                symbol = "▤"
            else:
                symbol = "?"

            canvas.create_text(
                *box(49, y + 16, 0, 0)[:2],
                text=symbol,
                fill="#819bd2",
                font=("Arial", max(9, int(12 * scale)), "bold"),
            )

            name = entry["name"]
            if len(name) > 25:
                name = name[:22] + "..."

            canvas.create_text(
                *box(70, y + 16, 0, 0)[:2],
                text=name,
                anchor="w",
                fill="#263653",
                font=("Arial", max(7, int(8 * scale))),
            )

            if entry["type"] == "file":
                size = entry["size_bytes"]
                if size < 1024:
                    size_text = f"{size} B"
                elif size < 1024 * 1024:
                    size_text = f"{size / 1024:.1f} KB"
                else:
                    size_text = f"{size / (1024 * 1024):.1f} MB"

                canvas.create_text(
                    *box(230, y + 16, 0, 0)[:2],
                    text=size_text,
                    anchor="e",
                    fill="#8793a8",
                    font=("Arial", max(5, int(6 * scale))),
                )

            if entry["type"] in ("file", "folder"):
                canvas.create_text(
                    *box(247, y + 16, 0, 0)[:2],
                    text="✂",
                    fill="#a34e58",
                    font=("Arial", max(8, int(10 * scale)), "bold"),
                )
                canvas.create_text(
                    *box(269, y + 16, 0, 0)[:2],
                    text="⧉",
                    fill="#3978d4",
                    font=("Arial", max(8, int(10 * scale)), "bold"),
                )
                canvas.create_text(
                    *box(293, y + 16, 0, 0)[:2],
                    text="✎",
                    fill="#5275ad",
                    font=("Arial", max(8, int(10 * scale)), "bold"),
                )
                canvas.create_text(
                    *box(309, y + 16, 0, 0)[:2],
                    text="×",
                    fill="#b34b58",
                    font=("Arial", max(10, int(13 * scale)), "bold"),
                )

        if total_pages > 1:
            canvas.create_text(
                *box(180, pager_y + 12, 0, 0)[:2],
                text=f"PAGE {current_page} / {total_pages}",
                fill="#65738a",
                font=("Arial", max(6, int(7 * scale))),
            )

            canvas.create_text(
                *box(70, pager_y + 12, 0, 0)[:2],
                text="< PREV",
                fill="#526d9f",
                font=("Arial", max(6, int(7 * scale)), "bold"),
            )

            canvas.create_text(
                *box(290, pager_y + 12, 0, 0)[:2],
                text="NEXT >",
                fill="#526d9f",
                font=("Arial", max(6, int(7 * scale)), "bold"),
            )

        self._draw_home_button(
            canvas, box, scale, screen_height
        )

    def _files_filter_label(self):
        if self.files_filter_mode == "folders":
            return "FOLDERS"
        if self.files_filter_mode == "files":
            return "FILES"
        if self.files_filter_mode == "extension":
            return f"EXT: {self.files_filter_extension}"
        return "FILTER: ALL"

    def _files_search(self):
        query = simpledialog.askstring(
            "Search files",
            "Enter a filename or part of a filename. "
            "Leave blank to clear:",
            initialvalue=self.files_search_query,
            parent=self.root,
        )

        if query is None:
            return

        self.files_search_query = query.strip()
        self.files_scroll_offset = 0
        self._draw_device()

    def _files_clear_search(self):
        self.files_search_query = ""
        self.files_scroll_offset = 0
        self._draw_device()

    def _files_cycle_filter(self):
        if self.files_filter_mode == "all":
            self.files_filter_mode = "folders"

        elif self.files_filter_mode == "folders":
            self.files_filter_mode = "files"

        elif self.files_filter_mode == "files":
            extension = simpledialog.askstring(
                "Filter by extension",
                "Enter an extension, such as .txt or .py:",
                parent=self.root,
            )

            if extension is None:
                return

            extension = extension.strip().lower()

            if not extension:
                self.files_filter_mode = "all"
                self.files_filter_extension = None
            else:
                if not extension.startswith("."):
                    extension = "." + extension

                self.files_filter_mode = "extension"
                self.files_filter_extension = extension

        else:
            self.files_filter_mode = "all"
            self.files_filter_extension = None

        self.files_scroll_offset = 0
        self._draw_device()

    def _files_get_visible_entries(self):
        entries = self.runtime.list_files(self.files_current_path)

        query = self.files_search_query.casefold()

        if query:
            entries = [
                entry for entry in entries
                if query in entry["name"].casefold()
            ]

        if self.files_filter_mode == "folders":
            entries = [
                entry for entry in entries
                if entry["type"] == "folder"
            ]

        elif self.files_filter_mode == "files":
            entries = [
                entry for entry in entries
                if entry["type"] == "file"
            ]

        elif self.files_filter_mode == "extension":
            extension = self.files_filter_extension or ""

            entries = [
                entry for entry in entries
                if entry["type"] == "file"
                and entry["name"].lower().endswith(extension)
            ]

        return entries

    def _files_child_path(self, name):
        """Build a safe child path from a single filename."""
        name = name.strip()

        if (
            not name
            or name in (".", "..")
            or "/" in name
            or "\\\\" in name
            or "\\x00" in name
        ):
            raise ValueError("Enter a valid filename or folder name.")

        if self.files_current_path:
            return f"{self.files_current_path}/{name}"

        return name

    def _files_create_folder(self):
        name = simpledialog.askstring(
            "New Folder",
            "Folder name:",
            parent=self.root,
        )

        if name is None:
            return

        self.runtime.create_folder(self._files_child_path(name))
        self.files_scroll_offset = 0
        self._draw_device()

    def _files_create_file(self):
        name = simpledialog.askstring(
            "New File",
            "Filename (for example, notes.txt):",
            parent=self.root,
        )

        if name is None:
            return

        file_path = self._files_child_path(name)
        self.runtime.write_file(file_path, "")
        self._open_files_editor(file_path)
        self._draw_device()

    def _open_application_package(self, file_path):
        """Install a validated VDL application package from virtual storage."""
        if not messagebox.askyesno(
            "Install application",
            f"Install the application package '{file_path}'?",
            parent=self.root,
        ):
            return

        try:
            package_data = self.runtime.read_bytes(file_path)
            application = self.runtime.install_application(package_data)

            app_name = (
                application.get("name", "Application")
                if isinstance(application, dict)
                else "Application"
            )

            messagebox.showinfo(
                "Application installed",
                f"{app_name} was installed successfully. "
                "It is now registered with the virtual device.",
                parent=self.root,
            )

            self._draw_device()

        except Exception as error:
            messagebox.showerror(
                "Installation failed",
                str(error),
                parent=self.root,
            )

    def _open_files_editor(self, file_path):
        """Open a text editor with a prominent save toolbar."""
        content = self.runtime.read_file(file_path)

        editor = tk.Toplevel(self.root)
        editor.title(f"VDL Files - {file_path}")
        editor.geometry("560x440")
        editor.minsize(360, 260)

        toolbar = ttk.Frame(editor)
        toolbar.pack(fill="x", padx=10, pady=10)

        status_text = tk.StringVar(value="Ready")

        text_widget = tk.Text(
            editor,
            wrap="word",
            undo=True,
            font=("DejaVu Sans Mono", 10),
        )
        text_widget.pack(
            fill="both",
            expand=True,
            padx=10,
            pady=(0, 5),
        )
        text_widget.insert("1.0", content)

        def save_file():
            try:
                updated_content = text_widget.get("1.0", "end-1c")
                self.runtime.write_file(file_path, updated_content)

                status_text.set("Saved successfully")
                editor.title(f"VDL Files - {file_path} (Saved)")

            except Exception as error:
                status_text.set("Save failed")
                messagebox.showerror(
                    "Save failed",
                    str(error),
                    parent=editor,
                )

        ttk.Button(
            toolbar,
            text="SAVE",
            command=save_file,
        ).pack(side="left")

        ttk.Button(
            toolbar,
            text="CLOSE",
            command=editor.destroy,
        ).pack(side="left", padx=6)

        ttk.Label(
            toolbar,
            textvariable=status_text,
        ).pack(side="right")

        text_widget.bind(
            "<Control-s>",
            lambda event: (save_file(), "break")[1],
        )

        text_widget.focus_set()

    def _files_rename_entry(self, entry, child_path):
        """Prompt for a new name and rename a Files app item."""
        new_name = simpledialog.askstring(
            "Rename",
            f"Enter a new name for '{entry['name']}':",
            initialvalue=entry["name"],
            parent=self.root,
        )

        if new_name is None:
            return

        try:
            self.runtime.rename_file(child_path, new_name)
            self.files_scroll_offset = 0
            self._draw_device()
        except Exception as error:
            messagebox.showerror(
                "Rename failed", str(error), parent=self.root
            )

    def _files_toggle_selection_mode(self):
        """Enter or leave multi-select mode."""
        self.files_selection_mode = not self.files_selection_mode
        self.files_selected_paths.clear()
        self._draw_device()

    def _files_toggle_selection(self, child_path):
        """Toggle one file or folder in the current selection."""
        if child_path in self.files_selected_paths:
            self.files_selected_paths.remove(child_path)
        else:
            self.files_selected_paths.add(child_path)
        self._draw_device()

    def _files_queue_selection(self, mode):
        """Queue selected items for a bulk copy or move."""
        if not self.files_selected_paths:
            messagebox.showinfo(
                "Selection",
                "Select at least one file or folder first.",
                parent=self.root,
            )
            return

        self.files_clipboard_path = None
        self.files_clipboard_paths = sorted(
            self.files_selected_paths
        )
        self.files_clipboard_mode = mode
        self.files_selected_paths.clear()
        self.files_selection_mode = False
        self._draw_device()

    def _files_delete_selection(self):
        """Delete all selected items after confirmation."""
        if not self.files_selected_paths:
            messagebox.showinfo(
                "Selection",
                "Select at least one file or folder first.",
                parent=self.root,
            )
            return

        count = len(self.files_selected_paths)
        if not messagebox.askyesno(
            "Delete selected items",
            f"Delete {count} selected item(s)? This cannot be undone.",
            parent=self.root,
        ):
            return

        failures = []
        for item_path in sorted(
            self.files_selected_paths,
            key=lambda value: value.count("/"),
            reverse=True,
        ):
            try:
                self.runtime.delete_file(item_path, recursive=True)
            except Exception as error:
                failures.append(f"{item_path}: {error}")

        self.files_selected_paths.clear()
        self.files_selection_mode = False
        self.files_scroll_offset = 0
        self._draw_device()

        if failures:
            messagebox.showwarning(
                "Some items could not be deleted",
                "\\n".join(failures),
                parent=self.root,
            )
        else:
            messagebox.showinfo(
                "Delete complete",
                f"Deleted {count} item(s).",
                parent=self.root,
            )

    def _files_copy_entry(self, child_path):
        """Place an item on the clipboard in copy mode."""
        self.files_clipboard_path = child_path
        self.files_clipboard_paths = []
        self.files_clipboard_mode = "copy"
        self._draw_device()

    def _files_cut_entry(self, child_path):
        """Place an item on the clipboard in move mode."""
        self.files_clipboard_path = child_path
        self.files_clipboard_paths = []
        self.files_clipboard_mode = "cut"
        self._draw_device()

    def _files_paste(self):
        """Copy or move the clipboard item into the current folder."""
        if not self.files_clipboard_path and not self.files_clipboard_paths:
            messagebox.showinfo(
                "Clipboard",
                "Copy or cut a file or folder first.",
                parent=self.root,
            )
            return

        mode = self.files_clipboard_mode

        if self.files_clipboard_paths:
            remaining = []
            completed = []

            for source_path in self.files_clipboard_paths:
                item_name = source_path.rsplit("/", 1)[-1]
                destination = self._files_child_path(item_name)

                try:
                    if mode == "cut":
                        self.runtime.move_file(source_path, destination)
                    else:
                        self.runtime.copy_file(source_path, destination)
                    completed.append(item_name)
                except Exception as error:
                    remaining.append(source_path)
                    completed_error = f"{item_name}: {error}"
                    print(completed_error)

            self.files_clipboard_paths = remaining
            if not remaining:
                self.files_clipboard_mode = None

            self.files_scroll_offset = 0
            self._draw_device()

            summary = (
                f"Completed: {len(completed)}\\n"
                f"Failed: {len(remaining)}"
            )
            if remaining:
                summary += (
                    "\\n\\nItems still on clipboard:\\n"
                    + "\\n".join(
                        item.rsplit("/", 1)[-1]
                        for item in remaining
                    )
                )
                messagebox.showwarning(
                    "Paste partially completed",
                    summary,
                    parent=self.root,
                )
            else:
                messagebox.showinfo(
                    "Paste complete",
                    summary,
                    parent=self.root,
                )
            return

        item_name = self.files_clipboard_path.rsplit("/", 1)[-1]
        destination = self._files_child_path(item_name)

        try:
            if mode == "cut":
                self.runtime.move_file(
                    self.files_clipboard_path,
                    destination,
                )
                action = "Moved"
            else:
                self.runtime.copy_file(
                    self.files_clipboard_path,
                    destination,
                )
                action = "Copied"

            # Clear only after a successful operation.
            self.files_clipboard_path = None
            self.files_clipboard_mode = None
            self.files_scroll_offset = 0
            self._draw_device()

            messagebox.showinfo(
                "Paste complete",
                f"{action} '{item_name}' successfully.",
                parent=self.root,
            )
        except Exception as error:
            messagebox.showerror(
                "Paste failed",
                str(error),
                parent=self.root,
            )

    def _files_clear_clipboard(self):
        """Cancel the pending copy or cut operation."""
        self.files_clipboard_path = None
        self.files_clipboard_paths = []
        self.files_clipboard_mode = None
        self._draw_device()

    def _handle_files_tap(self, x, y, screen_height):
        """Handle navigation and actions inside the Files app."""
        button_y = 48 + screen_height - 85

        if 105 <= x <= 255 and button_y <= y <= button_y + 42:
            self.runtime.go_home()
            self._draw_device()
            return

        if 39 <= x <= 89 and 120 <= y <= 151:
            if self.files_current_path:
                parts = self.files_current_path.split("/")
                self.files_current_path = "/".join(parts[:-1])
                self.files_search_query = ""
                self.files_scroll_offset = 0
                self._draw_device()
            return

        if 96 <= x <= 204 and 120 <= y <= 151:
            self._files_create_folder()
            return

        if 210 <= x <= 321 and 120 <= y <= 151:
            self._files_create_file()
            return

        if 156 <= y <= 184:
            if self.files_selection_mode:
                if 39 <= x <= 91:
                    self._files_queue_selection("copy")
                elif 96 <= x <= 148:
                    self._files_queue_selection("cut")
                elif 153 <= x <= 211:
                    self._files_delete_selection()
                elif 216 <= x <= 274:
                    self.files_selection_mode = False
                    self.files_selected_paths.clear()
                    self._draw_device()
                return

            if 39 <= x <= 91:
                self._files_paste()
                return
            if 96 <= x <= 148:
                self._files_clear_clipboard()
                return
            if 153 <= x <= 211:
                self._files_toggle_selection_mode()
                return

        if 224 <= y <= 251:
            if 39 <= x <= 145:
                self._files_search()
                return

            if 147 <= x <= 172:
                self._files_clear_search()
                return

            if 180 <= x <= 321:
                self._files_cycle_filter()
                return

        start_y = 260
        row_height = 36
        pager_y = button_y - 34

        entries = self._files_get_visible_entries()
        visible_count = max(
            1, int((pager_y - start_y - 5) // row_height)
        )

        total_pages = max(
            1, (len(entries) + visible_count - 1) // visible_count
        )

        if pager_y <= y <= pager_y + 24 and total_pages > 1:
            if x < 125:
                self.files_scroll_offset = max(
                    0, self.files_scroll_offset - visible_count
                )
            elif x > 235:
                self.files_scroll_offset = min(
                    (total_pages - 1) * visible_count,
                    self.files_scroll_offset + visible_count,
                )

            self._draw_device()
            return

        row_index = int((y - start_y) // row_height)

        if row_index < 0 or y < start_y:
            return

        entry_index = self.files_scroll_offset + row_index

        if entry_index >= len(entries):
            return

        entry = entries[entry_index]
        child_path = self._files_child_path(entry["name"])

        if self.files_selection_mode:
            self._files_toggle_selection(child_path)
            return

        # Cut control beside the item name.
        if 236 <= x < 258:
            self._files_cut_entry(child_path)
            return

        # Copy control beside the item name.
        if 258 <= x < 280:
            self._files_copy_entry(child_path)
            return

        # Rename control beside the item name.
        if 280 <= x < 302:
            self._files_rename_entry(entry, child_path)
            return

        # Delete control at the far right of a row.
        if x >= 302:
            if messagebox.askyesno(
                "Delete",
                f"Delete '{entry['name']}'?",
                parent=self.root,
            ):
                try:
                    self.runtime.delete_file(child_path)
                    self._draw_device()
                except Exception as error:
                    messagebox.showerror(
                        "Delete failed", str(error), parent=self.root
                    )
            return

        if entry["type"] == "folder":
            self.files_current_path = child_path
            self.files_search_query = ""
            self.files_scroll_offset = 0
            self._draw_device()
        elif entry["type"] == "file":
            if child_path.lower().endswith(".vdlapp"):
                self._open_application_package(child_path)
            else:
                self._open_files_editor(child_path)

    def _draw_alternative_settings_screen(
        self, canvas, box, scale, screen_height
    ):
        """Draw Settings using the active non-phone screen dimensions."""
        layout = self.form_factor_layout
        left = layout.screen_inset_x
        top = layout.screen_inset_y
        width = layout.frame_width - 2 * left
        right = left + width

        foreground = "#263653"
        muted = "#718096"
        panel = "#eaf0f9"

        canvas.create_text(
            *box(left + 18, top + 20, 0, 0)[:2],
            text="Settings",
            anchor="nw",
            fill=foreground,
            font=("Arial", max(12, int(19 * scale)), "bold"),
        )

        # Identity cards.
        identity_y = top + 52
        identity_gap = 10
        identity_width = (width - 36 - identity_gap) / 2

        for index, (label, value) in enumerate((
            ("DEVICE NAME", self.device.profile.name),
            ("DEVICE TYPE • TAP TO CHANGE",
             self.device.profile.device_type.title()),
        )):
            card_x = left + 18 + index * (identity_width + identity_gap)
            canvas.create_rectangle(
                *box(card_x, identity_y, identity_width, 43),
                fill=panel, outline="",
            )
            canvas.create_text(
                *box(card_x + 9, identity_y + 7, 0, 0)[:2],
                text=label, anchor="nw", fill=muted,
                font=("Arial", max(6, int(7 * scale)), "bold"),
            )
            canvas.create_text(
                *box(card_x + 9, identity_y + 25, 0, 0)[:2],
                text=value, anchor="nw", fill=foreground,
                font=("Arial", max(7, int(9 * scale)), "bold"),
            )

        profile = self.device.profile
        rows = (
            ("DISPLAY", f"{profile.screen_width} × {profile.screen_height}", "display"),
            ("MEMORY", f"{profile.ram_mb} MB", "ram_mb"),
            ("PROCESSOR", f"{profile.cpu_cores} cores", "cpu_cores"),
            ("STORAGE", f"{profile.storage_mb} MB", "storage_mb"),
        )

        grid_y = identity_y + 55
        grid_gap_x = 10
        grid_gap_y = 8
        card_width = (width - 36 - grid_gap_x) / 2
        card_height = 48

        for index, (label, value, setting_id) in enumerate(rows):
            column = index % 2
            row = index // 2
            card_x = left + 18 + column * (card_width + grid_gap_x)
            card_y = grid_y + row * (card_height + grid_gap_y)

            canvas.create_rectangle(
                *box(card_x, card_y, card_width, card_height),
                fill=panel, outline="",
            )
            canvas.create_text(
                *box(card_x + 9, card_y + 8, 0, 0)[:2],
                text=label, anchor="nw", fill=muted,
                font=("Arial", max(6, int(7 * scale)), "bold"),
            )
            canvas.create_text(
                *box(card_x + 9, card_y + 28, 0, 0)[:2],
                text=value, anchor="nw", fill=foreground,
                font=("Arial", max(7, int(8 * scale)), "bold"),
            )

            button_size = 22
            minus_x = card_x + card_width - 53
            plus_x = card_x + card_width - 27
            for button_x, symbol in (
                (minus_x, "−"), (plus_x, "+")
            ):
                canvas.create_rectangle(
                    *box(button_x, card_y + 13, button_size, button_size),
                    fill="#d4e1f5", outline="",
                )
                canvas.create_text(
                    *box(button_x + button_size / 2,
                         card_y + 24, 0, 0)[:2],
                    text=symbol, fill="#315f9f",
                    font=("Arial", max(9, int(12 * scale)), "bold"),
                )

        # Three distinct bottom actions: Save, Reset and Home.
        button_y = top + screen_height - 42
        button_gap = 8
        button_width = (width - 36 - 2 * button_gap) / 3
        actions = (
            ("SAVE", "#398d70"),
            ("RESET", "#d49a36"),
            ("HOME", "#3978d4"),
        )
        for index, (label, color) in enumerate(actions):
            button_x = left + 18 + index * (button_width + button_gap)
            canvas.create_rectangle(
                *box(button_x, button_y, button_width, 30),
                fill=color, outline="",
            )
            canvas.create_text(
                *box(button_x + button_width / 2,
                     button_y + 15, 0, 0)[:2],
                text=label, fill="white",
                font=("Arial", max(7, int(9 * scale)), "bold"),
            )

    def _draw_settings_screen(self, canvas, box, scale, screen_height):
        """Display editable device identity and virtual hardware."""

        canvas.create_text(
            *box(180, 83, 0, 0)[:2],
            text="Settings",
            fill="#263653",
            font=("Arial", max(17, int(22 * scale)), "bold"),
        )

        canvas.create_text(
            *box(180, 108, 0, 0)[:2],
            text="Device identity",
            fill="#77839a",
            font=("Arial", max(7, int(9 * scale))),
        )

        # Editable device name.
        canvas.create_rectangle(
            *box(39, 125, 282, 48),
            fill="#eaf0f9",
            outline="",
        )
        canvas.create_text(
            *box(50, 136, 0, 0)[:2],
            text="DEVICE NAME",
            anchor="nw",
            fill="#77839a",
            font=("Arial", max(6, int(7 * scale)), "bold"),
        )
        canvas.create_text(
            *box(50, 157, 0, 0)[:2],
            text=self.device.profile.name,
            anchor="nw",
            fill="#263653",
            font=("Arial", max(7, int(9 * scale)), "bold"),
        )

        # Device type selector.
        canvas.create_rectangle(
            *box(39, 181, 282, 48),
            fill="#eaf0f9",
            outline="",
        )
        canvas.create_text(
            *box(50, 192, 0, 0)[:2],
            text="DEVICE TYPE • TAP TO CHANGE",
            anchor="nw",
            fill="#77839a",
            font=("Arial", max(6, int(7 * scale)), "bold"),
        )
        canvas.create_text(
            *box(50, 213, 0, 0)[:2],
            text=self.device.profile.device_type.title(),
            anchor="nw",
            fill="#263653",
            font=("Arial", max(7, int(9 * scale)), "bold"),
        )

        canvas.create_text(
            *box(50, 248, 0, 0)[:2],
            text="VIRTUAL HARDWARE",
            anchor="nw",
            fill="#77839a",
            font=("Arial", max(7, int(8 * scale)), "bold"),
        )

        profile = self.device.profile

        rows = [
            ("DISPLAY", f"{profile.screen_width} × {profile.screen_height}", "display"),
            ("MEMORY", f"{profile.ram_mb} MB", "ram_mb"),
            ("PROCESSOR", f"{profile.cpu_cores} cores", "cpu_cores"),
            ("STORAGE", f"{profile.storage_mb} MB", "storage_mb"),
        ]

        row_y = 260
        row_height = 56

        for label, value, setting_id in rows:
            canvas.create_rectangle(
                *box(39, row_y, 282, 50),
                fill="#eaf0f9",
                outline="",
            )

            canvas.create_text(
                *box(50, row_y + 9, 0, 0)[:2],
                text=label,
                anchor="nw",
                fill="#77839a",
                font=("Arial", max(6, int(7 * scale)), "bold"),
            )

            canvas.create_text(
                *box(50, row_y + 29, 0, 0)[:2],
                text=value,
                anchor="nw",
                fill="#263653",
                font=("Arial", max(7, int(8 * scale)), "bold"),
            )

            for button_x, symbol in ((220, "−"), (274, "+")):
                canvas.create_rectangle(
                    *box(button_x, row_y + 10, 28, 30),
                    fill="#d4e1f5",
                    outline="",
                )
                canvas.create_text(
                    *box(button_x + 14, row_y + 25, 0, 0)[:2],
                    text=symbol,
                    fill="#315f9f",
                    font=("Arial", max(10, int(14 * scale)), "bold"),
                )

            row_y += row_height

        for button_x, label, color in (
            (39, "SAVE", "#398d70"),
            (196, "RESET", "#d49a36"),
        ):
            canvas.create_rectangle(
                *box(button_x, 500, 125, 42),
                fill=color,
                outline="",
            )
            canvas.create_text(
                *box(button_x + 62, 521, 0, 0)[:2],
                text=label,
                fill="white",
                font=("Arial", max(8, int(10 * scale)), "bold"),
            )

        self._draw_home_button(canvas, box, scale, screen_height)

    def _format_device_specs(self):
        profile = self.device.profile
        information = self.runtime.get_device_information(profile)

        runtime_state = self.runtime.state.value.upper()
        current_app = self.runtime.current_app or "None"

        return (
            f"Device ID: {profile.device_id}\\n"
            f"Display: {information['resolution']}\\n"
            f"Memory: {information['memory']}\\n"
            f"Processor: {information['cpu']}\\n"
            f"Storage: {information['storage']}\\n"
            f"\\n"
            f"Operating System: {information['os_name']}\\n"
            f"OS Version: {information['os_version']}\\n"
            f"\\n"
            f"Runtime State: {runtime_state}\\n"
            f"Current App: {current_app}"
        )

    def _refresh_device_information(self):
        self.device_name_text.set(self.device.name)
        self.device_type_text.set(
            self.device.profile.device_type.title()
        )
        self.device_specs_text.set(self._format_device_specs())

    def _rename_device(self):
        current_name = self.device.profile.name

        new_name = simpledialog.askstring(
            "Rename device",
            "Enter a name for this virtual device:",
            initialvalue=current_name,
            parent=self.root,
        )

        if new_name is None:
            return

        new_name = new_name.strip()

        if not new_name:
            messagebox.showwarning(
                "Invalid name",
                "Device name cannot be empty.",
                parent=self.root,
            )
            return

        try:
            self.device.profile = replace(
                self.device.profile,
                name=new_name,
            )
            self._refresh_device_information()
            self._draw_device()
        except ValueError as error:
            messagebox.showerror(
                "Invalid device name",
                str(error),
                parent=self.root,
            )

    def _cycle_device_type(self):
        device_types = (
            "phone",
            "tablet",
            "laptop",
            "workstation",
            "television",
            "console",
        )

        current = self.device.profile.device_type
        next_index = (device_types.index(current) + 1) % len(device_types)

        self.device.profile = replace(
            self.device.profile,
            device_type=device_types[next_index],
        )

        self._refresh_device_information()
        self._draw_device()

    def _adjust_setting(self, setting_id, direction):
        """Adjust a setting while enforcing DeviceProfile validation."""
        profile = self.device.profile

        if setting_id == "display":
            changes = {
                "screen_width": max(
                    240, min(7680, profile.screen_width + direction * 120)
                ),
                "screen_height": max(
                    320, min(7680, profile.screen_height + direction * 120)
                ),
            }
        elif setting_id == "ram_mb":
            changes = {
                "ram_mb": max(
                    256, min(65536, profile.ram_mb + direction * 256)
                )
            }
        elif setting_id == "cpu_cores":
            changes = {
                "cpu_cores": max(
                    1, min(64, profile.cpu_cores + direction)
                )
            }
        elif setting_id == "storage_mb":
            changes = {
                "storage_mb": max(
                    128, min(1048576, profile.storage_mb + direction * 1024)
                )
            }
        else:
            return

        self.device.profile = replace(profile, **changes)
        self._draw_device()

    def _save_settings(self):
        """Persist the currently displayed device configuration."""
        self.profile_manager.save(self.device.profile)
        self._refresh_device_information()
        messagebox.showinfo(
            "Settings saved",
            "Virtual device settings have been saved.",
            parent=self.root,
        )
        self._draw_device()

    def _reset_settings(self):
        """Discard unsaved changes and reload the saved profile."""
        self.device.profile = self.profile_manager.load(
            self.device.device_id
        )
        self._refresh_device_information()
        self._draw_device()

    def _draw_home_button(self, canvas, box, scale, screen_height):
        button_y = 48 + screen_height - 85

        canvas.create_rectangle(
            *box(105, button_y, 150, 42),
            fill="#3978d4",
            outline="",
        )

        canvas.create_text(
            *box(180, button_y + 21, 0, 0)[:2],
            text="HOME",
            fill="white",
            font=("Arial", max(9, int(11 * scale)), "bold"),
        )

    def _on_screen_tap(self, event):
        """Translate a screen tap into a guest OS navigation action."""
        if self.device.state.value != "running":
            return

        device_layout = getattr(self, "_device_layout", None)
        if device_layout is None:
            return

        (
            left, top, scale, screen_height,
            screen_left, screen_top, screen_width,
        ) = device_layout

        if scale <= 0:
            return

        x = (event.x - left) / scale
        y = (event.y - top) / scale

        if not (
            screen_left <= x <= screen_left + screen_width
            and screen_top <= y <= screen_top + screen_height
        ):
            return

        device_type = self.form_factor_layout.device_type
        is_phone = device_type == "phone"

        try:
            if self.runtime.state.value == "app":
                if self.runtime.current_app == "files":
                    if is_phone:
                        self._handle_files_tap(x, y, screen_height)
                    else:
                        self._handle_alternative_files_tap(
                            x, y, screen_height
                        )
                    return

                if self.runtime.current_app == "settings":
                    if not is_phone:
                        identity_y = screen_top + 52
                        identity_width = (screen_width - 46) / 2

                        if identity_y <= y <= identity_y + 43:
                            if x <= screen_left + 18 + identity_width:
                                self._rename_device()
                            else:
                                self._cycle_device_type()
                            return

                        grid_y = identity_y + 55
                        card_width = (screen_width - 46) / 2
                        card_height = 48
                        setting_ids = (
                            "display", "memory", "cpu", "storage"
                        )
                        setting_map = {
                            "display": "display",
                            "memory": "ram_mb",
                            "cpu": "cpu_cores",
                            "storage": "storage_mb",
                        }

                        for index, key in enumerate(setting_ids):
                            column = index % 2
                            row = index // 2
                            card_x = screen_left + 18 + column * (
                                card_width + 10
                            )
                            card_y = grid_y + row * (card_height + 8)

                            if (
                                card_y + 13 <= y <= card_y + 35
                                and card_x + card_width - 53 <= x
                                <= card_x + card_width - 5
                            ):
                                direction = (
                                    -1 if x < card_x + card_width - 27
                                    else 1
                                )
                                self._adjust_setting(
                                    setting_map[key], direction
                                )
                                return

                        button_y = (
                            screen_top + screen_height - 42
                        )
                        button_gap = 8
                        button_width = (
                            screen_width - 36 - 2 * button_gap
                        ) / 3
                        if button_y <= y <= button_y + 30:
                            relative_x = x - (screen_left + 18)
                            if 0 <= relative_x <= button_width:
                                self._save_settings()
                                return
                            if (
                                button_width + button_gap
                                <= relative_x
                                <= 2 * button_width + button_gap
                            ):
                                self._reset_settings()
                                return
                            if (
                                2 * (button_width + button_gap)
                                <= relative_x
                                <= 3 * button_width + 2 * button_gap
                            ):
                                self.runtime.go_home()
                                self._draw_device()
                                return
                        return

                    # Original phone Settings controls.
                    if 39 <= x <= 321 and 125 <= y <= 173:
                        self._rename_device()
                        return
                    if 39 <= x <= 321 and 181 <= y <= 229:
                        self._cycle_device_type()
                        return

                    row_y = 260
                    for setting_id in (
                        "display", "ram_mb", "cpu_cores", "storage_mb"
                    ):
                        if row_y + 10 <= y <= row_y + 40:
                            if 220 <= x <= 248:
                                self._adjust_setting(setting_id, -1)
                                return
                            if 274 <= x <= 302:
                                self._adjust_setting(setting_id, 1)
                                return
                        row_y += 56

                    if 39 <= x <= 164 and 500 <= y <= 542:
                        self._save_settings()
                        return
                    if 196 <= x <= 321 and 500 <= y <= 542:
                        self._reset_settings()
                        return

                button_y = 48 + screen_height - 85
                if 105 <= x <= 255 and button_y <= y <= button_y + 42:
                    self.runtime.go_home()
                    self._draw_device()
                return

            if self.runtime.state.value != "home":
                return

            apps = self.runtime.get_available_apps()
            for index, app in enumerate(apps):
                if is_phone:
                    icon_x, icon_y = self._home_app_grid_position(
                        index, screen_height
                    )
                    icon_size = 48
                else:
                    icon_x, icon_y, icon_size = (
                        self._alternative_home_app_position(
                            index, screen_height
                        )
                    )

                if (
                    icon_x <= x <= icon_x + icon_size
                    and icon_y <= y <= icon_y + icon_size
                ):
                    self.runtime.open_app(app["id"])
                    self._draw_device()
                    return

        except Exception as error:
            messagebox.showerror(
                "OS operation failed",
                str(error),
                parent=self.root,
            )

    def _draw_paused_screen(self, canvas, box, scale, screen_height):
        self._draw_status_bar(canvas, box, scale)

        x, y = box(180, 48 + screen_height * 0.46, 0, 0)[:2]

        canvas.create_text(
            x, y,
            text="PAUSED",
            fill="#c18a2f",
            font=("Arial", max(16, int(24 * scale)), "bold"),
        )

        canvas.create_text(
            x, y + 25 * scale,
            text="Virtual device suspended",
            fill="#65738a",
            font=("Arial", max(7, int(10 * scale))),
        )

    def _draw_stopped_screen(self, canvas, box, scale, screen_height):
        x, y = box(180, 48 + screen_height * 0.46, 0, 0)[:2]

        canvas.create_text(
            x, y,
            text="DEVICE OFF",
            fill="#7c8799",
            font=("Arial", max(16, int(23 * scale)), "bold"),
        )

        canvas.create_text(
            x, y + 25 * scale,
            text="Press START to launch",
            fill="#8b96a8",
            font=("Arial", max(7, int(10 * scale))),
        )
