"""VDL native Linux simulator frontend."""

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("WebKit", "6.0")

from gi.repository import Gtk, WebKit
from vdl.runtime.engine import OSRuntime


def activate(app):
    runtime = OSRuntime("workspace/os")
    runtime.boot()

    window = Gtk.ApplicationWindow(application=app)
    window.set_title("VDL Native Simulator")
    window.set_default_size(400, 700)

    layout = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
    layout.append(Gtk.Label(label="VDL Virtual Phone"))

    screen = Gtk.Stack()
    screen.set_vexpand(True)

    home = Gtk.Box(
        orientation=Gtk.Orientation.VERTICAL,
        spacing=15
    )

    home.append(Gtk.Label(label="Virtual OS"))

    launch = Gtk.Button(label="Browser")
    home.append(launch)

    settings_button = Gtk.Button(label="Settings")
    home.append(settings_button)

    settings = Gtk.Box(
        orientation=Gtk.Orientation.VERTICAL,
        spacing=12
    )

    settings.append(Gtk.Label(label="Network & Internet"))

    wifi = Gtk.Button()
    airplane = Gtk.Button()
    network_status = Gtk.Label()

    settings.append(wifi)
    settings.append(airplane)
    settings.append(network_status)

    offline = Gtk.Label(
        label="You are offline. Enable Wi-Fi in Settings."
    )

    screen.add_named(settings, "settings")
    screen.add_named(offline, "offline")

    panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
    toolbar = Gtk.Box(spacing=3)

    session = WebKit.NetworkSession.new_ephemeral()
    browser = WebKit.WebView(network_session=session)
    browser.set_vexpand(True)

    address = Gtk.Entry()
    address.set_hexpand(True)
    address.set_placeholder_text("Website address")

    def navigate(entry):
        url = entry.get_text().strip()

        if not url:
            return

        if "://" not in url:
            url = "https://" + url

        if url.startswith(("https://", "http://")):
            browser.load_uri(url)

    address.connect("activate", navigate)

    for label, action in (
        ("<", browser.go_back),
        (">", browser.go_forward),
        ("Reload", browser.reload),
        ("Stop", browser.stop_loading),
    ):
        button = Gtk.Button(label=label)
        button.connect("clicked", lambda b, a=action: a())
        toolbar.append(button)

    browser.connect(
        "notify::uri",
        lambda view, prop: address.set_text(view.get_uri() or "")
    )

    toolbar.append(address)
    panel.append(toolbar)
    panel.append(browser)

    screen.add_named(home, "home")
    screen.add_named(panel, "browser")

    def open_browser(button):
        runtime.open_app("browser")
        screen.set_visible_child_name("browser")

        if not browser.get_uri():
            browser.load_uri("https://www.google.com")

    def go_home(button):
        browser.stop_loading()
        runtime.go_home()
        screen.set_visible_child_name("home")


    network = runtime.network
    reconnect = False

    def update_network():
        nonlocal reconnect

        wifi.set_label(
            "Wi-Fi: ON" if network.wifi_enabled else "Wi-Fi: OFF"
        )

        airplane.set_label(
            "Airplane Mode: ON" if network.airplane_mode
            else "Airplane Mode: OFF"
        )

        wifi.set_sensitive(not network.airplane_mode)

        network_status.set_text(
            "Network enabled" if network.network_allowed()
            else "Offline"
        )

        if not network.network_allowed():
            browser.stop_loading()

            if browser.get_uri() and not reconnect:
                browser.terminate_web_process()

            reconnect = True

    def toggle_wifi(button):
        network.set_wifi(not network.wifi_enabled)
        update_network()

    def toggle_airplane(button):
        network.set_airplane_mode(not network.airplane_mode)
        update_network()

    def open_settings(button):
        runtime.open_app("settings")
        update_network()
        screen.set_visible_child_name("settings")

    def network_policy(view, decision, kind):
        if not network.network_allowed():
            decision.ignore()
            return True
        return False

    def open_managed_browser(button):
        nonlocal reconnect

        if not network.network_allowed():
            runtime.open_app("browser")
            screen.set_visible_child_name("offline")
            return

        open_browser(button)

        if reconnect:
            reconnect = False
            browser.load_uri("https://www.google.com")

    browser.connect("decide-policy", network_policy)
    wifi.connect("clicked", toggle_wifi)
    airplane.connect("clicked", toggle_airplane)
    settings_button.connect("clicked", open_settings)
    launch.connect("clicked", open_managed_browser)

    update_network()

    home_button = Gtk.Button(label="HOME")
    home_button.connect("clicked", go_home)

    layout.append(screen)
    layout.append(home_button)

    window.set_child(layout)
    window.present()


if __name__ == "__main__":
    app = Gtk.Application(
        application_id="com.dovely.vdl.native"
    )
    app.connect("activate", activate)
    app.run()
