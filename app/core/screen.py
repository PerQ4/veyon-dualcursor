"""
Screen capture, active window inspection, and system telemetry helpers.

Capture is native-only: DXGI Desktop Duplication + JPEG/PNG encoding live in
`_veyon_core`. There is no mss/Pillow fallback in this release.
"""

import ctypes
import threading
from typing import Optional, Tuple

from core import native


user32 = None
kernel32 = None
try:
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
except (AttributeError, OSError):
    pass


class MEMORYSTATUSEX(ctypes.Structure):
    _fields_ = [
        ("dwLength", ctypes.c_ulong),
        ("dwMemoryLoad", ctypes.c_ulong),
        ("ullTotalPhys", ctypes.c_ulonglong),
        ("ullAvailPhys", ctypes.c_ulonglong),
        ("ullTotalPageFile", ctypes.c_ulonglong),
        ("ullAvailPageFile", ctypes.c_ulonglong),
        ("ullTotalVirtual", ctypes.c_ulonglong),
        ("ullAvailVirtual", ctypes.c_ulonglong),
        ("sullAvailExtendedVirtual", ctypes.c_ulonglong),
    ]


def get_active_window_title() -> str:
    try:
        hwnd = user32.GetForegroundWindow()
        if not hwnd:
            return ""
        length = user32.GetWindowTextLengthW(hwnd)
        if length <= 0:
            return ""
        buf = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buf, length + 1)
        return buf.value
    except Exception:
        return ""


def get_memory_load_percent() -> int:
    try:
        stat = MEMORYSTATUSEX()
        stat.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
        if kernel32.GlobalMemoryStatusEx(ctypes.byref(stat)):
            return int(stat.dwMemoryLoad)
    except Exception:
        pass
    return 0


class ScreenCapturer:
    """Thread-local native capturer.

    DXGI/D3D objects are not safe to move between threads, so each worker
    thread gets its own `WindowsScreenCapturer` instance.
    """

    def __init__(self):
        self._tls = threading.local()

    def _get_capturer(self):
        capturer = getattr(self._tls, "capturer", None)
        if capturer is None:
            if not native.HAS_NATIVE_VIDEO:
                raise RuntimeError("Native screen capture is unavailable on this platform")
            capturer = native.SCREEN_CAPTURER()
            self._tls.capturer = capturer
        return capturer

    def capture_jpeg(
        self,
        quality: int = 70,
        max_width: Optional[int] = None,
        monitor_index: int = 0,
    ) -> Tuple[bytes, int, int, int, int, int, int]:
        """Returns (jpeg_bytes, origin_x, origin_y, orig_w, orig_h, cursor_x, cursor_y)."""
        return self._get_capturer().capture_jpeg(
            max(1, min(100, int(quality))),
            int(max_width or 0),
            int(monitor_index),
        )

    def capture_png(self, monitor_index: int = 0) -> Tuple[bytes, int, int]:
        return self._get_capturer().capture_png(int(monitor_index))
