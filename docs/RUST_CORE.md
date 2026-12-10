# Rust core

Ядро Veyon DualCursor постепенно переезжает на Rust. PyQt-интерфейс пока
остаётся без изменений, но сетевой протокол, HMAC, ключи, discovery и
инкрементальный декодер уже работают через нативный модуль `_veyon_core`.

## Структура

```text
rust/veyon-core/
  Cargo.toml
  pyproject.toml          # maturin
  src/lib.rs              # PyO3-модуль
  src/protocol.rs         # кадры, HMAC, PacketDecoder
  src/keys.rs             # VYN2 / .vkey
  src/discovery.rs        # UDP discovery payloads
  src/transport.rs        # PacketSocket / PacketListener (нативный TCP)
  src/video.rs            # Windows DXGI Desktop Duplication + JPEG (Windows-only)
  src/input.rs            # Windows SendInput / cursor / DPI (Windows-only)

app/core/native.py        # обязательный импорт нативного ядра
app/core/protocol.py      # публичный API, делегирует в Rust
app/core/key_manager.py   # публичный API, делегирует в Rust
app/core/discovery.py     # публичный API, делегирует в Rust
app/core/transport.py     # обязательный нативный TCP-транспорт
```

## Что уже на Rust

| API | Назначение |
|---|---|
| `encode_packet` / `decode_packet` / `decode_payload` | бинарный wire-формат |
| `PacketDecoder` | инкрементальный разбор потока |
| `compute_hmac` / `verify_hmac` | HMAC-SHA256, constant-time verify |
| `encode_connection_key` / `decode_connection_key` | `VYN2...` и JSON `.vkey` |
| `checksum_connection_key` | CRC-подобная проверка ключа |
| `build_discovery_reply` / `parse_discovery_reply` | UDP discovery |
| `PacketSocket` / `PacketListener` | нативный TCP-транспорт; подключён через `core.net` |
| `WindowsScreenCapturer` | DXGI Desktop Duplication + JPEG (Windows) |
| `NativeInputEngine`, `cursor_pos`, `set_cursor_pos`, `virtual_screen_rect` | SendInput/курсор/DPI (Windows) |

## Что пока на Python

- PyQt5 UI, окна, диалоги, конфигуратор.
- Оверлеи, блокировка, демонстрация.
- `ConfigManager` и dataclass-модель конфигурации.
- Windows-служба и установщик.

Это сознательно: сначала переносится то, что легко тестировать и что не зависит
от GUI/Windows API. TCP-транспорт уже переключён на Rust; следующая цель —
accept-loop и file transfer внутри агента.

## Видео и ввод (Windows)

- **Захват**: `WindowsScreenCapturer` использует DXGI Desktop Duplication
  (`windows-capture`, MIT), `fast_image_resize` для downscale и `jpeg-encoder`
  с SIMD. Формат провода остаётся JPEG, поэтому PyQt-клиент не меняется.
- **Без fallback**: если DXGI/JPEG недоступны, захват завершается ошибкой, а не
  переключается на Python.
- **Ввод**: `NativeInputEngine` использует `SendInput`, `SetCursorPos`,
  `GetForegroundWindow`/`SetForegroundWindow`; текст отправляется через
  `KEYEVENTF_UNICODE`.
- **`win32_msg` удалён**: поддерживается только atomic-режим через SendInput.
- **H.264/NVENC** пока не включён: для него нужно менять формат провода и
  декодер в PyQt. Следующий шаг после стабилизации DXGI+JPEG.

Проверка на Windows:

```bat
python scripts\windows_smoke.py --input
python scripts\windows_bench_video.py
```

`windows_smoke.py` сохраняет кадр в `artifacts/windows_capture.jpg` и проверяет
курсор. `windows_bench_video.py` печатает ms/FPS/размер JPEG.


## Сборка

```bash
# один раз
curl https://sh.rustup.rs -sSf | sh -s -- -y
source "$HOME/.cargo/env"
pip install -r requirements-dev.txt

# каждый раз после изменения Rust-кода
source .venv/bin/activate       # Windows: .venv\Scripts\activate
python scripts/build_native.py
# или: maturin develop --release --manifest-path rust/veyon-core/Cargo.toml
```

На Windows:

```bat
call .venv\Scripts\activate
scripts\build_native.bat
```

Кросс-проверка Windows-кода без сборки .exe:

```bash
rustup target add x86_64-pc-windows-gnu
cargo check --target x86_64-pc-windows-gnu --release
```

Для полной Windows-сборки нужен MSVC или mingw-w64 с `dlltool`.

Проверка backend:

```python
import sys
sys.path.insert(0, "app")
from core import backend_name
print(backend_name())   # "rust 0.1.0" или "python"
```

Fallback включается автоматически, если `_veyon_core` не собран. Для тестов
чистого Python:

```bash
```

## Тесты и бенчмарк

```bash
python -m pytest
python scripts/bench_core.py
```

Тесты `tests/test_native_equivalence.py` проверяют, что Rust и Python дают
одинаковые пакеты, HMAC и ключи. `tests/test_native_transport.py` проверяет
нативный TCP-обмен.

Типичный результат на текущей машине:

```text
operation                  python         rust    speedup
encode_packet            76.326 ms     63.567 ms       1.2x
decode_packet_64k        16.761 ms     11.238 ms       1.5x
hmac                     49.104 ms     10.579 ms       4.6x
encode_key               65.932 ms     13.446 ms       4.9x
decode_key               65.769 ms     21.770 ms       3.0x
```

Вывод: HMAC и ключи ускорились в 3–5 раз, кадры — в 1.2–1.5 раза.
Основной выигрыш по кадрам появится, когда `PacketSocket` заменит Python
`recv/send` и уберёт лишние копии.

## План миграции

### Этап 1 — сделано

- Rust-крейт и PyO3-биндинги.
- Протокол, HMAC, ключи, discovery, PacketDecoder.
- Обязательный адаптер `core.native`.
- Тесты эквивалентности.
- Нативный `PacketSocket`/`PacketListener` и переключение `client/agent` на него.

### Этап 2 — транспорт (сделано)

- `core.net` заменяет создание/accept/timeout/close сокетов.
- `master/client.py` и `student/agent.py` используют только `PacketSocket`/`PacketListener`.
- Протокол и кадры на нативном транспорте обрабатываются целиком в Rust.
- Проверен E2E: подключение учитель↔ученик, статус, push/pull файла 2 МБ.
- Осталось: перенести сам accept-loop и file transfer worker в Rust.

### Этап 3 — агент

- Перенести accept-loop, сессии и file transfer в Rust.
- Python оставить только для Qt-сигналов и оверлеев.
- Затем — служба Windows и per-session helper.

### Этап 4 — горячий путь (в процессе)

- [x] DXGI Desktop Duplication.
- [x] JPEG-кодирование в Rust с SIMD и downscale.
- [x] SendInput / курсор / DPI в Rust.
- [ ] H.264/NVENC + декодер в PyQt.
- [ ] Аудио и веб-камера.
- [x] Полный отказ от `mss`/Pillow и Python-сокетов.

## Ограничения

- PyO3 abi3-py310: один wheel работает на Python 3.10+.
- На Linux собирается и тестируется core, но Windows-ввод/захват/служба
  требуют отдельной проверки на Windows.
- PyInstaller должен включать `_veyon_core`; это уже добавлено в
  `scripts/build_teacher.spec` и `scripts/build_student.spec`.
