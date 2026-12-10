"""
Configuration management for Veyon DualCursor (Teacher & Student editions).
"""

import json
import os
import secrets
import uuid
from dataclasses import asdict, dataclass, field
from typing import List, Optional

from core.key_manager import (
    DEFAULT_UNIFIED_SECRET,
    find_bundled_vkey_path,
    load_vkey_file,
)


APP_NAME = "Veyon DualCursor"
APP_VERSION = "2.0.0"

DEFAULT_TCP_PORT = 11100
DEFAULT_DISCOVERY_PORT = 11101
DEFAULT_REVERSE_PORT = 11102


def get_app_data_dir() -> str:
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    path = os.path.join(base, "VeyonDualCursor")
    os.makedirs(path, exist_ok=True)
    return path


def get_default_screenshots_dir() -> str:
    docs = os.path.join(os.path.expanduser("~"), "Pictures", "VeyonDualCursor")
    os.makedirs(docs, exist_ok=True)
    return docs


def get_default_downloads_dir() -> str:
    dl = os.path.join(os.path.expanduser("~"), "Downloads", "VeyonTeacherFiles")
    os.makedirs(dl, exist_ok=True)
    return dl


@dataclass
class ComputerEntry:
    id: str
    name: str
    host: str
    port: int = DEFAULT_TCP_PORT
    mac: str = ""
    notes: str = ""
    enabled: bool = True

    @classmethod
    def from_dict(cls, data: dict) -> "ComputerEntry":
        return cls(
            id=data.get("id") or str(uuid.uuid4()),
            name=data.get("name", "PC"),
            host=data.get("host", "127.0.0.1"),
            port=int(data.get("port", DEFAULT_TCP_PORT)),
            mac=data.get("mac", ""),
            notes=data.get("notes", ""),
            enabled=bool(data.get("enabled", True)),
        )


@dataclass
class RoomEntry:
    id: str
    name: str
    computers: List[ComputerEntry] = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: dict) -> "RoomEntry":
        comps = [ComputerEntry.from_dict(c) for c in data.get("computers", [])]
        return cls(
            id=data.get("id") or str(uuid.uuid4()),
            name=data.get("name", "Кабинет 1"),
            computers=comps,
        )


@dataclass
class AppConfig:
    role: str = "both"  # "master", "student", "both"
    listen_port: int = DEFAULT_TCP_PORT
    discovery_port: int = DEFAULT_DISCOVERY_PORT
    reverse_port: int = DEFAULT_REVERSE_PORT
    auth_key: str = DEFAULT_UNIFIED_SECRET
    jpeg_quality: int = 72
    thumb_fps: float = 2.0
    remote_fps: int = 24
    remote_max_width: int = 1280
    demo_fps: int = 15

    # Student -> Teacher reverse connection settings
    teacher_host: str = ""
    teacher_port: int = DEFAULT_REVERSE_PORT
    auto_connect_teacher: bool = False

    # Teacher Second Cursor settings
    cursor_color: str = "#FF4D2D"
    cursor_label: str = "Учитель"
    cursor_size: float = 1.25
    restore_student_focus: bool = False
    show_click_ripple: bool = True
    auto_show_cursor_on_connect: bool = True

    # Safety & UX
    safe_power_localhost: bool = True
    allow_emergency_unlock: bool = True
    unlock_on_disconnect: bool = True
    emergency_unlock_pin: str = "0000"
    screenshots_dir: str = field(default_factory=get_default_screenshots_dir)
    student_files_dir: str = field(default_factory=get_default_downloads_dir)

    # Classroom directory
    rooms: List[RoomEntry] = field(default_factory=list)

    def ensure_defaults(self) -> None:
        if not self.rooms:
            self.rooms = [
                RoomEntry(
                    id="room-default",
                    name="Компьютерный класс №1",
                    computers=[
                        ComputerEntry(
                            id="pc-local",
                            name="Этот компьютер (Локальный)",
                            host="127.0.0.1",
                            port=self.listen_port,
                            mac="",
                            notes="Локальный агент для работы и тестирования на одном ПК",
                        )
                    ],
                )
            ]

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "AppConfig":
        rooms = [RoomEntry.from_dict(r) for r in data.get("rooms", [])]
        cfg = cls(
            role=data.get("role", "both"),
            listen_port=int(data.get("listen_port", DEFAULT_TCP_PORT)),
            discovery_port=int(data.get("discovery_port", DEFAULT_DISCOVERY_PORT)),
            reverse_port=int(data.get("reverse_port", DEFAULT_REVERSE_PORT)),
            auth_key=(
                DEFAULT_UNIFIED_SECRET
                if data.get("auth_key") in (None, "", "veyon-classroom-2026")
                else str(data.get("auth_key"))
            ),
            jpeg_quality=int(data.get("jpeg_quality", 72)),
            thumb_fps=float(data.get("thumb_fps", 2.0)),
            remote_fps=int(data.get("remote_fps", 24)),
            remote_max_width=int(data.get("remote_max_width", 1280)),
            demo_fps=int(data.get("demo_fps", 15)),
            teacher_host=data.get("teacher_host", ""),
            teacher_port=int(data.get("teacher_port", DEFAULT_REVERSE_PORT)),
            auto_connect_teacher=bool(data.get("auto_connect_teacher", False)),
            cursor_color=data.get("cursor_color", "#FF4D2D"),
            cursor_label=data.get("cursor_label", "Учитель"),
            cursor_size=float(data.get("cursor_size", 1.25)),
            restore_student_focus=bool(data.get("restore_student_focus", False)),
            show_click_ripple=bool(data.get("show_click_ripple", True)),
            auto_show_cursor_on_connect=bool(data.get("auto_show_cursor_on_connect", True)),
            safe_power_localhost=bool(data.get("safe_power_localhost", True)),
            allow_emergency_unlock=bool(data.get("allow_emergency_unlock", True)),
            unlock_on_disconnect=bool(data.get("unlock_on_disconnect", True)),
            emergency_unlock_pin=str(data.get("emergency_unlock_pin", "0000")),
            screenshots_dir=data.get("screenshots_dir") or get_default_screenshots_dir(),
            student_files_dir=data.get("student_files_dir") or get_default_downloads_dir(),
            rooms=rooms,
        )
        cfg.ensure_defaults()
        return cfg


class ConfigManager:
    def __init__(self, path: Optional[str] = None, edition: str = ""):
        filename = f"config_{edition}.json" if edition else "config.json"
        self.path = path or os.path.join(get_app_data_dir(), filename)
        self.config = self.load()

    def load(self) -> AppConfig:
        had_file = os.path.exists(self.path)
        cfg = None
        if had_file:
            try:
                with open(self.path, "r", encoding="utf-8") as f:
                    raw = json.load(f)
                cfg = AppConfig.from_dict(raw)
            except Exception:
                cfg = None

        if cfg is None:
            cfg = AppConfig()
            cfg.ensure_defaults()
            vkey_path = find_bundled_vkey_path()
            if vkey_path:
                try:
                    kd = load_vkey_file(vkey_path)
                    cfg.auth_key = kd.secret
                    cfg.listen_port = kd.listen_port
                    cfg.discovery_port = kd.discovery_port
                    cfg.reverse_port = kd.reverse_port
                    if kd.teacher_host:
                        cfg.teacher_host = kd.teacher_host
                except Exception:
                    pass
        return cfg

    def save(self, config: Optional[AppConfig] = None) -> None:
        if config is not None:
            self.config = config
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump(self.config.to_dict(), f, ensure_ascii=False, indent=2)

    @staticmethod
    def generate_auth_key() -> str:
        return secrets.token_urlsafe(18)
