"""Native Windows input engine (SendInput / cursor / DPI).

There is no ctypes or `win32_msg` fallback in this release. The required Rust
module provides `NativeInputEngine`, `cursor_pos`, `set_cursor_pos`,
`virtual_screen_rect` and `enable_dpi_awareness`.
"""

import sys
from typing import Tuple

from core import native


def ensure_default_desktop() -> bool:
    """Kept for API compatibility; native input does not need desktop attach."""
    return True


def enable_dpi_awareness() -> None:
    if native.ENABLE_DPI_AWARENESS is None:
        if sys.platform != "win32":
            return
        raise RuntimeError("Native DPI helpers are unavailable")
    native.ENABLE_DPI_AWARENESS()


def get_virtual_screen_rect() -> Tuple[int, int, int, int]:
    if native.VIRTUAL_SCREEN_RECT is None:
        raise RuntimeError("Native virtual screen helpers are unavailable")
    return tuple(int(value) for value in native.VIRTUAL_SCREEN_RECT())


def get_cursor_pos() -> Tuple[int, int]:
    if native.CURSOR_POS is None:
        raise RuntimeError("Native cursor helpers are unavailable")
    return tuple(int(value) for value in native.CURSOR_POS())


def set_cursor_pos(x: int, y: int) -> bool:
    if native.SET_CURSOR_POS is None:
        raise RuntimeError("Native cursor helpers are unavailable")
    native.SET_CURSOR_POS(int(x), int(y))
    return True


class DualCursorInputEngine:
    """Thin wrapper around the required native input engine."""

    def __init__(self):
        self._native = None
        self._dragging = False
        self._drag_saved_pos = None
        self._drag_button = "left"

    def _engine(self):
        if self._native is None:
            if native.INPUT_ENGINE is None:
                raise RuntimeError("Native input is unavailable on this platform")
            self._native = native.INPUT_ENGINE()
        return self._native

    def click(
        self,
        tx: int,
        ty: int,
        button: str = "left",
        action: str = "click",
        mode: str = "atomic",
        restore_focus: bool = False,
    ) -> None:
        if mode != "atomic":
            raise ValueError("Only atomic click mode is supported")
        self._engine().click(
            int(tx),
            int(ty),
            button,
            action,
            mode,
            bool(restore_focus),
        )

    def drag_move(self, tx: int, ty: int) -> None:
        self._engine().drag_move(int(tx), int(ty))

    def scroll(
        self,
        tx: int,
        ty: int,
        dx: int = 0,
        dy: int = 0,
        mode: str = "atomic",
    ) -> None:
        if mode != "atomic":
            raise ValueError("Only atomic scroll mode is supported")
        if dx:
            raise ValueError("Horizontal scroll is not supported")
        self._engine().scroll(int(tx), int(ty), 0, int(dy), mode)

    def send_key(
        self,
        vk: int = 0,
        action: str = "press",
        text: str = "",
    ) -> None:
        self._engine().send_key(int(vk), action, text)
