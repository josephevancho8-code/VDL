"""Embedded web browser for the Qt simulator."""

import re
from urllib.parse import urlencode

from PySide6.QtCore import Qt, QUrl, QRect, QTimer
from PySide6.QtWebEngineCore import (
    QWebEnginePage,
    QWebEngineProfile,
    QWebEngineSettings,
    QWebEngineUrlRequestInterceptor,
)
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import (
    QApplication,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLineEdit,
    QPushButton,
    QLabel,
)


class NetworkGate(QWebEngineUrlRequestInterceptor):

    def __init__(self, parent=None):
        super().__init__(parent)
        self.online = False

    def interceptRequest(self, info):
        url = info.requestUrl()

        if url.toString() == "about:blank":
            return

        allowed = (
            self.online
            and url.scheme() in (
                "http", "https", "ws", "wss",
                "data", "blob", "about"
            )
        )

        if not allowed:
            info.block(True)


class BrowserPage(QWebEnginePage):

    def acceptNavigationRequest(self, url, kind, main_frame):
        scheme = url.scheme()

        if url.toString() == "about:blank":
            return True

        if main_frame:
            return scheme in ("http", "https")

        return scheme in (
            "http", "https", "data", "blob", "about"
        )

    def createWindow(self, kind):
        return None

    def chooseFiles(self, mode, old_files, mime_types):
        # Host file selection is not exposed to the guest.
        return []


