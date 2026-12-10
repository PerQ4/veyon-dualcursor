"""Measures native DXGI+JPEG capture throughput on Windows."""

import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))

from core import native  # noqa: E402


def main() -> int:
    if not native.HAS_NATIVE_VIDEO:
        print("Native video is unavailable on this OS/build.")
        return 1
    capturer = native.SCREEN_CAPTURER()
    cap = capturer.capture_jpeg(75, 1280, 0)
    print(f"first frame: {cap[3]}x{cap[4]}, {len(cap[0]) / 1024:.1f} KiB")

    times = []
    sizes = []
    for _ in range(100):
        t0 = time.perf_counter()
        data = capturer.capture_jpeg(75, 1280, 0)[0]
        times.append((time.perf_counter() - t0) * 1000)
        sizes.append(len(data))
    print(f"frames: {len(times)}")
    print(f"avg: {statistics.mean(times):.2f} ms  p95: {sorted(times)[94]:.2f} ms")
    print(f"fps: {1000 / statistics.mean(times):.1f}")
    print(f"avg jpeg: {statistics.mean(sizes) / 1024:.1f} KiB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
