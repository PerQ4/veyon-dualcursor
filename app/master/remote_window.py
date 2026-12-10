"""
Interactive Remote View & Control window featuring the Teacher Second Cursor.
"""

import math
import time
from typing import Optional, Tuple

from PyQt5.QtCore import QPoint, QPointF, QRect, Qt, pyqtSignal
from PyQt5.QtGui import (
    QColor,
    QFont,
    QImage,
    QKeyEvent,
    QMouseEvent,
    QPainter,
    QPen,
    QPixmap,
    QPolygonF,
    QWheelEvent,
)
from PyQt5.QtWidgets import (
    QCheckBox,
    QInputDialog,
    QMainWindow,
    QPushButton,
    QScrollArea,
    QToolBar,
    QWidget,
)

from core.config import AppConfig
from master.client import StudentConnection


QT_KEY_TO_VK = {
    Qt.Key_Backspace: 0x08,
    Qt.Key_Tab: 0x09,
    Qt.Key_Return: 0x0D,
    Qt.Key_Enter: 0x0D,
    Qt.Key_Shift: 0x10,
    Qt.Key_Control: 0x11,
    Qt.Key_Alt: 0x12,
    Qt.Key_Pause: 0x13,
    Qt.Key_CapsLock: 0x14,
    Qt.Key_Escape: 0x1B,
    Qt.Key_Space: 0x20,
    Qt.Key_PageUp: 0x21,
    Qt.Key_PageDown: 0x22,
    Qt.Key_End: 0x23,
    Qt.Key_Home: 0x24,
    Qt.Key_Left: 0x25,
    Qt.Key_Up: 0x26,
    Qt.Key_Right: 0x27,
    Qt.Key_Down: 0x28,
    Qt.Key_Insert: 0x2D,
    Qt.Key_Delete: 0x2E,
    Qt.Key_Meta: 0x5B,
    Qt.Key_F1: 0x70,
    Qt.Key_F2: 0x71,
    Qt.Key_F3: 0x72,
    Qt.Key_F4: 0x73,
    Qt.Key_F5: 0x74,
    Qt.Key_F6: 0x75,
    Qt.Key_F7: 0x76,
    Qt.Key_F8: 0x77,
    Qt.Key_F9: 0x78,
    Qt.Key_F10: 0x79,
    Qt.Key_F11: 0x7A,
    Qt.Key_F12: 0x7B,
}


