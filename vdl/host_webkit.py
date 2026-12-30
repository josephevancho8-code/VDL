"""VDL Linux graphical browser adapter."""

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("WebKit", "6.0")

from gi.repository import Gtk, WebKit


def activate(app):
    window = Gtk.ApplicationWindow(application=app)
    window.set_title("VDL Browser")
    window.set_default_size(400, 640)

    layout = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
    toolbar = Gtk.Box(spacing=4)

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
    ):
        button = Gtk.Button(label=label)
        button.connect("clicked", lambda b, a=action: a())
        toolbar.append(button)

    toolbar.append(address)

    browser.connect(
        "notify::uri",
        lambda view, prop: address.set_text(view.get_uri() or "")
    )

    layout.append(toolbar)
    layout.append(browser)

    window.set_child(layout)
    browser.load_uri("https://www.google.com")
    window.present()


if __name__ == "__main__":
    app = Gtk.Application(application_id="com.dovely.vdl.browser")
    app.connect("activate", activate)
    app.run()
