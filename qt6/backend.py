"""Qt 6 / QML backend bridge for the teacher console."""

import os
import threading
import time
import uuid
from typing import Dict, List, Optional

from PySide6.QtCore import QObject, Property, Qt, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtQuick import QQuickImageProvider

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "app") not in sys.path:
    sys.path.insert(0, str(ROOT / "app"))

from core.config import ComputerEntry, ConfigManager, RoomEntry  # noqa: E402
from core.discovery import discover_students  # noqa: E402
from core.key_manager import (  # noqa: E402
    ConnectionKeyData,
    generate_unified_secret,
    load_vkey_file,
    save_vkey_file,
)
from core.network_utils import get_lan_interfaces  # noqa: E402
from core.screen import ScreenCapturer  # noqa: E402
from qt6.client import ReverseConnectionServer, StudentConnection  # noqa: E402


KEY_TO_VK = {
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
    configChanged = Signal()
    discoveryChanged = Signal()
    fileListChanged = Signal()
    fileProgress = Signal(str, str, int, int)
    fileDone = Signal(str, str, str)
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
        self.discovery_results: List[dict] = []
        self.discovery_running = False
        self.file_entries: List[dict] = []
        self.file_path = ""
        self.file_cid = ""
        self.demo_active = False
        self._demo_stop = threading.Event()
        self._demo_thread: Optional[threading.Thread] = None
        self._demo_targets: List[StudentConnection] = []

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

    @Property(str, notify=computersChanged)
    def selectedId(self):  # noqa: N802
        for cid, state in self.state.items():
            if state.get("selected"):
                return cid
        return ""

    @Property("QVariantMap", notify=computersChanged)
    def selectedComputer(self):  # noqa: N802
        cid = self.selectedId
        room = self._current_room()
        if not cid or room is None:
            return {}
        computer = next((c for c in room.computers if c.id == cid), None)
        if computer is None:
            return {}
        return {
            "id": computer.id,
            "name": computer.name,
            "host": computer.host,
            "port": computer.port,
            "mac": computer.mac,
            "notes": computer.notes,
        }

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

    @Property("QVariantMap", notify=configChanged)
    def configMap(self):  # noqa: N802
        cfg = self.config
        return {
            "listen_port": cfg.listen_port,
            "discovery_port": cfg.discovery_port,
            "reverse_port": cfg.reverse_port,
            "auth_key": cfg.auth_key,
            "jpeg_quality": cfg.jpeg_quality,
            "remote_fps": cfg.remote_fps,
            "remote_max_width": cfg.remote_max_width,
            "demo_fps": cfg.demo_fps,
            "cursor_color": cfg.cursor_color,
            "cursor_label": cfg.cursor_label,
            "cursor_size": cfg.cursor_size,
            "auto_show_cursor_on_connect": cfg.auto_show_cursor_on_connect,
            "show_click_ripple": cfg.show_click_ripple,
            "restore_student_focus": cfg.restore_student_focus,
            "safe_power_localhost": cfg.safe_power_localhost,
            "allow_emergency_unlock": cfg.allow_emergency_unlock,
            "unlock_on_disconnect": cfg.unlock_on_disconnect,
            "emergency_unlock_pin": cfg.emergency_unlock_pin,
            "screenshots_dir": cfg.screenshots_dir,
            "student_files_dir": cfg.student_files_dir,
        }

    @Property("QVariantList", notify=configChanged)
    def networkInterfaces(self):  # noqa: N802
        return [
            {"ip": iface.ip, "description": iface.description, "virtual": iface.is_virtual}
            for iface in get_lan_interfaces()
        ]

    @Property("QVariantList", notify=discoveryChanged)
    def discoveryResults(self):  # noqa: N802
        return self.discovery_results

    @Property(bool, notify=discoveryChanged)
    def discoveryRunning(self):  # noqa: N802
        return self.discovery_running

    @Property("QVariantList", notify=fileListChanged)
    def fileEntries(self):  # noqa: N802
        return self.file_entries

    @Property(str, notify=fileListChanged)
    def filePath(self):  # noqa: N802
        return self.file_path

    @Property(bool, notify=remoteChanged)
    def demoActive(self):  # noqa: N802
        return self.demo_active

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
        conn.file_list_received.connect(self._on_file_list)
        conn.file_transfer_progress.connect(self._on_file_progress)
        conn.file_pull_completed.connect(self._on_file_pull_done)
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
        directory = self.config.screenshots_dir
        os.makedirs(directory, exist_ok=True)
        hostname = header.get("hostname", cid)
        path = os.path.join(
            directory, f"screenshot_{hostname}_{time.strftime('%Y%m%d_%H%M%S')}.png"
        )
        with open(path, "wb") as file_obj:
            file_obj.write(data)
        self._set_status(f"Снимок сохранён: {path}")

    @Slot("QVariantMap")
    def saveConfig(self, data: dict) -> None:  # noqa: N802
        cfg = self.config
        old_reverse = cfg.reverse_port
        try:
            cfg.listen_port = int(data.get("listen_port", cfg.listen_port))
            cfg.discovery_port = int(data.get("discovery_port", cfg.discovery_port))
            cfg.reverse_port = int(data.get("reverse_port", cfg.reverse_port))
            cfg.jpeg_quality = int(data.get("jpeg_quality", cfg.jpeg_quality))
            cfg.remote_fps = int(data.get("remote_fps", cfg.remote_fps))
            cfg.remote_max_width = int(data.get("remote_max_width", cfg.remote_max_width))
            cfg.demo_fps = int(data.get("demo_fps", cfg.demo_fps))
            cfg.cursor_color = str(data.get("cursor_color", cfg.cursor_color))
            cfg.cursor_label = str(data.get("cursor_label", cfg.cursor_label))
            cfg.cursor_size = float(data.get("cursor_size", cfg.cursor_size))
            cfg.auto_show_cursor_on_connect = bool(
                data.get("auto_show_cursor_on_connect", cfg.auto_show_cursor_on_connect)
            )
            cfg.show_click_ripple = bool(data.get("show_click_ripple", cfg.show_click_ripple))
            cfg.restore_student_focus = bool(
                data.get("restore_student_focus", cfg.restore_student_focus)
            )
            cfg.safe_power_localhost = bool(
                data.get("safe_power_localhost", cfg.safe_power_localhost)
            )
            cfg.allow_emergency_unlock = bool(
                data.get("allow_emergency_unlock", cfg.allow_emergency_unlock)
            )
            cfg.unlock_on_disconnect = bool(
                data.get("unlock_on_disconnect", cfg.unlock_on_disconnect)
            )
            cfg.emergency_unlock_pin = str(
                data.get("emergency_unlock_pin", cfg.emergency_unlock_pin)
            )
            cfg.screenshots_dir = str(data.get("screenshots_dir", cfg.screenshots_dir))
            cfg.student_files_dir = str(data.get("student_files_dir", cfg.student_files_dir))
            if data.get("auth_key"):
                cfg.auth_key = str(data["auth_key"]).strip()
        except (TypeError, ValueError) as exc:
            self.error.emit(f"Некорректные настройки: {exc}")
            return
        self.config_manager.save()
        self.configChanged.emit()
        if cfg.reverse_port != old_reverse and self._reverse is not None:
            self._reverse.stop()
            self._reverse.config = cfg
            self._start_reverse()
        self._set_status("Настройки сохранены")

    @Slot(str)
    def addRoom(self, name: str) -> None:  # noqa: N802
        name = name.strip()
        if not name:
            return
        self.config.rooms.append(RoomEntry(id=str(uuid.uuid4()), name=name, computers=[]))
        self.config_manager.save()
        self.roomsChanged.emit()
        self._load_room(len(self.config.rooms) - 1)

    @Slot(int, str)
    def renameRoom(self, index: int, name: str) -> None:  # noqa: N802
        if 0 <= index < len(self.config.rooms) and name.strip():
            self.config.rooms[index].name = name.strip()
            self.config_manager.save()
            self.roomsChanged.emit()
            self.currentRoomChanged.emit()

    @Slot(int)
    def removeRoom(self, index: int) -> None:  # noqa: N802
        if len(self.config.rooms) <= 1 or not (0 <= index < len(self.config.rooms)):
            return
        del self.config.rooms[index]
        self.config_manager.save()
        self.roomsChanged.emit()
        self._load_room(min(index, len(self.config.rooms) - 1))

    @Slot("QVariantMap")
    def addComputer(self, data: dict) -> None:  # noqa: N802
        room = self._current_room()
        if room is None:
            return
        host = str(data.get("host", "")).strip()
        if not host:
            return
        room.computers.append(
            ComputerEntry(
                id=str(uuid.uuid4()),
                name=str(data.get("name", host)).strip() or host,
                host=host,
                port=int(data.get("port", self.config.listen_port)),
                mac=str(data.get("mac", "")).strip(),
                notes=str(data.get("notes", "")).strip(),
            )
        )
        self.config_manager.save()
        self._load_room(self.room_index)
        self._set_status(f"Добавлен компьютер {host}")

    @Slot(str, "QVariantMap")
    def updateComputer(self, cid: str, data: dict) -> None:  # noqa: N802
        room = self._current_room()
        if room is None:
            return
        computer = next((c for c in room.computers if c.id == cid), None)
        if computer is None:
            return
        computer.name = str(data.get("name", computer.name)).strip() or computer.host
        computer.host = str(data.get("host", computer.host)).strip() or computer.host
        computer.port = int(data.get("port", computer.port))
        computer.mac = str(data.get("mac", computer.mac)).strip()
        computer.notes = str(data.get("notes", computer.notes)).strip()
        self.config_manager.save()
        self._load_room(self.room_index)
        self._set_status("Компьютер сохранён")

    @Slot(str)
    def removeComputer(self, cid: str) -> None:  # noqa: N802
        room = self._current_room()
        if room is None:
            return
        room.computers = [c for c in room.computers if c.id != cid]
        self.config_manager.save()
        self._load_room(self.room_index)

    @Slot()
    def startDiscovery(self) -> None:  # noqa: N802
        if self.discovery_running:
            return
        self.discovery_running = True
        self.discovery_results = []
        self.discoveryChanged.emit()
        threading.Thread(target=self._discovery_worker, daemon=True).start()

    def _discovery_worker(self) -> None:
        try:
            found = discover_students(
                self.config.discovery_port,
                tcp_port=self.config.listen_port,
                timeout=1.2,
            )
            self.discovery_results = [
                {
                    "host": item.get("host", ""),
                    "port": int(item.get("tcp_port", self.config.listen_port)),
                    "hostname": item.get("hostname", item.get("host", "")),
                    "username": item.get("username", ""),
                    "mac": item.get("mac", ""),
                    "os": item.get("os", ""),
                    "via": item.get("via", "LAN"),
                }
                for item in found
            ]
        except Exception as exc:
            self.error.emit(f"Ошибка поиска LAN: {exc}")
            self.discovery_results = []
        self.discovery_running = False
        self.discoveryChanged.emit()

    @Slot("QVariantList")
    def addDiscovered(self, devices: list) -> None:  # noqa: N802
        room = self._current_room()
        if room is None:
            return
        existing = {(c.host, c.port) for c in room.computers}
        added = 0
        for item in devices:
            host = str(item.get("host", "")).strip()
            port = int(item.get("port", self.config.listen_port))
            if not host or (host, port) in existing:
                continue
            room.computers.append(
                ComputerEntry(
                    id=str(uuid.uuid4()),
                    name=str(item.get("hostname", host)),
                    host=host,
                    port=port,
                    mac=str(item.get("mac", "")),
                    notes=str(item.get("os", "")),
                )
            )
            existing.add((host, port))
            added += 1
        if added:
            self.config_manager.save()
            self._load_room(self.room_index)
            self.discovery_results = []
            self.discoveryChanged.emit()
            self._set_status(f"Добавлено компьютеров: {added}")

    def _key_data(self) -> ConnectionKeyData:
        ifaces = [i for i in get_lan_interfaces() if not i.is_virtual]
        host = ifaces[0].ip if ifaces else "127.0.0.1"
        return ConnectionKeyData(
            secret=self.config.auth_key,
            teacher_host=host,
            reverse_port=self.config.reverse_port,
            listen_port=self.config.listen_port,
            discovery_port=self.config.discovery_port,
        )

    @Slot(result=str)
    def currentKey(self) -> str:  # noqa: N802
        from core.key_manager import encode_connection_key

        return encode_connection_key(self._key_data())

    @Slot(result=str)
    def regenerateKey(self) -> str:  # noqa: N802
        self.config.auth_key = generate_unified_secret()
        self.config_manager.save()
        self.configChanged.emit()
        self._set_status("Создан новый ключ доступа")
        return self.currentKey()

    @staticmethod
    def _local_path(path: str) -> str:
        if path.startswith("file:"):
            return QUrl(path).toLocalFile()
        return path

    @Slot(str, result=bool)
    def saveKeyFile(self, path: str) -> bool:  # noqa: N802
        path = self._local_path(path)
        try:
            save_vkey_file(path, self._key_data())
            self._set_status(f"Ключ сохранён: {path}")
            return True
        except Exception as exc:
            self.error.emit(str(exc))
            return False

    @Slot(str, result=bool)
    def loadKeyFile(self, path: str) -> bool:  # noqa: N802
        path = self._local_path(path)
        try:
            data = load_vkey_file(path)
        except Exception as exc:
            self.error.emit(str(exc))
            return False
        self.config.auth_key = data.secret
        if data.teacher_host:
            self.config.teacher_host = data.teacher_host
        self.config.reverse_port = data.reverse_port
        self.config.listen_port = data.listen_port
        self.config.discovery_port = data.discovery_port
        self.config_manager.save()
        self.configChanged.emit()
        self._load_room(self.room_index)
        self._set_status("Ключ из файла применён")
        return True

    @Slot(str, bool)
    def runCommand(self, command: str, is_url: bool = False) -> None:  # noqa: N802
        targets = self._targets()
        for conn in targets:
            conn.run_command(command, is_url=is_url)
        self._set_status(f"Команда отправлена ({len(targets)} ПК)")

    @Slot(str)
    def powerAction(self, action: str) -> None:  # noqa: N802
        targets = self._targets(use_all_online_if_none=False)
        for conn in targets:
            conn.power_action(action)
        self._set_status(f"Команда питания отправлена ({len(targets)} ПК)")

    @Slot(bool)
    def setTeacherCursor(self, active: bool) -> None:  # noqa: N802
        targets = self._targets()
        for conn in targets:
            x = conn.screen_rect.get("x", 0) + conn.screen_rect.get("w", 1280) // 2
            y = conn.screen_rect.get("y", 0) + conn.screen_rect.get("h", 720) // 2
            conn.send_cursor_state(active=active, visible=active, x=x, y=y)
        self._set_status(f"Курсор {'включён' if active else 'скрыт'} ({len(targets)} ПК)")

    @Slot(bool)
    def startDemo(self, fullscreen: bool = True) -> None:  # noqa: N802
        if self.demo_active:
            self.stopDemo()
        targets = self._targets()
        if not targets:
            self.error.emit("Нет онлайн-компьютеров для демонстрации")
            return
        self._demo_targets = targets
        for conn in targets:
            conn.start_demo(fullscreen=fullscreen)
        self.demo_active = True
        self._demo_stop.clear()
        self._demo_thread = threading.Thread(target=self._demo_loop, daemon=True)
        self._demo_thread.start()
        self.remoteChanged.emit()
        self._set_status(f"Демонстрация запущена ({len(targets)} ПК)")

    @Slot()
    def stopDemo(self) -> None:  # noqa: N802
        self._demo_stop.set()
        for conn in self._demo_targets:
            conn.stop_demo()
        self._demo_targets = []
        self.demo_active = False
        self.remoteChanged.emit()
        self._set_status("Демонстрация остановлена")

    def _demo_loop(self) -> None:
        fps = max(2, min(30, self.config.demo_fps))
        while not self._demo_stop.is_set():
            started = time.monotonic()
            try:
                jpeg, *_ = self._capturer.capture_jpeg(
                    quality=self.config.jpeg_quality,
                    max_width=1280,
                )
                for conn in list(self._demo_targets):
                    if conn.online:
                        conn.send_demo_frame(jpeg)
            except Exception as exc:
                self.error.emit(f"Демонстрация остановлена: {exc}")
                break
            elapsed = time.monotonic() - started
            time.sleep(max(0.01, 1.0 / fps - elapsed))
        self._demo_stop.set()

    @Slot(str)
    def pushFile(self, path: str) -> None:  # noqa: N802
        path = self._local_path(path)
        targets = self._targets()
        if not targets:
            self.error.emit("Нет онлайн-компьютеров")
            return
        for conn in targets:
            conn.push_file(path)
        self._set_status(f"Отправка файла запущена ({len(targets)} ПК)")

    @Slot(str, str)
    def requestFileList(self, cid: str, path: str = "") -> None:  # noqa: N802
        conn = self.connections.get(cid)
        if conn is not None:
            self.file_cid = cid
            conn.list_files(path)

    @Slot(str, str)
    def pullFile(self, cid: str, path: str) -> None:  # noqa: N802
        conn = self.connections.get(cid)
        if conn is not None:
            self.file_cid = cid
            conn.pull_file(path)

    @Slot(str, str, list)
    def _on_file_list(self, cid: str, path: str, entries: list) -> None:
        self.file_cid = cid
        self.file_path = path
        self.file_entries = entries
        self.fileListChanged.emit()

    @Slot(str, str, int, int)
    def _on_file_progress(self, cid: str, direction: str, done: int, total: int) -> None:
        self.fileProgress.emit(cid, direction, done, total)

    @Slot(str, str, str)
    def _on_file_pull_done(self, cid: str, path: str, error: str) -> None:
        self.fileDone.emit(cid, path, error)
        self._set_status(("✔ Файл получен: " if not error else "✖ ") + (path or error))

    @Slot(int, str, int)
    def remoteKey(self, key: int, text: str, modifiers: int) -> None:  # noqa: N802
        if self._remote_conn is None or self.remote_view_only:
            return
        vk = KEY_TO_VK.get(key, 0)
        if vk and (key in KEY_TO_VK or modifiers):
            mods = []
            if modifiers & Qt.ControlModifier:
                mods.append(0x11)
            if modifiers & Qt.ShiftModifier:
                mods.append(0x10)
            if modifiers & Qt.AltModifier:
                mods.append(0x12)
            for mod in mods:
                self._remote_conn.send_key_event(vk=mod, action="down")
            self._remote_conn.send_key_event(vk=vk, action="press")
            for mod in reversed(mods):
                self._remote_conn.send_key_event(vk=mod, action="up")
        elif text:
            self._remote_conn.send_key_event(vk=0, action="text", text=text)
        elif vk:
            self._remote_conn.send_key_event(vk=vk, action="press")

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

    @Slot(str, result=str)
    def localPath(self, path: str) -> str:  # noqa: N802
        return QUrl(path).toLocalFile() if path.startswith("file:") else path

    @Slot(result=str)
    def homePath(self) -> str:  # noqa: N802
        import os

        return os.path.expanduser("~")

    @Slot(str, result=str)
    def pathToUrl(self, path: str) -> str:  # noqa: N802
        return QUrl.fromLocalFile(path).toString()

    @Slot(str, result=str)
    def urlToPath(self, url: str) -> str:  # noqa: N802
        return QUrl(url).toLocalFile()

    @Slot(str, str, result=str)
    def joinPath(self, directory: str, name: str) -> str:  # noqa: N802
        import os

        return os.path.join(directory, name)

    @Slot(str)
    def copyText(self, text: str) -> None:  # noqa: N802
        from PySide6.QtGui import QGuiApplication

        QGuiApplication.clipboard().setText(text)
        self._set_status("Скопировано в буфер обмена")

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
