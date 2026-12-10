import sys
import types
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))

pyo3 = pytest.importorskip("_veyon_core")

from PyQt5.QtCore import QCoreApplication  # noqa: E402

from core.config import AppConfig, ComputerEntry  # noqa: E402
from core.protocol import MsgType, recv_packet  # noqa: E402
from master.client import StudentConnection  # noqa: E402
from student.agent import ClientSession  # noqa: E402


def _native_pair():
    listener = pyo3.PacketListener("127.0.0.1", 0)
    host, port = listener.local_addr().rsplit(":", 1)
    client = pyo3.PacketSocket.connect(host, int(port), 2000)
    server = listener.accept()
    listener.close()
    client.set_timeout(5000)
    server.set_timeout(5000)
    return server, client, (host, int(port))


def _fake_agent(tmp_path):
    config = types.SimpleNamespace(student_files_dir=str(tmp_path))
    return types.SimpleNamespace(config=config)


def test_student_chunked_push(tmp_path):
    server, client, addr = _native_pair()
    agent = _fake_agent(tmp_path)
    session = ClientSession(server, addr, agent)
    payload = b"chunked-payload-" * 5000
    try:
        session._push_begin(
            {"transfer_id": "t1", "filename": "test.bin", "size": len(payload)}
        )
        for offset in range(0, len(payload), 4096):
            session._push_chunk(
                {"transfer_id": "t1", "offset": offset}, payload[offset : offset + 4096]
            )
        session._push_end({"transfer_id": "t1"})

        msg_type, header, _ = recv_packet(client)
        assert msg_type == MsgType.FILE_PUSH_ACK
        assert header["ok"] is True
        assert (tmp_path / "test.bin").read_bytes() == payload
    finally:
        session.close()
        client.close()


def test_student_chunked_pull(tmp_path):
    server, client, addr = _native_pair()
    agent = _fake_agent(tmp_path)
    session = ClientSession(server, addr, agent)
    source = tmp_path / "source.bin"
    payload = b"pull-me-" * 4000
    source.write_bytes(payload)
    try:
        session._send_file_chunks("t2", str(source), 4096)

        msg_type, header, _ = recv_packet(client)
        assert msg_type == MsgType.FILE_PULL_BEGIN
        assert header["filename"] == "source.bin"
        assert header["size"] == len(payload)

        received = b""
        while True:
            msg_type, header, chunk = recv_packet(client)
            if msg_type == MsgType.FILE_PULL_CHUNK:
                assert header["offset"] == len(received)
                received += chunk
                continue
            assert msg_type == MsgType.FILE_PULL_END
            assert header["ok"] is True
            break
        assert received == payload
    finally:
        session.close()
        client.close()


def test_teacher_assembles_chunked_pull(tmp_path):
    _app = QCoreApplication.instance() or QCoreApplication([])
    config = AppConfig()
    config.student_files_dir = str(tmp_path)
    conn = StudentConnection(
        ComputerEntry(id="c1", name="Test", host="127.0.0.1"), config
    )
    completed = []
    conn.file_pull_completed.connect(
        lambda cid, path, err: completed.append((cid, path, err))
    )
    payload = b"teacher-side-pull-" * 3000
    conn._begin_pull(
        {"transfer_id": "p1", "filename": "pulled.bin", "size": len(payload)}
    )
    for offset in range(0, len(payload), 4096):
        conn._chunk_pull(
            {"transfer_id": "p1", "offset": offset}, payload[offset : offset + 4096]
        )
    conn._end_pull({"transfer_id": "p1", "ok": True})

    assert len(completed) == 1
    cid, path, err = completed[0]
    assert cid == "c1"
    assert err == ""
    assert Path(path).read_bytes() == payload
