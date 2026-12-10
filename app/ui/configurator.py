"""
Veyon DualCursor Configurator dialog.
"""

from PyQt5.QtGui import QColor
from PyQt5.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from core.config import ConfigManager


class ConfiguratorDialog(QDialog):
    """Veyon Configurator-style settings window."""

    def __init__(self, config_manager: ConfigManager, parent=None):
        super().__init__(parent)
        self.config_manager = config_manager
        self.cfg = config_manager.config
        self._selected_color = self.cfg.cursor_color

        self.setWindowTitle("Конфигуратор Veyon DualCursor")
        self.resize(580, 470)
        self.setStyleSheet(
            """
            QDialog, QWidget {
                background-color: #0F172A;
                color: #F1F5F9;
                font-family: 'Segoe UI';
            }
            QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox {
                background-color: #1E293B;
                color: #F8FAFC;
                border: 1px solid #334155;
                border-radius: 5px;
                padding: 5px 8px;
            }
            QPushButton {
                background-color: #1E293B;
                color: #F8FAFC;
                border: 1px solid #475569;
                border-radius: 6px;
                padding: 6px 12px;
            }
            QPushButton:hover { background-color: #334155; }
            QTabWidget::pane { border: 1px solid #334155; border-radius: 6px; }
            QTabBar::tab {
                background: #1E293B;
                color: #94A3B8;
                padding: 8px 14px;
                border-top-left-radius: 6px;
                border-top-right-radius: 6px;
            }
            QTabBar::tab:selected {
                background: #2563EB;
                color: #FFFFFF;
            }
            """
        )

        layout = QVBoxLayout(self)
        tabs = QTabWidget()
        layout.addWidget(tabs, 1)

        # --- Tab 1: Role & Network ---
        net_tab = QWidget()
        nform = QFormLayout(net_tab)
        nform.setSpacing(10)

        self.role_combo = QComboBox()
        self.role_combo.addItem("Учитель + Ученик (полный режим / локальный тест)", "both")
        self.role_combo.addItem("Только Учитель (Veyon Master)", "master")
        self.role_combo.addItem("Только Ученик (Фоновый агент)", "student")
        idx = max(0, self.role_combo.findData(self.cfg.role))
        self.role_combo.setCurrentIndex(idx)
        nform.addRow("Режим запуска:", self.role_combo)

        self.tcp_port_spin = QSpinBox()
        self.tcp_port_spin.setRange(1024, 65535)
        self.tcp_port_spin.setValue(self.cfg.listen_port)
        nform.addRow("TCP порт агента:", self.tcp_port_spin)

        self.udp_port_spin = QSpinBox()
        self.udp_port_spin.setRange(1024, 65535)
        self.udp_port_spin.setValue(self.cfg.discovery_port)
        nform.addRow("UDP порт поиска LAN:", self.udp_port_spin)

        self.rev_port_spin = QSpinBox()
        self.rev_port_spin.setRange(1024, 65535)
        self.rev_port_spin.setValue(self.cfg.reverse_port)
        nform.addRow("Порт обратного подключения:", self.rev_port_spin)

        key_row = QHBoxLayout()
        self.auth_key_edit = QLineEdit(self.cfg.auth_key)
        self.auth_key_edit.setCursorPosition(0)
        btn_gen = QPushButton("Сгенерировать")
        btn_gen.clicked.connect(
            lambda: self.auth_key_edit.setText(ConfigManager.generate_auth_key())
        )
        key_row.addWidget(self.auth_key_edit, 1)
        key_row.addWidget(btn_gen)
        nform.addRow("Общий ключ доступа:", key_row)

        self.quality_spin = QSpinBox()
        self.quality_spin.setRange(25, 95)
        self.quality_spin.setValue(self.cfg.jpeg_quality)
        nform.addRow("Качество видео (JPEG):", self.quality_spin)

        self.remote_fps_spin = QSpinBox()
        self.remote_fps_spin.setRange(5, 40)
        self.remote_fps_spin.setValue(self.cfg.remote_fps)
        nform.addRow("FPS управления:", self.remote_fps_spin)

        self.remote_width_spin = QSpinBox()
        self.remote_width_spin.setRange(640, 3840)
        self.remote_width_spin.setSingleStep(160)
        self.remote_width_spin.setValue(self.cfg.remote_max_width)
        nform.addRow("Ширина потока (px):", self.remote_width_spin)

        self.demo_fps_spin = QSpinBox()
        self.demo_fps_spin.setRange(2, 30)
        self.demo_fps_spin.setValue(self.cfg.demo_fps)
        nform.addRow("FPS демонстрации:", self.demo_fps_spin)

        tabs.addTab(net_tab, "Сеть и Роль")

        # --- Tab 2: Teacher Second Cursor ---
        cur_tab = QWidget()
        cform = QFormLayout(cur_tab)
        cform.setSpacing(10)

        color_row = QHBoxLayout()
        self.color_preview = QLabel("   ")
        self.color_preview.setFixedSize(36, 24)
        self._update_color_preview()
        btn_color = QPushButton("Выбрать цвет...")
        btn_color.clicked.connect(self._pick_color)
        color_row.addWidget(self.color_preview)
        color_row.addWidget(btn_color)
        color_row.addStretch(1)
        cform.addRow("Цвет второго курсора:", color_row)

        self.label_edit = QLineEdit(self.cfg.cursor_label)
        cform.addRow("Подпись на бейдже:", self.label_edit)

        self.size_spin = QDoubleSpinBox()
        self.size_spin.setRange(0.7, 2.5)
        self.size_spin.setSingleStep(0.1)
        self.size_spin.setValue(self.cfg.cursor_size)
        cform.addRow("Масштаб курсора:", self.size_spin)

        self.auto_show_chk = QCheckBox("Показывать учительский курсор при подключении учителя")
        self.auto_show_chk.setChecked(self.cfg.auto_show_cursor_on_connect)
        cform.addRow("", self.auto_show_chk)

        self.ripple_chk = QCheckBox("Показывать анимацию клика (круги вокруг курсора)")
        self.ripple_chk.setChecked(self.cfg.show_click_ripple)
        cform.addRow("", self.ripple_chk)

        self.restore_focus_chk = QCheckBox("Возвращать фокус окна ученику после клика")
        self.restore_focus_chk.setChecked(self.cfg.restore_student_focus)
        cform.addRow("", self.restore_focus_chk)

        tabs.addTab(cur_tab, "Учительский курсор")

        # --- Tab 3: Safety & Paths ---
        safe_tab = QWidget()
        sform = QFormLayout(safe_tab)
        sform.setSpacing(10)

        self.safe_power_chk = QCheckBox(
            "Защита от выключения/перезагрузки localhost (127.0.0.1)"
        )
        self.safe_power_chk.setChecked(self.cfg.safe_power_localhost)
        sform.addRow("", self.safe_power_chk)

        self.emergency_chk = QCheckBox("Разрешить аварийную разблокировку экрана по PIN")
        self.emergency_chk.setChecked(self.cfg.allow_emergency_unlock)
        sform.addRow("", self.emergency_chk)

        self.unlock_disconnect_chk = QCheckBox(
            "Снимать блокировку экрана при потере связи с учителем"
        )
        self.unlock_disconnect_chk.setChecked(self.cfg.unlock_on_disconnect)
        sform.addRow("", self.unlock_disconnect_chk)

        self.pin_edit = QLineEdit(self.cfg.emergency_unlock_pin)
        sform.addRow("PIN разблокировки:", self.pin_edit)

        shot_row = QHBoxLayout()
        self.shots_edit = QLineEdit(self.cfg.screenshots_dir)
        btn_shots = QPushButton("Обзор...")
        btn_shots.clicked.connect(lambda: self._pick_dir(self.shots_edit))
        shot_row.addWidget(self.shots_edit, 1)
        shot_row.addWidget(btn_shots)
        sform.addRow("Папка скриншотов:", shot_row)

        dl_row = QHBoxLayout()
        self.dl_edit = QLineEdit(self.cfg.student_files_dir)
        btn_dl = QPushButton("Обзор...")
        btn_dl.clicked.connect(lambda: self._pick_dir(self.dl_edit))
        dl_row.addWidget(self.dl_edit, 1)
        dl_row.addWidget(btn_dl)
        sform.addRow("Папка файлов:", dl_row)

        tabs.addTab(safe_tab, "Безопасность и папки")

        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Save).setText("Сохранить")
        buttons.button(QDialogButtonBox.Cancel).setText("Отмена")
        buttons.accepted.connect(self._save_and_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _update_color_preview(self) -> None:
        self.color_preview.setStyleSheet(
            f"background-color: {self._selected_color}; border: 1px solid #FFFFFF; border-radius: 4px;"
        )

    def _pick_color(self) -> None:
        color = QColorDialog.getColor(QColor(self._selected_color), self, "Цвет курсора учителя")
        if color.isValid():
            self._selected_color = color.name()
            self._update_color_preview()

    def _pick_dir(self, target_edit: QLineEdit) -> None:
        d = QFileDialog.getExistingDirectory(self, "Выберите папку", target_edit.text())
        if d:
            target_edit.setText(d)

    def _save_and_accept(self) -> None:
        self.cfg.role = self.role_combo.currentData()
        self.cfg.listen_port = self.tcp_port_spin.value()
        self.cfg.discovery_port = self.udp_port_spin.value()
        self.cfg.reverse_port = self.rev_port_spin.value()
        self.cfg.auth_key = self.auth_key_edit.text().strip() or self.cfg.auth_key
        self.cfg.jpeg_quality = self.quality_spin.value()
        self.cfg.remote_fps = self.remote_fps_spin.value()
        self.cfg.remote_max_width = self.remote_width_spin.value()
        self.cfg.demo_fps = self.demo_fps_spin.value()

        self.cfg.cursor_color = self._selected_color
        self.cfg.cursor_label = self.label_edit.text().strip()
        self.cfg.cursor_size = self.size_spin.value()
        self.cfg.auto_show_cursor_on_connect = self.auto_show_chk.isChecked()
        self.cfg.show_click_ripple = self.ripple_chk.isChecked()
        self.cfg.restore_student_focus = self.restore_focus_chk.isChecked()

        self.cfg.safe_power_localhost = self.safe_power_chk.isChecked()
        self.cfg.allow_emergency_unlock = self.emergency_chk.isChecked()
        self.cfg.unlock_on_disconnect = self.unlock_disconnect_chk.isChecked()
        self.cfg.emergency_unlock_pin = self.pin_edit.text().strip() or "0000"
        self.cfg.screenshots_dir = self.shots_edit.text().strip() or self.cfg.screenshots_dir
        self.cfg.student_files_dir = self.dl_edit.text().strip() or self.cfg.student_files_dir

        self.config_manager.save()
        self.accept()
