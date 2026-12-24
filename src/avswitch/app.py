"""Application bootstrap: tray icon, single instance, autostart."""
from __future__ import annotations

import sys

from PySide6.QtCore import QCoreApplication, QStandardPaths
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtGui import QAction, QActionGroup, QIcon
from PySide6.QtWidgets import QApplication, QMenu, QMessageBox, \
    QSystemTrayIcon

from . import APP_NAME
from .config import Config
from .i18n import SUPPORTED, install_translator, resolved_language
from .ui.main_window import MainWindow

AUTOSTART_DIR = QStandardPaths.writableLocation(
    QStandardPaths.GenericConfigLocation) + "/autostart"
AUTOSTART_FILE = AUTOSTART_DIR + "/avswitch.desktop"


def _write_autostart(enabled: bool) -> None:
    import os
    if enabled:
        os.makedirs(AUTOSTART_DIR, exist_ok=True)
        exe = sys.executable
        content = (
            "[Desktop Entry]\n"
            "Type=Application\n"
            f"Name={APP_NAME}\n"
            f"Exec={exe} -m avswitch\n"
            "X-GNOME-Autostart-enabled=true\n"
            "Terminal=false\n"
        )
        with open(AUTOSTART_FILE, "w", encoding="utf-8") as f:
            f.write(content)
    else:
        try:
            os.remove(AUTOSTART_FILE)
        except OSError:
            pass


def _autostart_enabled() -> bool:
    import os
    return os.path.exists(AUTOSTART_FILE)


class TrayApp:
    def __init__(self, app: QApplication):
        self.app = app
        self.config = Config()
        self.window = MainWindow(self.config)

        app.setWindowIcon(self._icon())
        self.tray = QSystemTrayIcon(self._icon(), app)
        menu = QMenu()
        act_open = QAction(self._icon(), APP_NAME, menu)
        act_open.triggered.connect(self.show_window)
        menu.addAction(act_open)
        menu.addSeparator()

        self.act_autostart = QAction(
            QCoreApplication.translate("Tray", "自動起動"), menu)
        self.act_autostart.setCheckable(True)
        self.act_autostart.setChecked(_autostart_enabled())
        self.act_autostart.setIcon(QIcon.fromTheme("system-run"))
        self.act_autostart.toggled.connect(
            lambda c: _write_autostart(c))
        menu.addAction(self.act_autostart)

        # language submenu (manual override -> persisted, needs restart)
        lang_menu = menu.addMenu(
            QIcon.fromTheme("preferences-desktop-locale"),
            QCoreApplication.translate("Tray", "言語 / Language"))
        lang_group = QActionGroup(menu)
        lang_group.setExclusive(True)
        current_lang = resolved_language(self.config)
        for code, label in (("ja", "日本語"), ("en", "English")):
            act = QAction(label, lang_menu, checkable=True)
            act.setChecked(code == current_lang)
            act.triggered.connect(
                lambda _c=False, lc=code: self._set_language(lc))
            lang_group.addAction(act)
            lang_menu.addAction(act)

        menu.addSeparator()
        act_quit = QAction(
            QIcon.fromTheme("application-exit"),
            QCoreApplication.translate("Tray", "終了"), menu)
        act_quit.triggered.connect(app.quit)
        menu.addAction(act_quit)

        self.tray.setContextMenu(menu)
        self.tray.activated.connect(
            lambda r: self.show_window() if r == QSystemTrayIcon.Trigger else None)
        self.tray.show()

        self.window.show()

    @staticmethod
    def _icon() -> QIcon:
        from pathlib import Path
        svg = Path(__file__).parent / "resources" / "avswitch.svg"
        if svg.exists():
            return QIcon(str(svg))
        return QIcon.fromTheme("video-display", QIcon())

    def show_window(self) -> None:
        self.window.show()
        self.window.raise_()
        self.window.activateWindow()

    def _set_language(self, code: str) -> None:
        if code not in SUPPORTED or code == resolved_language(self.config):
            return
        self.config.set("language", code)
        QMessageBox.information(
            self.window, APP_NAME,
            QCoreApplication.translate(
                "Tray",
                "言語は次回起動時に適用されます。\n"
                "Language will be applied on next launch."))


IPC_NAME = "avswitch-single"


def run() -> int:
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("avswitch")
    app.setApplicationDisplayName(APP_NAME)
    app.setQuitOnLastWindowClosed(False)

    # install translator before any UI is built; keep a reference alive
    config = Config()
    _translator = install_translator(app, resolved_language(config))

    # single instance via QLocalSocket: if a server already exists,
    # send "raise" and exit so the running app shows its window.
    sock = QLocalSocket()
    sock.connectToServer(IPC_NAME)
    if sock.waitForConnected(300):
        sock.write(b"raise")
        sock.flush()
        sock.waitForBytesWritten(300)
        sock.disconnectFromServer()
        return 0

    tray = TrayApp(app)

    server = QLocalServer()
    QLocalServer.removeServer(IPC_NAME)  # clean up stale socket
    server.listen(IPC_NAME)
    server.newConnection.connect(
        lambda: (server.nextPendingConnection(), tray.show_window()))
    tray._server = server  # keep alive

    return app.exec()
