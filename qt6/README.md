# Qt 6 + QML UI

Новая внешняя оболочка учителя. Работает поверх общего Rust-ядра и
`qt6/client.py` — PySide6-порта мастер-клиента.

## Запуск

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows
pip install -r requirements.txt
pip install -r requirements-qt6.txt
pip install -r requirements-dev.txt
scripts\build_native.bat

python qt6\main.py             # учитель
python qt6\student_main.py     # ученик
```

Демо-режим без сети и учеников:

```bash
python qt6\main.py --mock
```

Скриншот без дисплея:

```bash
QT_QPA_PLATFORM=offscreen python qt6/main.py --mock --screenshot artifacts/qt6/teacher.png
```

## Структура

```text
qt6/
  main.py            # учитель: QGuiApplication + QQmlApplicationEngine
  student_main.py    # ученик: QApplication + QML + QSystemTrayIcon
  backend.py         # QObject-мост учителя
  student_backend.py # QObject-мост ученика
  client.py          # PySide6-порт master/client.py
  student_agent.py   # PySide6-порт student/agent.py
  student_overlays.py
  qml/
    Main.qml
    Sidebar.qml
    ComputerCard.qml
    RemoteWindow.qml
    ConfigDialog.qml
    DiscoveryDialog.qml
    ComputerDialog.qml
    KeyDialog.qml
    FileTransferDialog.qml
    RunDialog.qml
    StudentMain.qml
    StudentSettingsDialog.qml
```

## Что уже работает

- Тёмная Material-тема, адаптивная сетка плиток.
- Список классов и компьютеров, поиск.
- Выбор ПК, «Все / Сброс / Онлайн».
- Миниатюры через `QQuickImageProvider` (`image://thumbnails/...`).
- Управление/просмотр через `RemoteWindow` с потоком `image://streams/...`.
- Блокировка, сообщения, снимки.
- Обратные подключения.
- `--mock` для проверки UI без сети.
- QML-ученик: ключ, IP, ручное подключение, настройки, трей.
- Скриншоты: `artifacts/qt6/teacher.png`, `artifacts/qt6/student.png`.

## Что дальше

- Конфигуратор на QML.
- Поиск LAN и добавление ПК.
- Демонстрация экрана, файлы, питание.
- Сборка PyInstaller с QML-ресурсами.
- Сравнение с PyQt-версией `app/`.

## Сборка

```bash
pip install pyinstaller
pyinstaller --noconfirm scripts/build_qt6_teacher.spec
pyinstaller --noconfirm scripts/build_qt6_student.spec
```

Результат:

```text
dist/VeyonTeacherQt6
dist/VeyonStudentQt6
```

Для Windows PyInstaller создаст `.exe`; QML-ресурсы и иконки включаются
через spec-файлы. Проверка packaged-сборки:

```bash
QT_QPA_PLATFORM=offscreen dist/VeyonTeacherQt6 --mock --screenshot /tmp/teacher.png
```
