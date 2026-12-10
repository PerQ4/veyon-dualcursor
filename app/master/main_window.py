"""
Veyon Master main console window:
  - Veyon-style action toolbar (Monitoring, View, Control w/ Teacher Cursor,
    Fullscreen/Windowed Demo, Lock, Message, Run Program/URL, File Transfer,
    Screenshot, Power Control, Configurator)
  - Rooms & Computers sidebar with LAN auto-discovery
  - Responsive live Monitoring Thumbnail Grid
"""

import os
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from typing import Dict, List, Optional

from PyQt5.QtCore import Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QImage, QPixmap
from PyQt5.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSlider,
    QSplitter,
    QStatusBar,
    QToolBar,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from core.config import (
    APP_NAME,
    APP_VERSION,
    ComputerEntry,
    ConfigManager,
    RoomEntry,
)
from core.discovery import send_wake_on_lan
from core.network_utils import get_lan_interfaces, open_windows_firewall_ports
from core.screen import ScreenCapturer
from master.client import ReverseConnectionServer, StudentConnection
from master.dialogs import (
    ComputerEditDialog,
    ConnectionKeyDialog,
    DiscoveryDialog,
    FileTransferDialog,
    NetworkDiagnosticsDialog,
    RunProgramDialog,
)
from master.remote_window import RemoteViewWindow


class ComputerCard(QFrame):
    """Live monitoring card representing one student computer."""

    clicked = pyqtSignal(str, object)
    double_clicked = pyqtSignal(str)
    context_requested = pyqtSignal(str, object)

    def __init__(self, comp: ComputerEntry, parent=None):
        super().__init__(parent)
        self.comp_id = comp.id
        self.selected = False
        self.online = False
        self._thumb_width = 280
        self._last_pixmap: Optional[QPixmap] = None

        self.setFrameShape(QFrame.StyledPanel)
        self.setCursor(Qt.PointingHandCursor)
        self._apply_card_style()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)

        # Header row
        hdr = QHBoxLayout()
        self.dot_lbl = QLabel("●")
        self.dot_lbl.setStyleSheet("color: #EF4444; font-size: 12px;")
        self.name_lbl = QLabel(comp.name)
        self.name_lbl.setStyleSheet("font-weight: 700; font-size: 13px; color: #F8FAFC;")
        self.chk = QCheckBox()
        self.chk.stateChanged.connect(self._on_chk_changed)
        hdr.addWidget(self.dot_lbl)
        hdr.addWidget(self.name_lbl, 1)
        hdr.addWidget(self.chk)
        layout.addLayout(hdr)

        # Screen preview area
        self.preview_lbl = QLabel("Нет связи")
        self.preview_lbl.setAlignment(Qt.AlignCenter)
        self.preview_lbl.setStyleSheet(
            "background-color: #090D16; color: #64748B; border-radius: 6px; font-size: 12px;"
        )
        layout.addWidget(self.preview_lbl, 1)

        # Footer metadata
        self.meta_lbl = QLabel(f"{comp.host}:{comp.port}")
        self.meta_lbl.setStyleSheet("color: #94A3B8; font-size: 11px;")
        self.badges_lbl = QLabel("")
        self.badges_lbl.setStyleSheet("color: #60A5FA; font-size: 11px; font-weight: 600;")
        layout.addWidget(self.meta_lbl)
        layout.addWidget(self.badges_lbl)

        self.set_card_width(280)

    def set_card_width(self, w: int) -> None:
        self._thumb_width = w
        h = int(w * 9 / 16) + 74
        self.setFixedSize(w + 16, h)
        self.preview_lbl.setFixedSize(w, int(w * 9 / 16))
        self._render_pixmap()

    def set_selected(self, sel: bool) -> None:
        self.selected = sel
        self.chk.blockSignals(True)
        self.chk.setChecked(sel)
        self.chk.blockSignals(False)
        self._apply_card_style()

    def _on_chk_changed(self, state: int) -> None:
        self.selected = state == Qt.Checked
        self._apply_card_style()
        self.clicked.emit(self.comp_id, Qt.ControlModifier)

    def _apply_card_style(self) -> None:
        border = "#3B82F6" if self.selected else "#263248"
        bg = "#172540" if self.selected else "#11192B"
        self.setStyleSheet(
            f"""
            ComputerCard {{
                background-color: {bg};
                border: 2px solid {border};
                border-radius: 10px;
            }}
            ComputerCard:hover {{
                border-color: #60A5FA;
            }}
            """
        )

    def set_online(self, online: bool, info: str = "") -> None:
        self.online = online
        if online:
            self.dot_lbl.setStyleSheet("color: #22C55E; font-size: 12px;")
            if info:
                self.meta_lbl.setText(info)
        else:
            self.dot_lbl.setStyleSheet("color: #EF4444; font-size: 12px;")
            self._last_pixmap = None
            self.preview_lbl.setPixmap(QPixmap())
            self.preview_lbl.setText("Оффлайн")
            if info:
                self.meta_lbl.setText(info)
            self.badges_lbl.setText("")

    def update_status(self, status: dict) -> None:
        user = status.get("username", "")
        win = status.get("active_window", "")
        ram = status.get("ram_percent", 0)
        short_win = (win[:26] + "…") if len(win) > 27 else win
        parts = [p for p in [user, short_win, f"ОЗУ {ram}%"] if p]
        self.meta_lbl.setText(" • ".join(parts))

        badges = []
        if status.get("teacher_cursor_active"):
            badges.append("🖱 Курсор")
        if status.get("locked"):
            badges.append("🔒 Блок")
        if status.get("demo_active"):
            badges.append("📺 Демо")
        self.badges_lbl.setText("   ".join(badges))

    def update_thumbnail(self, jpeg_bytes: bytes) -> None:
        img = QImage.fromData(jpeg_bytes, "JPEG")
        if img.isNull():
            return
        self._last_pixmap = QPixmap.fromImage(img)
        self._render_pixmap()

    def _render_pixmap(self) -> None:
        if self._last_pixmap is None:
            return
        scaled = self._last_pixmap.scaled(
            self.preview_lbl.size(),
            Qt.KeepAspectRatio,
            Qt.SmoothTransformation,
        )
        self.preview_lbl.setPixmap(scaled)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.clicked.emit(self.comp_id, event.modifiers())
        elif event.button() == Qt.RightButton:
            self.context_requested.emit(self.comp_id, event.globalPos())
        super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.double_clicked.emit(self.comp_id)
        super().mouseDoubleClickEvent(event)