class RemoteCanvas(QWidget):
    """Displays student's live screen and maps Teacher cursor coordinates accurately."""

    def __init__(self, conn: StudentConnection, config: AppConfig, parent=None):
        super().__init__(parent)
        self.conn = conn
        self.config = config

        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)

        self.view_only = False
        self.laser_only = False
        self.keyboard_enabled = True
        self.restore_focus = config.restore_student_focus
        self.fit_to_window = True

        self._pixmap: Optional[QPixmap] = None
        self._origin_x = 0
        self._origin_y = 0
        self._remote_w = 1920
        self._remote_h = 1080
        self._student_cursor: Optional[Tuple[int, int]] = None
        self._teacher_cursor: Optional[Tuple[int, int]] = None

        self._last_move_sent = 0.0
        self._last_sent_xy: Optional[Tuple[int, int]] = None

        # Smart click-vs-drag tracking
        self._pressed_btn: Optional[str] = None
        self._press_widget_pos: Optional[QPoint] = None
        self._press_remote_xy: Optional[Tuple[int, int]] = None
        self._is_dragging = False
        self._skip_next_release = False

    def set_frame(self, jpeg_bytes: bytes, header: dict) -> None:
        img = QImage.fromData(jpeg_bytes, "JPEG")
        if img.isNull():
            return
        self._pixmap = QPixmap.fromImage(img)
        self._origin_x = int(header.get("origin_x", 0))
        self._origin_y = int(header.get("origin_y", 0))
        self._remote_w = max(1, int(header.get("width", self._pixmap.width())))
        self._remote_h = max(1, int(header.get("height", self._pixmap.height())))
        if "cursor_x" in header and "cursor_y" in header:
            self._student_cursor = (int(header["cursor_x"]), int(header["cursor_y"]))

        if not self.fit_to_window:
            self.setMinimumSize(self._remote_w, self._remote_h)
            self.resize(self._remote_w, self._remote_h)
        else:
            self.setMinimumSize(320, 200)
        self.update()

    def _target_rect(self) -> QRect:
        if not self._pixmap:
            return self.rect()
        if not self.fit_to_window:
            return QRect(0, 0, self._remote_w, self._remote_h)
        w, h = self.width(), self.height()
        rw, rh = self._remote_w, self._remote_h
        scale = min(w / float(rw), h / float(rh))
        dw = max(1, int(rw * scale))
        dh = max(1, int(rh * scale))
        dx = (w - dw) // 2
        dy = (h - dh) // 2
        return QRect(dx, dy, dw, dh)

    def _widget_to_remote(self, pos: QPoint) -> Tuple[int, int]:
        rect = self._target_rect()
        rx = (pos.x() - rect.x()) / max(1.0, float(rect.width()))
        ry = (pos.y() - rect.y()) / max(1.0, float(rect.height()))
        rx = max(0.0, min(1.0, rx))
        ry = max(0.0, min(1.0, ry))
        tx = self._origin_x + int(round(rx * (self._remote_w - 1)))
        ty = self._origin_y + int(round(ry * (self._remote_h - 1)))
        return tx, ty

    def _remote_to_widget(self, tx: int, ty: int) -> QPointF:
        rect = self._target_rect()
        nx = (tx - self._origin_x) / max(1.0, float(self._remote_w - 1))
        ny = (ty - self._origin_y) / max(1.0, float(self._remote_h - 1))
        return QPointF(rect.x() + nx * rect.width(), rect.y() + ny * rect.height())

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.SmoothPixmapTransform, True)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.fillRect(self.rect(), QColor("#0B0F19"))

        if not self._pixmap:
            painter.setPen(QColor("#94A3B8"))
            painter.setFont(QFont("Segoe UI", 13))
            painter.drawText(self.rect(), Qt.AlignCenter, "Подключение к экрану ученика...")
            return

        rect = self._target_rect()
        painter.drawPixmap(rect, self._pixmap)

        # Subtle Student Cursor marker
        if self._student_cursor:
            sp = self._remote_to_widget(*self._student_cursor)
            painter.setPen(QPen(QColor("#38BDF8"), 1.6))
            painter.setBrush(QColor(56, 189, 248, 70))
            painter.drawEllipse(sp, 6, 6)

        # Crisp local preview of Teacher Cursor
        if not self.view_only and self._teacher_cursor:
            tp = self._remote_to_widget(*self._teacher_cursor)
            tc = QColor(self.config.cursor_color)
            poly = QPolygonF(
                [
                    tp,
                    tp + QPointF(0, 16),
                    tp + QPointF(4.5, 12),
                    tp + QPointF(8, 19),
                    tp + QPointF(10.5, 17.8),
                    tp + QPointF(7, 11),
                    tp + QPointF(12.5, 11),
                ]
            )
            painter.setPen(QPen(QColor("#FFFFFF"), 1.4))
            painter.setBrush(tc)
            painter.drawPolygon(poly)

    @staticmethod
    def _qt_btn_name(btn: int) -> str:
        if btn == Qt.RightButton:
            return "right"
        if btn == Qt.MiddleButton:
            return "middle"
        return "left"

    def mouseMoveEvent(self, event: QMouseEvent):
        if self.view_only or not self._pixmap:
            return
        tx, ty = self._widget_to_remote(event.pos())
        self._teacher_cursor = (tx, ty)

        # Check if user initiated a drag (> 6px movement while button held)
        if (
            not self.laser_only
            and self._pressed_btn
            and self._press_widget_pos is not None
            and not self._is_dragging
        ):
            dist = math.hypot(
                event.pos().x() - self._press_widget_pos.x(),
                event.pos().y() - self._press_widget_pos.y(),
            )
            if dist >= 6.0 and self._press_remote_xy is not None:
                self._is_dragging = True
                px, py = self._press_remote_xy
                self.conn.send_cursor_click(
                    px,
                    py,
                    button=self._pressed_btn,
                    action="down",
                    mode="atomic",
                    restore_focus=self.restore_focus,
                )

        now = time.monotonic()
        if now - self._last_move_sent >= 0.022 or self._is_dragging:
            if self._last_sent_xy != (tx, ty):
                self.conn.send_cursor_state(
                    active=True,
                    visible=True,
                    x=tx,
                    y=ty,
                    laser_only=self.laser_only,
                )
                self._last_sent_xy = (tx, ty)
                self._last_move_sent = now
        self.update()

    def mousePressEvent(self, event: QMouseEvent):
        self.setFocus()
        if self.view_only or self.laser_only or not self._pixmap:
            return
        tx, ty = self._widget_to_remote(event.pos())
        self._teacher_cursor = (tx, ty)
        self._pressed_btn = self._qt_btn_name(event.button())
        self._press_widget_pos = event.pos()
        self._press_remote_xy = (tx, ty)
        self._is_dragging = False
        self._skip_next_release = False
        self.conn.send_cursor_state(active=True, visible=True, x=tx, y=ty, laser_only=False)
        self.update()

    def mouseReleaseEvent(self, event: QMouseEvent):
        if self.view_only or self.laser_only or not self._pixmap:
            return
        if self._skip_next_release:
            self._skip_next_release = False
            self._pressed_btn = None
            return

        btn = self._qt_btn_name(event.button())
        tx, ty = self._widget_to_remote(event.pos())
        if self._is_dragging:
            self.conn.send_cursor_click(
                tx,
                ty,
                button=btn,
                action="up",
                mode="atomic",
                restore_focus=self.restore_focus,
            )
        elif self._pressed_btn == btn:
            self.conn.send_cursor_click(
                tx,
                ty,
                button=btn,
                action="click",
                mode="atomic",
                restore_focus=self.restore_focus,
            )

        self._pressed_btn = None
        self._press_widget_pos = None
        self._press_remote_xy = None
        self._is_dragging = False

    def mouseDoubleClickEvent(self, event: QMouseEvent):
        if self.view_only or self.laser_only or not self._pixmap:
            return
        btn = self._qt_btn_name(event.button())
        tx, ty = self._widget_to_remote(event.pos())
        self._skip_next_release = True
        self._pressed_btn = None
        self._is_dragging = False
        self.conn.send_cursor_click(
            tx,
            ty,
            button=btn,
            action="dblclick",
            mode="atomic",
            restore_focus=self.restore_focus,
        )

    def wheelEvent(self, event: QWheelEvent):
        if self.view_only or self.laser_only or not self._pixmap:
            return
        tx, ty = self._widget_to_remote(event.pos())
        delta = event.angleDelta()
        self.conn.send_cursor_scroll(
            tx, ty, dx=delta.x(), dy=delta.y(), mode="atomic"
        )

    def keyPressEvent(self, event: QKeyEvent):
        if self.view_only or not self.keyboard_enabled:
            return
        key = event.key()
        mods = event.modifiers()
        vk = QT_KEY_TO_VK.get(key, 0)

        # Ctrl/Alt shortcuts -> send VK directly
        if vk and (
            key in QT_KEY_TO_VK
            or (mods & Qt.ControlModifier)
            or (mods & Qt.AltModifier)
        ):
            self._send_modifiers_and_key(mods, vk, "press")
            return

        # Alphanumeric with Ctrl/Alt (e.g. Ctrl+C, Ctrl+V)
        if (mods & Qt.ControlModifier) or (mods & Qt.AltModifier):
            if 0x20 <= key <= 0x5A:
                self._send_modifiers_and_key(mods, key, "press")
                return

        text = event.text()
        if text:
            self.conn.send_key_event(vk=0, action="text", text=text)
        elif vk:
            self.conn.send_key_event(vk=vk, action="press")

    def _send_modifiers_and_key(self, mods, vk: int, action: str) -> None:
        mod_vks = []
        if mods & Qt.ControlModifier:
            mod_vks.append(0x11)
        if mods & Qt.ShiftModifier:
            mod_vks.append(0x10)
        if mods & Qt.AltModifier:
            mod_vks.append(0x12)
        for mv in mod_vks:
            self.conn.send_key_event(vk=mv, action="down")
        self.conn.send_key_event(vk=vk, action="press")
        for mv in reversed(mod_vks):
            self.conn.send_key_event(vk=mv, action="up")


