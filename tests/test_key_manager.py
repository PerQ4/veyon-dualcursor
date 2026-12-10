import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))

from core.key_manager import (  # noqa: E402
    ConnectionKeyData,
    decode_connection_key,
    encode_connection_key,
    load_vkey_file,
    save_vkey_file,
)


def test_connection_key_roundtrip():
    original = ConnectionKeyData(
        secret="test-secret-123",
        teacher_host="192.168.1.10",
        reverse_port=11102,
        listen_port=11100,
        discovery_port=11101,
    )
    token = encode_connection_key(original)
    assert token.startswith("VYN2.")

    decoded = decode_connection_key(token)
    assert decoded == original


def test_connection_key_rejects_corruption():
    token = encode_connection_key(ConnectionKeyData(secret="abc"))
    broken = token[:-1] + ("0" if token[-1] != "0" else "1")
    with pytest.raises(ValueError):
        decode_connection_key(broken)


def test_vkey_file_roundtrip(tmp_path):
    data = ConnectionKeyData(
        secret="class-secret",
        teacher_host="10.0.0.5",
        reverse_port=12000,
    )
    path = tmp_path / "classroom.vkey"
    save_vkey_file(str(path), data)

    loaded = load_vkey_file(str(path))
    assert loaded == data
