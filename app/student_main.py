"""
Veyon DualCursor — Student Edition (VeyonStudent.exe)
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
from PyQt5.QtWidgets import (  # noqa: E402
    QAction,
    QApplication,
    QMenu,
    QMessageBox,
    QSystemTrayIcon,
)

from core.config import APP_NAME, ConfigManager  # noqa: E402
from core.logging_utils import install_exception_hooks, setup_logging  # noqa: E402
from core.native import (  # noqa: E402
    HAS_NATIVE_INPUT,
    HAS_NATIVE_TRANSPORT,
    HAS_NATIVE_VIDEO,
    backend_name,
)
from student.agent import StudentAgent  # noqa: E402
from student.student_window import StudentMainWindow  # noqa: E402
from ui.configurator import ConfiguratorDialog  # noqa: E402


def create_student_icon() -> QIcon:
    pm = QPixmap(64, 64)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing, True)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#0F766E"))
    p.drawRoundedRect(4, 4, 56, 56, 14, 14)

    c1 = QPolygonF(
        [
            QPointF(16, 15),
            QPointF(16, 40),
            QPointF(23, 34),
            QPointF(29, 44),
            QPointF(33, 42),
            QPointF(27, 32),
            QPointF(35, 32),
        ]
    )
    p.setPen(QPen(QColor("#FFFFFF"), 1.5))
    p.setBrush(QColor("#38BDF8"))
    p.drawPolygon(c1)

    c2 = QPolygonF(
        [
            QPointF(33, 21),
            QPointF(33, 46),
            QPointF(40, 40),
            QPointF(46, 50),
            QPointF(50, 48),
            QPointF(44, 38),
            QPointF(52, 38),
        ]
    )
    p.setPen(QPen(QColor("#FFFFFF"), 1.5))
    p.setBrush(QColor("#FF4D2D"))
    p.drawPolygon(c2)
    p.end()
    return QIcon(pm)


def main() -> int:
    logger = setup_logging("student")
    logger.info(
        "Core backend: %s (transport=%s, video=%s, input=%s)",
        backend_name(),
        HAS_NATIVE_TRANSPORT,
        HAS_NATIVE_VIDEO,
        HAS_NATIVE_INPUT,
    )
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
            "Antigravity.VeyonDualCursor.Student.2.0"
        )
    except Exception:
        pass

    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)

    app = QApplication(sys.argv)
    app.setApplicationName(f"{APP_NAME} — Ученик")
    icon = create_student_icon()
    app.setWindowIcon(icon)
    install_exception_hooks("student")

    tray_available = QSystemTrayIcon.isSystemTrayAvailable()
    app.setQuitOnLastWindowClosed(not tray_available)

    cfg_mgr = ConfigManager(edition="student")
    cfg_mgr.config.role = "student"

    agent = StudentAgent(cfg_mgr)
    if not agent.start():
        QMessageBox.critical(
            None,
            "Veyon Student",
            f"Не удалось запустить агент на порту {cfg_mgr.config.listen_port}.\n\n"
            "Вероятно, порт занят другой программой или не хватает прав.\n"
            "Проверьте лог: %APPDATA%\\VeyonDualCursor\\logs\\student.log",
        )
        return 1

    win = StudentMainWindow(cfg_mgr, agent)
    win.tray_available = tray_available
    if not tray_available:
        win.btn_tray.setEnabled(False)
        win.btn_tray.setText("Трей недоступен")

    def open_cfg():
        old_net = (
            cfg_mgr.config.listen_port,
            cfg_mgr.config.discovery_port,
            cfg_mgr.config.teacher_port,
        )
        dlg = ConfiguratorDialog(cfg_mgr, win)
        if dlg.exec_() == dlg.Accepted:
            cfg = cfg_mgr.config
            agent.cursor_overlay.configure(
                color=cfg.cursor_color,
                label=cfg.cursor_label,
                size=cfg.cursor_size,
                show_ripple=cfg.show_click_ripple,
            )
            agent.lock_overlay.allow_emergency = cfg.allow_emergency_unlock
            agent.lock_overlay.pin = cfg.emergency_unlock_pin
            new_net = (cfg.listen_port, cfg.discovery_port, cfg.teacher_port)
            if new_net != old_net:
                if not agent.restart():
                    QMessageBox.warning(
                        win,
                        "Порты",
                        "Не удалось занять новые порты. Проверьте, не заняты ли они "
                        "другой программой, и перезапустите приложение.",
                    )

    win.open_config_requested.connect(open_cfg)
    win.show()

    def quit_app():
        win.force_quit()
        agent.stop()
        app.quit()

    if tray_available:
        tray = QSystemTrayIcon(icon, app)
        tray.setToolTip(f"{APP_NAME} — Ученик (порт {cfg_mgr.config.listen_port})")
        menu = QMenu()

        act_show = QAction("Открыть окно ученика", menu)
        act_show.triggered.connect(lambda: (win.show(), win.raise_(), win.activateWindow()))
        menu.addAction(act_show)

        act_cfg = QAction("Настройки", menu)
        act_cfg.triggered.connect(open_cfg)
        menu.addAction(act_cfg)

        menu.addSeparator()
        act_exit = QAction("Выход", menu)
        act_exit.triggered.connect(quit_app)
        menu.addAction(act_exit)

        tray.setContextMenu(menu)
        tray.activated.connect(
            lambda reason: (win.show(), win.raise_(), win.activateWindow())
            if reason == QSystemTrayIcon.DoubleClick
            else None
        )
        tray.show()

    app.aboutToQuit.connect(agent.stop)
    return app.exec_()


if __name__ == "__main__":
    sys.exit(main())
