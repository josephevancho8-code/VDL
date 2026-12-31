"""Qt6 native VDL simulator frontend."""

import multiprocessing

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QToolButton,
    QMenu,
    QVBoxLayout,
    QWidget,
)

from vdl.display.qt_renderer import QtRenderer
from vdl.display.qt_controller import run_controller


class DeviceDisplay(QWidget):

    tapped = Signal(float, float)

    def __init__(self):
        super().__init__()

        self.scene = None
        self.renderer = QtRenderer()
        self.setMinimumSize(320, 240)

    def paintEvent(self, event):
        painter = QPainter(self)

        try:
            painter.setRenderHint(
                QPainter.RenderHint.Antialiasing
            )

            painter.setRenderHint(
                QPainter.RenderHint.TextAntialiasing, True
            )

            painter.fillRect(
                self.rect(), QColor("#dfe5ef")
            )

            if self.scene is not None:
                self.renderer.render(painter, self.scene)

        finally:
            painter.end()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            position = event.position()

            self.tapped.emit(
                position.x(), position.y()
            )


class QtSimulator(QMainWindow):

    def __init__(self, connection, process):
        super().__init__()

        self.connection = connection
        self.process = process

        self.pending = False
        self.closing = False
        self.stopped = False

        self.setWindowTitle("VDL - Virtual Device Lab")
        self.resize(950, 760)
        self.setMinimumSize(720, 500)

        content = QWidget()
        layout = QVBoxLayout(content)

        toolbar = QHBoxLayout()

        toolbar.addWidget(QLabel("VDL"))

        for title, action in (
            ("Start", "start"),
            ("Pause", "pause"),
            ("Resume", "resume"),
            ("Stop", "stop"),
            ("Open Studio", "studio"),
            ("OS Manager", "os_manager"),
            ("Backup", "backup_manager"),
        ):
            self.add_button(toolbar, title, action)

        self.exit_fullscreen_button = QPushButton(
            "Exit Fullscreen"
        )

        self.exit_fullscreen_button.clicked.connect(
            self.exit_browser_fullscreen
        )

        self.exit_fullscreen_button.hide()
        toolbar.addWidget(self.exit_fullscreen_button)

        self.escape_shortcut = QShortcut(
            QKeySequence("Escape"), self
        )

        self.escape_shortcut.activated.connect(
            self.exit_browser_fullscreen
        )

        self.escape_shortcut.setEnabled(False)

        toolbar.addStretch()
        layout.addLayout(toolbar)

        hardware = QHBoxLayout()

        self.selector = QComboBox()

        for kind in (
            "phone", "tablet", "laptop",
            "workstation", "television", "console"
        ):
            self.selector.addItem(kind.title(), kind)

        self.selector.currentIndexChanged.connect(
            lambda index: self.action(
                "device_type",
                self.selector.itemData(index)
            )
        )

        hardware.addWidget(self.selector)

        hardware_button = QToolButton()
        hardware_button.setText("Hardware")

        menu = QMenu(hardware_button)

        for title, setting in (
            ("Resolution", "display"),
            ("Memory", "ram_mb"),
            ("CPU", "cpu_cores"),
        ):
            for direction in (-1, 1):
                item = menu.addAction(
                    f"{title} {'+' if direction == 1 else '-'}"
                )

                item.triggered.connect(
                    lambda checked=False, key=setting, d=direction:
                        self.action("adjust", key, d)
                )

        for title, action in (
            ("Rename", "rename"),
            ("Save Profile", "save_profile"),
            ("Restore Profile", "restore_profile"),
        ):
            item = menu.addAction(title)

            item.triggered.connect(
                lambda checked=False, name=action:
                    self.action(name)
            )

        hardware_button.setMenu(menu)
        hardware_button.setPopupMode(
            QToolButton.ToolButtonPopupMode.InstantPopup
        )

        hardware.addWidget(hardware_button)

        self.status = QLabel("Connecting...")
        hardware.addWidget(self.status)

        self.volume_down = self.add_button(
            hardware, "Vol -", "volume", -1
        )

        self.volume_up = self.add_button(
            hardware, "Vol +", "volume", 1
        )

        self.rotate = self.add_button(
            hardware, "Rotate", "rotate"
        )

        self.mute = self.add_button(
            hardware, "Mute", "mute"
        )

        hardware.addStretch()
        layout.addLayout(hardware)

        self.display = DeviceDisplay()
        self.browser = None

        self.display.tapped.connect(
            lambda x, y: self.send({
                "type": "tap", "x": x, "y": y
            })
        )

        layout.addWidget(self.display, 1)

        self.setCentralWidget(content)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.sync)
        self.timer.start(120)

    def browser_fullscreen(self, enabled):
        self.exit_fullscreen_button.setVisible(enabled)
        self.escape_shortcut.setEnabled(enabled)
        self.rotate.setEnabled(not enabled)

        self._fullscreen_generation = (
            getattr(self, "_fullscreen_generation", 0) + 1
        )

        generation = self._fullscreen_generation

        def settle_rotation():
            if generation == self._fullscreen_generation:
                self.action("fullscreen_rotation", enabled)

        QTimer.singleShot(500, settle_rotation)

    def exit_browser_fullscreen(self):
        if self.browser is not None:
            self.browser.exit_fullscreen()

    def add_button(self, layout, title, action, *args):
        button = QPushButton(title)

        button.clicked.connect(
            lambda checked=False: self.action(action, *args)
        )

        layout.addWidget(button)

        return button

    def send(self, message):
        if self.stopped:
            return

        try:
            self.connection.send(message)
        except (EOFError, BrokenPipeError, OSError):
            self.stopped = True
            self.status.setText("Controller disconnected")

    def action(self, name, *args):
        self.send({
            "type": "action",
            "name": name,
            "args": args
        })

    def sync(self):
        try:
            while self.connection.poll():
                message = self.connection.recv()
                kind = message["type"]

                if kind == "scene":
                    self.pending = False

                    self.display.scene = message["scene"]
                    self.display.update()

                    if (
                        self.browser is None
                        and message["state"] == "running"
                        and message["current_app"] == "browser"
                    ):
                        from vdl.display.qt_browser import BrowserPanel

                        self.browser = BrowserPanel(
                            self.display,
                            lambda: self.action("home"),
                            self.browser_fullscreen
                        )

                    if self.browser is not None:
                        self.browser.sync(message)


                    device_type = message["device_type"]

                    index = self.selector.findData(device_type)

                    if index >= 0:
                        self.selector.blockSignals(True)
                        self.selector.setCurrentIndex(index)
                        self.selector.blockSignals(False)

                    has_volume = device_type in (
                        "phone", "tablet", "television"
                    )

                    self.volume_down.setVisible(has_volume)
                    self.volume_up.setVisible(has_volume)
                    self.mute.setVisible(has_volume)

                    self.rotate.setVisible(
                        device_type in ("phone", "tablet")
                    )

                    self.mute.setText(
                        "Unmute" if message["muted"] else "Mute"
                    )

                    if not self.closing:
                        self.status.setText(
                            f'{device_type.title()} | '
                            f'{message["state"].upper()}'
                        )

                elif kind == "close_blocked":
                    self.closing = False
                    self.status.setText(
                        "Close Studio or OS Manager first"
                    )

                elif kind == "closed":
                    self.stopped = True
                    self.close()
                    return

                elif kind in ("error", "fatal"):
                    self.pending = False

                    self.status.setText(message["message"])
                    print("VDL:", message["message"])

                    if kind == "fatal":
                        self.stopped = True

            if (
                not self.pending
                and not self.closing
                and not self.stopped
                and self.process.is_alive()
            ):
                self.pending = True

                self.send({
                    "type": "render",
                    "width": self.display.width(),
                    "height": self.display.height()
                })

        except (EOFError, BrokenPipeError, OSError):
            self.stopped = True
            self.status.setText("Controller disconnected")

    def closeEvent(self, event):
        if self.stopped or not self.process.is_alive():
            if self.browser is not None:
                self.browser.deactivate()

            self.timer.stop()
            event.accept()
            return

        event.ignore()

        if not self.closing:
            self.closing = True
            self.status.setText("Closing...")
            self.send({"type": "shutdown"})


def run_qt():
    context = multiprocessing.get_context("spawn")
    connection, child = context.Pipe()

    process = context.Process(
        target=run_controller,
        args=(child,),
        name="VDL Runtime Controller"
    )

    process.start()
    child.close()

    app = QApplication([])
    window = QtSimulator(connection, process)

    try:
        window.show()
        app.exec()

    finally:
        if process.is_alive():
            try:
                connection.send({"type": "shutdown"})
            except OSError:
                pass

        process.join(timeout=3)
        connection.close()

        if process.is_alive():
            print(
                "Close remaining VDL Studio or dialog windows "
                "to finish shutting down."
            )
            process.join()
