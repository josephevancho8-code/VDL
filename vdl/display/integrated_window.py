"""Integrated native display for the existing VDL Simulator."""

import tkinter as tk
from types import SimpleNamespace

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("WebKit", "6.0")

from gi.repository import Gtk, GLib, WebKit, Gdk
from vdl.display.window import DeviceWindow
from vdl.display.gtk_renderer import GTKRenderer


def run_native(manager, device, runtime, profiles):
    root = tk.Tk()
    root.withdraw()

    controller = DeviceWindow(
        root, manager, device, runtime, profiles
    )

    renderer = GTKRenderer()

    def activate(app):
        window = Gtk.ApplicationWindow(application=app)
        window.set_title("VDL - Virtual Device Lab")
        window.set_default_size(950, 760)

        layout = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL, spacing=5
        )

        toolbar = Gtk.Box(spacing=5)

        def button(parent, label, action):
            item = Gtk.Button(label=label)
            item.connect("clicked", lambda b: action())
            parent.append(item)
            return item

        toolbar.append(Gtk.Label(label="VDL"))

        button(toolbar, "Start", controller._start)
        button(toolbar, "Pause", controller._pause)
        button(toolbar, "Resume", controller._resume)
        button(toolbar, "Stop", controller._stop)
        button(toolbar, "Open Studio", controller._open_studio)
        button(toolbar, "OS Manager", controller._open_os_manager)
        button(toolbar, "Backup", controller._open_backup_manager)

        layout.append(toolbar)

        hardware = Gtk.Box(spacing=5)

        selector = Gtk.ComboBoxText()

        for kind in (
            "phone", "tablet", "laptop",
            "workstation", "television", "console"
        ):
            selector.append(kind, kind.title())

        selector.set_active_id(device.profile.device_type)

        def select_device(combo):
            kind = combo.get_active_id()
            if kind and kind != device.profile.device_type:
                controller._select_device_type(kind)

        selector.connect("changed", select_device)
        hardware.append(selector)

        menu = Gtk.MenuButton(label="Hardware")
        popover = Gtk.Popover()
        options = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL, spacing=4
        )

        for label, key in (
            ("Resolution", "display"),
            ("Memory", "ram_mb"),
            ("CPU", "cpu_cores")
        ):
            for direction in (-1, 1):
                button(
                    options,
                    f"{label} {'+' if direction == 1 else '-'}",
                    lambda k=key, d=direction:
                        controller._adjust_setting(k, d)
                )

        button(options, "Rename", controller._rename_device)
        button(options, "Save Profile", controller._save_settings)
        button(options, "Restore Profile", controller._reset_settings)

        popover.set_child(options)
        menu.set_popover(popover)
        hardware.append(menu)

        status = Gtk.Label()
        hardware.append(status)

        volume_down = button(
            hardware, "Vol -",
            lambda: controller._change_media_volume(-1)
        )

        volume_up = button(
            hardware, "Vol +",
            lambda: controller._change_media_volume(1)
        )

        volume_down.set_tooltip_text("Virtual hardware volume down")
        volume_up.set_tooltip_text("Virtual hardware volume up")

        rotate_control = button(
            hardware, "Rotate",
            controller._rotate_device
        )


        volume_mute = button(
            hardware, "Mute",
            controller._toggle_media_mute
        )

        layout.append(hardware)

        overlay = Gtk.Overlay()
        overlay.set_vexpand(True)

        area = Gtk.DrawingArea()
        overlay.set_child(area)

        def draw(widget, context, width, height):
            context.set_source_rgb(0.87, 0.90, 0.94)
            context.paint()
            scene = controller.render_scene(width, height)
            renderer.render(context, scene)

        area.set_draw_func(draw)

        gesture = Gtk.GestureClick()
        gesture.connect(
            "released",
            lambda g, n, x, y:
                controller._on_screen_tap(SimpleNamespace(x=x, y=y))
        )
        area.add_controller(gesture)

        def redraw():
            controller._refresh_device_information()
            area.queue_draw()

        controller._draw_device = redraw

        # Native WebKit replaces only the Browser content.
        controller._draw_browser_screen = lambda *args: None

        panel = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL, spacing=2
        )
        panel.add_css_class("background")

        viewport = Gtk.ScrolledWindow()
        viewport.set_policy(
            Gtk.PolicyType.AUTOMATIC,
            Gtk.PolicyType.AUTOMATIC
        )
        viewport.set_propagate_natural_width(False)
        viewport.set_propagate_natural_height(False)
        viewport.set_min_content_width(0)
        viewport.set_min_content_height(0)
        viewport.set_child(panel)
        viewport.set_overflow(Gtk.Overflow.HIDDEN)

        overlay.add_overlay(viewport)
        overlay.set_measure_overlay(viewport, False)
        overlay.set_clip_overlay(viewport, True)

        address = Gtk.Entry()
        address.set_width_chars(1)
        address.set_placeholder_text("Website address")
        panel.append(address)

        navigation = Gtk.Box(spacing=2)
        panel.append(navigation)

        view = None
        last_url = "https://www.google.com"

        fullscreen_active = False

        def set_virtual_fullscreen(enabled):
            nonlocal fullscreen_active

            fullscreen_active = enabled
            address.set_visible(not enabled)
            navigation.set_visible(not enabled)
            exit_control.set_visible(enabled)
            controller._set_fullscreen_rotation(enabled)

        def enter_fullscreen(webview):
            set_virtual_fullscreen(True)
            return True

        def leave_fullscreen(webview):
            set_virtual_fullscreen(False)
            return True

        def exit_fullscreen():
            current = view

            if current is None:
                set_virtual_fullscreen(False)
                return

            current.evaluate_javascript(
                "if (document.exitFullscreen && document.fullscreenElement) { document.exitFullscreen(); } else if (document.webkitExitFullscreen) { document.webkitExitFullscreen(); }",
                -1, None, None, None, None, None
            )

            def recover():
                if view is current and fullscreen_active:
                    set_virtual_fullscreen(False)
                    current.reload()
                return False

            GLib.timeout_add(1000, recover)

        exit_control = button(
            toolbar, "Exit Fullscreen", exit_fullscreen
        )
        exit_control.set_visible(False)

        keys = Gtk.EventControllerKey()
        keys.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)

        def key_pressed(controller, keyval, keycode, state):
            if keyval == Gdk.KEY_Escape and fullscreen_active:
                exit_fullscreen()
                return True
            return False

        keys.connect("key-pressed", key_pressed)
        window.add_controller(keys)


        def configure_browser(webview, kind, width):
            settings = webview.get_settings()

            if kind in ("phone", "tablet"):
                device_name = "iPhone" if kind == "phone" else "iPad"

                agent = (
                    f"Mozilla/5.0 ({device_name}; CPU OS 17_6 like Mac OS X) "
                    "AppleWebKit/605.1.15 (KHTML, like Gecko) "
                    "Version/17.6 Mobile/15E148 Safari/604.1"
                )

                landscape = (
                    controller._current_device_orientation()
                    == "landscape"
                )

                if kind == "phone":
                    target_width = 844 if landscape else 390
                else:
                    target_width = 1024 if landscape else 768

                zoom = max(0.25, min(1.0, width / target_width))
            else:
                agent = None
                zoom = max(0.25, min(1.0, width / 1024))

            settings.set_zoom_text_only(False)

            changed = getattr(webview, "_vdl_browser_kind", None) != kind

            if changed:
                settings.set_user_agent(agent)
                webview._vdl_browser_kind = kind

            if abs(webview.get_zoom_level() - zoom) > 0.01:
                webview.set_zoom_level(zoom)

            return changed


        def navigate(entry):
            if view is None or not runtime.network.network_allowed():
                return

            url = entry.get_text().strip()

            if "://" not in url:
                url = "https://" + url

            if url.startswith(("https://", "http://")):
                view.load_uri(url)

        address.connect("activate", navigate)

        def browser_action(name):
            if view is not None and runtime.network.network_allowed():
                getattr(view, name)()

        for label, action in (
            ("<", "go_back"),
            (">", "go_forward"),
            ("Reload", "reload"),
            ("Stop", "stop_loading"),
        ):
            control = button(
                navigation, label,
                lambda a=action: browser_action(a)
            )

            icons = {
                "go_back": "go-previous-symbolic",
                "go_forward": "go-next-symbolic",
                "reload": "view-refresh-symbolic",
                "stop_loading": "process-stop-symbolic",
            }

            control.set_icon_name(icons[action])
            control.set_tooltip_text(label)
            control.add_css_class("flat")

        def home():
            runtime.go_home()
            redraw()

        home_control = button(navigation, "Home", home)
        home_control.set_icon_name("go-home-symbolic")
        home_control.set_tooltip_text("Home")
        home_control.add_css_class("flat")

        offline = Gtk.Label(label="Offline. Enable Wi-Fi in Settings.")
        offline.set_wrap(True)
        offline.set_vexpand(True)
        panel.append(offline)

        def policy(webview, decision, kind):
            if not runtime.network.network_allowed():
                decision.ignore()
                return True

            if kind == WebKit.PolicyDecisionType.NEW_WINDOW_ACTION:
                decision.ignore()
                return True

            return False


        def apply_browser_volume(webview, force=False):
            volume = runtime.audio.volume

            if not force and getattr(
                webview, "_vdl_media_volume", None
            ) == volume:
                return

            webview._vdl_media_volume = volume

            script = """
            (() => {
                const state = globalThis.__vdlAudioState ||
                    (globalThis.__vdlAudioState = {
                        volume: 1,
                        watched: new WeakSet()
                    });

                state.volume = __VOLUME__;

                function apply(doc) {
                    if (!doc) return;

                    for (const media of doc.querySelectorAll(
                        "video, audio"
                    )) {
                        media.volume = state.volume;
                    }

                    if (!state.watched.has(doc)) {
                        state.watched.add(doc);

                        doc.addEventListener(
                            "play", () => apply(doc), true
                        );

                        doc.addEventListener(
                            "loadedmetadata", () => apply(doc), true
                        );

                        doc.addEventListener(
                            "load", event => {
                                if (event.target.tagName === "IFRAME")
                                    apply(doc);
                            }, true
                        );
                    }

                    for (const frame of doc.querySelectorAll("iframe")) {
                        try {
                            if (frame.contentDocument)
                                apply(frame.contentDocument);
                        } catch (_) {}
                    }
                }

                apply(document);
            })();
            """.replace("__VOLUME__", str(volume / 100))

            webview.evaluate_javascript(
                script, -1, "vdl-media-volume",
                None, None, None, None
            )

        def browser_load_changed(webview, event):
            if event in (
                WebKit.LoadEvent.COMMITTED,
                WebKit.LoadEvent.FINISHED
            ):
                apply_browser_volume(webview, force=True)

        def uri_changed(webview, prop):
            nonlocal last_url
            uri = webview.get_uri() or ""
            if uri.startswith(("https://", "http://")):
                last_url = uri
                address.set_text(uri)

        def sync():
            nonlocal view

            root.update()

            kind = device.profile.device_type

            has_volume_buttons = kind in (
                "phone", "tablet", "television"
            )

            volume_down.set_visible(has_volume_buttons)
            volume_up.set_visible(has_volume_buttons)
            volume_mute.set_visible(has_volume_buttons)

            rotate_control.set_visible(
                kind in ("phone", "tablet")
            )

            rotate_control.set_sensitive(
                not fullscreen_active
                or getattr(controller, "_rotation_locked", False)
            )

            volume_mute.set_label(
                "Unmute" if runtime.audio.muted else "Mute"
            )
            if selector.get_active_id() != kind:
                selector.set_active_id(kind)

            status.set_text(
                f"{kind.title()} | {device.state.value.upper()}"
            )

            active = (
                device.state.value == "running"
                and runtime.current_app == "browser"
            )

            online = runtime.network.network_allowed()

            viewport.set_visible(
                active and not getattr(
                    controller, "_quick_panel_open", False
                )
            )
            offline.set_visible(active and not online)
            address.set_sensitive(online)

            if view is not None and (not active or not online):
                view.stop_loading()
                set_virtual_fullscreen(False)
                view.terminate_web_process()
                panel.remove(view)
                view = None

            if active:
                browser_width = 390
                geometry = getattr(controller, "_device_layout", None)

                if geometry:
                    x, y, scale, h, sx, sy, w = geometry
                    browser_width = max(1, int(w * scale))

                    left = int(x + sx * scale)
                    top = int(y + (sy + 29) * scale)
                    right = int(area.get_width() - x - (sx + w) * scale)
                    bottom = int(area.get_height() - y - (sy + h) * scale)

                    viewport.set_margin_start(max(0, left))
                    viewport.set_margin_top(max(0, top))
                    viewport.set_margin_end(max(0, right))
                    viewport.set_margin_bottom(max(0, bottom))

                if online and view is None:
                    session = WebKit.NetworkSession.new_ephemeral()

                    session.connect(
                        "download-started",
                        lambda s, download: download.cancel()
                    )

                    view = WebKit.WebView(network_session=session)
                    view.set_vexpand(True)
                    view.connect("decide-policy", policy)
                    view.connect("enter-fullscreen", enter_fullscreen)
                    view.connect("leave-fullscreen", leave_fullscreen)

                    view.connect("notify::uri", uri_changed)
                    view.connect("load-changed", browser_load_changed)

                    panel.append(view)
                    configure_browser(view, kind, browser_width)
                    view.load_uri(last_url)

                elif online and view is not None:
                    if configure_browser(view, kind, browser_width):
                        view.reload()


            if view is not None:
                muted = (
                    runtime.audio.muted
                    or runtime.audio.volume == 0
                )

                if view.get_is_muted() != muted:
                    view.set_is_muted(muted)

                apply_browser_volume(view)

            return True

        viewport.set_visible(False)
        layout.append(overlay)

        window.set_child(layout)
        window.present()

        GLib.timeout_add(80, sync)

    app = Gtk.Application(
        application_id="com.dovely.vdl.integrated"
    )

    app.connect("activate", activate)

    try:
        app.run([])
    finally:
        runtime.audio.stop()
        root.destroy()
