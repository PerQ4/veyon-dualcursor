"""
Classroom tool dialogs for Veyon Master:
  - Run Program / Open URL dialog
  - File Transfer dialog (Send to students & Browse/Download from student)
  - Add/Edit Room & Computer dialogs
  - LAN Auto-Discovery dialog
"""

import os
from typing import Dict, List, Optional

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QTabWidget,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from core.config import ComputerEntry, ConfigManager, DEFAULT_TCP_PORT
from core.discovery import discover_students
from core.key_manager import (
    ConnectionKeyData,
    encode_connection_key,
    generate_unified_secret,
    get_primary_lan_ip,
    load_vkey_file,
    save_vkey_file,
)
from core.network_utils import diagnose_host, get_lan_interfaces, open_windows_firewall_ports
from master.client import StudentConnection


class RunProgramDialog(QDialog):
    def __init__(self, target_count: int, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Запуск программы / Открытие сайта")
        self.setMinimumWidth(460)

        layout = QVBoxLayout(self)
        info = QLabel(f"Выбранных компьютеров: {target_count}")
        info.setStyleSheet("color: #94A3B8; font-size: 12px;")
        layout.addWidget(info)

        form = QFormLayout()
        self.preset_combo = QComboBox()
        self.preset_combo.addItem("— Быстрый выбор —", ("", False))
        self.preset_combo.addItem("Блокнот (notepad.exe)", ("notepad.exe", False))
        self.preset_combo.addItem("Калькулятор (calc.exe)", ("calc.exe", False))
        self.preset_combo.addItem("Paint (mspaint.exe)", ("mspaint.exe", False))
        self.preset_combo.addItem("Проводник (explorer.exe)", ("explorer.exe", False))
        self.preset_combo.addItem("Командная строка (cmd.exe)", ("cmd.exe", False))
        self.preset_combo.addItem("Открыть Wikipedia (URL)", ("https://ru.wikipedia.org", True))
        self.preset_combo.currentIndexChanged.connect(self._apply_preset)
        form.addRow("Шаблон:", self.preset_combo)

        self.cmd_edit = QLineEdit()
        self.cmd_edit.setPlaceholderText("Например: notepad.exe или https://example.com")
        form.addRow("Команда / URL:", self.cmd_edit)

        self.is_url_chk = QCheckBox("Открыть как веб-ссылку в браузере")
        form.addRow("", self.is_url_chk)
        layout.addLayout(form)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Ok).setText("Запустить")
        buttons.button(QDialogButtonBox.Cancel).setText("Отмена")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _apply_preset(self) -> None:
        cmd, is_url = self.preset_combo.currentData()
        if cmd:
            self.cmd_edit.setText(cmd)
            self.is_url_chk.setChecked(is_url)


