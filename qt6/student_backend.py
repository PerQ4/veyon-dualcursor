"""Qt 6 / QML backend bridge for the student edition."""

import sys
from pathlib import Path

from PySide6.QtCore import QObject, Property, QUrl, Signal, Slot
from PySide6.QtGui import QGuiApplication

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "app") not in sys.path:
    sys.path.insert(0, str(ROOT / "app"))

from core.config import ConfigManager  # noqa: E402
from core.key_manager import ConnectionKeyData, decode_connection_key, encode_connection_key  # noqa: E402
from core.network_utils import get_lan_interfaces, open_windows_firewall_ports  # noqa: E402
from qt6.student_agent import StudentAgent  # noqa: E402


class StudentBackend(QObject):
    sessionsChanged = Signal()
    reverseChanged = Signal()
    ipsChanged = Signal()
    configChanged = Signal()
    statusChanged = Signal()
    error = Signal(str)
    quitRequested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.config_manager = ConfigManager(edition="student")
        self.config_manager.config.role = "student"
        self.config = self.config_manager.config
        self.agent = StudentAgent(self.config_manager)
        self.sessions = 0
        self.reverse_status = "Не подключено"
        self.status_text = "Агент запущен"
        self.tray_available = False
        self.cursor_enabled = True

        self.agent.signals.connection_changed.connect(self._on_sessions)
        self.agent.signals.reverse_status_changed.connect(self._on_reverse)
        self.agent.signals.message_received.connect(
            lambda title, text: self._set_status(f"{title}: {text}")
        )

        if not self.agent.start():
            self._set_status(f"Не удалось занять порт {self.config.listen_port}")
            self.error.emit(
                f"Порт {self.config.listen_port} занят. Проверьте другой экземпляр VeyonStudent."
            )

        if self.config.auto_connect_teacher and self.config.teacher_host.strip():
            self.agent.connect_to_teacher(self.config.teacher_host, self.config.teacher_port)

    # --- properties ---

    @Property(int, notify=sessionsChanged)
    def sessionCount(self):  # noqa: N802
        return self.sessions

    @Property(str, notify=reverseChanged)
    def reverseStatus(self):  # noqa: N802
        return self.reverse_status

    @Property(str, notify=statusChanged)
    def statusText(self):  # noqa: N802
        return self.status_text

    @Property("QVariantList", notify=ipsChanged)
    def ips(self):
        result = []
        for iface in get_lan_interfaces():
            result.append(
                {
                    "ip": iface.ip,
                    "description": iface.description,
                    "virtual": iface.is_virtual,
                }
            )
        return result

    @Property(str, notify=ipsChanged)
    def primaryIp(self):  # noqa: N802
        real = [i for i in get_lan_interfaces() if not i.is_virtual]
        return real[0].ip if real else "127.0.0.1"

    @Property("QVariantMap", notify=configChanged)
    def configMap(self):  # noqa: N802
        cfg = self.config
        return {
            "listen_port": cfg.listen_port,
            "discovery_port": cfg.discovery_port,
            "teacher_port": cfg.teacher_port,
            "teacher_host": cfg.teacher_host,
            "auto_connect_teacher": cfg.auto_connect_teacher,
            "auth_key": cfg.auth_key,
            "cursor_color": cfg.cursor_color,
            "cursor_label": cfg.cursor_label,
            "cursor_size": cfg.cursor_size,
            "auto_show_cursor_on_connect": cfg.auto_show_cursor_on_connect,
            "show_click_ripple": cfg.show_click_ripple,
            "allow_emergency_unlock": cfg.allow_emergency_unlock,
            "unlock_on_disconnect": cfg.unlock_on_disconnect,
            "emergency_unlock_pin": cfg.emergency_unlock_pin,
            "student_files_dir": cfg.student_files_dir,
        }

    @Property(str, notify=configChanged)
    def teacherHost(self):  # noqa: N802
        return self.config.teacher_host

    @Property(int, notify=configChanged)
    def teacherPort(self):  # noqa: N802
        return self.config.teacher_port

    @Property(bool, notify=configChanged)
    def autoConnect(self):  # noqa: N802
        return self.config.auto_connect_teacher

    @Property(bool, notify=configChanged)
    def cursorEnabled(self):  # noqa: N802
        return self.cursor_enabled

    @Property(bool, notify=configChanged)
    def trayAvailable(self):  # noqa: N802
        return self.tray_available

    @trayAvailable.setter
    def trayAvailable(self, value):  # noqa: N802
        self.tray_available = bool(value)
        self.configChanged.emit()

    @Property(str, notify=configChanged)
    def currentKey(self):  # noqa: N802
        return encode_connection_key(
            ConnectionKeyData(
                secret=self.config.auth_key,
                teacher_host=self.config.teacher_host,
                reverse_port=self.config.teacher_port,
                listen_port=self.config.listen_port,
                discovery_port=self.config.discovery_port,
            )
        )

    # --- actions ---

    @Slot(str, result=bool)
    def loadKeyFile(self, path: str) -> bool:  # noqa: N802
        try:
            if path.startswith("file:"):
                path = QUrl(path).toLocalFile()
            with open(path, "r", encoding="utf-8") as file_obj:
                self.applyKey(file_obj.read().strip())
            return True
        except Exception as exc:
            self.error.emit(str(exc))
            return False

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
    def applyKey(self, text: str) -> None:  # noqa: N802
        try:
            data = decode_connection_key(text)
        except Exception as exc:
            self.error.emit(str(exc))
            return
        self.config.auth_key = data.secret
        if data.teacher_host:
            self.config.teacher_host = data.teacher_host
        self.config.teacher_port = data.reverse_port
        self.config.auto_connect_teacher = True
        self.config_manager.save()
        self.configChanged.emit()
        if data.teacher_host:
            self.agent.connect_to_teacher(data.teacher_host, data.reverse_port)
            self._set_status(f"Подключение к учителю {data.teacher_host}:{data.reverse_port}")
        else:
            self._set_status("Ключ применён. Учитель найдёт ПК в LAN.")

    @Slot(str, int, bool)
    def connectManual(self, host: str, port: int, auto: bool) -> None:  # noqa: N802
        host = host.strip()
        if not host:
            self.error.emit("Введите IP учителя")
            return
        self.config.teacher_host = host
        self.config.teacher_port = int(port)
        self.config.auto_connect_teacher = bool(auto)
        self.config_manager.save()
        self.configChanged.emit()
        self.agent.connect_to_teacher(host, int(port))
        self._set_status(f"Подключение к {host}:{port}")

    @Slot()
    def disconnectTeacher(self) -> None:  # noqa: N802
        self.agent.disconnect_teacher()
        self._set_status("Отключено от учителя")

    @Slot()
    def refreshIps(self) -> None:  # noqa: N802
        self.ipsChanged.emit()
        self._set_status("Сетевые адреса обновлены")

    @Slot()
    def openFirewall(self) -> None:  # noqa: N802
        ok, message = open_windows_firewall_ports(
            tcp_ports=(self.config.listen_port, self.config.teacher_port),
            udp_ports=(self.config.discovery_port,),
            app_name="VeyonStudent",
        )
        self._set_status(message)

    @Slot(str)
    def copyText(self, text: str) -> None:  # noqa: N802
        QGuiApplication.clipboard().setText(text)
        self._set_status("Скопировано в буфер обмена")

    @Slot(bool)
    def setCursorEnabled(self, enabled: bool) -> None:  # noqa: N802
        self.cursor_enabled = bool(enabled)
        self.agent.signals.cursor_state.emit(
            {
                "active": enabled,
                "visible": enabled,
                "color": self.config.cursor_color,
                "label": self.config.cursor_label,
                "size": self.config.cursor_size,
                "show_ripple": self.config.show_click_ripple,
            }
        )
        self.configChanged.emit()

    @Slot("QVariantMap")
    def saveConfig(self, data: dict) -> None:  # noqa: N802
        cfg = self.config
        old_net = (cfg.listen_port, cfg.discovery_port)
        try:
            cfg.listen_port = int(data.get("listen_port", cfg.listen_port))
            cfg.discovery_port = int(data.get("discovery_port", cfg.discovery_port))
            if data.get("auth_key"):
                cfg.auth_key = str(data["auth_key"]).strip()
            cfg.cursor_color = str(data.get("cursor_color", cfg.cursor_color))
            cfg.cursor_label = str(data.get("cursor_label", cfg.cursor_label))
            cfg.cursor_size = float(data.get("cursor_size", cfg.cursor_size))
            cfg.auto_show_cursor_on_connect = bool(
                data.get("auto_show_cursor_on_connect", cfg.auto_show_cursor_on_connect)
            )
            cfg.show_click_ripple = bool(data.get("show_click_ripple", cfg.show_click_ripple))
            cfg.allow_emergency_unlock = bool(
                data.get("allow_emergency_unlock", cfg.allow_emergency_unlock)
            )
            cfg.unlock_on_disconnect = bool(
                data.get("unlock_on_disconnect", cfg.unlock_on_disconnect)
            )
            cfg.emergency_unlock_pin = str(
                data.get("emergency_unlock_pin", cfg.emergency_unlock_pin)
            )
            cfg.student_files_dir = str(data.get("student_files_dir", cfg.student_files_dir))
        except (TypeError, ValueError) as exc:
            self.error.emit(str(exc))
            return
        self.agent.lock_overlay.allow_emergency = cfg.allow_emergency_unlock
        self.agent.lock_overlay.pin = cfg.emergency_unlock_pin
        self.agent.cursor_overlay.configure(
            color=cfg.cursor_color,
            label=cfg.cursor_label,
            size=cfg.cursor_size,
            show_ripple=cfg.show_click_ripple,
        )
        self.config_manager.save()
        self.configChanged.emit()
        if old_net != (cfg.listen_port, cfg.discovery_port):
            if not self.agent.restart():
                self.error.emit(f"Не удалось занять порт {cfg.listen_port}")
        self._set_status("Настройки сохранены")

    @Slot()
    def quit(self) -> None:  # noqa: N802
        self.agent.stop()
        self.quitRequested.emit()

    # --- agent signals ---

    @Slot(int)
    def _on_sessions(self, count: int) -> None:
        self.sessions = count
        self.sessionsChanged.emit()
        self._set_status(f"Подключённых учителей: {count}")

    @Slot(bool, str)
    def _on_reverse(self, ok: bool, message: str) -> None:
        self.reverse_status = message
        self.reverseChanged.emit()

    def _set_status(self, text: str) -> None:
        self.status_text = text
        self.statusChanged.emit()
