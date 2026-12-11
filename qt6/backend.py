"""Qt 6 / QML backend bridge for the teacher console."""

import threading
import time
import uuid
from typing import Dict, List, Optional

from PySide6.QtCore import QObject, Property, Qt, QTimer, Signal, Slot
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtQuick import QQuickImageProvider

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "app") not in sys.path:
    sys.path.insert(0, str(ROOT / "app"))

from core.config import ComputerEntry, ConfigManager, RoomEntry  # noqa: E402
from core.screen import ScreenCapturer  # noqa: E402
from qt6.client import ReverseConnectionServer, StudentConnection  # noqa: E402


PLACEHOLDER_COLORS = [
    "#172554",
    "#3B0764",
    "#064E3B",
    "#7C2D12",
    "#1E3A5F",
    "#4C1D95",
]


class ImageStore(QQuickImageProvider):
    """Thread-safe image store for QML image:// providers."""

    def __init__(self):
        super().__init__(QQuickImageProvider.Image)
        self._images: Dict[str, QImage] = {}
        self._lock = threading.Lock()

    def set_image(self, key: str, image: QImage) -> None:
        with self._lock:
            self._images[key] = image

    def requestImage(self, image_id, size, requested_size):  # noqa: N802
        key = image_id.split("?", 1)[0]
        with self._lock:
            image = self._images.get(key)
        if image is None:
            image = QImage(640, 360, QImage.Format_RGB32)
            image.fill(QColor("#0B1220"))
        return image