class FileTransferDialog(QDialog):
    """Send files to selected students AND browse/download files from a student PC."""

    def __init__(
        self,
        connections: List[StudentConnection],
        save_dir: str,
        parent=None,
    ):
        super().__init__(parent)
        self.connections = connections
        self.save_dir = save_dir
        self.setWindowTitle("Передача файлов (Veyon File Transfer)")
        self.resize(640, 460)

        layout = QVBoxLayout(self)
        tabs = QTabWidget()
        self.tabs = tabs
        layout.addWidget(tabs)

        # Tab 1: Push files to selected students
        send_tab = QWidget()
        slay = QVBoxLayout(send_tab)
        slay.addWidget(
            QLabel(f"Отправить файл на выбранные ПК ({len(connections)} шт.) в папку VeyonTeacherFiles:")
        )
        file_row = QHBoxLayout()
        self.send_path_edit = QLineEdit()
        btn_browse = QPushButton("Выбрать файл...")
        btn_browse.clicked.connect(self._browse_send_file)
        file_row.addWidget(self.send_path_edit, 1)
        file_row.addWidget(btn_browse)
        slay.addLayout(file_row)

        self.open_after_chk = QCheckBox("Автоматически открыть файл на компьютерах учеников")
        slay.addWidget(self.open_after_chk)

        self.send_status_lbl = QLabel("")
        self.send_status_lbl.setStyleSheet("color: #60A5FA;")
        slay.addWidget(self.send_status_lbl)

        btn_send = QPushButton("📤 Отправить выбранным ученикам")
        btn_send.clicked.connect(self._do_send_file)
        slay.addWidget(btn_send)
        slay.addStretch(1)
        tabs.addTab(send_tab, "Отправить ученикам")

        # Tab 2: Collect / browse student files
        pull_tab = QWidget()
        play = QVBoxLayout(pull_tab)
        top_row = QHBoxLayout()
        top_row.addWidget(QLabel("Компьютер:"))
        self.student_combo = QComboBox()
        for c in connections:
            self.student_combo.addItem(f"{c.computer.name} ({c.computer.host})", c)
            c.file_list_received.connect(self._on_file_list)
            c.file_pull_completed.connect(self._on_file_pull_completed)
            c.file_transfer_progress.connect(self._on_transfer_progress)
            c.file_pushed_ack.connect(self._on_push_ack)
        top_row.addWidget(self.student_combo, 1)
        btn_refresh = QPushButton("🔄 Обновить")
        btn_refresh.clicked.connect(self._request_list)
        top_row.addWidget(btn_refresh)
        play.addLayout(top_row)

        path_row = QHBoxLayout()
        self.remote_path_edit = QLineEdit()
        self.remote_path_edit.setPlaceholderText("Путь на ПК ученика (оставьте пустым для папки файлов)")
        btn_go = QPushButton("Перейти")
        btn_go.clicked.connect(self._request_list)
        btn_up = QPushButton("⬆ Вверх")
        btn_up.clicked.connect(self._go_up)
        path_row.addWidget(self.remote_path_edit, 1)
        path_row.addWidget(btn_go)
        path_row.addWidget(btn_up)
        play.addLayout(path_row)

        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["Имя", "Тип", "Размер"])
        self.tree.itemDoubleClicked.connect(self._on_item_dbl)
        play.addWidget(self.tree, 1)

        self.pull_status_lbl = QLabel("")
        self.pull_status_lbl.setStyleSheet("color: #60A5FA;")
        play.addWidget(self.pull_status_lbl)

        btn_pull = QPushButton("📥 Скачать выбранный файл")
        btn_pull.clicked.connect(self._do_pull_file)
        play.addWidget(btn_pull)
        tabs.addTab(pull_tab, "Забрать у ученика")

        if connections:
            self._request_list()

    def _browse_send_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Выберите файл для отправки")
        if path:
            self.send_path_edit.setText(path)

    def _do_send_file(self) -> None:
        path = self.send_path_edit.text().strip()
        if not path or not os.path.isfile(path):
            QMessageBox.warning(self, "Ошибка", "Выберите существующий файл.")
            return
        sent = 0
        for c in self.connections:
            if c.push_file(path, open_after=self.open_after_chk.isChecked()):
                sent += 1
        self.send_status_lbl.setText(f"Отправка инициирована для {sent} ПК...")

    def _on_push_ack(self, cid: str, ok: bool, msg: str) -> None:
        if ok:
            self.send_status_lbl.setText(f"✔ Доставлено: {msg}")
        else:
            self.send_status_lbl.setText(f"✖ Ошибка доставки: {msg}")

    def _on_transfer_progress(
        self, cid: str, direction: str, done: int, total: int
    ) -> None:
        pct = int(done * 100 / total) if total else 0
        text = (
            f"{'📤 Отправка' if direction == 'push' else '📥 Загрузка'}: "
            f"{done / (1024 * 1024):.1f} / {total / (1024 * 1024):.1f} МБ ({pct}%)"
        )
        if direction == "push":
            self.send_status_lbl.setText(text)
        else:
            self.pull_status_lbl.setText(text)

    def _on_file_pull_completed(self, cid: str, path: str, err: str) -> None:
        if err:
            self.pull_status_lbl.setText(f"✖ Ошибка: {err}")
            QMessageBox.warning(self, "Ошибка загрузки", err)
            return
        self.pull_status_lbl.setText(f"✔ Файл сохранён: {path}")
        QMessageBox.information(self, "Файл получен", f"Сохранено в:\n{path}")

    def _current_conn(self) -> Optional[StudentConnection]:
        return self.student_combo.currentData()

    def _request_list(self) -> None:
        conn = self._current_conn()
        if conn:
            conn.list_files(self.remote_path_edit.text().strip())

    def _go_up(self) -> None:
        cur = self.remote_path_edit.text().strip()
        if cur:
            self.remote_path_edit.setText(os.path.dirname(cur))
            self._request_list()

    def _on_file_list(self, cid: str, path: str, entries: list) -> None:
        conn = self._current_conn()
        if not conn or conn.computer.id != cid:
            return
        self.remote_path_edit.setText(path)
        self.tree.clear()
        for e in entries:
            kind = "Папка" if e["is_dir"] else "Файл"
            size = "" if e["is_dir"] else f"{e['size']:,} Б"
            item = QTreeWidgetItem([e["name"], kind, size])
            item.setData(0, Qt.UserRole, e)
            self.tree.addTopLevelItem(item)

    def _on_item_dbl(self, item: QTreeWidgetItem) -> None:
        e = item.data(0, Qt.UserRole)
        if e and e.get("is_dir"):
            self.remote_path_edit.setText(e["path"])
            self._request_list()

    def _do_pull_file(self) -> None:
        item = self.tree.currentItem()
        conn = self._current_conn()
        if not item or not conn:
            return
        e = item.data(0, Qt.UserRole)
        if not e or e.get("is_dir"):
            QMessageBox.information(self, "Выбор файла", "Выберите файл (не папку).")
            return
        conn.pull_file(e["path"])


