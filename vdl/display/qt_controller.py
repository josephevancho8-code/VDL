"""Local controller bridge for the Qt simulator."""

from types import SimpleNamespace


def run_controller(connection):
    import tkinter as tk

    from vdl.session import create_session
    from vdl.display.window import DeviceWindow

    root = None
    runtime = None

    try:
        manager, device, runtime, profiles = create_session()

        root = tk.Tk()
        root.withdraw()

        controller = DeviceWindow(
            root, manager, device, runtime, profiles
        )

        # Qt requests the shared drawing scene directly.
        controller._draw_device = lambda: None
        controller._draw_browser_screen = lambda *args: None

        actions = {
            "start": controller._start,
            "pause": controller._pause,
            "resume": controller._resume,
            "stop": controller._stop,
            "studio": controller._open_studio,
            "home": runtime.go_home,
            "os_manager": controller._open_os_manager,
            "backup_manager": controller._open_backup_manager,
            "rotate": controller._rotate_device,
            "fullscreen_rotation": controller._set_fullscreen_rotation,
            "device_type": controller._select_device_type,
            "volume": controller._change_media_volume,
            "mute": controller._toggle_media_mute,
            "adjust": controller._adjust_setting,
            "rename": controller._rename_device,
            "save_profile": controller._save_settings,
            "restore_profile": controller._reset_settings,
        }

        def pump():
            try:
                for _ in range(8):
                    if not connection.poll():
                        break

                    request = connection.recv()
                    kind = request.get("type")

                    try:
                        if kind == "render":
                            width = max(
                                1, min(8192, int(request["width"]))
                            )
                            height = max(
                                1, min(8192, int(request["height"]))
                            )

                            scene = controller.render_scene(
                                width, height
                            )

                            connection.send({
                                "type": "scene",
                                "scene": scene,
                                "device_type": device.profile.device_type,
                                "state": device.state.value,
                                "muted": runtime.audio.muted,
                                "volume": runtime.audio.volume,
                                "current_app": runtime.current_app,
                                "online": runtime.network.network_allowed(),
                                "geometry": getattr(
                                    controller, "_device_layout", None
                                ),
                                "quick_panel": getattr(
                                    controller, "_quick_panel_open", False
                                ),
                            })

                        elif kind == "action":
                            action = actions[request["name"]]
                            action(*request.get("args", []))

                        elif kind == "tap":
                            controller._on_screen_tap(
                                SimpleNamespace(
                                    x=request["x"],
                                    y=request["y"]
                                )
                            )

                        elif kind == "shutdown":
                            open_windows = [
                                child
                                for child in root.winfo_children()
                                if isinstance(child, tk.Toplevel)
                                and child.winfo_viewable()
                            ]

                            if open_windows:
                                connection.send({
                                    "type": "close_blocked"
                                })
                                continue

                            runtime.audio.stop()

                            connection.send({"type": "closed"})
                            root.quit()
                            return

                    except Exception as error:
                        connection.send({
                            "type": "error",
                            "message": str(error),
                            "render": kind == "render",
                        })

            except (EOFError, BrokenPipeError, OSError):
                root.quit()
                return

            root.after(20, pump)

        root.after(20, pump)
        root.mainloop()

    except Exception as error:
        try:
            connection.send({
                "type": "fatal",
                "message": str(error)
            })
        except OSError:
            pass

    finally:
        if runtime is not None:
            runtime.audio.stop()

        if root is not None:
            try:
                root.destroy()
            except tk.TclError:
                pass

        connection.close()