class Backend(QObject):
    roomsChanged = Signal()
    currentRoomChanged = Signal()
    computersChanged = Signal()
    statsChanged = Signal()
    statusChanged = Signal()
    remoteChanged = Signal()
    remoteFrameChanged = Signal()
    remoteCursorChanged = Signal()
    error = Signal(str)

    def __init__(self, mock: bool = False, parent=None):
        super().__init__(parent)
        self.mock = mock
        self.config_manager = ConfigManager(edition="teacher")
        self.config_manager.config.role = "master"
        self.config = self.config_manager.config
        self.connections: Dict[str, StudentConnection] = {}
        self.room_index = 0
        self.state: Dict[str, dict] = {}
        self.search_text = ""
        self.status_text = "Готово"
        self.thumb_revision: Dict[str, int] = {}
        self.remote_id = ""
        self.remote_name = ""
        self.remote_view_only = False
        self.remote_width = 1280
        self.remote_height = 720
        self.remote_cursor_x = 0.5
        self.remote_cursor_y = 0.5
        self.remote_revision = 0
        self._remote_conn: Optional[StudentConnection] = None
        self._last_move_sent = 0.0
        self._capturer = ScreenCapturer()
        self._reverse: Optional[ReverseConnectionServer] = None

        self.images = ImageStore()
        self.streams = ImageStore()

        if not self.mock:
            self._start_reverse()
            self._load_room(0)
            self._poll_timer = QTimer(self)
            self._poll_timer.setInterval(1000)
            self._poll_timer.timeout.connect(self._poll)
            self._poll_timer.start()
        else:
            self._make_mock_data()

    # --- properties ---

    @Property("QVariantList", notify=roomsChanged)
    def rooms(self):
        return [{"id": room.id, "name": room.name} for room in self.config.rooms]

    @Property(int, notify=currentRoomChanged)
    def currentRoomIndex(self):  # noqa: N802
        return self.room_index

    @currentRoomIndex.setter
    def currentRoomIndex(self, value):  # noqa: N802
        self._load_room(int(value))

    @Property("QVariantList", notify=computersChanged)
    def computers(self):
        room = self._current_room()
        if room is None:
            return []
        query = self.search_text.lower().strip()
        result = []
        for computer in room.computers:
            if query and query not in computer.name.lower() and query not in computer.host.lower():
                continue
            state = self.state.get(computer.id, {})
            result.append(
                {
                    "id": computer.id,
                    "name": computer.name,
                    "host": computer.host,
                    "online": bool(state.get("online")),
                    "meta": state.get("meta", f"{computer.host}:{computer.port}"),
                    "badges": state.get("badges", ""),
                    "selected": bool(state.get("selected")),
                    "thumbRev": self.thumb_revision.get(computer.id, 0),
                }
            )
        return result

    @Property(int, notify=statsChanged)
    def totalCount(self):  # noqa: N802
        room = self._current_room()
        return len(room.computers) if room else 0

    @Property(int, notify=statsChanged)
    def onlineCount(self):  # noqa: N802
        return sum(1 for state in self.state.values() if state.get("online"))

    @Property(int, notify=statsChanged)
    def selectedCount(self):  # noqa: N802
        return sum(1 for state in self.state.values() if state.get("selected"))

    @Property(str, notify=statusChanged)
    def statusText(self):  # noqa: N802
        return self.status_text

    @Property(str, notify=currentRoomChanged)
    def roomName(self):  # noqa: N802
        room = self._current_room()
        return room.name if room else ""

    @Property(str, notify=remoteChanged)
    def remoteId(self):  # noqa: N802
        return self.remote_id

    @Property(str, notify=remoteChanged)
    def remoteName(self):  # noqa: N802
        return self.remote_name

    @Property(bool, notify=remoteChanged)
    def remoteActive(self):  # noqa: N802
        return bool(self.remote_id)

    @Property(bool, notify=remoteChanged)
    def remoteViewOnly(self):  # noqa: N802
        return self.remote_view_only

    @Property(int, notify=remoteChanged)
    def remoteWidth(self):  # noqa: N802
        return self.remote_width

    @Property(int, notify=remoteChanged)
    def remoteHeight(self):  # noqa: N802
        return self.remote_height

    @Property(int, notify=remoteFrameChanged)
    def remoteRevision(self):  # noqa: N802
        return self.remote_revision

    @Property(float, notify=remoteCursorChanged)
    def remoteCursorX(self):  # noqa: N802
        return self.remote_cursor_x

    @Property(float, notify=remoteCursorChanged)
    def remoteCursorY(self):  # noqa: N802
        return self.remote_cursor_y

    # --- room and selection ---

    def _current_room(self):
        if not self.config.rooms:
            return None
        if self.room_index < 0 or self.room_index >= len(self.config.rooms):
            self.room_index = 0
        return self.config.rooms[self.room_index]

    def _load_room(self, index: int) -> None:
        if not self.config.rooms:
            return
        self.closeRemote()
        for conn in self.connections.values():
            conn.stop()
        self.connections.clear()
        self.state.clear()
        self.thumb_revision.clear()
        self.room_index = max(0, min(index, len(self.config.rooms) - 1))
        room = self._current_room()
        if room and not self.mock:
            for computer in room.computers:
                self._add_connection(computer)
        self.currentRoomChanged.emit()
        self.computersChanged.emit()
        self.statsChanged.emit()
        self._set_status(room.name if room else "")

    def _add_connection(self, computer: ComputerEntry) -> StudentConnection:
        conn = StudentConnection(computer, self.config)
        conn.connected_changed.connect(self._on_connected)
        conn.status_updated.connect(self._on_status)
        conn.thumbnail_updated.connect(self._on_thumbnail)
        conn.stream_frame_updated.connect(self._on_stream)
        conn.file_pushed_ack.connect(self._on_file_ack)
        conn.screenshot_received.connect(self._on_screenshot)
        self.connections[computer.id] = conn
        self.state[computer.id] = {
            "online": False,
            "selected": False,
            "meta": f"{computer.host}:{computer.port}",
            "badges": "",
        }
        conn.start()
        return conn

    @Slot(str)
    def setSearchText(self, text: str) -> None:  # noqa: N802
        self.search_text = text
        self.computersChanged.emit()

    @Slot(str, bool)
    def selectComputer(self, cid: str, ctrl: bool = False) -> None:  # noqa: N802
        if cid not in self.state:
            return
        if ctrl:
            self.state[cid]["selected"] = not self.state[cid].get("selected", False)
        else:
            for key in self.state:
                self.state[key]["selected"] = key == cid
        self.computersChanged.emit()
        self.statsChanged.emit()

    @Slot()
    def selectAll(self) -> None:  # noqa: N802
        for state in self.state.values():
            state["selected"] = True
        self.computersChanged.emit()
        self.statsChanged.emit()

    @Slot()
    def selectNone(self) -> None:  # noqa: N802
        for state in self.state.values():
            state["selected"] = False
        self.computersChanged.emit()
        self.statsChanged.emit()

    @Slot()
    def selectOnline(self) -> None:  # noqa: N802
        for cid, state in self.state.items():
            state["selected"] = bool(state.get("online"))
        self.computersChanged.emit()
        self.statsChanged.emit()

    # --- connection signals ---

    @Slot(str, bool, str)
    def _on_connected(self, cid: str, online: bool, info: str) -> None:
        state = self.state.setdefault(cid, {})
        state["online"] = online
        state["meta"] = info or state.get("meta", "")
        if not online:
            state["badges"] = ""
        self.computersChanged.emit()
        self.statsChanged.emit()

    @Slot(str, dict)
    def _on_status(self, cid: str, status: dict) -> None:
        state = self.state.setdefault(cid, {})
        user = status.get("username", "")
        window = status.get("active_window", "")
        short = (window[:28] + "…") if len(window) > 29 else window
        state["meta"] = " • ".join(part for part in (user, short) if part)
        badges = []
        if status.get("teacher_cursor_active"):
            badges.append("Курсор")
        if status.get("locked"):
            badges.append("Блок")
        if status.get("demo_active"):
            badges.append("Демо")
        state["badges"] = "   ".join(badges)
        self.computersChanged.emit()

    @Slot(str, bytes, dict)
    def _on_thumbnail(self, cid: str, data: bytes, header: dict) -> None:
        image = QImage.fromData(data, "JPEG")
        if image.isNull():
            return
        self.images.set_image(cid, image)
        self.thumb_revision[cid] = self.thumb_revision.get(cid, 0) + 1
        self.computersChanged.emit()

    @Slot(str, bytes, dict)
    def _on_stream(self, cid: str, data: bytes, header: dict) -> None:
        image = QImage.fromData(data, "JPEG")
        if image.isNull():
            return
        self.streams.set_image(cid, image)
        self.remote_width = int(header.get("width", self.remote_width) or self.remote_width)
        self.remote_height = int(header.get("height", self.remote_height) or self.remote_height)
        self.remote_revision += 1
        self.remoteFrameChanged.emit()

    @Slot(str, bool, str)
    def _on_file_ack(self, cid: str, ok: bool, message: str) -> None:
        self._set_status(("✔ " if ok else "✖ ") + message)

    @Slot(str, bytes, dict)
    def _on_screenshot(self, cid: str, data: bytes, header: dict) -> None:
        import os
        import time

        directory = self.config.screenshots_dir
        os.makedirs(directory, exist_ok=True)
        hostname = header.get("hostname", cid)
        path = os.path.join(
            directory, f"screenshot_{hostname}_{time.strftime('%Y%m%d_%H%M%S')}.png"
        )
        with open(path, "wb") as file_obj:
            file_obj.write(data)
        self._set_status(f"Снимок сохранён: {path}")

    @Slot()
    def pollNow(self) -> None:  # noqa: N802
        self._poll()

    def _poll(self) -> None:
        for cid, conn in self.connections.items():
            if not conn.online:
                continue
            if cid == self.remote_id:
                continue
            conn.request_status()
            conn.request_thumbnail(max_width=420, quality=62)

    # --- actions ---

    def _targets(self, use_all_online_if_none: bool = True) -> List[StudentConnection]:
        selected = [
            self.connections[cid]
            for cid, state in self.state.items()
            if state.get("selected") and cid in self.connections and self.connections[cid].online
        ]
        if selected:
            return selected
        if use_all_online_if_none:
            return [conn for conn in self.connections.values() if conn.online]
        return []

    @Slot(bool)
    def openSelectedRemote(self, view_only: bool = False) -> None:  # noqa: N802
        targets = self._targets(use_all_online_if_none=False)
        if not targets:
            self.error.emit("Выберите онлайн-компьютер")
            return
        self.openRemote(targets[0].computer.id, view_only)

    @Slot(str, bool)
    def openRemote(self, cid: str, view_only: bool = False) -> None:  # noqa: N802
        conn = self.connections.get(cid)
        if conn is None or not conn.online:
            self.error.emit("Компьютер оффлайн")
            return
        self.closeRemote()
        self._remote_conn = conn
        self.remote_id = cid
        self.remote_view_only = view_only
        self.remote_name = conn.computer.name
        self.remote_width = max(1, int(conn.screen_rect.get("w", 1280)))
        self.remote_height = max(1, int(conn.screen_rect.get("h", 720)))
        self.remote_revision += 1
        conn.start_stream(
            fps=self.config.remote_fps,
            quality=self.config.jpeg_quality,
            max_width=self.config.remote_max_width,
        )
        if not view_only:
            conn.send_cursor_state(active=True, visible=True)
        self.remoteChanged.emit()
        self.remoteFrameChanged.emit()

    @Slot()
    def closeRemote(self) -> None:  # noqa: N802
        if self._remote_conn is not None:
            self._remote_conn.stop_stream()
            if not self.config.auto_show_cursor_on_connect:
                self._remote_conn.send_cursor_state(active=False, visible=False)
        self._remote_conn = None
        self.remote_id = ""
        self.remote_revision += 1
        self.remoteChanged.emit()

    def _remote_point(self, nx: float, ny: float):
        return int(nx * self.remote_width), int(ny * self.remote_height)

    @Slot(float, float)
    def remoteMouseMove(self, nx: float, ny: float) -> None:  # noqa: N802
        if self._remote_conn is None or self.remote_view_only:
            return
        self.remote_cursor_x = max(0.0, min(1.0, nx))
        self.remote_cursor_y = max(0.0, min(1.0, ny))
        now = time.monotonic()
        if now - self._last_move_sent >= 0.022:
            x, y = self._remote_point(nx, ny)
            self._remote_conn.send_cursor_state(active=True, visible=True, x=x, y=y)
            self._last_move_sent = now
        self.remoteCursorChanged.emit()

    @Slot(float, float, str, str)
    def remoteClick(self, nx: float, ny: float, button: str, action: str) -> None:  # noqa: N802
        if self._remote_conn is None or self.remote_view_only:
            return
        x, y = self._remote_point(nx, ny)
        self._remote_conn.send_cursor_click(x, y, button=button, action=action)

    @Slot(float, float, int)
    def remoteScroll(self, nx: float, ny: float, delta: int) -> None:  # noqa: N802
        if self._remote_conn is None or self.remote_view_only:
            return
        x, y = self._remote_point(nx, ny)
        self._remote_conn.send_cursor_scroll(x, y, dy=delta)

    @Slot(bool)
    def setLocked(self, locked: bool) -> None:  # noqa: N802
        targets = self._targets()
        for conn in targets:
            conn.set_lock(locked, "Внимание на преподавателя!")
        self._set_status(f"Экран {'заблокирован' if locked else 'разблокирован'} ({len(targets)} ПК)")

    @Slot(str)
    def sendMessage(self, text: str) -> None:  # noqa: N802
        text = text.strip()
        if not text:
            return
        targets = self._targets()
        for conn in targets:
            conn.send_message("Сообщение от учителя", text)
        self._set_status(f"Сообщение отправлено ({len(targets)} ПК)")

    @Slot()
    def takeScreenshot(self) -> None:  # noqa: N802
        targets = self._targets()
        for conn in targets:
            conn.request_screenshot()

    @Slot(str)
    def setStatus(self, text: str) -> None:  # noqa: N802
        self._set_status(text)

    def _set_status(self, text: str) -> None:
        self.status_text = text
        self.statusChanged.emit()

    # --- reverse connections ---

    def _start_reverse(self) -> None:
        self._reverse = ReverseConnectionServer(self.config, self)
        self._reverse.student_connected.connect(self._on_reverse_connected)
        self._reverse.auth_error.connect(lambda ip, message: self.error.emit(f"{ip}: {message}"))
        if not self._reverse.start():
            self._set_status(f"Порт обратного подключения {self.config.reverse_port} занят")

    @Slot(object, str, dict)
    def _on_reverse_connected(self, sock, peer_ip: str, meta: dict) -> None:
        room = self._current_room()
        if room is None:
            return
        hostname = meta.get("hostname") or peer_ip
        target = next((c for c in room.computers if c.host == peer_ip), None)
        if target is None:
            target = ComputerEntry(
                id=str(uuid.uuid4()),
                name=hostname,
                host=peer_ip,
                port=int(meta.get("tcp_port", self.config.listen_port)),
                mac=meta.get("mac", ""),
                notes="Обратное подключение",
            )
            room.computers.append(target)
            self.config_manager.save()
            self._load_room(self.room_index)
        conn = self.connections.get(target.id)
        if conn is not None:
            conn.adopt_reverse_socket(sock, meta)
            self._set_status(f"Ученик подключился сам: {hostname} ({peer_ip})")

    @Slot()
    def shutdown(self) -> None:
        self.closeRemote()
        if self._reverse is not None:
            self._reverse.stop()
        for conn in self.connections.values():
            conn.stop()


    @Slot()
    def openMockRemote(self) -> None:  # noqa: N802
        image = QImage(1280, 720, QImage.Format_RGB32)
        image.fill(QColor("#172554"))
        painter = QPainter(image)
        painter.fillRect(0, 0, 1280, 64, QColor("#1E293B"))
        painter.setPen(QColor("#BFDBFE"))
        painter.drawText(image.rect().adjusted(40, 64, -40, -40), Qt.AlignCenter,
                         "Демонстрационный экран ученика")
        painter.end()
        self.streams.set_image("mock-0", image)
        self.remote_id = "mock-0"
        self.remote_name = "Ученик 01"
        self.remote_view_only = False
        self.remote_width = 1280
        self.remote_height = 720
        self.remote_revision += 1
        self.remoteChanged.emit()
        self.remoteFrameChanged.emit()

    # --- mock data for screenshots/UI work ---

    def _make_mock_data(self) -> None:
        room = RoomEntry(
            id="mock-room",
            name="Демо-класс",
            computers=[
                ComputerEntry(
                    id=f"mock-{index}",
                    name=f"Ученик {index + 1:02d}",
                    host=f"192.168.1.{20 + index}",
                    notes="mock",
                )
                for index in range(8)
            ],
        )
        self.config.rooms = [room]
        self.state.clear()
        for index in range(8):
            cid = f"mock-{index}"
            self.state[cid] = {
                "online": index != 7,
                "selected": index == 0,
                "meta": f"ученик-{index + 1:02d} • {['Chrome', 'Word', 'Python', 'Проводник'][index % 4]}",
                "badges": "Курсор" if index == 0 else "",
            }
            image = QImage(640, 360, QImage.Format_RGB32)
            image.fill(QColor(PLACEHOLDER_COLORS[index % len(PLACEHOLDER_COLORS)]))
            painter = QPainter(image)
            painter.setPen(QColor("#BFDBFE"))
            painter.drawText(
                image.rect().adjusted(30, 30, -30, -30),
                Qt.AlignCenter,
                f"Экран ученика {index + 1}",
            )
            painter.end()
            self.images.set_image(cid, image)
            self.thumb_revision[cid] = 1
        self.computersChanged.emit()
        self.statsChanged.emit()
        self.currentRoomChanged.emit()