class ComputerEditDialog(QDialog):
    def __init__(self, entry: Optional[ComputerEntry] = None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Компьютер ученика" if entry else "Добавить компьютер")
        self.setMinimumWidth(380)
        layout = QFormLayout(self)

        self.name_edit = QLineEdit(entry.name if entry else "")
        self.host_edit = QLineEdit(entry.host if entry else "")
        self.port_spin = QSpinBox()
        self.port_spin.setRange(1024, 65535)
        self.port_spin.setValue(entry.port if entry else DEFAULT_TCP_PORT)
        self.mac_edit = QLineEdit(entry.mac if entry else "")
        self.mac_edit.setPlaceholderText("AA:BB:CC:DD:EE:FF (для Wake-on-LAN)")
        self.notes_edit = QLineEdit(entry.notes if entry else "")

        layout.addRow("Имя в классе:", self.name_edit)
        layout.addRow("IP / Hostname:", self.host_edit)
        layout.addRow("Порт агента:", self.port_spin)
        layout.addRow("MAC-адрес:", self.mac_edit)
        layout.addRow("Заметки:", self.notes_edit)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Ok).setText("Сохранить")
        buttons.button(QDialogButtonBox.Cancel).setText("Отмена")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)


class DiscoveryDialog(QDialog):
    def __init__(self, discovery_port: int, tcp_port: int = DEFAULT_TCP_PORT, parent=None):
        super().__init__(parent)
        self.discovery_port = discovery_port
        self.tcp_port = tcp_port
        self.setWindowTitle("Поиск компьютеров в локальной сети (LAN)")
        self.resize(540, 360)

        layout = QVBoxLayout(self)
        top = QHBoxLayout()
        top.addWidget(QLabel("Найденные агенты (UDP + TCP сканер подсети):"))
        btn_scan = QPushButton("🔍 Сканировать сеть")
        btn_scan.clicked.connect(self.scan)
        top.addWidget(btn_scan)
        layout.addLayout(top)

        self.list_widget = QListWidget()
        self.list_widget.setSelectionMode(QListWidget.MultiSelection)
        layout.addWidget(self.list_widget, 1)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Ok).setText("Добавить выбранные")
        buttons.button(QDialogButtonBox.Cancel).setText("Закрыть")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        self.scan()

    def scan(self) -> None:
        self.list_widget.clear()
        found = discover_students(self.discovery_port, tcp_port=self.tcp_port, timeout=1.2)
        for info in found:
            via = info.get("via", "LAN")
            text = (
                f"[{via}] {info.get('hostname', 'PC')} — "
                f"{info['host']}:{info.get('tcp_port')} ({info.get('username', '')})"
            )
            item = QListWidgetItem(text)
            item.setData(Qt.UserRole, info)
            item.setSelected(True)
            self.list_widget.addItem(item)
        if not found:
            item = QListWidgetItem(
                "Агенты не обнаружены. Проверьте Брандмауэр или используйте «Подключиться к учителю» на ПК ученика."
            )
            item.setFlags(Qt.NoItemFlags)
            self.list_widget.addItem(item)

    def selected_devices(self) -> List[Dict]:
        res = []
        for item in self.list_widget.selectedItems():
            data = item.data(Qt.UserRole)
            if data:
                res.append(data)
        return res


