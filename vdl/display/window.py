"""Tkinter display for VDL virtual devices."""

import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
from datetime import datetime
from dataclasses import replace

from vdl.monitor.system_monitor import SystemMonitor
from vdl.display.layouts import (
    get_form_factor_layout,
    get_oriented_form_factor_layout,
)
from vdl.studio.window import StudioWindow


class DeviceWindow:
    def __init__(self, root, lifecycle_manager, device, runtime, profile_manager):
        self.root = root

        from vdl.display.tk_compat import install_dialog_compatibility
        install_dialog_compatibility(self.root)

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

        tk.Button(
            header,
            text="OS MANAGER",
            command=self._open_os_manager,
            font=("Arial", 9, "bold"),
            bg="#354762",
            fg="white",
            activebackground="#293951",
            activeforeground="white",
            relief="flat",
            padx=14,
            pady=8,
        ).pack(side="right", padx=5)

        self._build_hardware_toolbar()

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

    def _open_os_manager(self):
        from vdl.display.os_manager import OSManagerWindow

        if not hasattr(self.runtime, "os_library"):
            messagebox.showerror(
                "OS Manager",
                "No OS library is connected.",
                parent=self.root
            )
            return

        existing = getattr(self, "os_manager_window", None)

        if existing is not None and existing.window.winfo_exists():
            existing.refresh()
            existing.window.lift()
            return

        self.os_manager_window = OSManagerWindow(
            self.root, self.runtime,
            open_source=self._open_os_source
        )

    def _open_os_source(self, installation_id):
        from vdl.paths import WORKSPACE_ROOT

        source = self.runtime.os_library.source_workspace(
            installation_id, WORKSPACE_ROOT
        )

        self._open_studio(initial_project=source)

    def _open_backup_manager(self):
        from vdl.display.backup_window import BackupWindow

        existing = getattr(self, "backup_window", None)

        if existing is not None and existing.window.winfo_exists():
            existing.window.lift()
            return

        self.backup_window = BackupWindow(
            self.root, self.device
        )

    def _open_studio(self, initial_project=None):
        from vdl.paths import WORKSPACE_ROOT

        try:
            if (
                initial_project is None
                and hasattr(self.runtime, "os_library")
            ):
                initial_project = (
                    self.runtime.os_library.source_workspace(
                        self.runtime.os_installation_id,
                        WORKSPACE_ROOT
                    )
                )

            StudioWindow(
                self.root,
                self.manager,
                self.device,
                device_window=self,
                initial_project=initial_project
            )

        except Exception as error:
            messagebox.showerror(
                "Open Studio failed",
                str(error),
                parent=self.root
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

            audio = self.runtime.audio

            if action.__name__ == "pause":
                self._resume_music_on_resume = (
                    audio.state == "playing"
                )

                if self._resume_music_on_resume:
                    audio.pause()

            elif action.__name__ == "resume":
                if getattr(self, "_resume_music_on_resume", False):
                    audio.play()

                self._resume_music_on_resume = False

            elif action.__name__ == "stop":
                self._resume_music_on_resume = False
                audio.stop()
                self._quick_panel_open = False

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
        self.runtime.audio.poll()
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
        self._render_device(self.display_canvas)


    def render_scene(self, width, height):
        """Render existing VDL screens for a native frontend."""
        from vdl.display.scene import CanvasScene

        scene = CanvasScene(width, height)
        self._render_device(scene)
        return scene


    def _current_device_orientation(self):
        kind = self.device.profile.device_type

        if kind not in ("phone", "tablet"):
            return get_form_factor_layout(kind).orientation

        manual = getattr(
            self, "_device_orientations", {}
        ).get(kind, "portrait")

        if (
            getattr(self, "_fullscreen_rotation", False)
            and not getattr(self, "_rotation_locked", False)
        ):
            return "landscape"

        return manual

    def _uses_portrait_phone_layout(self):
        layout = self.form_factor_layout

        return (
            layout.device_type == "phone"
            and layout.orientation == "portrait"
        )

    def _rotate_device(self):
        kind = self.device.profile.device_type

        if kind not in ("phone", "tablet"):
            return

        if not hasattr(self, "_device_orientations"):
            self._device_orientations = {}

        current = self._device_orientations.get(kind, "portrait")

        self._device_orientations[kind] = (
            "landscape" if current == "portrait"
            else "portrait"
        )

        self._draw_device()

    def _set_fullscreen_rotation(self, enabled):
        if getattr(self, "_fullscreen_rotation", False) != enabled:
            self._fullscreen_rotation = enabled
            self._draw_device()

    def _toggle_rotation_lock(self):
        self._rotation_locked = not getattr(
            self, "_rotation_locked", False
        )
        self._draw_device()

    def _render_device(self, canvas):
        canvas.delete("all")

        width = canvas.winfo_width()
        height = canvas.winfo_height()

        if width < 10 or height < 10:
            return

        profile = self.device.profile
        self.form_factor_layout = get_oriented_form_factor_layout(
            profile.device_type,
            self._current_device_orientation()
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
            elif getattr(self.runtime, "guest_ui", None):
                from vdl.display.guest_ui import draw_guest_home

                draw_guest_home(self, canvas, box, scale)

            else:
                if self._uses_portrait_phone_layout():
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

        if (
            self.device.state.value == "running"
            and getattr(self, "_quick_panel_open", False)
        ):
            self._draw_quick_controls(
                canvas, box, scale, screen_height
            )

        # Phone-only physical details.
        if (
            layout.device_type == "phone"
            and layout.orientation == "portrait"
        ):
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



    def _network_status_label(self):
        network = self.runtime.network

        if network.airplane_mode:
            return "AIRPLANE"

        if network.wifi_enabled:
            return "Wi-Fi"

        return "OFFLINE"


    def _quick_controls_layout(self, screen_height):
        layout = self.form_factor_layout

        left = layout.screen_inset_x
        top = layout.screen_inset_y
        width = layout.frame_width - 2 * left
        available = width - 24

        controls = []

        groups = [
            (68, ("Wi-Fi", "Airplane")),
            (145, ("Previous", "Play/Pause", "Next")),
            (190, ("Vol -", "Vol +", "Mute")),
        ]

        if self.device.profile.device_type in ("phone", "tablet"):
            groups.append((225, ("Rotation Lock",)))

        groups.append(
            (screen_height - 39, ("Settings", "Close"))
        )

        for offset, labels in groups:
            w = (available - (len(labels) - 1) * 6) / len(labels)

            for i, key in enumerate(labels):
                controls.append((
                    key,
                    left + 12 + i * (w + 6),
                    top + offset,
                    w, 28
                ))

        return left, top, width, controls

    def _draw_quick_controls(self, canvas, box, scale, screen_height):
        left, top, width, controls = self._quick_controls_layout(
            screen_height
        )

        audio = self.runtime.audio
        network = self.runtime.network

        canvas.create_rectangle(
            *box(left, top + 29, width, screen_height - 29),
            fill="#202938", outline=""
        )

        def label(x, y, title, size=11, bold=False, anchor="w"):
            font = ("Arial", -max(1, int(size * scale)))

            if bold:
                font += ("bold",)

            canvas.create_text(
                *box(x, y, 0, 0)[:2],
                text=title,
                anchor=anchor,
                fill="white",
                font=font
            )

        label(left + 12, top + 46, "Quick Controls", 18, True)

        track = audio.track.name if audio.track else "No music selected"

        limit = max(20, int(width / 7))

        if len(track) > limit:
            track = track[:limit - 3] + "..."

        label(left + 12, top + 112, track, 12, True)
        label(left + 12, top + 130, audio.state.title(), 10)

        label(
            left + 12, top + 181,
            f"Media volume: {audio.volume}%", 11
        )

        for key, x, y, w, h in controls:
            title = key
            color = "#435675"

            if key == "Wi-Fi":
                title = "Wi-Fi ON" if network.wifi_enabled else "Wi-Fi OFF"
                color = "#398d70" if network.wifi_enabled else "#435675"

            elif key == "Airplane":
                title = (
                    "Airplane ON" if network.airplane_mode
                    else "Airplane OFF"
                )

                if network.airplane_mode:
                    color = "#d49a36"

            elif key == "Play/Pause":
                title = "Pause" if audio.state == "playing" else "Play"
                color = "#8b5cf6"

            elif key == "Rotation Lock":
                locked = getattr(self, "_rotation_locked", False)

                title = (
                    "Rotation Locked" if locked
                    else "Auto-Rotate Enabled"
                )

                if locked:
                    color = "#d49a36"

            elif key == "Mute" and audio.muted:
                title = "Unmute"

            canvas.create_rectangle(
                *box(x, y, w, h),
                fill=color, outline=""
            )

            label(
                x + w / 2, y + h / 2,
                title, 10, True, "center"
            )

    def _handle_quick_controls(self, x, y, screen_height):
        _, _, _, controls = self._quick_controls_layout(
            screen_height
        )

        audio = self.runtime.audio
        network = self.runtime.network
        music = self.runtime.music

        for key, bx, by, bw, bh in controls:
            if not (
                bx <= x <= bx + bw and by <= y <= by + bh
            ):
                continue

            if key == "Close":
                self._quick_panel_open = False

            elif key == "Settings":
                self.runtime.open_app("settings")
                self._guest_settings_page = None
                self._quick_panel_open = False

            elif key == "Wi-Fi":
                if not network.airplane_mode:
                    network.set_wifi(not network.wifi_enabled)

            elif key == "Airplane":
                network.set_airplane_mode(not network.airplane_mode)

            elif key == "Play/Pause":
                if audio.state == "playing":
                    audio.pause()
                elif audio.track is not None:
                    audio.play()
                else:
                    music.next_track()

            elif key == "Previous":
                music.next_track(-1)

            elif key == "Next":
                music.next_track(1)

            elif key == "Vol -":
                self._change_media_volume(-1)

            elif key == "Vol +":
                self._change_media_volume(1)

            elif key == "Rotation Lock":
                self._toggle_rotation_lock()

            elif key == "Mute":
                self._toggle_media_mute()

            self._draw_device()
            return

    def _draw_status_bar(self, canvas, box, scale):
        layout = self.form_factor_layout
        left = layout.screen_inset_x
        top = layout.screen_inset_y
        width = layout.frame_width - 2 * left

        canvas.create_rectangle(
            *box(left, top, width, 29),
            fill="#f4f7fc", outline=""
        )

        canvas.create_text(
            *box(left + 14, top + 5, 0, 0)[:2],
            text=self.clock_text.get(),
            anchor="nw",
            fill="#263653",
            font=("Arial", max(7, int(10 * scale)), "bold")
        )

        canvas.create_text(
            *box(left + width - 10, top + 5, 0, 0)[:2],
            text=self._network_status_label() + "  Controls ▾",
            anchor="ne",
            fill="#263653",
            font=("Arial", max(6, int(8 * scale)))
        )

    def _home_app_grid_position(self, index, screen_height):
        """Return consistent icon coordinates for the home-screen grid."""
        column = index % 3
        row = index // 3

        icon_x = 52 + column * 104
        icon_y = 48 + screen_height * 0.46 + row * 82

        return icon_x, icon_y

    def _fit_home_title(
        self, title, width, scale,
        maximum=31, minimum=17, bold=True
    ):
        from tkinter import font as tkfont
        from vdl.display.text_layout import fit_single_line

        maximum_size = max(1, int(maximum * scale))
        minimum_size = max(1, int(minimum * scale))

        measuring_font = tkfont.Font(
            root=self.root,
            family="Arial",
            size=-maximum_size,
            weight="bold" if bold else "normal"
        )

        def measure(value, size):
            measuring_font.configure(size=-size)
            return measuring_font.measure(value)

        fitted, size = fit_single_line(
            title, width * 0.90,
            maximum_size, minimum_size, measure
        )

        style = (
            ("Arial", -size, "bold")
            if bold else ("Arial", -size)
        )

        return fitted, style

    def _draw_home_screen(self, canvas, box, scale, screen_height):
        """Draw the guest operating system home screen and its apps."""
        self._draw_status_bar(canvas, box, scale)

        screen = self.runtime.current_screen
        title = screen.title if screen else self.runtime.manifest["display_name"]

        center_y = 48 + screen_height * 0.32

        layout = self.form_factor_layout

        title_width = (
            layout.frame_width
            - layout.screen_inset_x * 2
            - 32
        ) * scale

        title, title_font = self._fit_home_title(
            title, title_width, scale
        )

        canvas.create_text(
            *box(180, center_y, 0, 0)[:2],
            text=title,
            width=title_width,
            justify="center",
            fill="#263653",
            font=title_font,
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

            from vdl.display.icons import draw_app_icon

            draw_app_icon(
                canvas, box, app["id"],
                icon_x, icon_y, 48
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

        if device_type in ("phone", "tablet"):
            background = "#e9eff8"
            columns = 4
            tile_size = 58
            tile_gap = 24
            heading = (
                "Phone Home" if device_type == "phone"
                else "Tablet Home"
            )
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

        heading_width = max(
            40, screen_width - 168
        ) * scale

        heading, heading_font = self._fit_home_title(
            heading, heading_width, scale,
            maximum=25, minimum=15, bold=True
        )

        canvas.create_text(
            *box(screen_left + 24, screen_top + 18, 0, 0)[:2],
            text=heading,
            width=heading_width,
            justify="left",
            anchor="nw",
            fill=foreground,
            font=heading_font,
        )

        canvas.create_text(
            *box(screen_right - 18, screen_top + 25, 0, 0)[:2],
            text=self.clock_text.get() + "  Controls ▾",
            anchor="ne",
            fill=secondary,
            font=("Arial", max(7, int(10 * scale))),
        )

        title_width = (screen_width - 48) * scale

        title, title_font = self._fit_home_title(
            title, title_width, scale,
            maximum=15, minimum=10, bold=False
        )

        canvas.create_text(
            *box(screen_left + 24, screen_top + 62, 0, 0)[:2],
            text=title,
            width=title_width,
            justify="left",
            anchor="nw",
            fill=secondary,
            font=title_font,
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

            from vdl.display.icons import draw_app_icon

            draw_app_icon(
                canvas, box, app["id"],
                x, y, tile_size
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
        columns = 4 if device_type in ("phone", "tablet", "laptop") else (
            5 if device_type == "workstation" else 3
        )
        tile_size = 58 if device_type in (
            "phone", "tablet", "laptop", "workstation"
        ) else 76
        tile_gap = (
            28 if device_type in ("laptop", "workstation")
            else 24
        )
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


    def _browser_layout(self, screen_height):
        layout = self.form_factor_layout
        left = layout.screen_inset_x
        top = layout.screen_inset_y
        width = layout.frame_width - 2 * left

        controls = (
            ("address", left + 10, top + 34, width - 90, 30),
            ("refresh", left + width - 74, top + 34, 64, 30),
            ("previous", left + 10, top + screen_height - 38, 65, 28),
            ("home", left + width / 2 - 35,
             top + screen_height - 38, 70, 28),
            ("next", left + width - 75,
             top + screen_height - 38, 65, 28),
        )

        return left, top, width, controls

    def _browser_pages(self, screen_height):
        import textwrap

        _, _, width, _ = self._browser_layout(screen_height)

        content = getattr(
            self, "_browser_content",
            "Welcome to VDL Browser. Select the address bar to visit a website."
        )

        lines = []

        for paragraph in content.splitlines():
            lines.extend(
                textwrap.wrap(paragraph, max(15, int((width - 30) / 7)))
                or [""]
            )

        count = max(1, int((screen_height - 130) / 16))

        return [
            lines[i:i + count]
            for i in range(0, len(lines), count)
        ] or [[""]]

    def _draw_browser_screen(self, canvas, box, scale, screen_height):
        left, top, width, controls = self._browser_layout(screen_height)

        address = getattr(self, "_browser_address", "")
        busy = getattr(self, "_browser_busy", False)

        labels = {
            "address": address or "Enter website address",
            "refresh": "Refresh",
            "previous": "Prev",
            "home": "Home",
            "next": "Next",
        }

        for key, x, y, w, h in controls:
            canvas.create_rectangle(
                *box(x, y, w, h),
                fill="#eaf0f9" if key == "address" else "#3978d4",
                outline=""
            )

            limit = max(6, int(w / 7))
            label = labels[key]

            if len(label) > limit:
                label = label[:limit - 3] + "..."

            canvas.create_text(
                *box(x + w / 2, y + h / 2, 0, 0)[:2],
                text=label,
                fill="#263653" if key == "address" else "white",
                font=("Arial", -max(1, int(11 * scale)))
            )

        pages = self._browser_pages(screen_height)
        page = min(getattr(self, "_browser_page", 0), len(pages) - 1)

        status = "Loading..." if busy else f"Page {page + 1} / {len(pages)}"

        canvas.create_text(
            *box(left + 14, top + 70, 0, 0)[:2],
            text=status, anchor="nw", fill="#718096",
            font=("Arial", -max(1, int(10 * scale)))
        )

        for index, line in enumerate(pages[page]):
            canvas.create_text(
                *box(left + 14, top + 88 + index * 16, 0, 0)[:2],
                text=line, anchor="nw", fill="#263653",
                font=("Arial", -max(1, int(11 * scale)))
            )

    def _load_browser_page(self, url):
        import queue
        import threading

        if getattr(self, "_browser_busy", False):
            return

        if "://" not in url:
            url = "https://" + url

        self._browser_busy = True
        self._browser_address = url
        self._draw_device()

        results = queue.Queue()
        browser = self.runtime.browser

        def worker():
            try:
                content = browser.navigate(url)
                results.put((browser.url, content))
            except Exception as error:
                results.put((url, f"Connection failed: {error}"))

        def poll():
            try:
                address, content = results.get_nowait()
            except queue.Empty:
                self.root.after(100, poll)
                return

            self._browser_address = address
            self._browser_content = content
            self._browser_page = 0
            self._browser_busy = False
            self._draw_device()

        threading.Thread(target=worker, daemon=True).start()
        self.root.after(100, poll)

    def _handle_browser_tap(self, x, y, screen_height):
        _, _, _, controls = self._browser_layout(screen_height)

        for key, bx, by, bw, bh in controls:
            if not (bx <= x <= bx + bw and by <= y <= by + bh):
                continue

            if key == "home":
                self.runtime.go_home()

            elif key == "address":
                if getattr(self, "_browser_busy", False):
                    return

                url = simpledialog.askstring(
                    "VDL Browser", "Website address:",
                    initialvalue=getattr(self, "_browser_address", ""),
                    parent=self.root
                )

                if url and url.strip():
                    self._load_browser_page(url.strip())

            elif key == "refresh":
                url = getattr(self, "_browser_address", "")
                if url:
                    self._load_browser_page(url)

            elif key in ("previous", "next"):
                pages = self._browser_pages(screen_height)
                page = getattr(self, "_browser_page", 0)
                direction = -1 if key == "previous" else 1
                self._browser_page = max(
                    0, min(len(pages) - 1, page + direction)
                )

            self._draw_device()
            return


    def _music_layout(self, screen_height):
        layout = self.form_factor_layout

        left = layout.screen_inset_x
        top = layout.screen_inset_y
        width = layout.frame_width - 2 * left
        usable = width - 24

        controls = []

        for y, labels in (
            (120, ("Prev", "Play/Pause", "Next", "Stop")),
            (152, ("Vol -", "Vol +", "Mute", "Import")),
        ):
            w = (usable - 12) / 4

            for index, label in enumerate(labels):
                controls.append((
                    label,
                    left + 12 + index * (w + 4),
                    top + y,
                    w, 27
                ))

        w = (usable - 8) / 3

        for index, label in enumerate(("Earlier", "Home", "More")):
            controls.append((
                label,
                left + 12 + index * (w + 4),
                top + screen_height - 36,
                w, 26
            ))

        tracks = self.runtime.music.list_tracks()
        count = max(1, int((screen_height - 244) / 28))

        pages = max(1, (len(tracks) + count - 1) // count)

        page = max(
            0, min(
                getattr(self, "_music_page", 0),
                pages - 1
            )
        )

        visible = tracks[page * count:(page + 1) * count]

        rows = [
            (name, left + 12, top + 208 + i * 28, usable, 24)
            for i, name in enumerate(visible)
        ]

        seek = (left + 12, top + 85, usable, 12)

        return left, top, width, controls, rows, seek, page, pages

    def _draw_music_screen(self, canvas, box, scale, screen_height):
        left, top, width, controls, rows, seek, page, pages = (
            self._music_layout(screen_height)
        )

        info = self.runtime.audio.information()

        def label(x, y, value, size=11, color="#263653",
                  anchor="w", bold=False):

            font = ("Arial", -max(1, int(size * scale)))

            if bold:
                font += ("bold",)

            canvas.create_text(
                *box(x, y, 0, 0)[:2],
                text=value,
                fill=color,
                anchor=anchor,
                font=font
            )

        def shorten(value, limit):
            if len(value) > limit:
                return value[:max(1, limit - 3)] + "..."
            return value

        def format_time(seconds):
            seconds = int(seconds)
            return f"{seconds // 60}:{seconds % 60:02d}"

        label(left + 12, top + 45, "Music", 20, bold=True)

        track = info["track"] or "No track selected"

        label(
            left + 12, top + 67,
            shorten(track, max(18, int(width / 7))),
            12, bold=True
        )

        x, y, w, h = seek

        canvas.create_rectangle(
            *box(x, y, w, h),
            fill="#dce3ee", outline=""
        )

        if info["duration"] > 0:
            progress = min(1, info["position"] / info["duration"])

            canvas.create_rectangle(
                *box(x, y, w * progress, h),
                fill="#8b5cf6", outline=""
            )

        label(
            left + 12, top + 108,
            format_time(info["position"]) + " / "
            + format_time(info["duration"]),
            10
        )

        label(
            left + width - 12, top + 108,
            f'Volume: {info["volume"]}%',
            10, anchor="e"
        )

        for key, x, y, w, h in controls:
            title = key

            if key == "Play/Pause":
                title = "Pause" if info["state"] == "playing" else "Play"

            elif key == "Mute" and info["muted"]:
                title = "Unmute"

            canvas.create_rectangle(
                *box(x, y, w, h),
                fill="#8b5cf6" if key == "Play/Pause"
                else "#435675",
                outline=""
            )

            label(
                x + w / 2, y + h / 2, title,
                10, "white", "center", True
            )

        heading = f"Music Library ({page + 1}/{pages})"

        if info["error"]:
            heading = "Playback error"

        label(left + 12, top + 193, heading, 12, bold=True)

        for name, x, y, w, h in rows:
            canvas.create_rectangle(
                *box(x, y, w, h),
                fill="#ddd1ff" if name == info["track"]
                else "#eaf0f9",
                outline=""
            )

            label(
                x + 8, y + h / 2,
                shorten(name, max(18, int(w / 6))),
                11
            )

        if not rows:
            label(
                left + 12, top + 222,
                "Import music to get started.", 11
            )

    def _handle_music_tap(self, x, y, screen_height):
        from tkinter import filedialog

        audio = self.runtime.audio
        music = self.runtime.music

        _, _, _, controls, rows, seek, page, pages = (
            self._music_layout(screen_height)
        )

        sx, sy, sw, sh = seek

        if sx <= x <= sx + sw and sy <= y <= sy + sh:
            duration = audio.information()["duration"]

            if duration > 0:
                audio.seek(duration * (x - sx) / sw)

            self._draw_device()
            return

        for name, bx, by, bw, bh in rows:
            if bx <= x <= bx + bw and by <= y <= by + bh:
                music.play_track(name)
                self._draw_device()
                return

        for key, bx, by, bw, bh in controls:
            if not (
                bx <= x <= bx + bw and by <= y <= by + bh
            ):
                continue

            if key == "Home":
                self.runtime.go_home()

            elif key == "Import":
                source = filedialog.askopenfilename(
                    title="Import into virtual Music library",
                    filetypes=[
                        ("Audio files",
                         "*.mp3 *.wav *.ogg *.flac *.m4a *.aac *.opus"),
                        ("All files", "*")
                    ],
                    parent=self.root
                )

                if source:
                    music.import_track(source)

            elif key == "Play/Pause":
                if audio.state == "playing":
                    audio.pause()

                elif audio.track is not None:
                    audio.play()

                else:
                    music.next_track()

            elif key == "Prev":
                music.next_track(-1)

            elif key == "Next":
                music.next_track(1)

            elif key == "Stop":
                audio.stop()

            elif key == "Vol -":
                audio.set_volume(max(0, audio.volume - 5))

            elif key == "Vol +":
                audio.set_volume(min(100, audio.volume + 5))

            elif key == "Mute":
                audio.set_muted(not audio.muted)

            elif key == "Earlier":
                self._music_page = max(0, page - 1)

            elif key == "More":
                self._music_page = min(pages - 1, page + 1)

            self._draw_device()
            return

    def _draw_app_screen(self, canvas, box, scale, screen_height):
        """Draw the currently open guest application."""
        self._draw_status_bar(canvas, box, scale)

        screen = self.runtime.current_screen
        if screen is None:
            return

        guest_ui = getattr(self.runtime, "guest_ui", None)

        if guest_ui and self.runtime.current_app in guest_ui["apps"]:
            from vdl.display.guest_ui import draw_guest_app

            draw_guest_app(self, canvas, box, scale)
            return

        if self.runtime.current_app == "music":
            self._draw_music_screen(canvas, box, scale, screen_height)
            return

        if self.runtime.current_app == "browser":
            self._draw_browser_screen(
                canvas, box, scale, screen_height
            )
            return

        if self.runtime.current_app == "settings":
            if self._uses_portrait_phone_layout():
                self._draw_settings_screen(
                    canvas, box, scale, screen_height
                )
            else:
                self._draw_alternative_settings_screen(
                    canvas, box, scale, screen_height
                )
            return

        if self.runtime.current_app == "files":
            if self._uses_portrait_phone_layout():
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

        header_y = screen_top + 42
        header_width = 60

        title, title_font = self._fit_home_title(
            "Files", header_width * scale, scale,
            maximum=18, minimum=14, bold=True
        )

        canvas.create_text(
            *box(x0 + pad, header_y, 0, 0)[:2],
            text=title,
            anchor="w",
            fill="#263653",
            font=title_font,
        )

        path_label = self.files_current_path or "/"

        path_width = max(
            1, width - header_width - 2 * pad
        ) * scale

        path_label, path_font = self._fit_home_title(
            path_label, path_width, scale,
            maximum=12, minimum=9, bold=False
        )

        canvas.create_text(
            *box(x0 + pad + header_width, header_y, 0, 0)[:2],
            text=path_label,
            width=path_width,
            justify="left",
            anchor="w",
            fill="#65738a",
            font=path_font,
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


    def _guest_settings_layout(self, screen_height):
        layout = self.form_factor_layout
        phone = self._uses_portrait_phone_layout()

        left = layout.screen_inset_x
        top = layout.screen_inset_y
        width = layout.frame_width - 2 * left

        categories = (
            "Network & Internet",
            "Connected Devices",
            "Apps",
            "Sound & Media",
            "Display",
            "Battery",
            "Storage",
            "Security",
            "System",
            "About Device",
        )

        columns = 1 if phone else 2
        rows = (len(categories) + columns - 1) // columns

        home_y = top + screen_height - (85 if phone else 42)
        row_height = min(48, (home_y - top - 82) / rows)
        card_width = (width - 36 - (columns - 1) * 10) / columns

        cards = []

        for i, label in enumerate(categories):
            x = left + 18 + (i % columns) * (card_width + 10)
            y = top + 70 + (i // columns) * row_height
            cards.append((label, x, y, card_width, row_height - 4))

        home = (left + width / 2 - 75, home_y, 150, 30)

        return left, top, width, cards, home

    def _draw_alternative_settings_screen(
        self, canvas, box, scale, screen_height
    ):
        self._draw_settings_screen(
            canvas, box, scale, screen_height
        )


    def _guest_network_controls(self, screen_height):
        left, top, width, _, _ = self._guest_settings_layout(
            screen_height
        )

        network = self.runtime.network

        return (
            ("wifi", "Wi-Fi", network.wifi_enabled,
             left + 18, top + 76, width - 36, 38),
            ("airplane", "Airplane Mode", network.airplane_mode,
             left + 18, top + 124, width - 36, 38),
        )


    def _change_media_volume(self, direction):
        audio = self.runtime.audio

        audio.set_volume(
            max(0, min(100, audio.volume + direction * 5))
        )

        self._draw_device()

    def _toggle_media_mute(self):
        audio = self.runtime.audio
        audio.set_muted(not audio.muted)
        self._draw_device()

    def _guest_sound_controls(self, screen_height):
        left, top, width, _, _ = self._guest_settings_layout(
            screen_height
        )

        w = (width - 44) / 3

        return [
            (key, left + 18 + i * (w + 4),
             top + 126, w, 32)
            for i, key in enumerate(("Volume -", "Volume +", "Mute"))
        ]


    def _update_scan_identity(self):
        return (
            self.device.profile.device_type,
            self.runtime.manifest["name"],
            self.runtime.manifest["version"],
        )

    def _system_update_layout(self, screen_height):
        left, top, width, _, home = self._guest_settings_layout(
            screen_height
        )

        check = (left + 18, top + 85, width - 36, 32)

        button_width = (width - 44) / 2

        install = (
            left + 18,
            home[1] - 38,
            button_width,
            30
        )

        recovery = (
            left + 26 + button_width,
            home[1] - 38,
            button_width,
            30
        )

        return left, top, width, check, install, recovery

    def _check_virtual_updates(self):
        from vdl.runtime.updates import discover_updates

        self._update_scan_result = discover_updates(
            self.runtime.os_directory,
            self.runtime.manifest,
            self.device.profile.device_type
        )

        self._update_scan_key = self._update_scan_identity()

        self._draw_device()

    def _draw_system_update_page(
        self, canvas, box, scale, screen_height
    ):
        left, top, width, check, install, recovery = self._system_update_layout(
            screen_height
        )

        def label(x, y, value, size=12, color="#263653",
                  bold=False, anchor="w"):

            font = ("Arial", -max(1, int(size * scale)))

            if bold:
                font += ("bold",)

            canvas.create_text(
                *box(x, y, 0, 0)[:2],
                text=value,
                anchor=anchor,
                fill=color,
                font=font
            )

        version = self.runtime.manifest["version"]

        label(
            left + 18, top + 68,
            f"Installed version: {version}",
            12, bold=True
        )

        x, y, w, h = check

        canvas.create_rectangle(
            *box(x, y, w, h),
            fill="#3978d4", outline=""
        )

        label(
            x + w / 2, y + h / 2,
            "Check for Updates",
            12, "white", True, "center"
        )

        result = getattr(self, "_update_scan_result", None)

        if getattr(self, "_update_scan_key", None) != (
            self._update_scan_identity()
        ):
            result = None

        if result is None:
            label(
                left + 18, top + 139,
                "Check for local software updates.",
                11
            )

        elif not result["available"]:
            label(
                left + 18, top + 139,
                "No compatible updates available.",
                11
            )

            if result["rejected"]:
                label(
                    left + 18, top + 160,
                    f'{len(result["rejected"])} package(s) skipped.',
                    10
                )

        else:
            metadata = result["available"][0]["metadata"]

            label(
                left + 18, top + 139,
                f'Update available: {metadata["to_version"]}',
                14, "#398d70", True
            )

            label(
                left + 18, top + 160,
                "Release notes:", 11, bold=True
            )

            notes = metadata["release_notes"][:160]

            canvas.create_text(
                *box(left + 18, top + 176, 0, 0)[:2],
                text=notes or "No release notes.",
                width=max(1, int((width - 36) * scale)),
                anchor="nw", fill="#263653",
                font=("Arial", -max(1, int(11 * scale)))
            )

            bx, by, bw, bh = install

            canvas.create_rectangle(
                *box(bx, by, bw, bh),
                fill="#398d70", outline=""
            )

            label(
                bx + bw / 2, by + bh / 2,
                "Install Update",
                12, "white", True, "center"
            )


        bx, by, bw, bh = recovery

        canvas.create_rectangle(
            *box(bx, by, bw, bh),
            fill="#435675", outline=""
        )

        label(
            bx + bw / 2, by + bh / 2,
            "Recovery",
            12, "white", True, "center"
        )

    def _handle_system_update_tap(self, x, y, screen_height):
        _, _, _, check, install, recovery = self._system_update_layout(
            screen_height
        )

        bx, by, bw, bh = check

        if bx <= x <= bx + bw and by <= y <= by + bh:
            self._check_virtual_updates()
            return

        bx, by, bw, bh = recovery

        if bx <= x <= bx + bw and by <= y <= by + bh:
            self._restore_previous_os()
            return

        bx, by, bw, bh = install

        if bx <= x <= bx + bw and by <= y <= by + bh:
            if getattr(self, "_update_scan_key", None) != (
                self._update_scan_identity()
            ):
                return

            result = getattr(self, "_update_scan_result", None)

            if result and result["available"]:
                self._install_virtual_update(
                    result["available"][0]
                )

    def _stop_for_system_update(self):
        if self.device.state.value != "stopped":
            self.manager.stop(self.device.device_id)

        if self.runtime.state.value != "off":
            self.runtime.shutdown()

        self._resume_music_on_resume = False
        self._quick_panel_open = False

        self._update_status()
        self._draw_device()

    def _start_after_system_update(self):
        self.runtime.reload_installed_os()
        self.runtime.boot()
        self.manager.start(self.device.device_id)

        self._guest_settings_page = None
        self._update_scan_result = None
        self._quick_panel_open = False

        self._update_status()
        self._draw_device()


    def _restore_previous_os(self):
        from vdl.runtime.updates import (
            list_recovery_versions,
            rollback_update,
            recover_interrupted_install,
        )

        runtime = self.runtime

        backups = list_recovery_versions(
            runtime.os_directory,
            runtime.runtime_environment
        )

        if not backups:
            messagebox.showinfo(
                "OS Recovery",
                "No previous OS versions are available.",
                parent=self.root
            )
            return

        previous = backups[0]

        approved = messagebox.askyesno(
            "Restore Previous OS",
            f'Restore OS version {previous["version"]}?'
            + chr(10) + chr(10)
            + "The virtual device will restart. "
            + "Your virtual files and applications will be preserved.",
            parent=self.root
        )

        if not approved:
            return

        newer_backup = None

        try:
            self._stop_for_system_update()

            newer_backup = rollback_update(
                runtime.os_directory,
                previous["path"],
                runtime.runtime_environment
            )

            self._start_after_system_update()

        except Exception as error:
            try:
                self._stop_for_system_update()

                if newer_backup is not None:
                    rollback_update(
                        runtime.os_directory,
                        newer_backup,
                        runtime.runtime_environment
                    )
                else:
                    recover_interrupted_install(
                        runtime.os_directory,
                        runtime.runtime_environment
                    )

                self._start_after_system_update()

            except Exception as recovery_error:
                messagebox.showerror(
                    "Recovery failed",
                    str(recovery_error),
                    parent=self.root
                )
                return

            messagebox.showerror(
                "Could not restore OS",
                str(error),
                parent=self.root
            )
            return

        messagebox.showinfo(
            "Recovery Complete",
            "Installed OS: " + runtime.manifest["version"],
            parent=self.root
        )

    def _install_virtual_update(self, candidate):
        from vdl.runtime.updates import (
            install_update,
            rollback_update,
            recover_interrupted_install,
        )

        runtime = self.runtime
        package = candidate["path"]
        expected = candidate["metadata"]

        approved = messagebox.askyesno(
            "Install Software Update",
            f'Install OS version {expected["to_version"]}?'
            + chr(10) + chr(10)
            + "The virtual device will restart."
            + chr(10)
            + "Your virtual applications and files will be preserved."
            + chr(10) + chr(10)
            + "Only install updates from sources you trust.",
            parent=self.root
        )

        if not approved:
            return

        backup = None

        try:
            self._stop_for_system_update()

            metadata, backup = install_update(
                package,
                runtime.os_directory,
                self.device.profile.device_type,
                runtime.runtime_environment,
                expected_metadata=expected
            )

            self._start_after_system_update()

        except Exception as error:
            try:
                self._stop_for_system_update()

                if backup is not None:
                    rollback_update(
                        runtime.os_directory,
                        backup,
                        runtime.runtime_environment
                    )

                else:
                    recover_interrupted_install(
                        runtime.os_directory,
                        runtime.runtime_environment
                    )

                self._start_after_system_update()

                messagebox.showerror(
                    "Update failed",
                    str(error) + chr(10)
                    + "Current installed version: "
                    + runtime.manifest["version"],
                    parent=self.root
                )

            except Exception as recovery_error:
                messagebox.showerror(
                    "Update recovery required",
                    str(error) + chr(10)
                    + "Recovery error: " + str(recovery_error),
                    parent=self.root
                )

            return

        archive_note = ""

        try:
            applied = package.parent / "applied"

            if applied.is_symlink():
                raise ValueError("Invalid update archive directory.")

            applied.mkdir(exist_ok=True)

            target = applied / package.name

            if target.exists() or target.is_symlink():
                raise FileExistsError("Archived package already exists.")

            package.rename(target)

        except (OSError, ValueError) as error:
            archive_note = (
                chr(10) + "Package remains in the update inbox: "
                + str(error)
            )

        messagebox.showinfo(
            "Software Update Complete",
            f'Installed OS version {metadata["to_version"]}.'
            + chr(10)
            + "Your virtual device has restarted."
            + archive_note,
            parent=self.root
        )


    def _draw_settings_screen(self, canvas, box, scale, screen_height):
        left, top, width, cards, home = self._guest_settings_layout(
            screen_height
        )

        page = getattr(self, "_guest_settings_page", None)

        canvas.create_text(
            *box(left + 18, top + 35, 0, 0)[:2],
            text=page or "Settings",
            anchor="nw", fill="#263653",
            font=("Arial", max(11, int(19 * scale)), "bold")
        )

        if page is None:
            for label, x, y, w, h in cards:
                canvas.create_rectangle(
                    *box(x, y, w, h),
                    fill="#eaf0f9", outline=""
                )
                canvas.create_text(
                    *box(x + 10, y + h / 2, 0, 0)[:2],
                    text=label, anchor="w", fill="#263653",
                    font=("Arial", max(8, int(12 * scale)))
                )

        elif page == "Sound & Media":
            audio = self.runtime.audio

            canvas.create_text(
                *box(left + 18, top + 82, 0, 0)[:2],
                text=f"Media volume: {audio.volume}%",
                anchor="w", fill="#263653",
                font=("Arial", -max(1, int(13 * scale)), "bold")
            )

            bar_width = width - 36

            canvas.create_rectangle(
                *box(left + 18, top + 101, bar_width, 12),
                fill="#dce3ee", outline=""
            )

            canvas.create_rectangle(
                *box(left + 18, top + 101,
                     bar_width * audio.volume / 100, 12),
                fill="#8b5cf6", outline=""
            )

            for key, x, y, w, h in self._guest_sound_controls(
                screen_height
            ):
                title = (
                    "Unmute" if key == "Mute" and audio.muted
                    else key
                )

                canvas.create_rectangle(
                    *box(x, y, w, h),
                    fill="#435675", outline=""
                )

                canvas.create_text(
                    *box(x + w / 2, y + h / 2, 0, 0)[:2],
                    text=title, fill="white",
                    font=("Arial", -max(1, int(10 * scale)))
                )

            canvas.create_text(
                *box(left + 18, top + 181, 0, 0)[:2],
                text="Music player: " + audio.state.title(),
                anchor="w", fill="#263653",
                font=("Arial", -max(1, int(12 * scale)))
            )

        elif page == "Network & Internet":
            for key, label, enabled, x, y, w, h in (
                self._guest_network_controls(screen_height)
            ):
                canvas.create_rectangle(
                    *box(x, y, w, h),
                    fill="#eaf0f9", outline=""
                )
                canvas.create_text(
                    *box(x + 10, y + h / 2, 0, 0)[:2],
                    text=label, anchor="w", fill="#263653",
                    font=("Arial", max(8, int(12 * scale)))
                )
                canvas.create_rectangle(
                    *box(x + w - 48, y + 8, 38, 22),
                    fill="#398d70" if enabled else "#8993a4",
                    outline=""
                )
                canvas.create_text(
                    *box(x + w - 29, y + 19, 0, 0)[:2],
                    text="ON" if enabled else "OFF",
                    fill="white",
                    font=("Arial", max(7, int(9 * scale)), "bold")
                )

        elif page == "System":
            self._draw_system_update_page(
                canvas, box, scale, screen_height
            )

        else:
            info = self.runtime.get_device_information(
                self.device.profile
            )

            details = {
                "About Device": [
                    info["os_name"],
                    "Version: " + info["os_version"],
                    info["device_name"],
                    info["device_type"],
                    info["resolution"],
                    info["memory"],
                    info["cpu"],
                ],
                "Apps": [
                    f"{len(self.runtime.get_available_apps())} available apps",
                    "App management integration pending."
                ],
                "Storage": [
                    "Profile capacity: " + info["storage"],
                    "Storage usage integration pending."
                ],
                "System": [
                    info["os_name"],
                    "Version: " + info["os_version"],
                    "Software updates not yet available."
                ],
            }

            lines = details.get(page, [
                "Runtime service not yet available."
            ])

            canvas.create_text(
                *box(left + 18, top + 76, 0, 0)[:2],
                text=chr(10).join(lines),
                width=max(100, int((width - 36) * scale)),
                anchor="nw", fill="#263653",
                font=("Arial", max(9, int(13 * scale)))
            )

        x, y, w, h = home
        canvas.create_rectangle(
            *box(x, y, w, h), fill="#3978d4", outline=""
        )
        canvas.create_text(
            *box(x + w / 2, y + h / 2, 0, 0)[:2],
            text="BACK" if page else "HOME",
            fill="white",
            font=("Arial", max(9, int(11 * scale)), "bold")
        )

    def _handle_guest_settings_tap(self, x, y, screen_height):
        _, _, _, cards, home = self._guest_settings_layout(
            screen_height
        )

        page = getattr(self, "_guest_settings_page", None)
        bx, by, bw, bh = home

        if bx <= x <= bx + bw and by <= y <= by + bh:
            if page:
                self._guest_settings_page = None
            else:
                self.runtime.go_home()

            self._draw_device()
            return


        if page == "Sound & Media":
            for key, bx, by, bw, bh in self._guest_sound_controls(
                screen_height
            ):
                if bx <= x <= bx + bw and by <= y <= by + bh:
                    if key == "Volume -":
                        self._change_media_volume(-1)
                    elif key == "Volume +":
                        self._change_media_volume(1)
                    else:
                        self._toggle_media_mute()

                    return

        if page == "Network & Internet":
            network = self.runtime.network

            for key, label, enabled, bx, by, bw, bh in (
                self._guest_network_controls(screen_height)
            ):
                if bx <= x <= bx + bw and by <= y <= by + bh:
                    if key == "airplane":
                        network.set_airplane_mode(not enabled)
                    elif not network.airplane_mode:
                        network.set_wifi(not enabled)

                    self._draw_device()
                    return

        if page == "System":
            self._handle_system_update_tap(
                x, y, screen_height
            )
            return

        if page is None:
            for label, bx, by, bw, bh in cards:
                if bx <= x <= bx + bw and by <= y <= by + bh:
                    self._guest_settings_page = label
                    self._draw_device()
                    return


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


    def _build_hardware_toolbar(self):
        bar = tk.Frame(self.root, bg="#263653")
        bar.pack(fill="x", padx=20, pady=(0, 4))

        tk.Label(
            bar, text="SIMULATOR CONTROLS",
            bg="#263653", fg="white",
            font=("Arial", 9, "bold")
        ).pack(side="left", padx=12, pady=8)

        def create_menu(label):
            button = tk.Menubutton(
                bar, text=label,
                bg="#354866", fg="white",
                activebackground="#3978d4",
                activeforeground="white",
                relief="flat", padx=12, pady=6
            )
            button.pack(side="left", padx=4, pady=4)

            menu = tk.Menu(button, tearoff=False)
            button.configure(menu=menu)
            return menu

        devices = create_menu("Device Type")

        for kind in (
            "phone", "tablet", "laptop",
            "workstation", "television", "console"
        ):
            devices.add_command(
                label=kind.title(),
                command=lambda k=kind: self._select_device_type(k)
            )

        hardware = create_menu("Hardware")

        for label, setting in (
            ("Resolution", "display"),
            ("Memory", "ram_mb"),
            ("CPU Cores", "cpu_cores")
        ):
            hardware.add_command(
                label=f"Increase {label}",
                command=lambda s=setting: self._adjust_setting(s, 1)
            )
            hardware.add_command(
                label=f"Decrease {label}",
                command=lambda s=setting: self._adjust_setting(s, -1)
            )
            hardware.add_separator()


        hardware.add_command(
            label="Rename Device",
            command=self._rename_device
        )

        hardware.add_command(
            label="Save Hardware Profile",
            command=self._save_settings
        )
        hardware.add_command(
            label="Restore Saved Profile",
            command=self._reset_settings
        )

        platform = create_menu("VDL")

        platform.add_command(
            label="Backup & Recovery",
            command=self._open_backup_manager
        )

    def _select_device_type(self, kind):
        self.device.profile = replace(
            self.device.profile,
            device_type=kind
        )
        self._refresh_device_information()
        self._draw_device()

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
        is_phone = self._uses_portrait_phone_layout()

        try:
            if (
                screen_top <= y <= screen_top + 29
                and x >= screen_left + screen_width * 0.55
            ):
                self._quick_panel_open = not getattr(
                    self, "_quick_panel_open", False
                )
                self._draw_device()
                return

            if getattr(self, "_quick_panel_open", False):
                self._handle_quick_controls(x, y, screen_height)
                return

            if self.runtime.state.value == "app":
                guest_ui = getattr(self.runtime, "guest_ui", None)

                if guest_ui and self.runtime.current_app in guest_ui["apps"]:
                    from vdl.display.guest_ui import handle_guest_app_tap

                    handle_guest_app_tap(self, x, y)
                    self._draw_device()
                    return

                if self.runtime.current_app == "files":
                    if is_phone:
                        self._handle_files_tap(x, y, screen_height)
                    else:
                        self._handle_alternative_files_tap(
                            x, y, screen_height
                        )
                    return


                if self.runtime.current_app == "music":
                    self._handle_music_tap(x, y, screen_height)
                    return

                if self.runtime.current_app == "browser":
                    self._handle_browser_tap(
                        x, y, screen_height
                    )
                    return

                if self.runtime.current_app == "settings":
                    self._handle_guest_settings_tap(
                        x, y, screen_height
                    )
                    return

                button_y = 48 + screen_height - 85
                if 105 <= x <= 255 and button_y <= y <= button_y + 42:
                    self.runtime.go_home()
                    self._draw_device()
                return

            if self.runtime.state.value != "home":
                return

            if getattr(self.runtime, "guest_ui", None):
                from vdl.display.guest_ui import handle_guest_home_tap

                handle_guest_home_tap(self, x, y)
                self._draw_device()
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
