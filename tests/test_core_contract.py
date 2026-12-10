import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))

from core.key_manager import ConnectionKeyData, decode_connection_key, encode_connection_key  # noqa: E402
from core.protocol import (  # noqa: E402
    MsgType,
    PacketDecoder,
    compute_hmac,
    decode_packet,
    encode_packet,
)


def test_wire_contract_is_stable():
    packet = encode_packet(MsgType.FRAME_RESP, {"width": 640, "n": 1}, b"payload")
    assert packet.hex() == (
        "000000210d000000167b227769647468223a203634302c20226e223a20317d7061796c6f6164"
    )
    msg_type, header, binary = decode_packet(packet)
    assert msg_type == MsgType.FRAME_RESP
    assert header == {"width": 640, "n": 1}
    assert binary == b"payload"


def test_hmac_contract_is_stable():
    assert compute_hmac("s", "n") == (
        "f985a5e0259156809487522e2ad3a20fc7cd4723e652b96f3b464ad8f41ad9d4"
    )


def test_connection_key_contract_is_stable():
    key = ConnectionKeyData(secret="s", teacher_host="10.0.0.1")
    token = encode_connection_key(key)
    assert token == (
        "VYN2.eyJrIjoicyIsImgiOiIxMC4wLjAuMSIsInJwIjoxMTEwMiwibHAiOjExMTAwLCJkcCI6MTExMDF9.C7EB80"
    )
    assert decode_connection_key(token) == key


def test_incremental_decoder():
    packet = encode_packet(MsgType.PING, {"n": 1})
    decoder = PacketDecoder()
    decoder.feed(packet[:3])
    assert decoder.next_packet() is None
    decoder.feed(packet[3:])
    msg_type, header, binary = decoder.next_packet()
    assert msg_type == MsgType.PING
    assert header == {"n": 1}
    assert binary == b""