class NetworkDiagnosticsDialog(QDialog):
    """LAN Diagnostics & Windows Firewall troubleshooter dialog."""

    def __init__(
        self,
        tcp_port: int,
        discovery_port: int,
        reverse_port: int,
        default_ip: str = "",
        parent=None,
    ):
        super().__init__(parent)
        self.tcp_port = tcp_port
        self.discovery_port = discovery_port
        self.reverse_port = reverse_port
        self.setWindowTitle("Диагностика локальной сети и Брандмауэр")
        self.resize(650, 470)

        layout = QVBoxLayout(self)
        top = QHBoxLayout()
        top.addWidget(QLabel("IP ученика:"))
        self.ip_edit = QLineEdit(default_ip or "192.168.1.100")
        btn_check = QPushButton("🩺 Проверить связь")
        btn_check.clicked.connect(self._run_diag)
        btn_fw = QPushButton("🛡 Открыть порты на этом ПК")
        btn_fw.clicked.connect(self._open_fw)
        top.addWidget(self.ip_edit, 1)
        top.addWidget(btn_check)
        top.addWidget(btn_fw)
        layout.addLayout(top)

        self.output = QPlainTextEdit()
        self.output.setReadOnly(True)
        self.output.setStyleSheet(
            "background-color: #090D16; color: #E2E8F0; font-family: Consolas; font-size: 12px;"
        )
        layout.addWidget(self.output, 1)

        if default_ip:
            self._run_diag()

    def _run_diag(self) -> None:
        ip = self.ip_edit.text().strip()
        if not ip:
            return
        self.output.setPlainText("Выполняется проверка...")
        from PyQt5.QtWidgets import QApplication
        QApplication.processEvents()
        report = diagnose_host(ip, self.tcp_port, self.discovery_port)
        self.output.setPlainText(report)

    def _open_fw(self) -> None:
        ok, msg = open_windows_firewall_ports(
            tcp_ports=(self.tcp_port, self.reverse_port),
            udp_ports=(self.discovery_port,),
            app_name="VeyonTeacher",
        )
        QMessageBox.information(self, "Брандмауэр Windows", msg)


