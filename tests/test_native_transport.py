import threading

import pytest

pyo3 = pytest.importorskip("_veyon_core")


def test_native_packet_socket_roundtrip():
    listener = pyo3.PacketListener("127.0.0.1", 0)
    host, port = listener.local_addr().rsplit(":", 1)
    port = int(port)
    received = {}

    def server():
        sock = listener.accept()
        sock.set_timeout(3000)
        packet = sock.recv_packet(pyo3.MAX_PACKET_SIZE)
        received["packet"] = packet
        sock.send_packet(13, '{"ok": true}', b"reply")
        sock.close()

    thread = threading.Thread(target=server, daemon=True)
    thread.start()
    try:
        client = pyo3.PacketSocket.connect(host, port, 2000)
        client.set_timeout(3000)
        client.send_packet(13, '{"width": 640}', b"payload")
        reply = client.recv_packet(pyo3.MAX_PACKET_SIZE)
        client.close()
    finally:
        listener.close()
        thread.join(timeout=5)

    assert received["packet"][0] == 13
    assert received["packet"][1] == '{"width": 640}'
    assert bytes(received["packet"][2]) == b"payload"
    assert reply[0] == 13
    assert reply[1] == '{"ok": true}'
    assert bytes(reply[2]) == b"reply"
