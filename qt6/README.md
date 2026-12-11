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

python qt6\main.py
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
  main.py          # QGuiApplication + QQmlApplicationEngine
  backend.py       # QObject-мост: комнаты, подключения, thumbnails, remote
  client.py        # PySide6-порт master/client.py
  qml/
    Main.qml
    Sidebar.qml
    ComputerCard.qml
    RemoteWindow.qml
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

## Что дальше

- Конфигуратор на QML.
- Поиск LAN и добавление ПК.
- Демонстрация экрана, файлы, питание.
- Сборка PyInstaller с QML-ресурсами.
- Сравнение с PyQt-версией `app/`.
