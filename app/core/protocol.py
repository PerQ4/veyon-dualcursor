"""
Binary-framed network protocol with HMAC-SHA256 challenge-response authentication.

Wire framing, HMAC, key handling, discovery and the incremental decoder live in
the required Rust extension `_veyon_core`. This module is the stable Python API
used by the rest of the application.
"""

import json
from enum import IntEnum
from typing import Any, Dict, Optional, Tuple

from core import native

_NATIVE = native.get()

MAX_PACKET_SIZE = _NATIVE.MAX_PACKET_SIZE
AUTH_MAX_PACKET_SIZE = _NATIVE.AUTH_MAX_PACKET_SIZE
PROTOCOL_VERSION = _NATIVE.PROTOCOL_VERSION
FILE_CHUNK_SIZE = _NATIVE.FILE_CHUNK_SIZE


class MsgType(IntEnum):
    # Auth & lifecycle
    AUTH_CHALLENGE = 1
    AUTH_RESPONSE = 2
    AUTH_OK = 3
    AUTH_FAIL = 4
    PING = 5
    PONG = 6

    # Status & monitoring
    STATUS_REQ = 10
    STATUS_RESP = 11
    FRAME_REQ = 12
    FRAME_RESP = 13
    STREAM_START = 14
    STREAM_STOP = 15

    # Teacher Second Cursor & Remote Control
    CURSOR_STATE = 20
    CURSOR_CLICK = 21
    CURSOR_SCROLL = 22
    KEY_EVENT = 23

    # Veyon classroom controls
    LOCK_SCREEN = 30
    DEMO_START = 31
    DEMO_FRAME = 32
    DEMO_STOP = 33
    MESSAGE = 34
    RUN_COMMAND = 35
    POWER_ACTION = 36

    # Screenshots & File transfer
    SCREENSHOT_REQ = 40
    SCREENSHOT_RESP = 41
    FILE_PUSH_ACK = 43
    FILE_LIST_REQ = 44
    FILE_LIST_RESP = 45
    FILE_PULL_REQ = 46

    # Chunked file transfer
    FILE_PUSH_BEGIN = 48
    FILE_PUSH_CHUNK = 49
    FILE_PUSH_END = 50
    FILE_PULL_BEGIN = 51
    FILE_PULL_CHUNK = 52
    FILE_PULL_END = 53
    FILE_CANCEL = 54

    ERROR = 99


BINARY_MSG_TYPES = {
    MsgType.FRAME_RESP,
    MsgType.DEMO_FRAME,
    MsgType.SCREENSHOT_RESP,
    MsgType.FILE_PUSH_CHUNK,
    MsgType.FILE_PULL_CHUNK,
}


def configure_socket(sock: Any) -> None:
    """Low-latency + dead-peer detection settings for native sockets."""
    sock.set_nodelay(True)
    sock.set_keepalive(True)


def is_protocol_compatible(header: Dict[str, Any]) -> bool:
    """Missing version means a legacy peer (0); reject future versions."""
    try:
        version = int(header.get("proto", 0) or 0)
    except (TypeError, ValueError):
        return False
    return version in (0, PROTOCOL_VERSION)


def compute_hmac(auth_key: str, nonce_hex: str) -> str:
    return _NATIVE.compute_hmac(auth_key, nonce_hex)


def verify_hmac(auth_key: str, nonce_hex: str, signature_hex: str) -> bool:
    return _NATIVE.verify_hmac(auth_key, nonce_hex, signature_hex)


def encode_packet(
    msg_type: MsgType,
    header: Optional[Dict[str, Any]] = None,
    binary: bytes = b"",
) -> bytes:
    return _NATIVE.encode_packet(
        int(msg_type),
        json.dumps(header or {}, ensure_ascii=False),
        binary,
    )


def send_packet(
    sock: Any,
    msg_type: MsgType,
    header: Optional[Dict[str, Any]] = None,
    binary: bytes = b"",
) -> None:
    sock.send_packet(
        int(msg_type),
        json.dumps(header or {}, ensure_ascii=False),
        binary,
    )


def recv_packet(
    sock: Any, max_payload: int = MAX_PACKET_SIZE
) -> Optional[Tuple[MsgType, Dict[str, Any], bytes]]:
    raw = sock.recv_packet(max_payload)
    if raw is None:
        return None
    raw_type, header_json, binary = raw
    return (
        MsgType(raw_type),
        json.loads(header_json) if header_json else {},
        bytes(binary),
    )


def decode_packet(data: bytes) -> Tuple[MsgType, Dict[str, Any], bytes]:
    raw_type, header_json, binary = _NATIVE.decode_packet(data)
    return (
        MsgType(raw_type),
        json.loads(header_json) if header_json else {},
        bytes(binary),
    )


class PacketDecoder:
    """Incremental decoder backed by Rust."""

    def __init__(self) -> None:
        self._native = _NATIVE.PacketDecoder()

    def feed(self, data: bytes) -> None:
        self._native.feed(data)

    def buffered(self) -> int:
        return self._native.buffered()

    def next_packet(self) -> Optional[Tuple[MsgType, Dict[str, Any], bytes]]:
        raw = self._native.next_packet()
        if raw is None:
            return None
        raw_type, header_json, binary = raw
        return (
            MsgType(raw_type),
            json.loads(header_json) if header_json else {},
            bytes(binary),
        )
