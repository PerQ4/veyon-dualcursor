import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))

from core.protocol import (  # noqa: E402
    BINARY_MSG_TYPES,
    FILE_CHUNK_SIZE,
    PROTOCOL_VERSION,
    MsgType,
    compute_hmac,
    decode_packet,
    encode_packet,
    is_protocol_compatible,
    verify_hmac,
)


def test_json_packet_roundtrip():
    packet = encode_packet(MsgType.PING, {"n": 1})
    msg_type, header, binary = decode_packet(packet)
    assert msg_type == MsgType.PING
    assert header == {"n": 1}
    assert binary == b""


def test_binary_packet_roundtrip():
    payload = b"\xff\xd8fake-jpeg\xff\xd9"
    packet = encode_packet(MsgType.FRAME_RESP, {"width": 640}, payload)
    msg_type, header, binary = decode_packet(packet)
    assert msg_type == MsgType.FRAME_RESP
    assert header == {"width": 640}
    assert binary == payload


def test_hmac_verify():
    signature = compute_hmac("secret", "nonce")
    assert verify_hmac("secret", "nonce", signature)
    assert not verify_hmac("wrong", "nonce", signature)
    assert not verify_hmac("secret", "other", signature)


def test_protocol_version_compatibility():
    assert is_protocol_compatible({})  # legacy peer
    assert is_protocol_compatible({"proto": PROTOCOL_VERSION})
    assert not is_protocol_compatible({"proto": PROTOCOL_VERSION + 1})
    assert not is_protocol_compatible({"proto": "not-a-number"})


def test_chunk_packets_are_binary():
    chunk = b"x" * 1024
    packet = encode_packet(
        MsgType.FILE_PUSH_CHUNK,
        {"transfer_id": "t1", "offset": FILE_CHUNK_SIZE},
        chunk,
    )
    msg_type, header, binary = decode_packet(packet)
    assert msg_type == MsgType.FILE_PUSH_CHUNK
    assert header == {"transfer_id": "t1", "offset": FILE_CHUNK_SIZE}
    assert binary == chunk


def test_binary_type_table_matches_rust():
    import _veyon_core

    for msg_type in MsgType:
        assert _veyon_core.is_binary_type(int(msg_type)) == (
            msg_type in BINARY_MSG_TYPES
        )
