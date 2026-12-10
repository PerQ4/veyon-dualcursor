"""
Veyon DualCursor — Teacher Edition (VeyonTeacher.exe)
"""

import ctypes
import os
import sys

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from core.input_engine import enable_dpi_awareness  # noqa: E402

enable_dpi_awareness()

from PyQt5.QtCore import Qt, QPointF  # noqa: E402
from PyQt5.QtGui import QColor, QIcon, QPainter, QPen, QPixmap, QPolygonF  # noqa: E402
from PyQt5.QtWidgets import QApplication  # noqa: E402

from core.config import APP_NAME, ConfigManager  # noqa: E402
from core.logging_utils import install_exception_hooks, setup_logging  # noqa: E402
from core.native import (  # noqa: E402
    HAS_NATIVE_INPUT,
    HAS_NATIVE_TRANSPORT,
    HAS_NATIVE_VIDEO,
    backend_name,
)
from master.main_window import MasterMainWindow  # noqa: E402
from ui.configurator import ConfiguratorDialog  # noqa: E402


def create_teacher_icon() -> QIcon:
    pm = QPixmap(64, 64)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing, True)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#1D4ED8"))
    p.drawRoundedRect(4, 4, 56, 56, 14, 14)

    c = QPolygonF(
        [
            QPointF(20, 14),
            QPointF(20, 44),
            QPointF(28, 37),
            QPointF(36, 50),
            QPointF(41, 47),
            QPointF(33, 34),
            QPointF(44, 34),
        ]
    )
    p.setPen(QPen(QColor("#FFFFFF"), 2.0))
    p.setBrush(QColor("#FF4D2D"))
    p.drawPolygon(c)
    p.end()
    return QIcon(pm)


def main() -> int:
    logger = setup_logging("teacher")
    logger.info(
        "Core backend: %s (transport=%s, video=%s, input=%s)",
        backend_name(),
        HAS_NATIVE_TRANSPORT,
        HAS_NATIVE_VIDEO,
        HAS_NATIVE_INPUT,
    )
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
            "Antigravity.VeyonDualCursor.Teacher.2.0"
        )
    except Exception:
        pass

    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)

    app = QApplication(sys.argv)
    app.setApplicationName(f"{APP_NAME} — Учитель")
    app.setWindowIcon(create_teacher_icon())
    install_exception_hooks("teacher")

    cfg_mgr = ConfigManager(edition="teacher")
    cfg_mgr.config.role = "master"

    win = MasterMainWindow(cfg_mgr, local_agent=None)
    win.setWindowTitle(f"{APP_NAME} — Издание Учителя")

    def open_cfg():
        dlg = ConfiguratorDialog(cfg_mgr, win)
        if dlg.exec_() == dlg.Accepted:
            win.reload_from_config()

    win.open_configurator_requested.connect(open_cfg)
    win.show()
    return app.exec_()


if __name__ == "__main__":
    sys.exit(main())
