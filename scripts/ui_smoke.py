"""Headless UI smoke test: renders main windows to PNG for visual inspection.

Run on a machine without a display:
    QT_QPA_PLATFORM=offscreen python scripts/ui_smoke.py
"""

import os
import socket
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE / "app"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtCore import QBuffer, QByteArray, Qt  # noqa: E402
from PyQt5.QtGui import QColor, QImage, QPainter  # noqa: E402
from PyQt5.QtWidgets import QApplication  # noqa: E402

from core.config import ConfigManager  # noqa: E402
from master.dialogs import FileTransferDialog  # noqa: E402
from master.main_window import MasterMainWindow  # noqa: E402
from master.remote_window import RemoteViewWindow  # noqa: E402
from master.client import StudentConnection  # noqa: E402
from student.agent import StudentAgent  # noqa: E402
from student.student_window import StudentMainWindow  # noqa: E402
from ui.configurator import ConfiguratorDialog  # noqa: E402


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def save(widget, name: str, out_dir: Path) -> None:
    for _ in range(5):
        QApplication.processEvents()
    path = out_dir / name
    if not widget.grab().save(str(path), "PNG"):
        raise RuntimeError(f"Could not save {path}")
    print(path)


def make_jpeg(width: int = 1280, height: int = 720) -> bytes:
    image = QImage(width, height, QImage.Format_RGB32)
    image.fill(QColor("#0B1220"))
    painter = QPainter(image)
    painter.fillRect(0, 0, width, 56, QColor("#1E293B"))
    painter.fillRect(40, 96, width - 80, height - 150, QColor("#172554"))
    painter.setPen(QColor("#93C5FD"))
    painter.drawText(
        image.rect().adjusted(40, 96, -40, -54),
        Qt.AlignCenter,
        "Рабочий стол ученика — тестовый кадр",
    )
    painter.end()
    buffer = QBuffer()
    buffer.open(QBuffer.WriteOnly)
    image.save(buffer, "JPEG", 80)
    return bytes(QByteArray(buffer.data()))


def main() -> int:
    out_dir = BASE / "artifacts" / "ui"
    out_dir.mkdir(parents=True, exist_ok=True)
    app = QApplication([])
    app.setApplicationName("Veyon DualCursor UI smoke")

    teacher_cfg = ConfigManager(path=str(out_dir / "config_teacher.json"), edition="teacher")
    teacher_cfg.config.reverse_port = free_port()
    teacher_cfg.config.rooms[0].computers[0].enabled = False
    teacher_cfg.save()

    teacher = MasterMainWindow(teacher_cfg)
    teacher.resize(1360, 820)
    teacher.show()
    jpeg = make_jpeg()
    card = teacher.cards.get(teacher_cfg.config.rooms[0].computers[0].id)
    if card is not None:
        card.set_online(True, "student@PC-01 • Chrome • ОЗУ 42%")
        card.update_thumbnail(jpeg)
        card.update_status(
            {
                "username": "student",
                "active_window": "Браузер — учебный портал",
                "ram_percent": 42,
                "teacher_cursor_active": True,
            }
        )
        card.set_selected(True)
    save(teacher, "01_teacher_main.png", out_dir)

    cfg_dialog = ConfiguratorDialog(teacher_cfg, teacher)
    cfg_dialog.show()
    save(cfg_dialog, "02_configurator.png", out_dir)
    cfg_dialog.close()

    fake_conn = StudentConnection(teacher_cfg.config.rooms[0].computers[0], teacher_cfg.config)
    remote = RemoteViewWindow(fake_conn, teacher_cfg.config, view_only=False, parent=teacher)
    remote.canvas.set_frame(
        jpeg,
        {
            "origin_x": 0,
            "origin_y": 0,
            "width": 1280,
            "height": 720,
            "cursor_x": 420,
            "cursor_y": 300,
        },
    )
    remote.canvas._teacher_cursor = (760, 360)
    remote.show()
    save(remote, "03_remote_window.png", out_dir)
    remote.close()

    files = FileTransferDialog([], teacher_cfg.config.student_files_dir, teacher)
    files.show()
    save(files, "04_file_transfer_send.png", out_dir)
    files.tabs.setCurrentIndex(1)
    save(files, "05_file_transfer_pull.png", out_dir)
    files.close()

    student_cfg = ConfigManager(path=str(out_dir / "config_student.json"), edition="student")
    agent = StudentAgent(student_cfg)
    student = StudentMainWindow(student_cfg, agent)
    student.resize(640, 760)
    student.show()
    save(student, "06_student_main.png", out_dir)

    teacher.close()
    student.force_quit()
    agent.stop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