class MasterMainWindow(QMainWindow):
    """Veyon Master main console window."""

    open_configurator_requested = pyqtSignal()

    def __init__(
        self,
        config_manager: ConfigManager,
        local_agent=None,
        parent=None,
    ):
        super().__init__(parent)
        self.config_manager = config_manager
        self.local_agent = local_agent
        self.setWindowTitle(f"{APP_NAME} {APP_VERSION} — Панель учителя (Master)")
        self.resize(1360, 820)

        self.connections: Dict[str, StudentConnection] = {}
        self.cards: Dict[str, ComputerCard] = {}
        self.remote_windows: Dict[str, RemoteViewWindow] = {}
        self.current_room_id: Optional[str] = None

        self._demo_active = False
        self._demo_fullscreen = True
        self._demo_targets: List[StudentConnection] = []
        self._demo_stop = threading.Event()
        self._demo_thread: Optional[threading.Thread] = None
        self._demo_capturer = ScreenCapturer()
        self._demo_pool: Optional[ThreadPoolExecutor] = None
        self._demo_busy: set = set()
        self._demo_busy_lock = threading.Lock()

        self._apply_theme()
        self._build_toolbar()
        self._build_central()
        self._build_statusbar()

        # Timers for monitoring thumbnails & status
        self._thumb_timer = QTimer(self)
        self._thumb_timer.timeout.connect(self._poll_all)
        self._update_poll_interval()
        self._thumb_timer.start()

        # Reverse connection server (accepts Student -> Teacher connections)
        self.reverse_server = ReverseConnectionServer(self.config, self)
        self.reverse_server.student_connected.connect(self._on_reverse_student_connected)
        self.reverse_server.auth_error.connect(
            lambda ip, err: self.status_lbl.setText(f"⚠ Отклонено подключение от {ip}: {err}")
        )
        if not self.reverse_server.start():
            self.status_lbl.setText(
                f"⚠ Порт обратного подключения {self.config.reverse_port} занят — "
                "ученики не смогут подключиться сами"
            )
        self._reverse_port = self.config.reverse_port

        self._load_rooms()

    @property
    def config(self):
        return self.config_manager.config

    def _apply_theme(self) -> None:
        self.setStyleSheet(
            """
            QMainWindow, QWidget {
                background-color: #0B1120;
                color: #F1F5F9;
                font-family: 'Segoe UI';
            }
            QToolBar {
                background-color: #111827;
                border-bottom: 1px solid #1E293B;
                spacing: 6px;
                padding: 6px 10px;
            }
            QToolButton {
                background-color: #1E293B;
                color: #E2E8F0;
                border: 1px solid #334155;
                border-radius: 8px;
                padding: 4px 4px;
                font-size: 11px;
                font-weight: 600;
            }
            QToolButton:hover {
                background-color: #293548;
                border-color: #60A5FA;
            }
            QToolButton:checked {
                background-color: #2563EB;
                border-color: #60A5FA;
                color: #FFFFFF;
            }
            QPushButton {
                background-color: #1E293B;
                color: #F1F5F9;
                border: 1px solid #334155;
                border-radius: 6px;
                padding: 6px 12px;
                font-size: 12px;
            }
            QPushButton:hover {
                background-color: #334155;
            }
            QLineEdit, QListWidget, QComboBox {
                background-color: #0F172A;
                color: #F1F5F9;
                border: 1px solid #334155;
                border-radius: 6px;
                padding: 5px 8px;
            }
            QStatusBar {
                background-color: #111827;
                border-top: 1px solid #1E293B;
                color: #94A3B8;
            }
            """
        )

    def _build_toolbar(self) -> None:
        tb = QToolBar("Панель Veyon")
        tb.setMovable(False)
        tb.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
        self.addToolBar(tb)

        def add_btn(emoji: str, text: str, slot, checkable: bool = False) -> QToolButton:
            btn = QToolButton()
            btn.setText(f"{emoji}\n{text}")
            btn.setToolTip(text)
            btn.setCheckable(checkable)
            btn.setMinimumWidth(84)
            btn.clicked.connect(slot)
            tb.addWidget(btn)
            return btn

        add_btn("🖥", "Мониторинг", self._poll_all)
        add_btn("👁", "Просмотр", lambda: self._open_remote(view_only=True))
        add_btn("🖱", "Управление", lambda: self._open_remote(view_only=False))

        self.btn_teacher_cursor = add_btn(
            "🎯", "2-й Курсор", self._toggle_teacher_cursor, checkable=True
        )
        self.btn_teacher_cursor.setChecked(self.config.auto_show_cursor_on_connect)

        tb.addSeparator()

        self.btn_demo_full = add_btn(
            "📺", "Демо (Экран)", lambda v: self._toggle_demo(v, True), checkable=True
        )
        self.btn_demo_win = add_btn(
            "🪟", "Демо (Окно)", lambda v: self._toggle_demo(v, False), checkable=True
        )
        self.btn_lock = add_btn(
            "🔒", "Блокировка", self._toggle_lock_screens, checkable=True
        )

        tb.addSeparator()

        add_btn("💬", "Сообщение", self._send_message_dialog)
        add_btn("🚀", "Запуск", self._run_program_dialog)
        add_btn("📁", "Файлы", self._file_transfer_dialog)
        add_btn("📷", "Снимок", self._capture_screenshots)

        # Power dropdown button
        power_btn = QToolButton()
        power_btn.setText("⏻\nПитание")
        power_btn.setToolTip("Питание")
        power_btn.setMinimumWidth(84)
        power_btn.setPopupMode(QToolButton.InstantPopup)
        power_menu = QMenu(power_btn)
        power_menu.setStyleSheet(
            "QMenu { background: #1E293B; color: #F8FAFC; border: 1px solid #334155; }"
            "QMenu::item:selected { background: #2563EB; }"
        )
        power_menu.addAction("⚡ Включить по сети (Wake-on-LAN)", self._wake_on_lan)
        power_menu.addSeparator()
        power_menu.addAction("🔒 Заблокировать сеанс Windows", lambda: self._power_action("lock_session"))
        power_menu.addAction("🚪 Выход из сеанса", lambda: self._power_action("logout"))
        power_menu.addAction("🔄 Перезагрузить ПК", lambda: self._power_action("reboot"))
        power_menu.addAction("⏻ Выключить ПК", lambda: self._power_action("shutdown"))
        power_btn.setMenu(power_menu)
        tb.addWidget(power_btn)

        tb.addSeparator()
        add_btn("🔑", "Ключ", self._open_key_dialog)
        add_btn("⚙", "Настройки", self.open_configurator_requested.emit)

    def _build_central(self) -> None:
        splitter = QSplitter(Qt.Horizontal)
        self.setCentralWidget(splitter)

        # Left Sidebar: Rooms & Computers
        sidebar = QWidget()
        sidebar.setMinimumWidth(300)
        sidebar.setMaximumWidth(380)
        slay = QVBoxLayout(sidebar)
        slay.setContentsMargins(10, 10, 6, 10)
        slay.setSpacing(8)

        lbl = QLabel("🏫 Классы и компьютеры")
        lbl.setStyleSheet("font-size: 14px; font-weight: 700; color: #F8FAFC;")
        slay.addWidget(lbl)

        room_row = QHBoxLayout()
        self.room_combo = QComboBox()
        self.room_combo.setMinimumWidth(180)
        self.room_combo.currentIndexChanged.connect(self._on_room_changed)
        btn_add_room = QPushButton("+ Класс")
        btn_add_room.clicked.connect(self._add_room)
        room_row.addWidget(self.room_combo, 1)
        room_row.addWidget(btn_add_room)
        slay.addLayout(room_row)

        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Поиск компьютера...")
        self.search_edit.textChanged.connect(self._filter_computers)
        slay.addWidget(self.search_edit)

        self.comp_list = QListWidget()
        self.comp_list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.comp_list.setTextElideMode(Qt.ElideRight)
        self.comp_list.itemDoubleClicked.connect(
            lambda item: self._open_remote_by_id(item.data(Qt.UserRole), view_only=False)
        )
        slay.addWidget(self.comp_list, 1)

        btn_row1 = QHBoxLayout()
        btn_add_pc = QPushButton("+ Добавить ПК")
        btn_add_pc.clicked.connect(self._add_computer)
        btn_scan = QPushButton("🔍 Поиск LAN")
        btn_scan.clicked.connect(self._scan_lan)
        btn_row1.addWidget(btn_add_pc)
        btn_row1.addWidget(btn_scan)
        slay.addLayout(btn_row1)

        btn_row2 = QHBoxLayout()
        btn_edit_pc = QPushButton("✏ Изменить")
        btn_edit_pc.clicked.connect(self._edit_selected_computer)
        btn_del_pc = QPushButton("🗑 Удалить")
        btn_del_pc.clicked.connect(self._delete_selected_computer)
        btn_row2.addWidget(btn_edit_pc)
        btn_row2.addWidget(btn_del_pc)
        slay.addLayout(btn_row2)

        btn_row3 = QHBoxLayout()
        btn_diag = QPushButton("🩺 Диагностика")
        btn_diag.clicked.connect(self._open_diagnostics)
        btn_fw = QPushButton("🛡 Брандмауэр")
        btn_fw.clicked.connect(self._open_firewall)
        btn_row3.addWidget(btn_diag)
        btn_row3.addWidget(btn_fw)
        slay.addLayout(btn_row3)

        sel_row = QHBoxLayout()
        b_all = QPushButton("Все")
        b_all.clicked.connect(self._select_all)
        b_none = QPushButton("Сброс")
        b_none.clicked.connect(self._select_none)
        b_on = QPushButton("Онлайн")
        b_on.clicked.connect(self._select_online)
        sel_row.addWidget(b_all)
        sel_row.addWidget(b_none)
        sel_row.addWidget(b_on)
        slay.addLayout(sel_row)

        splitter.addWidget(sidebar)

        # Right Main Area: Monitoring Grid
        right_panel = QWidget()
        rlay = QVBoxLayout(right_panel)
        rlay.setContentsMargins(6, 10, 10, 10)

        self.grid_scroll = QScrollArea()
        self.grid_scroll.setWidgetResizable(True)
        self.grid_scroll.setStyleSheet("border: none; background: #0B1120;")

        self.grid_container = QWidget()
        self.grid_layout = QGridLayout(self.grid_container)
        self.grid_layout.setSpacing(12)
        self.grid_layout.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        self.grid_scroll.setWidget(self.grid_container)
        rlay.addWidget(self.grid_scroll, 1)

        splitter.addWidget(right_panel)
        splitter.setStretchFactor(1, 1)

    def _build_statusbar(self) -> None:
        sb = QStatusBar()
        self.setStatusBar(sb)

        self.status_lbl = QLabel("Готово")
        sb.addWidget(self.status_lbl, 1)

        ifaces = [i for i in get_lan_interfaces() if not i.is_virtual]
        ip_str = ifaces[0].ip if ifaces else "127.0.0.1"
        self.teacher_ip_lbl = QLabel(
            f"🌐 Ваш IP: {ip_str}:{self.config.reverse_port}  "
        )
        self.teacher_ip_lbl.setStyleSheet("color: #60A5FA; font-weight: 600; margin-right: 10px;")
        self.teacher_ip_lbl.setTextInteractionFlags(Qt.TextSelectableByMouse)
        sb.addPermanentWidget(self.teacher_ip_lbl)

        if self.local_agent is not None:
            self.local_agent_lbl = QLabel("🟢 Локальный агент активен (127.0.0.1)")
            self.local_agent_lbl.setStyleSheet("color: #4ADE80; font-weight: 600; margin-right: 12px;")
            sb.addPermanentWidget(self.local_agent_lbl)

        sb.addPermanentWidget(QLabel("Размер плиток:"))
        self.size_slider = QSlider(Qt.Horizontal)
        self.size_slider.setRange(180, 440)
        self.size_slider.setValue(280)
        self.size_slider.setFixedWidth(120)
        self.size_slider.valueChanged.connect(self._resize_cards)
        sb.addPermanentWidget(self.size_slider)

        sb.addPermanentWidget(QLabel("  Частота:"))
        self.fps_combo = QComboBox()
        self.fps_combo.addItem("0.5 с (2 FPS)", 500)
        self.fps_combo.addItem("1 с (1 FPS)", 1000)
        self.fps_combo.addItem("2 с", 2000)
        self.fps_combo.addItem("5 с", 5000)
        self.fps_combo.setCurrentIndex(1)
        self.fps_combo.currentIndexChanged.connect(self._update_poll_interval)
        sb.addPermanentWidget(self.fps_combo)

    # --- Room & Computer Loading ---

    def reload_from_config(self) -> None:
        self._load_rooms()
        if hasattr(self, "reverse_server"):
            if self.config.reverse_port != getattr(self, "_reverse_port", None):
                self.reverse_server.stop()
                self.reverse_server.config = self.config
                if self.reverse_server.start():
                    self._reverse_port = self.config.reverse_port
                    self.status_lbl.setText(
                        f"🔗 Порт обратного подключения: {self.config.reverse_port}"
                    )
                else:
                    self.status_lbl.setText(
                        "⚠ Не удалось занять новый порт обратного подключения"
                    )
        for conn in self.connections.values():
            conn.config = self.config
        if hasattr(self, "teacher_ip_lbl"):
            ifaces = [i for i in get_lan_interfaces() if not i.is_virtual]
            ip_str = ifaces[0].ip if ifaces else "127.0.0.1"
            self.teacher_ip_lbl.setText(
                f"🌐 Ваш IP: {ip_str}:{self.config.reverse_port}  "
            )

    def _load_rooms(self) -> None:
        self.room_combo.blockSignals(True)
        self.room_combo.clear()
        for room in self.config.rooms:
            self.room_combo.addItem(room.name, room.id)
        for index, room in enumerate(self.config.rooms):
            self.room_combo.setItemData(index, room.name, Qt.ToolTipRole)
        if self.current_room_id:
            idx = self.room_combo.findData(self.current_room_id)
            if idx >= 0:
                self.room_combo.setCurrentIndex(idx)
        self.room_combo.blockSignals(False)
        self._on_room_changed()

    def _current_room(self) -> Optional[RoomEntry]:
        rid = self.room_combo.currentData()
        for r in self.config.rooms:
            if r.id == rid:
                return r
        return self.config.rooms[0] if self.config.rooms else None

    def _on_room_changed(self) -> None:
        room = self._current_room()
        if not room:
            return
        self.current_room_id = room.id
        self.room_combo.setToolTip(room.name)
        wanted_ids = {c.id for c in room.computers}
        for cid, win in list(self.remote_windows.items()):
            if cid not in wanted_ids:
                win.close()
                self.remote_windows.pop(cid, None)
        self._sync_connections(room)
        self._rebuild_ui_for_room(room)

    def _sync_connections(self, room: RoomEntry) -> None:
        wanted = {c.id: c for c in room.computers}
        # Remove obsolete connections
        for cid in list(self.connections.keys()):
            if cid not in wanted:
                self.connections[cid].stop()
                del self.connections[cid]
        # Add/update connections
        for cid, comp in wanted.items():
            if cid in self.connections:
                self.connections[cid].update_target(comp, self.config)
            else:
                conn = StudentConnection(comp, self.config)
                conn.connected_changed.connect(self._on_conn_changed)
                conn.status_updated.connect(self._on_status_updated)
                conn.thumbnail_updated.connect(self._on_thumb_updated)
                conn.screenshot_received.connect(self._on_screenshot_received)
                conn.auth_failed.connect(self._on_auth_failed)
                self.connections[cid] = conn
                conn.start()

    def _rebuild_ui_for_room(self, room: RoomEntry) -> None:
        self.comp_list.clear()
        for card in self.cards.values():
            card.setParent(None)
            card.deleteLater()
        self.cards.clear()

        for comp in room.computers:
            item = QListWidgetItem(f"⚪ {comp.name} ({comp.host})")
            item.setData(Qt.UserRole, comp.id)
            self.comp_list.addItem(item)

            card = ComputerCard(comp)
            card.set_card_width(self.size_slider.value())
            card.clicked.connect(self._on_card_clicked)
            card.double_clicked.connect(lambda cid: self._open_remote_by_id(cid, False))
            card.context_requested.connect(self._on_card_context)
            conn = self.connections.get(comp.id)
            if conn and conn.online:
                card.set_online(True)
                if conn.last_status:
                    card.update_status(conn.last_status)
            self.cards[comp.id] = card

        self._relayout_grid()
        self._update_status_summary()

    def _relayout_grid(self) -> None:
        while self.grid_layout.count():
            self.grid_layout.takeAt(0)
        avail_w = max(400, self.grid_scroll.viewport().width() - 24)
        card_w = self.size_slider.value() + 28
        cols = max(1, avail_w // card_w)
        query = self.search_edit.text().strip().lower()

        idx = 0
        room = self._current_room()
        if not room:
            return
        for comp in room.computers:
            card = self.cards.get(comp.id)
            if not card:
                continue
            visible = not query or query in comp.name.lower() or query in comp.host.lower()
            card.setVisible(visible)
            if visible:
                self.grid_layout.addWidget(card, idx // cols, idx % cols)
                idx += 1

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._relayout_grid()

    def _resize_cards(self, w: int) -> None:
        for card in self.cards.values():
            card.set_card_width(w)
        self._relayout_grid()

    def _filter_computers(self) -> None:
        self._relayout_grid()

    # --- Connection Signals ---

    def _on_conn_changed(self, cid: str, online: bool, info: str) -> None:
        card = self.cards.get(cid)
        if card:
            card.set_online(online, info)
        for i in range(self.comp_list.count()):
            item = self.comp_list.item(i)
            if item.data(Qt.UserRole) == cid:
                comp_name = card.name_lbl.text() if card else cid
                dot = "🟢" if online else "🔴"
                item.setText(f"{dot} {comp_name}")
                break
        self._update_status_summary()

    def _on_status_updated(self, cid: str, status: dict) -> None:
        card = self.cards.get(cid)
        if card:
            card.update_status(status)

    def _on_thumb_updated(self, cid: str, jpeg_bytes: bytes, header: dict) -> None:
        card = self.cards.get(cid)
        if card:
            card.update_thumbnail(jpeg_bytes)

    def _on_auth_failed(self, cid: str, reason: str) -> None:
        self.status_lbl.setText(f"⚠ Ошибка авторизации ({cid}): {reason}")

    def _on_screenshot_received(self, cid: str, png_bytes: bytes, header: dict) -> None:
        out_dir = self.config.screenshots_dir
        os.makedirs(out_dir, exist_ok=True)
        host = header.get("hostname", cid)
        ts = time.strftime("%Y%m%d_%H%M%S")
        path = os.path.join(out_dir, f"screenshot_{host}_{ts}.png")
        with open(path, "wb") as f:
            f.write(png_bytes)
        self.status_lbl.setText(f"📷 Снимок сохранён: {path}")

    def _update_status_summary(self) -> None:
        total = len(self.cards)
        online = sum(1 for c in self.connections.values() if c.online)
        sel = sum(1 for c in self.cards.values() if c.selected)
        self.status_lbl.setText(
            f"Компьютеров: {total}  |  Онлайн: {online}  |  Выбрано: {sel}"
        )

    # --- Polling ---

    def _update_poll_interval(self) -> None:
        ms = self.fps_combo.currentData() or 1000
        self._thumb_timer.setInterval(ms)

    def _poll_all(self) -> None:
        max_w = max(360, self.size_slider.value() + 100)
        for cid, conn in self.connections.items():
            if not conn.online:
                continue
            # A full stream is already running for this PC; don't capture twice.
            remote = self.remote_windows.get(cid)
            if remote is not None and remote.isVisible():
                continue
            conn.request_status()
            conn.request_thumbnail(max_width=max_w, quality=62)

    # --- Selection ---

    def _on_card_clicked(self, cid: str, mods) -> None:
        if mods & Qt.ControlModifier:
            card = self.cards.get(cid)
            if card:
                card.set_selected(not card.selected)
        else:
            for k, c in self.cards.items():
                c.set_selected(k == cid)
        self._update_status_summary()

    def _select_all(self) -> None:
        for c in self.cards.values():
            c.set_selected(True)
        self._update_status_summary()

    def _select_none(self) -> None:
        for c in self.cards.values():
            c.set_selected(False)
        self._update_status_summary()

    def _select_online(self) -> None:
        for cid, c in self.cards.items():
            conn = self.connections.get(cid)
            c.set_selected(bool(conn and conn.online))
        self._update_status_summary()

    def _target_connections(self, use_all_online_if_none: bool = True) -> List[StudentConnection]:
        selected = [
            self.connections[cid]
            for cid, card in self.cards.items()
            if card.selected and cid in self.connections and self.connections[cid].online
        ]
        if selected:
            return selected
        if use_all_online_if_none:
            return [c for c in self.connections.values() if c.online]
        return []

    # --- Veyon Actions ---

    def _open_remote(self, view_only: bool) -> None:
        targets = self._target_connections(use_all_online_if_none=False)
        if not targets:
            online = [c for c in self.connections.values() if c.online]
            if len(online) == 1:
                targets = online
            else:
                QMessageBox.information(
                    self, "Выбор компьютера", "Выберите компьютер ученика (онлайн) для подключения."
                )
                return
        self._open_remote_by_id(targets[0].computer.id, view_only=view_only)

    def _open_remote_by_id(self, cid: str, view_only: bool) -> None:
        conn = self.connections.get(cid)
        if not conn or not conn.online:
            QMessageBox.warning(self, "Нет связи", "Выбранный компьютер сейчас оффлайн.")
            return
        if cid in self.remote_windows and self.remote_windows[cid].isVisible():
            win = self.remote_windows[cid]
            win.raise_()
            win.activateWindow()
            return
        win = RemoteViewWindow(conn, self.config, view_only=view_only)
        win.closed_signal.connect(lambda k: self.remote_windows.pop(k, None))
        self.remote_windows[cid] = win
        win.show()

    def _toggle_teacher_cursor(self, active: bool) -> None:
        targets = self._target_connections(use_all_online_if_none=True)
        for conn in targets:
            sx = conn.screen_rect.get("x", 0) + conn.screen_rect.get("w", 1280) // 2
            sy = conn.screen_rect.get("y", 0) + conn.screen_rect.get("h", 720) // 2
            conn.send_cursor_state(active=active, visible=active, x=sx, y=sy)
        self.status_lbl.setText(
            f"🎯 Учительский курсор {'включён' if active else 'скрыт'} ({len(targets)} ПК)"
        )

    def _toggle_lock_screens(self, locked: bool) -> None:
        targets = self._target_connections(use_all_online_if_none=True)
        if not targets:
            self.btn_lock.setChecked(False)
            return
        msg = ""
        if locked:
            text, ok = QInputDialog.getText(
                self,
                "Блокировка экрана",
                "Сообщение на экране блокировки (необязательно):",
                text="Внимание на преподавателя!",
            )
            if not ok:
                self.btn_lock.setChecked(False)
                return
            msg = text
        for conn in targets:
            conn.set_lock(locked, msg)
        self.status_lbl.setText(
            f"🔒 Экран {'заблокирован' if locked else 'разблокирован'} ({len(targets)} ПК)"
        )

    def _toggle_demo(self, start: bool, fullscreen: bool) -> None:
        if start:
            if self._demo_active:
                self._stop_demo_broadcast()
            targets = self._target_connections(use_all_online_if_none=True)
            if not targets:
                self.btn_demo_full.setChecked(False)
                self.btn_demo_win.setChecked(False)
                return
            self.btn_demo_full.setChecked(fullscreen)
            self.btn_demo_win.setChecked(not fullscreen)
            self._start_demo_broadcast(targets, fullscreen)
        else:
            self._stop_demo_broadcast()

    def _start_demo_broadcast(self, targets: List[StudentConnection], fullscreen: bool) -> None:
        self._demo_active = True
        self._demo_fullscreen = fullscreen
        self._demo_targets = targets
        for c in targets:
            c.start_demo(fullscreen=fullscreen)
        with self._demo_busy_lock:
            self._demo_busy.clear()
        if self._demo_pool is None:
            self._demo_pool = ThreadPoolExecutor(
                max_workers=16, thread_name_prefix="DemoSend"
            )
        self._demo_stop.clear()
        self._demo_thread = threading.Thread(target=self._demo_loop, daemon=True)
        self._demo_thread.start()
        self.status_lbl.setText(
            f"📺 Идёт демонстрация экрана ({'полный экран' if fullscreen else 'в окне'}) для {len(targets)} ПК"
        )

    def _stop_demo_broadcast(self) -> None:
        self._demo_active = False
        self._demo_stop.set()
        for c in self._demo_targets:
            c.stop_demo()
        self._demo_targets = []
        with self._demo_busy_lock:
            self._demo_busy.clear()
        if self._demo_pool is not None:
            self._demo_pool.shutdown(wait=False, cancel_futures=True)
            self._demo_pool = None
        self.btn_demo_full.setChecked(False)
        self.btn_demo_win.setChecked(False)
        self.status_lbl.setText("Демонстрация экрана остановлена")

    def _demo_loop(self) -> None:
        from core.input_engine import ensure_default_desktop

        ensure_default_desktop()
        fps = max(2, min(30, self.config.demo_fps))
        while not self._demo_stop.is_set() and self._demo_active:
            t0 = time.monotonic()
            try:
                jpeg, *_ = self._demo_capturer.capture_jpeg(
                    quality=self.config.jpeg_quality, max_width=1280
                )
                pool = self._demo_pool
                if pool is None:
                    break
                for c in list(self._demo_targets):
                    if not c.online:
                        continue
                    cid = c.computer.id
                    with self._demo_busy_lock:
                        if cid in self._demo_busy:
                            continue  # slow PC: drop this frame instead of blocking the class
                        self._demo_busy.add(cid)
                    pool.submit(self._send_demo_frame_safe, c, jpeg)
            except Exception:
                pass
            dt = time.monotonic() - t0
            time.sleep(max(0.01, (1.0 / fps) - dt))

    def _send_demo_frame_safe(self, conn: StudentConnection, jpeg: bytes) -> None:
        try:
            conn.send_demo_frame(jpeg)
        finally:
            with self._demo_busy_lock:
                self._demo_busy.discard(conn.computer.id)

    def _send_message_dialog(self) -> None:
        targets = self._target_connections(use_all_online_if_none=True)
        if not targets:
            QMessageBox.information(self, "Сообщение", "Нет подключённых компьютеров.")
            return
        text, ok = QInputDialog.getMultiLineText(
            self,
            "Отправить сообщение ученикам",
            f"Получателей: {len(targets)}\nВведите текст сообщения:",
        )
        if ok and text.strip():
            for c in targets:
                c.send_message("Сообщение от учителя", text.strip())
            self.status_lbl.setText(f"💬 Сообщение отправлено ({len(targets)} ПК)")

    def _run_program_dialog(self) -> None:
        targets = self._target_connections(use_all_online_if_none=True)
        if not targets:
            QMessageBox.information(self, "Запуск программы", "Нет подключённых компьютеров.")
            return
        dlg = RunProgramDialog(len(targets), self)
        if dlg.exec_() == dlg.Accepted:
            cmd = dlg.cmd_edit.text().strip()
            is_url = dlg.is_url_chk.isChecked()
            if cmd:
                for c in targets:
                    c.run_command(cmd, is_url=is_url)
                self.status_lbl.setText(f"🚀 Команда «{cmd}» отправлена ({len(targets)} ПК)")

    def _file_transfer_dialog(self) -> None:
        targets = self._target_connections(use_all_online_if_none=True)
        if not targets:
            QMessageBox.information(self, "Файлы", "Нет подключённых компьютеров.")
            return
        dlg = FileTransferDialog(targets, self.config.student_files_dir, self)
        dlg.exec_()

    def _capture_screenshots(self) -> None:
        targets = self._target_connections(use_all_online_if_none=True)
        for c in targets:
            c.request_screenshot()

    def _wake_on_lan(self) -> None:
        room = self._current_room()
        if not room:
            return
        sent = 0
        for comp in room.computers:
            card = self.cards.get(comp.id)
            if (card and card.selected) or not any(c.selected for c in self.cards.values()):
                if comp.mac and send_wake_on_lan(comp.mac):
                    sent += 1
        QMessageBox.information(
            self,
            "Wake-on-LAN",
            f"Отправлено WOL-пакетов: {sent}\n(Для работы у компьютера должен быть указан MAC-адрес).",
        )

    def _power_action(self, action: str) -> None:
        targets = self._target_connections(use_all_online_if_none=False)
        if not targets:
            QMessageBox.information(
                self, "Питание", "Для команд питания выберите конкретные компьютеры вручную."
            )
            return
        names = {
            "shutdown": "выключить",
            "reboot": "перезагрузить",
            "logout": "завершить сеанс на",
            "lock_session": "заблокировать Windows на",
        }
        ans = QMessageBox.question(
            self,
            "Подтверждение",
            f"Вы уверены, что хотите {names.get(action, action)} выбранные ПК ({len(targets)} шт.)?",
        )
        if ans == QMessageBox.Yes:
            for c in targets:
                c.power_action(action)

    # --- Context Menu ---

    def _on_card_context(self, cid: str, global_pos) -> None:
        conn = self.connections.get(cid)
        menu = QMenu(self)
        menu.setStyleSheet(
            "QMenu { background: #1E293B; color: #F8FAFC; border: 1px solid #334155; }"
            "QMenu::item:selected { background: #2563EB; }"
        )
        menu.addAction("🖱 Управление (Учительский курсор)", lambda: self._open_remote_by_id(cid, False))
        menu.addAction("👁 Просмотр экрана", lambda: self._open_remote_by_id(cid, True))
        menu.addSeparator()
        if conn and conn.online:
            locked = bool(conn.last_status.get("locked", False))
            menu.addAction(
                "🔓 Разблокировать" if locked else "🔒 Заблокировать экран",
                lambda: conn.set_lock(not locked, "Внимание на преподавателя!"),
            )
            menu.addAction("📷 Снимок экрана", conn.request_screenshot)
            menu.addAction("💬 Отправить сообщение", lambda: self._send_single_msg(conn))
        menu.addSeparator()
        menu.addAction("✏ Редактировать ПК", lambda: self._edit_computer_by_id(cid))
        menu.addAction("🗑 Удалить ПК", lambda: self._delete_computer_by_id(cid))
        menu.exec_(global_pos)

    def _send_single_msg(self, conn: StudentConnection) -> None:
        text, ok = QInputDialog.getText(self, f"Сообщение для {conn.computer.name}", "Текст:")
        if ok and text.strip():
            conn.send_message("Сообщение от учителя", text.strip())

    # --- Room & Computer CRUD ---

    def _add_room(self) -> None:
        name, ok = QInputDialog.getText(self, "Новый класс", "Название класса / кабинета:")
        if ok and name.strip():
            room = RoomEntry(id=str(uuid.uuid4()), name=name.strip(), computers=[])
            self.config.rooms.append(room)
            self.current_room_id = room.id
            self.config_manager.save()
            self._load_rooms()

    def _add_computer(self) -> None:
        room = self._current_room()
        if not room:
            return
        dlg = ComputerEditDialog(parent=self)
        if dlg.exec_() == dlg.Accepted:
            host = dlg.host_edit.text().strip()
            if not host:
                return
            comp = ComputerEntry(
                id=str(uuid.uuid4()),
                name=dlg.name_edit.text().strip() or host,
                host=host,
                port=dlg.port_spin.value(),
                mac=dlg.mac_edit.text().strip(),
                notes=dlg.notes_edit.text().strip(),
            )
            room.computers.append(comp)
            self.config_manager.save()
            self._on_room_changed()

    def _edit_selected_computer(self) -> None:
        item = self.comp_list.currentItem()
        if item:
            self._edit_computer_by_id(item.data(Qt.UserRole))

    def _edit_computer_by_id(self, cid: str) -> None:
        room = self._current_room()
        if not room:
            return
        comp = next((c for c in room.computers if c.id == cid), None)
        if not comp:
            return
        dlg = ComputerEditDialog(comp, parent=self)
        if dlg.exec_() == dlg.Accepted:
            comp.name = dlg.name_edit.text().strip() or comp.host
            comp.host = dlg.host_edit.text().strip() or comp.host
            comp.port = dlg.port_spin.value()
            comp.mac = dlg.mac_edit.text().strip()
            comp.notes = dlg.notes_edit.text().strip()
            self.config_manager.save()
            self._on_room_changed()

    def _delete_selected_computer(self) -> None:
        item = self.comp_list.currentItem()
        if item:
            self._delete_computer_by_id(item.data(Qt.UserRole))

    def _delete_computer_by_id(self, cid: str) -> None:
        room = self._current_room()
        if not room:
            return
        room.computers = [c for c in room.computers if c.id != cid]
        self.config_manager.save()
        self._on_room_changed()

    def _scan_lan(self) -> None:
        room = self._current_room()
        if not room:
            return
        dlg = DiscoveryDialog(
            self.config.discovery_port, self.config.listen_port, self
        )
        if dlg.exec_() == dlg.Accepted:
            existing_hosts = {(c.host, c.port) for c in room.computers}
            added = 0
            for info in dlg.selected_devices():
                host = info["host"]
                port = int(info.get("tcp_port", self.config.listen_port))
                if (host, port) in existing_hosts:
                    continue
                room.computers.append(
                    ComputerEntry(
                        id=str(uuid.uuid4()),
                        name=info.get("hostname") or host,
                        host=host,
                        port=port,
                        mac=info.get("mac", ""),
                        notes=info.get("os", ""),
                    )
                )
                added += 1
            if added:
                self.config_manager.save()
                self._on_room_changed()

    def _open_key_dialog(self) -> None:
        dlg = ConnectionKeyDialog(self.config_manager, self)
        dlg.exec_()
        self.reload_from_config()

    def _open_diagnostics(self) -> None:
        default_ip = ""
        item = self.comp_list.currentItem()
        room = self._current_room()
        if item and room:
            cid = item.data(Qt.UserRole)
            comp = next((c for c in room.computers if c.id == cid), None)
            if comp:
                default_ip = comp.host
        dlg = NetworkDiagnosticsDialog(
            self.config.listen_port,
            self.config.discovery_port,
            self.config.reverse_port,
            default_ip=default_ip,
            parent=self,
        )
        dlg.exec_()

    def _open_firewall(self) -> None:
        ok, msg = open_windows_firewall_ports(
            tcp_ports=(self.config.listen_port, self.config.reverse_port),
            udp_ports=(self.config.discovery_port,),
            app_name="VeyonTeacher",
        )
        QMessageBox.information(self, "Брандмауэр Windows", msg)

    def _on_reverse_student_connected(self, sock, peer_ip: str, meta: dict) -> None:
        """Handles an incoming Student -> Teacher reverse connection."""
        room = self._current_room()
        if not room:
            try:
                sock.close()
            except Exception:
                pass
            return

        hostname = meta.get("hostname") or peer_ip
        student_port = int(meta.get("tcp_port", self.config.listen_port))

        # Match existing offline computer by IP or hostname, else add new entry
        target_comp = None
        for c in room.computers:
            existing_conn = self.connections.get(c.id)
            if c.host == peer_ip or (
                c.name == hostname and existing_conn is not None and not existing_conn.online
            ):
                target_comp = c
                break

        if target_comp is None:
            target_comp = ComputerEntry(
                id=str(uuid.uuid4()),
                name=hostname,
                host=peer_ip,
                port=student_port,
                mac=meta.get("mac", ""),
                notes=f"Обратное подключение ({meta.get('os', '')})",
            )
            room.computers.append(target_comp)
            self.config_manager.save()
            self._sync_connections(room)
            self._rebuild_ui_for_room(room)

        conn = self.connections.get(target_comp.id)
        if conn:
            conn.adopt_reverse_socket(sock, meta)
            self.status_lbl.setText(f"🔗 Ученик подключился сам: {hostname} ({peer_ip})")

    def closeEvent(self, event):
        self._stop_demo_broadcast()
        self._thumb_timer.stop()
        if hasattr(self, "reverse_server"):
            self.reverse_server.stop()
        for w in list(self.remote_windows.values()):
            w.close()
        for c in list(self.connections.values()):
            c.stop()
        super().closeEvent(event)
