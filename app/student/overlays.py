"""
Student-side visual overlays:
  - TeacherCursorOverlay: independent, click-through second cursor with label and click ripples
  - LockScreenOverlay: fullscreen classroom screen lock with safe emergency unlock
  - DemoViewerWindow: fullscreen or windowed teacher screen broadcast receiver
  - TeacherMessageDialog: prominent classroom message popup
"""

import ctypes
import time
from typing import Optional

from PyQt5.QtCore import QPointF, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import (
    QColor,
    QFont,
    QImage,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QPolygonF,
)
from PyQt5.QtWidgets import (
    QInputDialog,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from core.input_engine import get_virtual_screen_rect


user32 = None
try:
    user32 = ctypes.WinDLL("user32", use_last_error=True)
except (AttributeError, OSError):
    pass

GWL_EXSTYLE = -20
WS_EX_TRANSPARENT = 0x00000020
WS_EX_LAYERED = 0x00080000
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_NOACTIVATE = 0x08000000

HWND_TOPMOST = -1
SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
SWP_NOACTIVATE = 0x0010
SWP_SHOWWINDOW = 0x0040


def _apply_click_through_exstyle(widget: QWidget) -> None:
    try:
        hwnd = int(widget.winId())
        ex = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
        ex |= WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE
        user32.SetWindowLongW(hwnd, GWL_EXSTYLE, ex)
        user32.SetWindowPos(
            hwnd, HWND_TOPMOST, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE
        )
    except Exception:
        pass


class TeacherCursorOverlay(QWidget):
    """
    Click-through transparent widget rendering the independent Teacher Second Cursor.
    Hotspot (pointer tip) is located at (HOTSPOT_X, HOTSPOT_Y) inside the widget.
    """

    HOTSPOT_X = 36
    HOTSPOT_Y = 36
    WIDGET_W = 220
    WIDGET_H = 110

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowFlags(
            Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.Tool
            | Qt.WindowTransparentForInput
            | Qt.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)

        self._tx = 300
        self._ty = 300
        self._color = QColor("#FF4D2D")
        self._label = "Учитель"
        self._scale = 1.25
        self._laser_only = False
        self._show_ripple = True

        # Active click ripple animation state
        self._ripple_progress = 0.0
        self._ripple_active = False
        self._ripple_color = QColor("#FF4D2D")

        self._anim_timer = QTimer(self)
        self._anim_timer.setInterval(16)
        self._anim_timer.timeout.connect(self._tick_animation)

        # Keep topmost without stealing focus
        self._topmost_timer = QTimer(self)
        self._topmost_timer.setInterval(1500)
        self._topmost_timer.timeout.connect(self._ensure_topmost)

        self.resize(self.WIDGET_W, self.WIDGET_H)

    def showEvent(self, event):
        super().showEvent(event)
        _apply_click_through_exstyle(self)
        self._topmost_timer.start()

    def hideEvent(self, event):
        super().hideEvent(event)
        self._topmost_timer.stop()

    def _ensure_topmost(self):
        if self.isVisible():
            try:
                hwnd = int(self.winId())
                user32.SetWindowPos(
                    hwnd, HWND_TOPMOST, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE
                )
            except Exception:
                pass

    def configure(
        self,
        color: Optional[str] = None,
        label: Optional[str] = None,
        size: Optional[float] = None,
        laser_only: Optional[bool] = None,
        show_ripple: Optional[bool] = None,
    ) -> None:
        if color:
            c = QColor(color)
            if c.isValid():
                self._color = c
        if label is not None:
            self._label = label
        if size is not None:
            self._scale = max(0.7, min(2.5, float(size)))
        if laser_only is not None:
            self._laser_only = bool(laser_only)
        if show_ripple is not None:
            self._show_ripple = bool(show_ripple)
        self.update()

    def move_cursor(self, tx: int, ty: int) -> None:
        self._tx = int(tx)
        self._ty = int(ty)
        # Convert physical screen coords to Qt logical coordinates if DPI scaled
        dpr = self.devicePixelRatioF() or 1.0
        lx = int(round(self._tx / dpr)) - self.HOTSPOT_X
        ly = int(round(self._ty / dpr)) - self.HOTSPOT_Y
        self.move(lx, ly)
        if not self.isVisible():
            self.show()
            _apply_click_through_exstyle(self)

    def trigger_click_ripple(self, button: str = "left") -> None:
        if not self._show_ripple:
            return
        if button == "right":
            self._ripple_color = QColor("#2D9CFF")
        elif button == "middle":
            self._ripple_color = QColor("#FFB020")
        else:
            self._ripple_color = QColor(self._color)
        self._ripple_progress = 0.05
        self._ripple_active = True
        if not self._anim_timer.isActive():
            self._anim_timer.start()
        self.update()

    def _tick_animation(self) -> None:
        self._ripple_progress += 0.08
        if self._ripple_progress >= 1.0:
            self._ripple_active = False
            self._ripple_progress = 0.0
            self._anim_timer.stop()
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)

        hx, hy = self.HOTSPOT_X, self.HOTSPOT_Y

        # 1. Expanding click ripple around hotspot
        if self._ripple_active:
            p = self._ripple_progress
            radius = 5.0 + p * 26.0
            alpha = int(230 * (1.0 - p))
            rc = QColor(self._ripple_color)
            rc.setAlpha(max(0, alpha))
            painter.setPen(QPen(rc, 2.5))
            painter.setBrush(Qt.NoBrush)
            painter.drawEllipse(QPointF(hx, hy), radius, radius)

            if p < 0.7:
                rc2 = QColor(self._ripple_color)
                rc2.setAlpha(int(120 * (1.0 - p / 0.7)))
                painter.setPen(Qt.NoPen)
                painter.setBrush(rc2)
                painter.drawEllipse(QPointF(hx, hy), 3.0 + p * 10.0, 3.0 + p * 10.0)

        # 2. Optional laser glow dot
        if self._laser_only:
            glow = QColor(self._color)
            glow.setAlpha(90)
            painter.setPen(Qt.NoPen)
            painter.setBrush(glow)
            painter.drawEllipse(QPointF(hx, hy), 10 * self._scale, 10 * self._scale)

        # 3. Vector arrow pointer
        s = self._scale
        arrow = QPolygonF(
            [
                QPointF(hx, hy),
                QPointF(hx, hy + 21 * s),
                QPointF(hx + 5.5 * s, hy + 16 * s),
                QPointF(hx + 10 * s, hy + 25 * s),
                QPointF(hx + 13.5 * s, hy + 23.5 * s),
                QPointF(hx + 9 * s, hy + 14.5 * s),
                QPointF(hx + 16 * s, hy + 14.5 * s),
            ]
        )

        # Subtle dark drop shadow
        shadow_poly = arrow.translated(1.5, 2.0)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(0, 0, 0, 95))
        painter.drawPolygon(shadow_poly)

        # Colored cursor fill with crisp white outline
        painter.setPen(QPen(QColor("#FFFFFF"), 1.8, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        painter.setBrush(self._color)
        painter.drawPolygon(arrow)

        # 4. Teacher badge pill
        if self._label:
            font = QFont("Segoe UI", 8, QFont.Bold)
            painter.setFont(font)
            fm = painter.fontMetrics()
            text_w = fm.horizontalAdvance(self._label)
            text_h = fm.height()
            badge_x = hx + 17 * s
            badge_y = hy + 16 * s
            pad_x, pad_y = 7, 3
            rect_w = text_w + pad_x * 2
            rect_h = text_h + pad_y * 2

            path = QPainterPath()
            path.addRoundedRect(badge_x, badge_y, rect_w, rect_h, 7, 7)

            painter.setPen(QPen(QColor(255, 255, 255, 210), 1.2))
            bg = QColor(self._color)
            bg.setAlpha(235)
            painter.setBrush(bg)
            painter.drawPath(path)

            painter.setPen(QColor("#FFFFFF"))
            painter.drawText(
                int(badge_x + pad_x),
                int(badge_y + pad_y + fm.ascent()),
                self._label,
            )


class LockScreenOverlay(QWidget):
    """Fullscreen classroom lock screen overlay."""

    emergency_unlocked = pyqtSignal()

    def __init__(self, allow_emergency: bool = True, pin: str = "0000", parent=None):
        super().__init__(parent)
        self.allow_emergency = allow_emergency
        self.pin = pin
        self._locked = False

        self.setWindowFlags(
            Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.Tool
        )
        self.setStyleSheet(
            """
            QWidget#LockBg {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                    stop:0 #0B1020, stop:0.5 #131B33, stop:1 #0A1326);
                color: #F1F5F9;
            }
            """
        )
        self.setObjectName("LockBg")

        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignCenter)
        layout.setSpacing(18)

        self.icon_label = QLabel("🔒")
        self.icon_label.setAlignment(Qt.AlignCenter)
        self.icon_label.setStyleSheet("font-size: 72px; background: transparent;")

        self.title_label = QLabel("Экран заблокирован учителем")
        self.title_label.setAlignment(Qt.AlignCenter)
        self.title_label.setStyleSheet(
            "font-family: 'Segoe UI'; font-size: 32px; font-weight: 700; color: #FFFFFF; background: transparent;"
        )

        self.msg_label = QLabel("Пожалуйста, обратите внимание на преподавателя.")
        self.msg_label.setAlignment(Qt.AlignCenter)
        self.msg_label.setWordWrap(True)
        self.msg_label.setMaximumWidth(760)
        self.msg_label.setStyleSheet(
            "font-family: 'Segoe UI'; font-size: 18px; color: #CBD5E1; background: transparent;"
        )

        self.clock_label = QLabel("")
        self.clock_label.setAlignment(Qt.AlignCenter)
        self.clock_label.setStyleSheet(
            "font-family: 'Segoe UI'; font-size: 14px; color: #64748B; background: transparent; margin-top: 12px;"
        )

        layout.addWidget(self.icon_label)
        layout.addWidget(self.title_label)
        layout.addWidget(self.msg_label)
        layout.addWidget(self.clock_label)

        if self.allow_emergency:
            self.unlock_btn = QPushButton("Аварийная разблокировка (PIN)")
            self.unlock_btn.setFixedWidth(260)
            self.unlock_btn.setCursor(Qt.PointingHandCursor)
            self.unlock_btn.setStyleSheet(
                """
                QPushButton {
                    background: rgba(255, 255, 255, 0.08);
                    color: #94A3B8;
                    border: 1px solid rgba(255, 255, 255, 0.14);
                    border-radius: 8px;
                    padding: 8px 14px;
                    font-size: 12px;
                }
                QPushButton:hover {
                    background: rgba(255, 255, 255, 0.16);
                    color: #FFFFFF;
                }
                """
            )
            self.unlock_btn.clicked.connect(self._prompt_emergency_unlock)
            layout.addSpacing(24)
            layout.addWidget(self.unlock_btn, alignment=Qt.AlignCenter)

        self._guard_timer = QTimer(self)
        self._guard_timer.setInterval(400)
        self._guard_timer.timeout.connect(self._guard_tick)

    def lock(self, message: str = "") -> None:
        if message:
            self.msg_label.setText(message)
        else:
            self.msg_label.setText("Пожалуйста, обратите внимание на преподавателя.")

        vx, vy, vw, vh = get_virtual_screen_rect()
        dpr = self.devicePixelRatioF() or 1.0
        self.setGeometry(
            int(vx / dpr),
            int(vy / dpr),
            max(800, int(vw / dpr)),
            max(600, int(vh / dpr)),
        )
        self._locked = True
        self.showFullScreen()
        self.raise_()
        self.activateWindow()
        self._guard_tick()
        self._guard_timer.start()

    def unlock(self) -> None:
        self._locked = False
        self._guard_timer.stop()
        self.hide()

    def _guard_tick(self) -> None:
        if not self._locked:
            return
        self.clock_label.setText(time.strftime("%H:%M:%S"))
        if not self.isActiveWindow():
            self.raise_()
            self.activateWindow()

    def _prompt_emergency_unlock(self) -> None:
        if not self.allow_emergency:
            return
        text, ok = QInputDialog.getText(
            self,
            "Аварийная разблокировка",
            "Введите PIN-код разблокировки:",
        )
        if ok and text == self.pin:
            self.unlock()
            self.emergency_unlocked.emit()

    def keyPressEvent(self, event):
        if (
            self.allow_emergency
            and event.key() == Qt.Key_U
            and (event.modifiers() & Qt.ControlModifier)
            and (event.modifiers() & Qt.AltModifier)
            and (event.modifiers() & Qt.ShiftModifier)
        ):
            self._prompt_emergency_unlock()
            return
        event.ignore()

    def closeEvent(self, event):
        if self._locked:
            event.ignore()
        else:
            super().closeEvent(event)


class DemoViewerWindow(QWidget):
    """Receives and displays the Teacher's screen broadcast (Fullscreen or Windowed)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._fullscreen = False
        self._active = False
        self.setWindowTitle("Демонстрация экрана учителя — Veyon DualCursor")
        self.setStyleSheet("background-color: #090D16; color: #E2E8F0;")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.banner = QLabel("  📺 Идёт демонстрация экрана учителя")
        self.banner.setFixedHeight(28)
        self.banner.setStyleSheet(
            "background-color: #1D4ED8; color: #FFFFFF; font-family: 'Segoe UI'; font-size: 12px; font-weight: 600;"
        )
        layout.addWidget(self.banner)

        self.image_label = QLabel("Ожидание видеопотока от учителя...")
        self.image_label.setAlignment(Qt.AlignCenter)
        self.image_label.setStyleSheet("background-color: #090D16; color: #94A3B8; font-size: 15px;")
        layout.addWidget(self.image_label, 1)

        self._last_pixmap: Optional[QPixmap] = None

    def start_demo(self, fullscreen: bool) -> None:
        self._active = True
        self._fullscreen = fullscreen
        if fullscreen:
            self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
            vx, vy, vw, vh = get_virtual_screen_rect()
            dpr = self.devicePixelRatioF() or 1.0
            self.setGeometry(
                int(vx / dpr),
                int(vy / dpr),
                max(800, int(vw / dpr)),
                max(600, int(vh / dpr)),
            )
            self.showFullScreen()
            self.raise_()
        else:
            self.setWindowFlags(Qt.Window)
            self.resize(960, 580)
            self.showNormal()
            self.raise_()

    def stop_demo(self) -> None:
        self._active = False
        self._last_pixmap = None
        self.hide()

    def update_frame(self, jpeg_bytes: bytes) -> None:
        if not self._active:
            return
        img = QImage.fromData(jpeg_bytes, "JPEG")
        if img.isNull():
            return
        self._last_pixmap = QPixmap.fromImage(img)
        self._render_pixmap()

    def _render_pixmap(self) -> None:
        if self._last_pixmap is None or self.image_label.width() <= 10:
            return
        scaled = self._last_pixmap.scaled(
            self.image_label.size(),
            Qt.KeepAspectRatio,
            Qt.SmoothTransformation,
        )
        self.image_label.setPixmap(scaled)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._render_pixmap()

    def closeEvent(self, event):
        if self._active and self._fullscreen:
            event.ignore()
        else:
            super().closeEvent(event)


class TeacherMessageDialog(QWidget):
    """Topmost classroom notification dialog from Teacher."""

    def __init__(self, title: str, text: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle(title or "Сообщение от учителя")
        self.setWindowFlags(Qt.WindowStaysOnTopHint | Qt.Dialog)
        self.setMinimumWidth(420)
        self.setStyleSheet(
            """
            QWidget {
                background-color: #111827;
                color: #F8FAFC;
                font-family: 'Segoe UI';
            }
            QPushButton {
                background-color: #2563EB;
                color: #FFFFFF;
                border: none;
                border-radius: 6px;
                padding: 8px 20px;
                font-weight: 600;
            }
            QPushButton:hover {
                background-color: #1D4ED8;
            }
            """
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(12)

        hdr = QLabel(f"💬  {title or 'Сообщение от учителя'}")
        hdr.setStyleSheet("font-size: 16px; font-weight: 700; color: #60A5FA;")

        body = QLabel(text)
        body.setWordWrap(True)
        body.setStyleSheet("font-size: 14px; color: #E2E8F0; padding: 6px 0;")

        ts = QLabel(f"Получено в {time.strftime('%H:%M:%S')}")
        ts.setStyleSheet("font-size: 11px; color: #64748B;")

        btn = QPushButton("Прочитано")
        btn.setCursor(Qt.PointingHandCursor)
        btn.clicked.connect(self.close)

        layout.addWidget(hdr)
        layout.addWidget(body)
        layout.addWidget(ts)
        layout.addWidget(btn, alignment=Qt.AlignRight)
