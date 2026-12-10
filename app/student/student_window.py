"""
Dedicated UI window for the Student Edition (VeyonStudent.exe).
Supports 1-click connection using the Teacher's Unified Connection Key (VYN2... / .vkey),
local LAN IP inspection, 1-click Windows Firewall setup, and manual Reverse Connect.
"""

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import (
    QApplication,
    QCheckBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from core.config import APP_NAME, APP_VERSION, ConfigManager
from core.key_manager import (
    ConnectionKeyData,
    decode_connection_key,
    encode_connection_key,
    load_vkey_file,
)
from core.network_utils import get_lan_interfaces, open_windows_firewall_ports
from student.agent import StudentAgent


class StudentMainWindow(QMainWindow):
    """Status & connection window for VeyonStudent."""

    open_config_requested = pyqtSignal()

    def __init__(self, config_manager: ConfigManager, agent: StudentAgent, parent=None):
        super().__init__(parent)
        self.config_manager = config_manager
        self.agent = agent
        self._force_quit = False

        self.setWindowTitle(f"{APP_NAME} {APP_VERSION} — Ученик (Student)")
        self.setMinimumWidth(560)
        self.setStyleSheet(
            """
            QMainWindow, QWidget {
                background-color: #0B1120;
                color: #F1F5F9;
                font-family: 'Segoe UI';
            }
            QGroupBox {
                border: 1px solid #1E293B;
                border-radius: 8px;
                margin-top: 12px;
                padding: 12px;
                font-weight: 700;
                color: #93C5FD;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 6px;
            }
            QLineEdit, QSpinBox {
                background-color: #0F172A;
                color: #F8FAFC;
                border: 1px solid #334155;
                border-radius: 6px;
                padding: 6px 8px;
            }
            QPushButton {
                background-color: #1E293B;
                color: #F8FAFC;
                border: 1px solid #334155;
                border-radius: 6px;
                padding: 7px 14px;
                font-weight: 600;
            }
            QPushButton:hover {
                background-color: #334155;
                border-color: #60A5FA;
            }
            QPushButton#PrimaryBtn {
                background-color: #2563EB;
                border-color: #3B82F6;
            }
            QPushButton#PrimaryBtn:hover {
                background-color: #1D4ED8;
            }
            """
        )

        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        # Header status
        self.status_lbl = QLabel(
            f"🟢 Агент ученика активен (порт {self.config.listen_port})"
        )
        self.status_lbl.setStyleSheet("font-size: 15px; font-weight: 700; color: #4ADE80;")
        layout.addWidget(self.status_lbl)

        self.sessions_lbl = QLabel("Подключённых учителей: 0")
        self.sessions_lbl.setStyleSheet("font-size: 12px; color: #94A3B8;")
        layout.addWidget(self.sessions_lbl)

        # Unified Connection Key Group
        key_box = QGroupBox("🔑 Единый ключ подключения")
        klay = QVBoxLayout(key_box)
        klay.setSpacing(8)

        key_hint = QLabel(
            "Вставьте единый ключ от учителя (начинается с VYN2...) или загрузите файл .vkey:"
        )
        key_hint.setStyleSheet("font-size: 12px; color: #CBD5E1; font-weight: 400;")
        klay.addWidget(key_hint)

        key_row = QHBoxLayout()
        self.unified_key_edit = QLineEdit()
        self.unified_key_edit.setPlaceholderText("Вставьте единый ключ подключения VYN2....")
        if self.config.teacher_host:
            self.unified_key_edit.setText(
                encode_connection_key(
                    ConnectionKeyData(
                        secret=self.config.auth_key,
                        teacher_host=self.config.teacher_host,
                        reverse_port=self.config.teacher_port,
                        listen_port=self.config.listen_port,
                        discovery_port=self.config.discovery_port,
                    )
                )
            )
        btn_load_vkey = QPushButton("📂 Файл .vkey")
        btn_load_vkey.clicked.connect(self._load_vkey_file)
        key_row.addWidget(self.unified_key_edit, 1)
        key_row.addWidget(btn_load_vkey)
        klay.addLayout(key_row)

        key_actions = QHBoxLayout()
        btn_connect_key = QPushButton("🔑 Подключиться по ключу")
        btn_connect_key.setObjectName("PrimaryBtn")
        btn_connect_key.clicked.connect(self._connect_by_unified_key)
        self.active_key_lbl = QLabel("")
        self.active_key_lbl.setStyleSheet("color: #94A3B8; font-size: 11px; font-weight: 400;")
        self.active_key_lbl.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self._update_active_key_label()
        key_actions.addWidget(btn_connect_key)
        key_actions.addStretch(1)
        klay.addLayout(key_actions)
        klay.addWidget(self.active_key_lbl)
        layout.addWidget(key_box)

        # Network & IP group
        net_box = QGroupBox("Сетевые адреса этого ПК")
        nlay = QVBoxLayout(net_box)
        self.ip_lbl = QLabel("")
        self.ip_lbl.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.ip_lbl.setStyleSheet("font-size: 12px; color: #E2E8F0; font-weight: 400;")
        nlay.addWidget(self.ip_lbl)

        net_btns = QHBoxLayout()
        btn_refresh_ip = QPushButton("🔄 Обновить IP")
        btn_refresh_ip.clicked.connect(self._refresh_ips)
        btn_copy_ip = QPushButton("📋 Копировать IP")
        btn_copy_ip.clicked.connect(self._copy_primary_ip)
        btn_fw = QPushButton("🛡 Брандмауэр")
        btn_fw.clicked.connect(self._open_firewall)
        net_btns.addWidget(btn_refresh_ip)
        net_btns.addWidget(btn_copy_ip)
        net_btns.addWidget(btn_fw)
        nlay.addLayout(net_btns)
        layout.addWidget(net_box)

        # Manual Reverse Connect to Teacher group
        rev_box = QGroupBox("Ручное подключение к Учителю")
        rlay = QFormLayout(rev_box)
        rlay.setSpacing(8)

        self.teacher_host_edit = QLineEdit(self.config.teacher_host)
        self.teacher_host_edit.setPlaceholderText("IP компьютера учителя, например 192.168.50.147")
        rlay.addRow("IP учителя:", self.teacher_host_edit)

        self.teacher_port_spin = QSpinBox()
        self.teacher_port_spin.setRange(1024, 65535)
        self.teacher_port_spin.setValue(self.config.teacher_port)
        rlay.addRow("Порт учителя:", self.teacher_port_spin)

        self.auto_conn_chk = QCheckBox("Автоподключение при запуске")
        self.auto_conn_chk.setChecked(self.config.auto_connect_teacher)
        rlay.addRow("", self.auto_conn_chk)

        rev_btns = QHBoxLayout()
        self.btn_connect_teacher = QPushButton("🔗 Подключиться по IP")
        self.btn_connect_teacher.clicked.connect(self._connect_teacher_manual)
        self.btn_disconnect_teacher = QPushButton("Отключиться")
        self.btn_disconnect_teacher.clicked.connect(self._disconnect_teacher)
        rev_btns.addWidget(self.btn_connect_teacher)
        rev_btns.addWidget(self.btn_disconnect_teacher)
        rlay.addRow("", rev_btns)

        self.rev_status_lbl = QLabel("Статус подключения к учителю: не активно")
        self.rev_status_lbl.setWordWrap(True)
        self.rev_status_lbl.setStyleSheet("color: #94A3B8; font-size: 12px; font-weight: 400;")
        rlay.addRow("", self.rev_status_lbl)

        layout.addWidget(rev_box)

        # Bottom controls
        bottom = QHBoxLayout()
        self.chk_cursor = QCheckBox("2-й курсор учителя")
        self.chk_cursor.setChecked(self.config.auto_show_cursor_on_connect)
        self.chk_cursor.toggled.connect(self._toggle_cursor)

        btn_cfg = QPushButton("⚙ Настройки")
        btn_cfg.clicked.connect(self.open_config_requested.emit)
        btn_tray = QPushButton("Свернуть в трей")
        btn_tray.clicked.connect(self.hide)
        self.btn_tray = btn_tray
        self.tray_available = True

        bottom.addWidget(self.chk_cursor)
        bottom.addStretch(1)
        bottom.addWidget(btn_cfg)
        bottom.addWidget(btn_tray)
        layout.addLayout(bottom)

        self.agent.signals.connection_changed.connect(self._on_conn_count)
        self.agent.signals.reverse_status_changed.connect(self._on_reverse_status)

        self._refresh_ips()
        if self.config.auto_connect_teacher and self.config.teacher_host.strip():
            self.agent.connect_to_teacher(
                self.config.teacher_host, self.config.teacher_port
            )

    @property
    def config(self):
        return self.config_manager.config

    def _update_active_key_label(self) -> None:
        key = self.config.auth_key
        self.active_key_lbl.setText(f"Активный ключ: {key}")
        self.active_key_lbl.setToolTip(key)

    def apply_key_data(self, kd: ConnectionKeyData, connect_now: bool = True) -> None:
        self.config.auth_key = kd.secret
        if kd.teacher_host:
            self.config.teacher_host = kd.teacher_host
            self.teacher_host_edit.setText(kd.teacher_host)
        self.config.teacher_port = kd.reverse_port
        self.teacher_port_spin.setValue(kd.reverse_port)
        self.config.auto_connect_teacher = True
        self.auto_conn_chk.setChecked(True)
        self.config_manager.save()
        self._update_active_key_label()

        if connect_now and kd.teacher_host:
            self.agent.connect_to_teacher(kd.teacher_host, kd.reverse_port)

    def _load_vkey_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Выберите файл единого ключа (.vkey)",
            "",
            "Veyon Key Files (*.vkey);;All Files (*)",
        )
        if not path:
            return
        try:
            kd = load_vkey_file(path)
            self.unified_key_edit.setText(encode_connection_key(kd))
            self.apply_key_data(kd, connect_now=True)
        except Exception as e:
            QMessageBox.warning(self, "Ошибка ключа", str(e))

    def _connect_by_unified_key(self) -> None:
        raw = self.unified_key_edit.text().strip()
        try:
            kd = decode_connection_key(raw)
        except Exception as e:
            QMessageBox.warning(self, "Некорректный ключ", str(e))
            return
        self.apply_key_data(kd, connect_now=True)
        if not kd.teacher_host:
            QMessageBox.information(
                self,
                "Ключ применён",
                "Единый ключ доступа сохранён. Теперь учитель может найти этот компьютер по LAN.",
            )

    def _refresh_ips(self) -> None:
        ifaces = get_lan_interfaces()
        real = [i for i in ifaces if not i.is_virtual]
        virt = [i for i in ifaces if i.is_virtual]
        lines = []
        for i in real:
            lines.append(f"• {i.ip}  ({i.description})")
        if not real:
            lines.append("• Основной сетевой адаптер не найден")
        if virt:
            lines.append("Виртуальные адаптеры (VMware/VPN): " + ", ".join(v.ip for v in virt))
        self.ip_lbl.setText("\n".join(lines))
        self._primary_ip = real[0].ip if real else (ifaces[0].ip if ifaces else "127.0.0.1")

    def _copy_primary_ip(self) -> None:
        QApplication.clipboard().setText(getattr(self, "_primary_ip", "127.0.0.1"))
        QMessageBox.information(
            self, "Скопировано", f"IP-адрес {self._primary_ip} скопирован в буфер обмена."
        )

    def _open_firewall(self) -> None:
        ok, msg = open_windows_firewall_ports(
            tcp_ports=(self.config.listen_port, self.config.reverse_port),
            udp_ports=(self.config.discovery_port,),
            app_name="VeyonStudent",
        )
        QMessageBox.information(self, "Брандмауэр Windows", msg)

    def _connect_teacher_manual(self) -> None:
        host = self.teacher_host_edit.text().strip()
        if not host:
            QMessageBox.warning(self, "IP учителя", "Введите IP-адрес компьютера учителя.")
            return
        self.config.teacher_host = host
        self.config.teacher_port = self.teacher_port_spin.value()
        self.config.auto_connect_teacher = self.auto_conn_chk.isChecked()
        self.config_manager.save()
        self.agent.connect_to_teacher(host, self.config.teacher_port)

    def _disconnect_teacher(self) -> None:
        self.agent.disconnect_teacher()

    def _toggle_cursor(self, checked: bool) -> None:
        self.agent.signals.cursor_state.emit(
            {
                "active": checked,
                "visible": checked,
                "color": self.config.cursor_color,
                "label": self.config.cursor_label,
                "size": self.config.cursor_size,
                "show_ripple": self.config.show_click_ripple,
            }
        )

    def _on_conn_count(self, count: int) -> None:
        self.sessions_lbl.setText(f"Подключённых учителей: {count}")

    def _on_reverse_status(self, ok: bool, msg: str) -> None:
        color = "#4ADE80" if ok else "#FBBF24"
        self.rev_status_lbl.setStyleSheet(f"color: {color}; font-size: 12px; font-weight: 400;")
        self.rev_status_lbl.setText(f"Статус подключения к учителю: {msg}")

    def force_quit(self) -> None:
        self._force_quit = True
        self.close()

    def closeEvent(self, event):
        if self._force_quit or not self.tray_available:
            super().closeEvent(event)
        else:
            event.ignore()
            self.hide()