class BrowserPanel(QWidget):

    def __init__(self, parent, go_home, fullscreen_changed):
        super().__init__(parent)

        self.setObjectName("vdlBrowserPanel")

        self.setAttribute(
            Qt.WidgetAttribute.WA_StyledBackground, True
        )

        self.setStyleSheet("""
            #vdlBrowserPanel {
                background-color: #263447;
            }

            #vdlBrowserPanel QPushButton {
                background-color: #3c4f69;
                color: #f5f7fc;
                border: 1px solid #657892;
                border-radius: 3px;
                padding: 2px 4px;
                font-size: 11px;
            }

            #vdlBrowserPanel QPushButton:hover {
                background-color: #536d91;
            }

            #vdlBrowserPanel QPushButton:pressed {
                background-color: #24334a;
            }

            #vdlBrowserPanel QLineEdit {
                background-color: #162133;
                color: #ffffff;
                border: 1px solid #657892;
                border-radius: 3px;
                padding: 3px;
                font-size: 11px;
            }

            #vdlBrowserPanel QLabel {
                color: #f5f7fc;
            }
        """)

        self.last_url = "https://www.google.com/"
        self.loaded = False

        self.fullscreen = False
        self.fullscreen_changed = fullscreen_changed
        self.chrome = []
        self.media_volume = 50
        self.applied_volume = None

        self.profile = QWebEngineProfile(
            QApplication.instance()
        )

        self.gate = NetworkGate(self.profile)

        self.profile.setUrlRequestInterceptor(self.gate)

        self.profile.downloadRequested.connect(
            lambda download: download.cancel()
        )

        self.default_agent = self.profile.httpUserAgent()

        chrome = re.search(
            r"Chrome/([\d.]+)", self.default_agent
        )

        version = chrome.group(1) if chrome else "140.0.0.0"

        self.mobile_agent = (
            "Mozilla/5.0 (Linux; Android 14; VDL) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            f"Chrome/{version} Mobile Safari/537.36"
        )

        self.mobile = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(3, 3, 3, 3)
        layout.setSpacing(3)

        address_row = QHBoxLayout()
        address_row.setSpacing(3)

        self.address = QLineEdit()
        self.address.setPlaceholderText("Search or enter URL")
        self.address.setMinimumWidth(0)

        self.address.returnPressed.connect(self.navigate)

        address_row.addWidget(self.address, 1)
        self.chrome.append(self.address)

        go = QPushButton("Go")
        go.clicked.connect(self.navigate)
        address_row.addWidget(go)
        self.chrome.append(go)

        layout.addLayout(address_row)

        self.view = QWebEngineView()
        self.view.setMinimumSize(0, 0)

        self.page = BrowserPage(
            self.profile, self.view
        )

        self.view.setPage(self.page)

        settings = self.page.settings()
        attribute = QWebEngineSettings.WebAttribute

        settings.setAttribute(
            attribute.FullScreenSupportEnabled, True
        )

        self.page.fullScreenRequested.connect(
            self.handle_fullscreen
        )

        self.page.loadFinished.connect(
            lambda success: self.apply_volume(force=True)
            if success else None
        )

        settings.setAttribute(
            attribute.LocalContentCanAccessFileUrls, False
        )

        settings.setAttribute(
            attribute.LocalContentCanAccessRemoteUrls, False
        )

        settings.setAttribute(
            attribute.JavascriptCanOpenWindows, False
        )

        if hasattr(self.page, "permissionRequested"):
            self.page.permissionRequested.connect(
                lambda permission: permission.deny()
            )

        navigation = QHBoxLayout()
        navigation.setSpacing(2)

        for title, action in (
            ("‹", self.view.back),
            ("›", self.view.forward),
            ("↻", self.view.reload),
            ("Home", go_home),
        ):
            button = QPushButton(title)
            button.setMinimumWidth(24)
            button.clicked.connect(action)
            navigation.addWidget(button)
            self.chrome.append(button)

        layout.addLayout(navigation)

        self.offline = QLabel(
            "No internet connection\n"
            "Check your virtual network settings."
        )

        self.offline.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        self.offline.setWordWrap(True)

        layout.addWidget(self.offline, 1)
        layout.addWidget(self.view, 1)

        self.view.urlChanged.connect(self.url_changed)

        self.hide()

    def set_fullscreen_state(self, enabled):
        if self.fullscreen == enabled:
            return

        self.fullscreen = enabled

        for widget in self.chrome:
            widget.setVisible(not enabled)

        self.fullscreen_changed(enabled)

    def handle_fullscreen(self, request):
        enabled = request.toggleOn()

        if enabled and not self.gate.online:
            request.reject()
            return

        request.accept()

        self.set_fullscreen_state(enabled)

    def exit_fullscreen(self):
        if self.fullscreen:
            self.page.triggerAction(
                QWebEnginePage.WebAction.ExitFullScreen
            )

    def apply_volume(self, force=False):
        if not self.loaded or not self.gate.online:
            return

        if not force and self.applied_volume == self.media_volume:
            return

        self.applied_volume = self.media_volume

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

                    doc.addEventListener("load", event => {
                        if (event.target.tagName === "IFRAME")
                            apply(doc);
                    }, true);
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
        """.replace(
            "__VOLUME__", str(self.media_volume / 100)
        )

        # Execute in Qt's isolated application script world.
        self.page.runJavaScript(script, 1)

    def navigate(self):
        if not self.gate.online:
            return

        value = self.address.text().strip()

        if not value:
            return

        if value.lower().startswith(("http://", "https://")):
            url = value

        elif "://" in value:
            self.address.setText("Only HTTP and HTTPS supported")
            return

        elif "." in value and not any(
            character.isspace() for character in value
        ):
            url = "https://" + value

        else:
            url = (
                "https://www.google.com/search?"
                + urlencode({"q": value})
            )

        self.view.setUrl(QUrl(url))

    def url_changed(self, url):
        if url.scheme() in ("http", "https"):
            self.last_url = url.toString()

            if not self.address.hasFocus():
                self.address.setText(self.last_url)

    def deactivate(self):
        if self.fullscreen:
            self.exit_fullscreen()
            self.set_fullscreen_state(False)

        self.gate.online = False
        self.applied_volume = None

        if self.loaded:
            self.view.stop()
            self.view.setUrl(QUrl("about:blank"))
            self.loaded = False

    def sync(self, message):
        active = (
            message["state"] == "running"
            and message["current_app"] == "browser"
        )

        online = active and message["online"]

        if not active:
            self.deactivate()
            self.hide()
            return

        geometry = message.get("geometry")

        if not geometry:
            self.hide()
            return

        x, y, scale, height, sx, sy, width = geometry

        rect = QRect(
            int(x + sx * scale),
            int(y + (sy + 29) * scale),
            max(1, int(width * scale)),
            max(1, int((height - 29) * scale))
        )

        geometry_changed = self.geometry() != rect

        if geometry_changed:
            self.setGeometry(rect)

        mobile = message["device_type"] in (
            "phone", "tablet"
        )

        if self.mobile != mobile:
            self.mobile = mobile

            self.profile.setHttpUserAgent(
                self.mobile_agent if mobile
                else self.default_agent
            )

        zoom = (
            max(0.4, min(1.0, rect.width() / 390))
            if mobile else 1.0
        )

        if online:
            self.gate.online = True

            if not self.loaded:
                # Set zoom when starting a browsing session,
                # not while an existing page is rotating.
                self.view.setZoomFactor(zoom)
                self.loaded = True
                self.address.setText(self.last_url)
                self.view.setUrl(QUrl(self.last_url))
        else:
            self.deactivate()

        self.address.setEnabled(online)
        self.view.setVisible(online)
        self.offline.setVisible(not online)

        self.media_volume = max(
            0, min(100, int(message["volume"]))
        )

        muted = message["muted"] or self.media_volume == 0

        if self.page.isAudioMuted() != muted:
            self.page.setAudioMuted(muted)

        self.apply_volume()

        should_show = not message["quick_panel"]

        if should_show != self.isVisible():
            self.setVisible(should_show)

            if should_show:
                self.raise_()

        if geometry_changed and online:
            QTimer.singleShot(100, self.view.update)
