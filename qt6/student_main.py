"""Qt 6 + QML entrypoint for the student agent window."""

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "app"))

if os.environ.get("QT_QPA_PLATFORM") == "offscreen":
    os.environ.setdefault("QT_QUICK_BACKEND", "software")

from PySide6.QtCore import QTimer, QUrl  # noqa: E402
from PySide6.QtGui import QAction, QIcon  # noqa: E402
from PySide6.QtQml import QQmlApplicationEngine  # noqa: E402
from PySide6.QtQuickControls2 import QQuickStyle  # noqa: E402
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon  # noqa: E402

from qt6.student_backend import StudentBackend  # noqa: E402
from qt6.theme import xp_palette  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--screenshot", help="Save the student window to PNG and exit")
    parser.add_argument("--dialog", choices=["settings", "error", "filepicker"])
    args = parser.parse_args()

    QQuickStyle.setStyle("Basic")
    app = QApplication(sys.argv)
    app.setPalette(xp_palette())
    app.setApplicationName("Veyon DualCursor 3.0 — Ученик (Qt 6/QML)")
    app.setOrganizationName("Veyon DualCursor")

    icon_path = ROOT / "app" / "assets" / "student.ico"
    icon = QIcon(str(icon_path)) if icon_path.exists() else QIcon()
    app.setWindowIcon(icon)

    backend = StudentBackend()
    engine = QQmlApplicationEngine()
    engine.rootContext().setContextProperty("backend", backend)
    engine.load(QUrl.fromLocalFile(str(ROOT / "qt6" / "qml" / "StudentMain.qml")))
    roots = engine.rootObjects()
    if not roots:
        return 1

    window = roots[0]
    window.show()
    if args.dialog:
        QTimer.singleShot(300, lambda: window.setProperty("requestedDialog", args.dialog))

    tray_available = QSystemTrayIcon.isSystemTrayAvailable()
    backend.trayAvailable = tray_available
    app.setQuitOnLastWindowClosed(not tray_available)

    tray = None
    if tray_available:
        tray = QSystemTrayIcon(icon, app)
        tray.setToolTip("Veyon DualCursor — Ученик")
        menu = QMenu()
        action_show = QAction("Открыть окно ученика", menu)
        action_show.triggered.connect(lambda: (window.show(), window.raise_(), window.requestActivate()))
        menu.addAction(action_show)
        menu.addSeparator()
        action_exit = QAction("Выход", menu)
        action_exit.triggered.connect(lambda: (backend.quit(), app.quit()))
        menu.addAction(action_exit)
        tray.setContextMenu(menu)
        tray.activated.connect(
            lambda reason: (window.show(), window.raise_(), window.requestActivate())
            if reason == QSystemTrayIcon.DoubleClick
            else None
        )
        tray.show()

    if args.screenshot:
        target = Path(args.screenshot)
        target.parent.mkdir(parents=True, exist_ok=True)

        def capture():
            image = window.grabWindow()
            image.save(str(target), "PNG")
            print(target)
            app.quit()

        QTimer.singleShot(1200, capture)

    app.aboutToQuit.connect(backend.agent.stop)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
