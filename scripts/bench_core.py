"""Microbenchmark for the required Rust core."""

import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))

from core import backend_name  # noqa: E402
from core.key_manager import (  # noqa: E402
    ConnectionKeyData,
    decode_connection_key,
    encode_connection_key,
)
from core.protocol import MsgType, compute_hmac, decode_packet, encode_packet  # noqa: E402


def bench(fn, iterations: int) -> float:
    start = time.perf_counter()
    for _ in range(iterations):
        fn()
    return time.perf_counter() - start


def main() -> int:
    packet = encode_packet(
        MsgType.FRAME_RESP,
        {"width": 1280, "height": 720, "is_stream": False},
        b"x" * 65536,
    )
    key = ConnectionKeyData(secret="bench-secret", teacher_host="192.168.1.10")
    token = encode_connection_key(key)

    results = {
        "encode_packet": bench(lambda: encode_packet(MsgType.STATUS_RESP, {"n": 1}), 20_000),
        "decode_packet_64k": bench(lambda: decode_packet(packet), 2_000),
        "hmac": bench(lambda: compute_hmac("secret", "nonce"), 20_000),
        "encode_key": bench(lambda: encode_connection_key(key), 10_000),
        "decode_key": bench(lambda: decode_connection_key(token), 10_000),
    }
    print(f"backend: {backend_name()}")
    for name, seconds in results.items():
        print(f"{name:<20} {seconds * 1000:>9.3f} ms")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
