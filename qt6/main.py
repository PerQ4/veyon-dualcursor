"""Qt 6 + QML entrypoint for the teacher console."""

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
from PySide6.QtGui import QGuiApplication  # noqa: E402
from PySide6.QtQml import QQmlApplicationEngine  # noqa: E402
from PySide6.QtQuickControls2 import QQuickStyle  # noqa: E402
from PySide6.QtQuick import QQuickWindow  # noqa: E402

from qt6.backend import Backend  # noqa: E402
from qt6.theme import xp_palette  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mock", action="store_true", help="Use sample data for UI work")
    parser.add_argument("--screenshot", help="Save the main window to PNG and exit")
    parser.add_argument("--remote", action="store_true", help="Open a mock remote stream")
    parser.add_argument("--dialog", choices=["config", "key", "discovery", "computer", "files", "run", "room", "error", "power", "filepicker"])
    args = parser.parse_args()

    QQuickStyle.setStyle("Basic")
    app = QGuiApplication(sys.argv)
    app.setPalette(xp_palette())
    app.setApplicationName("Veyon DualCursor 3.0 — Qt 6/QML")
    app.setOrganizationName("Veyon DualCursor")

    backend = Backend(mock=args.mock)
    engine = QQmlApplicationEngine()
    engine.addImageProvider("thumbnails", backend.images)
    engine.addImageProvider("streams", backend.streams)
    engine.rootContext().setContextProperty("backend", backend)

    qml = ROOT / "qt6" / "qml" / "Main.qml"
    engine.load(QUrl.fromLocalFile(str(qml)))
    roots = engine.rootObjects()
    if not roots:
        return 1

    window = roots[0]
    window.show()
    if args.remote:
        backend.openMockRemote()
    if args.dialog:
        QTimer.singleShot(300, lambda: window.setProperty("requestedDialog", args.dialog))

    if args.screenshot:
        target = Path(args.screenshot)
        target.parent.mkdir(parents=True, exist_ok=True)

        def capture():
            target_window = window
            if args.remote:
                remote = [obj for obj in window.findChildren(QQuickWindow) if obj.objectName == "remoteWindow"]
                if remote:
                    target_window = remote[0]
            image = target_window.grabWindow()
            image.save(str(target), "PNG")
            print(target)
            app.quit()

        QTimer.singleShot(1600, capture)

    app.aboutToQuit.connect(backend.shutdown)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
