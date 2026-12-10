"""
Unified Connection Key generator, encoder, parser, and .vkey file handler.

Token format and validation are implemented in the required Rust core.
"""

import os
import secrets
import sys
from dataclasses import dataclass
from typing import Optional

from core import native
from core.network_utils import get_lan_interfaces

_NATIVE = native.get()

KEY_PREFIX = "VYN2"
DEFAULT_UNIFIED_SECRET = "vyn-c84e29a7b15d4f039e62a18c4d70f3b9"


@dataclass
class ConnectionKeyData:
    secret: str
    teacher_host: str = ""
    reverse_port: int = 11102
    listen_port: int = 11100
    discovery_port: int = 11101


def _checksum(encoded_payload: str) -> str:
    return _NATIVE.checksum_connection_key(encoded_payload)


def generate_unified_secret() -> str:
    return "vyn-" + secrets.token_hex(16)


def encode_connection_key(data: ConnectionKeyData) -> str:
    return _NATIVE.encode_connection_key(
        data.secret,
        data.teacher_host,
        int(data.reverse_port),
        int(data.listen_port),
        int(data.discovery_port),
    )


def decode_connection_key(token: str) -> ConnectionKeyData:
    secret, host, reverse_port, listen_port, discovery_port = _NATIVE.decode_connection_key(
        token
    )
    return ConnectionKeyData(
        secret=secret,
        teacher_host=host,
        reverse_port=reverse_port,
        listen_port=listen_port,
        discovery_port=discovery_port,
    )


def get_primary_lan_ip() -> str:
    ifaces = [i for i in get_lan_interfaces() if not i.is_virtual]
    return ifaces[0].ip if ifaces else "127.0.0.1"


def find_bundled_vkey_path() -> Optional[str]:
    candidates = []
    if getattr(sys, "frozen", False):
        candidates.append(os.path.join(os.path.dirname(sys.executable), "classroom.vkey"))
    candidates.append(
        os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "classroom.vkey",
        )
    )
    for path in candidates:
        if os.path.isfile(path):
            return path
    return None


def save_vkey_file(path: str, data: ConnectionKeyData) -> str:
    import json

    token = encode_connection_key(data)
    content = {
        "format": "VeyonDualCursorKey_v2",
        "token": token,
        "teacher_host": data.teacher_host,
        "reverse_port": data.reverse_port,
        "listen_port": data.listen_port,
        "discovery_port": data.discovery_port,
    }
    with open(path, "w", encoding="utf-8") as file_obj:
        json.dump(content, file_obj, ensure_ascii=False, indent=2)
    return token


def load_vkey_file(path: str) -> ConnectionKeyData:
    with open(path, "r", encoding="utf-8") as file_obj:
        raw = file_obj.read().strip()
    return decode_connection_key(raw)