class ConnectionKeyDialog(QDialog):
    """Unified Connection Key manager for Teacher Edition."""

    def __init__(self, config_manager: ConfigManager, parent=None):
        super().__init__(parent)
        self.config_manager = config_manager
        self.cfg = config_manager.config
        self.setWindowTitle("Единый ключ подключения — Teacher Edition")
        self.resize(620, 360)

        layout = QVBoxLayout(self)
        intro = QLabel(
            "Единый ключ содержит криптографический пароль доступа, IP учителя и порты.\n"
            "Передайте этот ключ (или файл .vkey) ученикам — они смогут подключиться в 1 клик."
        )
        intro.setWordWrap(True)
        intro.setStyleSheet("color: #CBD5E1; font-size: 12px;")
        layout.addWidget(intro)

        ip_row = QHBoxLayout()
        ip_row.addWidget(QLabel("IP учителя в ключе:"))
        self.ip_combo = QComboBox()
        ifaces = get_lan_interfaces()
        for iface in ifaces:
            tag = "[Вирт.]" if iface.is_virtual else "[LAN]"
            self.ip_combo.addItem(f"{tag} {iface.ip} — {iface.description}", iface.ip)
        if not ifaces:
            self.ip_combo.addItem("127.0.0.1", "127.0.0.1")
        self.ip_combo.currentIndexChanged.connect(self._refresh_token)
        ip_row.addWidget(self.ip_combo, 1)
        layout.addLayout(ip_row)

        layout.addWidget(QLabel("Единый ключ подключения (VYN2):"))
        self.token_edit = QPlainTextEdit()
        self.token_edit.setReadOnly(True)
        self.token_edit.setMaximumHeight(90)
        self.token_edit.setStyleSheet(
            "background-color: #090D16; color: #4ADE80; font-family: Consolas; font-size: 13px; border: 1px solid #334155; border-radius: 6px; padding: 6px;"
        )
        layout.addWidget(self.token_edit)

        self.secret_lbl = QLabel("")
        self.secret_lbl.setStyleSheet("color: #94A3B8; font-size: 11px;")
        layout.addWidget(self.secret_lbl)

        btn_row = QHBoxLayout()
        btn_copy = QPushButton("📋 Копировать ключ")
        btn_copy.clicked.connect(self._copy_token)
        btn_regen = QPushButton("🔄 Создать новый ключ")
        btn_regen.clicked.connect(self._regenerate)
        btn_save = QPushButton("💾 Сохранить .vkey файл")
        btn_save.clicked.connect(self._save_vkey)
        btn_load = QPushButton("📂 Загрузить .vkey")
        btn_load.clicked.connect(self._load_vkey)
        btn_row.addWidget(btn_copy)
        btn_row.addWidget(btn_regen)
        btn_row.addWidget(btn_save)
        btn_row.addWidget(btn_load)
        layout.addLayout(btn_row)

        close_box = QDialogButtonBox(QDialogButtonBox.Close)
        close_box.button(QDialogButtonBox.Close).setText("Закрыть")
        close_box.rejected.connect(self.reject)
        layout.addWidget(close_box)

        self._refresh_token()

    def _current_key_data(self) -> ConnectionKeyData:
        ip = self.ip_combo.currentData() or get_primary_lan_ip()
        return ConnectionKeyData(
            secret=self.cfg.auth_key,
            teacher_host=ip,
            reverse_port=self.cfg.reverse_port,
            listen_port=self.cfg.listen_port,
            discovery_port=self.cfg.discovery_port,
        )

    def _refresh_token(self) -> None:
        token = encode_connection_key(self._current_key_data())
        self.token_edit.setPlainText(token)
        self.secret_lbl.setText(
            f"Секретный идентификатор: {self.cfg.auth_key}  |  Порты: TCP {self.cfg.listen_port}/{self.cfg.reverse_port}, UDP {self.cfg.discovery_port}"
        )

    def _copy_token(self) -> None:
        from PyQt5.QtWidgets import QApplication
        QApplication.clipboard().setText(self.token_edit.toPlainText().strip())
        QMessageBox.information(self, "Скопировано", "Единый ключ подключения скопирован в буфер обмена.")

    def _regenerate(self) -> None:
        ans = QMessageBox.question(
            self,
            "Новый ключ",
            "Создать новый единый ключ? Прежний ключ перестанет подходить для учеников, пока они не обновят его.",
        )
        if ans == QMessageBox.Yes:
            self.cfg.auth_key = generate_unified_secret()
            self.config_manager.save()
            self._refresh_token()

    def _save_vkey(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Сохранить единый ключ",
            "classroom.vkey",
            "Veyon Key Files (*.vkey)",
        )
        if path:
            save_vkey_file(path, self._current_key_data())
            QMessageBox.information(self, "Сохранено", f"Файл ключа сохранён:\n{path}")

    def _load_vkey(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Загрузить единый ключ",
            "",
            "Veyon Key Files (*.vkey);;All Files (*)",
        )
        if not path:
            return
        try:
            kd = load_vkey_file(path)
            self.cfg.auth_key = kd.secret
            self.cfg.listen_port = kd.listen_port
            self.cfg.discovery_port = kd.discovery_port
            self.cfg.reverse_port = kd.reverse_port
            self.config_manager.save()
            self._refresh_token()
            QMessageBox.information(self, "Готово", "Ключ из файла применён.")
        except Exception as e:
            QMessageBox.warning(self, "Ошибка", str(e))
