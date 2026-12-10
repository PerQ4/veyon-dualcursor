"""Required Rust extension for Veyon DualCursor.

There is intentionally no Python fallback for the core: the application must
ship with `_veyon_core` built for the target platform.
"""

from typing import Any

try:
    import _veyon_core as _native  # type: ignore[no-redef]
except Exception as exc:  # pragma: no cover - depends on packaging
    raise RuntimeError(
        "Rust core `_veyon_core` is required. "
        "Build it with `maturin develop --release` in rust/veyon-core, "
        "or install the wheel that ships with the application."
    ) from exc

HAS_RUST = True
NATIVE_VERSION = getattr(_native, "__version__", "")
PACKET_SOCKET = getattr(_native, "PacketSocket")
PACKET_LISTENER = getattr(_native, "PacketListener")
HAS_NATIVE_TRANSPORT = PACKET_SOCKET is not None and PACKET_LISTENER is not None
INPUT_ENGINE = getattr(_native, "NativeInputEngine", None)
SCREEN_CAPTURER = getattr(_native, "WindowsScreenCapturer", None)
CURSOR_POS = getattr(_native, "cursor_pos", None)
SET_CURSOR_POS = getattr(_native, "set_cursor_pos", None)
VIRTUAL_SCREEN_RECT = getattr(_native, "virtual_screen_rect", None)
ENABLE_DPI_AWARENESS = getattr(_native, "enable_dpi_awareness", None)
HAS_NATIVE_INPUT = INPUT_ENGINE is not None and CURSOR_POS is not None
HAS_NATIVE_VIDEO = SCREEN_CAPTURER is not None


def get() -> Any:
    return _native


def backend_name() -> str:
    return f"rust {NATIVE_VERSION}"


def require_native() -> Any:
    return _native
