# Veyon DualCursor

Учебный аналог Veyon: учительский пульт и агент ученика на Python/PyQt5.

## Структура

```text
app/
  core/          # общий протокол, сеть, конфиг, ввод, экран
  master/        # учитель: клиент, окно мониторинга, удалённое управление
  student/       # ученик: агент, оверлеи, окно подключения
  ui/            # общий конфигуратор
  assets/        # иконки
  teacher_main.py
  student_main.py
tests/           # базовые тесты протокола/ключей/конфига
docs/            # анализ и роадмап
```

`src/` — исходная распаковка архива (Teacher/Student Edition). Рабочая версия —
`app/`: дублирование `core` устранено, Teacher и Student используют один `app/core`.

## Готовые сборки (Windows)

Собранные `.exe` для Windows x64 публикуются в
[GitHub Releases](https://github.com/PerQ4/veyon-dualcursor/releases):

- `VeyonTeacherQt6-*-windows-x64.zip` — учительский пульт;
- `VeyonStudentQt6-*-windows-x64.zip` — агент ученика;
- `SHA256SUMS.txt` — контрольные суммы.

Сборка не подписана сертификатом, поэтому SmartScreen может предупредить.
Rust-ядро, Qt 6, QML-тема и иконки уже включены в exe.

## Запуск (Windows)

```powershell
py -3.11 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt

# Rust-ядро обязательно
pip install -r requirements-dev.txt
scripts\build_native.bat

python app\teacher_main.py
python app\student_main.py
```

Rust-ядро обязательно: без `_veyon_core` приложение не запустится. Приложение Windows-only; видео и ввод идут через DXGI/SendInput. Подробности: `docs/RUST_CORE.md`.

Порты по умолчанию: TCP `11100`, UDP `11101`, reverse TCP `11102`.

## Что уже исправлено

- Клавиатура в удалённом управлении: `ctypes.Structure` больше не создаётся с
  keyword-аргументами; добавлена корректная отправка UTF-16 (включая emoji).
- Окно ученика без системного трея больше не «пропадает»: приложение завершается
  штатно, а кнопка «Свернуть в трей» отключается.
- Блокировка экрана снимается при потере связи с учителем (настраивается).
- Конфигуратор больше не сбрасывает ключ доступа на старый публичный
  `veyon-classroom-2026`.
- Смена портов перезапускает TCP/UDP-listener'ы без перезапуска приложения.
- Добавлены версия протокола, `PING/PONG`, TCP keepalive, `TCP_NODELAY` и
  таймаут мёртвого соединения.
- Логи пишутся в `%APPDATA%\VeyonDualCursor\logs\teacher.log` /
  `student.log` с ротацией; необработанные исключения тоже логируются.
- Добавлены PyInstaller-спеки: `scripts/build_teacher.spec`,
  `scripts/build_student.spec`.
- Файлы передаются чанками по 512 КБ: больше нет лимита 64 МБ, UI не
  замораживается, в диалоге виден прогресс.
- Поток управления сжимается до заданной ширины (`remote_max_width`), качество
  адаптируется к скорости сети, миниатюры не снимаются одновременно с потоком.
- Демонстрация экрана рассылается параллельно; медленный ученик не блокирует
  остальных (кадры для него пропускаются).
- Проверен внешний вид окон: тулбары больше не обрезают подписи, длинные
  заголовки и ключ ученика помещаются. Скриншоты: `artifacts/ui/`.
- Ядро протокола, HMAC, ключей и discovery вынесено в Rust-модуль
  `_veyon_core` (PyO3), без Python-фоллбеков. TCP-транспорт
  (`PacketSocket`/`PacketListener`) уже используется client/agent через
  `core.net`; при нативном транспорте кадры кодируются/декодируются в Rust.
- На Windows добавлен нативный захват через DXGI Desktop Duplication + JPEG
  (`fast_image_resize` + SIMD `jpeg-encoder`) и ввод через `SendInput`.
  Python `mss`/Pillow/`ctypes` больше не используются.
  См. `docs/RUST_CORE.md`.

## Две UI-версии

- `app/` — стабильная PyQt5-версия 2.1.0.
- `qt6/` — Qt 6 + QML-оболочка (PySide6) с отдельной **Windows XP/Luna-inspired pixel + современные плоские панели** темой по умолчанию; использует то же Rust-ядро и `qt6/client.py` как PySide6-порт мастер-клиента.

Запуск Qt6:

```powershell
pip install -r requirements-qt6.txt
python qt6\main.py          # учитель
python qt6\student_main.py  # ученик
```

Демо без сети:

```powershell
python qt6\main.py --mock
```

Скриншоты: `artifacts/qt6/teacher.png`, `artifacts/qt6/student.png`. Сборка: `pyinstaller --noconfirm scripts/build_qt6_teacher.spec` и `scripts/build_qt6_student.spec`. Подробности: `qt6/README.md`.

## Тесты

```bash
python -m pytest
```

Тесты не требуют Windows: проверяются протокол, ключи и конфиг.

## Дальше

См. `docs/ANALYSIS.md` и `docs/ROADMAP.md`: TLS, служба Windows, H.264/NVENC,
экзаменационный режим, Qt 6 + QML для следующей версии UI.