class RemoteViewWindow(QMainWindow):
    """Full Veyon-style Remote View / Remote Control window with Second Teacher Cursor."""

    closed_signal = pyqtSignal(str)

    def __init__(
        self,
        conn: StudentConnection,
        config: AppConfig,
        view_only: bool = False,
        parent=None,
    ):
        super().__init__(parent)
        self.conn = conn
        self.config = config

        mode_title = "Просмотр" if view_only else "Управление (Учительский курсор)"
        self.setWindowTitle(f"{conn.computer.name} ({conn.computer.host}) — {mode_title}")
        self.resize(1120, 700)
        self.setStyleSheet(
            """
            QMainWindow { background-color: #0F172A; color: #F8FAFC; }
            QToolBar {
                background-color: #1E293B;
                border-bottom: 1px solid #334155;
                spacing: 6px;
                padding: 4px 8px;
            }
            QToolButton, QPushButton {
                background-color: #334155;
                color: #F8FAFC;
                border: 1px solid #475569;
                border-radius: 6px;
                padding: 5px 10px;
                font-family: 'Segoe UI';
                font-size: 12px;
            }
            QToolButton:hover, QPushButton:hover { background-color: #475569; }
            QToolButton:checked, QPushButton:checked {
                background-color: #2563EB;
                border-color: #3B82F6;
            }
            QComboBox {
                background-color: #0F172A;
                color: #F8FAFC;
                border: 1px solid #475569;
                border-radius: 5px;
                padding: 4px 8px;
                font-size: 12px;
            }
            QCheckBox { color: #E2E8F0; font-size: 12px; }
            """
        )

        self.canvas = RemoteCanvas(conn, config)
        self.canvas.view_only = view_only

        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setWidget(self.canvas)
        self.scroll_area.setStyleSheet("border: none; background: #0B0F19;")
        self.setCentralWidget(self.scroll_area)

        self._build_toolbar(view_only)

        self.conn.stream_frame_updated.connect(self._on_frame)
        self.conn.start_stream(
            fps=config.remote_fps,
            quality=config.jpeg_quality,
            max_width=config.remote_max_width,
        )
        if not view_only:
            self.conn.send_cursor_state(active=True, visible=True)

    def _build_toolbar(self, view_only: bool) -> None:
        tb = QToolBar("Инструменты")
        tb.setMovable(False)
        self.addToolBar(tb)

        self.btn_control = QPushButton("🖱 Курсор")
        self.btn_control.setToolTip("Учительский курсор и управление")
        self.btn_control.setCheckable(True)
        self.btn_control.setChecked(not view_only)
        self.btn_control.toggled.connect(self._on_toggle_control)
        tb.addWidget(self.btn_control)

        self.btn_laser = QPushButton("🔴 Указка")
        self.btn_laser.setToolTip("Только показывать курсор, без кликов")
        self.btn_laser.setCheckable(True)
        self.btn_laser.toggled.connect(self._on_toggle_laser)
        tb.addWidget(self.btn_laser)

        self.chk_kbd = QCheckBox("Клавиатура")
        self.chk_kbd.setChecked(True)
        self.chk_kbd.toggled.connect(lambda v: setattr(self.canvas, "keyboard_enabled", v))
        tb.addWidget(self.chk_kbd)

        self.chk_restore = QCheckBox("Фокус ученику")
        self.chk_restore.setToolTip("Возвращать фокус окну ученика после клика")
        self.chk_restore.setChecked(self.config.restore_student_focus)
        self.chk_restore.toggled.connect(lambda v: setattr(self.canvas, "restore_focus", v))
        tb.addWidget(self.chk_restore)

        tb.addSeparator()

        self.btn_fit = QPushButton("⛶ Вписать")
        self.btn_fit.setToolTip("Вписать экран ученика в окно")
        self.btn_fit.setCheckable(True)
        self.btn_fit.setChecked(True)
        self.btn_fit.toggled.connect(self._on_toggle_fit)
        tb.addWidget(self.btn_fit)

        btn_shot = QPushButton("📷")
        btn_shot.setToolTip("Сделать снимок экрана")
        btn_shot.clicked.connect(self.conn.request_screenshot)
        tb.addWidget(btn_shot)

        btn_lock = QPushButton("🔒")
        btn_lock.setToolTip("Заблокировать экран ученика")
        btn_lock.setCheckable(True)
        btn_lock.toggled.connect(lambda v: self.conn.set_lock(v))
        tb.addWidget(btn_lock)

        btn_msg = QPushButton("💬")
        btn_msg.setToolTip("Отправить сообщение")
        btn_msg.clicked.connect(self._send_quick_message)
        tb.addWidget(btn_msg)

    def _on_toggle_control(self, enabled: bool) -> None:
        self.canvas.view_only = not enabled
        self.conn.send_cursor_state(
            active=enabled, visible=enabled, laser_only=self.canvas.laser_only
        )
        self.canvas.update()

    def _on_toggle_laser(self, laser: bool) -> None:
        self.canvas.laser_only = laser
        if laser and self.canvas.view_only:
            self.btn_control.setChecked(True)
        self.conn.send_cursor_state(
            active=not self.canvas.view_only,
            visible=not self.canvas.view_only,
            laser_only=laser,
        )

    def _on_toggle_fit(self, fit: bool) -> None:
        self.canvas.fit_to_window = fit
        self.scroll_area.setWidgetResizable(fit)
        self.canvas.update()

    def _send_quick_message(self) -> None:
        text, ok = QInputDialog.getText(
            self, "Сообщение ученику", "Текст сообщения:"
        )
        if ok and text.strip():
            self.conn.send_message("Сообщение от учителя", text.strip())

    def _on_frame(self, comp_id: str, jpeg_bytes: bytes, header: dict) -> None:
        if comp_id == self.conn.computer.id:
            self.canvas.set_frame(jpeg_bytes, header)

    def closeEvent(self, event):
        self.conn.stop_stream()
        if not self.config.auto_show_cursor_on_connect:
            self.conn.send_cursor_state(active=False, visible=False)
        self.closed_signal.emit(self.conn.computer.id)
        super().closeEvent(event)
