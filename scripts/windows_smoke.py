"""Windows-only smoke test for native video and input.

Run on a Windows machine:
    python scripts/windows_smoke.py
    python scripts/windows_smoke.py --input
"""

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))

from core import native  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", action="store_true", help="Also test cursor/click injection")
    args = parser.parse_args()

    print("backend:", native.backend_name())
    print("transport:", native.HAS_NATIVE_TRANSPORT)
    print("video:", native.HAS_NATIVE_VIDEO)
    print("input:", native.HAS_NATIVE_INPUT)
    if not native.HAS_NATIVE_VIDEO:
        print("Native video is unavailable on this OS/build.")
        return 1

    capturer = native.SCREEN_CAPTURER()
    data, ox, oy, width, height, cx, cy = capturer.capture_jpeg(80, 1280, 0)
    out = ROOT / "artifacts" / "windows_capture.jpg"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(data)
    print(
        f"capture: {width}x{height} origin=({ox},{oy}) cursor=({cx},{cy}) "
        f"jpeg={len(data) / 1024:.1f} KiB -> {out}"
    )

    if args.input:
        if not native.HAS_NATIVE_INPUT:
            print("Native input is unavailable.")
            return 1
        start = native.CURSOR_POS()
        print("cursor before:", start)
        native.SET_CURSOR_POS(start[0] + 10, start[1] + 10)
        print("cursor moved:", native.CURSOR_POS())
        native.SET_CURSOR_POS(start[0], start[1])
        print("cursor restored:", native.CURSOR_POS())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
