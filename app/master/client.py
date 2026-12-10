"""
Master-side TCP client & Reverse Connection Server managing persistent
authenticated connections to Student Agents.
"""

import logging
import os
import secrets
import socket
import threading
import time
from typing import Any, Dict, Optional

from PyQt5.QtCore import QObject, pyqtSignal

from core import net
from core.config import AppConfig, ComputerEntry
from core.protocol import (
    AUTH_MAX_PACKET_SIZE,
    FILE_CHUNK_SIZE,
    PROTOCOL_VERSION,
    MsgType,
    compute_hmac,
    configure_socket,
    is_protocol_compatible,
    recv_packet,
    send_packet,
    verify_hmac,
)

logger = logging.getLogger(__name__)


class ReverseConnectionServer(QObject):
    """
    Listens on TCP (default 11102) for incoming Reverse Connections from Students.
    Solves connectivity when Students are behind a switch/second router (NAT) or
    strict inbound firewall.
    """

    student_connected = pyqtSignal(object, str, dict)
    auth_error = pyqtSignal(str, str)

    def __init__(self, config: AppConfig, parent=None):
        super().__init__(parent)
        self.config = config
        self._sock: Optional[socket.socket] = None
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None

    def start(self) -> bool:
        if self._thread and self._thread.is_alive():
            return True
        self._stop_event.clear()
        try:
            srv = net.create_listener("0.0.0.0", int(self.config.reverse_port))
            self._sock = srv
        except OSError:
            return False
        self._thread = threading.Thread(
            target=self._accept_loop, daemon=True, name="MasterReverseServer"
        )
        self._thread.start()
        return True

    def stop(self) -> None:
        self._stop_event.set()
        if (
            self._thread
            and self._thread.is_alive()
            and threading.current_thread() is not self._thread
        ):
            self._thread.join(timeout=2.0)
        if self._sock:
            net.close(self._sock)
            self._sock = None

    def _accept_loop(self) -> None:
        while not self._stop_event.is_set() and self._sock:
            try:
                conn = net.accept(self._sock)
                if conn is None:
                    net.poll_sleep()
                    continue
                peer_ip = net.peer_addr(conn)[0]
                threading.Thread(
                    target=self._handshake_student,
                    args=(conn, peer_ip),
                    daemon=True,
                ).start()
            except OSError:
                break
            except Exception:
                continue

    def _handshake_student(self, sock, peer_ip: str) -> None:
        try:
            configure_socket(sock)
            net.set_timeout(sock, 12.0)
            nonce = secrets.token_hex(24)
            send_packet(sock, MsgType.AUTH_CHALLENGE, {"nonce": nonce, "proto": PROTOCOL_VERSION})

            pkt = recv_packet(sock, max_payload=AUTH_MAX_PACKET_SIZE)
            if not pkt or pkt[0] != MsgType.AUTH_RESPONSE:
                send_packet(sock, MsgType.AUTH_FAIL, {"reason": "Expected AUTH_RESPONSE"})
                net.close(sock)
                return

            hdr = pkt[1]
            if not is_protocol_compatible(hdr):
                send_packet(sock, MsgType.AUTH_FAIL, {"reason": "Несовместимая версия протокола"})
                self.auth_error.emit(peer_ip, "Несовместимая версия протокола")
                net.close(sock)
                return
            sig = hdr.get("hmac", "")
            if not verify_hmac(self.config.auth_key, nonce, sig):
                send_packet(sock, MsgType.AUTH_FAIL, {"reason": "Неверный ключ доступа"})
                self.auth_error.emit(peer_ip, "Неверный ключ доступа")
                logger.warning("Reverse auth failed from %s", peer_ip)
                net.close(sock)
                return

            send_packet(sock, MsgType.AUTH_OK, {"proto": PROTOCOL_VERSION})
            net.set_timeout(sock, None)
            logger.info("Reverse student connected: %s (%s)", hdr.get("hostname"), peer_ip)
            self.student_connected.emit(sock, peer_ip, hdr)
        except Exception:
            logger.debug("Reverse handshake failed from %s", peer_ip, exc_info=True)
            net.close(sock)


class StudentConnection(QObject):
    """Persistent threaded client connection to a single student PC."""

    connected_changed = pyqtSignal(str, bool, str)
    status_updated = pyqtSignal(str, dict)
    thumbnail_updated = pyqtSignal(str, bytes, dict)
    stream_frame_updated = pyqtSignal(str, bytes, dict)
    screenshot_received = pyqtSignal(str, bytes, dict)
    file_list_received = pyqtSignal(str, str, list)
    file_pushed_ack = pyqtSignal(str, bool, str)
    file_transfer_progress = pyqtSignal(str, str, int, int)
    file_pull_completed = pyqtSignal(str, str, str)
    auth_failed = pyqtSignal(str, str)

    def __init__(
        self,
        computer: ComputerEntry,
        config: AppConfig,
        reverse_only: bool = False,
        parent=None,
    ):
        super().__init__(parent)
        self.computer = computer
        self.config = config
        self.reverse_only = reverse_only
        self.online = False
        self.last_status: Dict[str, Any] = {}
        self.screen_rect: Dict[str, int] = {"x": 0, "y": 0, "w": 1920, "h": 1080}
        self.student_meta: Dict[str, Any] = {}
        self._incoming_pull: Dict[str, Dict[str, Any]] = {}

        self._sock: Optional[socket.socket] = None
        self._adopted_sock: Optional[socket.socket] = None
        self._adopted_meta: Dict[str, Any] = {}
        self._wake_event = threading.Event()
        self._send_lock = threading.Lock()
        self._stop_event = threading.Event()
        self._worker: Optional[threading.Thread] = None
        self._heartbeat_stop: Optional[threading.Event] = None
        self._last_rx = 0.0

    def start(self) -> None:
        if self._worker and self._worker.is_alive():
            return
        self._stop_event.clear()
        self._worker = threading.Thread(
            target=self._run, daemon=True, name=f"MasterConn-{self.computer.host}"
        )
        self._worker.start()

    def stop(self) -> None:
        self._stop_event.set()
        self._wake_event.set()
        self._close_socket()
        if (
            self._worker
            and self._worker.is_alive()
            and threading.current_thread() is not self._worker
        ):
            self._worker.join(timeout=2.0)

    def adopt_reverse_socket(self, sock: socket.socket, meta: Dict[str, Any]) -> None:
        """Accepts an already-authenticated reverse socket from ReverseConnectionServer."""
        self._adopted_sock = sock
        self._adopted_meta = meta
        self._close_socket()
        self._wake_event.set()
        if not self._worker or not self._worker.is_alive():
            self.start()

    def update_target(self, computer: ComputerEntry, config: AppConfig) -> None:
        host_changed = (
            computer.host != self.computer.host or computer.port != self.computer.port
        )
        self.computer = computer
        self.config = config
        if host_changed and not self.reverse_only:
            self._close_socket()

    def _close_socket(self) -> None:
        s = self._sock
        self._sock = None
        if s:
            net.shutdown(s)
            net.close(s)

    def _send(self, msg_type: MsgType, header: Optional[dict] = None, binary: bytes = b"") -> bool:
        with self._send_lock:
            if not self._sock or not self.online:
                return False
            try:
                send_packet(self._sock, msg_type, header, binary)
                return True
            except Exception:
                return False

    def _run(self) -> None:
        while not self._stop_event.is_set():
            if not self.computer.enabled:
                if self.online:
                    self.online = False
                    self.connected_changed.emit(self.computer.id, False, "Отключён")
                time.sleep(1.0)
                continue

            sock = None
            disconnect_reason = "Оффлайн"
            try:
                if self._adopted_sock is not None:
                    sock = self._adopted_sock
                    self._adopted_sock = None
                    rhdr = self._adopted_meta or {}
                elif self.reverse_only:
                    self._wake_event.wait(0.8)
                    self._wake_event.clear()
                    continue
                else:
                    sock = net.create_connection(
                        self.computer.host, int(self.computer.port), 2.5
                    )
                    configure_socket(sock)
                    net.set_timeout(sock, 8.0)

                    pkt = recv_packet(sock, max_payload=AUTH_MAX_PACKET_SIZE)
                    if not pkt or pkt[0] != MsgType.AUTH_CHALLENGE:
                        raise ConnectionError("Нет ответа AUTH_CHALLENGE")

                    _, ch_hdr, _ = pkt
                    if not is_protocol_compatible(ch_hdr):
                        raise ConnectionError("Несовместимая версия протокола ученика")
                    nonce = ch_hdr.get("nonce", "")
                    sig = compute_hmac(self.config.auth_key, nonce)
                    send_packet(
                        sock,
                        MsgType.AUTH_RESPONSE,
                        {"hmac": sig, "proto": PROTOCOL_VERSION},
                    )

                    resp = recv_packet(sock, max_payload=AUTH_MAX_PACKET_SIZE)
                    if not resp:
                        raise ConnectionError("Нет ответа авторизации")
                    rtype, rhdr, _ = resp
                    if rtype == MsgType.AUTH_FAIL:
                        reason = rhdr.get("reason", "Неверный ключ доступа")
                        self.auth_failed.emit(self.computer.id, reason)
                        self.connected_changed.emit(
                            self.computer.id, False, f"Ошибка ключа: {reason}"
                        )
                        net.close(sock)
                        self._wake_event.wait(3.5)
                        self._wake_event.clear()
                        continue
                    if rtype != MsgType.AUTH_OK:
                        raise ConnectionError("Неожиданный ответ авторизации")

                net.set_timeout(sock, None)
                self._sock = sock
                self.online = True
                self._last_rx = time.monotonic()
                self._start_heartbeat(sock)
                self.student_meta = rhdr
                if "screen" in rhdr:
                    self.screen_rect = rhdr["screen"]

                label = f"{rhdr.get('username', '')}@{rhdr.get('hostname', '')}".strip("@")
                if self.reverse_only:
                    label = f"{label} (Обратное подключ.)".strip()
                logger.info("Connected to %s (%s)", label, self.computer.host)
                self.connected_changed.emit(self.computer.id, True, label)

                self.request_status()
                self.request_thumbnail()

                while not self._stop_event.is_set():
                    pkt = recv_packet(sock)
                    if pkt is None:
                        break
                    self._handle_packet(*pkt)

            except socket.timeout:
                disconnect_reason = "Таймаут (проверьте IP / Брандмауэр)"
            except ConnectionRefusedError:
                disconnect_reason = f"Порт {self.computer.port} закрыт (запустите VeyonStudent)"
            except OSError as e:
                if getattr(e, "winerror", 0) in (10060, 10051, 10065):
                    disconnect_reason = "Нет маршрута / Брандмауэр"
                elif getattr(e, "winerror", 0) == 10061:
                    disconnect_reason = f"Порт {self.computer.port} закрыт"
                else:
                    disconnect_reason = "Оффлайн"
            except Exception:
                disconnect_reason = "Оффлайн"
            finally:
                if self._heartbeat_stop:
                    self._heartbeat_stop.set()
                self._cleanup_incoming_pulls()
                was_online = self.online
                self.online = False
                self._close_socket()
                if sock:
                    net.close(sock)
                if was_online:
                    logger.info(
                        "Disconnected from %s: %s", self.computer.host, disconnect_reason
                    )
                if was_online or not self.reverse_only:
                    self.connected_changed.emit(self.computer.id, False, disconnect_reason)

            self._wake_event.wait(2.5)
            self._wake_event.clear()

    def _start_heartbeat(self, sock: socket.socket) -> None:
        stop = threading.Event()
        self._heartbeat_stop = stop
        threading.Thread(
            target=self._heartbeat_loop,
            args=(sock, stop),
            daemon=True,
            name=f"MasterHeartbeat-{self.computer.host}",
        ).start()

    def _heartbeat_loop(self, sock: socket.socket, stop: threading.Event) -> None:
        while not stop.wait(5.0):
            if self._stop_event.is_set() or not self.online or self._sock is not sock:
                return
            if time.monotonic() - self._last_rx > 20.0:
                logger.warning("Heartbeat timeout for %s", self.computer.host)
                self._close_socket()
                return
            self._send(MsgType.PING)

    def _handle_packet(self, msg_type: MsgType, header: Dict[str, Any], data: bytes) -> None:
        cid = self.computer.id
        self._last_rx = time.monotonic()
        if msg_type == MsgType.PING:
            self._send(MsgType.PONG)
            return
        if msg_type == MsgType.PONG:
            return
        if msg_type == MsgType.STATUS_RESP:
            self.last_status = header
            if "screen" in header:
                self.screen_rect = header["screen"]
            self.status_updated.emit(cid, header)
        elif msg_type == MsgType.FRAME_RESP:
            if header.get("is_stream"):
                self.stream_frame_updated.emit(cid, data, header)
            else:
                self.thumbnail_updated.emit(cid, data, header)
        elif msg_type == MsgType.SCREENSHOT_RESP:
            self.screenshot_received.emit(cid, data, header)
        elif msg_type == MsgType.FILE_LIST_RESP:
            self.file_list_received.emit(cid, header.get("path", ""), header.get("entries", []))
        elif msg_type == MsgType.FILE_PULL_BEGIN:
            self._begin_pull(header)
        elif msg_type == MsgType.FILE_PULL_CHUNK:
            self._chunk_pull(header, data)
        elif msg_type == MsgType.FILE_PULL_END:
            self._end_pull(header)
        elif msg_type == MsgType.FILE_CANCEL:
            self._end_pull(header)
        elif msg_type == MsgType.FILE_PUSH_ACK:
            self.file_pushed_ack.emit(
                cid,
                bool(header.get("ok", False)),
                header.get("path") or header.get("error", ""),
            )

    def _begin_pull(self, header: Dict[str, Any]) -> None:
        transfer_id = str(header.get("transfer_id", ""))
        if not transfer_id:
            return
        filename = os.path.basename(header.get("filename", "file.bin")) or "file.bin"
        dest_dir = self.config.student_files_dir
        os.makedirs(dest_dir, exist_ok=True)
        final_path = self._unique_path(dest_dir, filename)
        temp_path = f"{final_path}.{transfer_id}.part"
        try:
            file_obj = open(temp_path, "wb")
        except Exception as e:
            self.file_pull_completed.emit(self.computer.id, "", str(e))
            return
        self._incoming_pull[transfer_id] = {
            "file": file_obj,
            "path": final_path,
            "temp": temp_path,
            "received": 0,
            "size": int(header.get("size", 0) or 0),
        }
        self.file_transfer_progress.emit(
            self.computer.id, "pull", 0, int(header.get("size", 0) or 0)
        )

    def _chunk_pull(self, header: Dict[str, Any], data: bytes) -> None:
        transfer_id = str(header.get("transfer_id", ""))
        info = self._incoming_pull.get(transfer_id)
        if not info:
            return
        try:
            offset = int(header.get("offset", info["received"]))
            if offset != info["received"]:
                info["file"].seek(offset)
            info["file"].write(data)
            info["received"] = offset + len(data)
            self.file_transfer_progress.emit(
                self.computer.id, "pull", info["received"], info["size"]
            )
        except Exception as e:
            self._abort_pull(transfer_id, str(e))

    def _end_pull(self, header: Dict[str, Any]) -> None:
        transfer_id = str(header.get("transfer_id", ""))
        info = self._incoming_pull.pop(transfer_id, None)
        if not info:
            return
        try:
            info["file"].close()
            if not bool(header.get("ok", True)):
                raise OSError(header.get("error", "Передача отменена"))
            os.replace(info["temp"], info["path"])
            self.file_pull_completed.emit(self.computer.id, info["path"], "")
        except Exception as e:
            try:
                info["file"].close()
            except Exception:
                pass
            try:
                os.remove(info["temp"])
            except OSError:
                pass
            self.file_pull_completed.emit(self.computer.id, "", str(e))

    def _abort_pull(self, transfer_id: str, error: str) -> None:
        info = self._incoming_pull.pop(transfer_id, None)
        if info:
            try:
                info["file"].close()
            except Exception:
                pass
            try:
                os.remove(info["temp"])
            except OSError:
                pass
        self.file_pull_completed.emit(self.computer.id, "", error)

    def _cleanup_incoming_pulls(self) -> None:
        for info in list(self._incoming_pull.values()):
            try:
                info["file"].close()
            except Exception:
                pass
            try:
                os.remove(info["temp"])
            except OSError:
                pass
        self._incoming_pull.clear()

    @staticmethod
    def _unique_path(directory: str, filename: str) -> str:
        base, ext = os.path.splitext(filename)
        candidate = os.path.join(directory, filename)
        index = 1
        while os.path.exists(candidate):
            candidate = os.path.join(directory, f"{base} ({index}){ext}")
            index += 1
        return candidate

    # --- Veyon actions ---

    def request_status(self) -> None:
        self._send(MsgType.STATUS_REQ)

    def request_thumbnail(self, max_width: int = 440, quality: int = 62) -> None:
        self._send(MsgType.FRAME_REQ, {"max_width": max_width, "quality": quality})

    def start_stream(
        self,
        fps: int = 24,
        quality: int = 72,
        max_width: int = 1280,
        monitor: int = 0,
    ) -> None:
        self._send(
            MsgType.STREAM_START,
            {
                "fps": fps,
                "quality": quality,
                "max_width": max_width,
                "monitor": monitor,
            },
        )

    def stop_stream(self) -> None:
        self._send(MsgType.STREAM_STOP)

    def send_cursor_state(
        self,
        active: bool = True,
        visible: bool = True,
        x: Optional[int] = None,
        y: Optional[int] = None,
        laser_only: bool = False,
    ) -> None:
        payload: Dict[str, Any] = {
            "active": active,
            "visible": visible,
            "color": self.config.cursor_color,
            "label": self.config.cursor_label,
            "size": self.config.cursor_size,
            "laser_only": laser_only,
            "show_ripple": self.config.show_click_ripple,
        }
        if x is not None and y is not None:
            payload["x"] = int(x)
            payload["y"] = int(y)
        self._send(MsgType.CURSOR_STATE, payload)

    def send_cursor_click(
        self,
        x: int,
        y: int,
        button: str = "left",
        action: str = "click",
        mode: str = "atomic",
        restore_focus: Optional[bool] = None,
    ) -> None:
        self._send(
            MsgType.CURSOR_CLICK,
            {
                "x": int(x),
                "y": int(y),
                "button": button,
                "action": action,
                "mode": mode,
                "restore_focus": (
                    self.config.restore_student_focus
                    if restore_focus is None
                    else bool(restore_focus)
                ),
            },
        )

    def send_cursor_scroll(
        self, x: int, y: int, dx: int = 0, dy: int = 0, mode: str = "atomic"
    ) -> None:
        self._send(
            MsgType.CURSOR_SCROLL,
            {
                "x": int(x),
                "y": int(y),
                "dx": int(dx),
                "dy": int(dy),
                "mode": mode,
            },
        )

    def send_key_event(self, vk: int = 0, action: str = "press", text: str = "") -> None:
        self._send(MsgType.KEY_EVENT, {"vk": int(vk), "action": action, "text": text})

    def set_lock(self, locked: bool, message: str = "") -> None:
        self._send(MsgType.LOCK_SCREEN, {"locked": locked, "message": message})

    def start_demo(self, fullscreen: bool = True) -> None:
        self._send(MsgType.DEMO_START, {"fullscreen": fullscreen})

    def send_demo_frame(self, jpeg_bytes: bytes) -> None:
        self._send(MsgType.DEMO_FRAME, {}, jpeg_bytes)

    def stop_demo(self) -> None:
        self._send(MsgType.DEMO_STOP)

    def send_message(self, title: str, text: str) -> None:
        self._send(MsgType.MESSAGE, {"title": title, "text": text})

    def run_command(self, command: str, is_url: bool = False) -> None:
        self._send(MsgType.RUN_COMMAND, {"command": command, "is_url": is_url})

    def request_screenshot(self) -> None:
        self._send(MsgType.SCREENSHOT_REQ)

    def push_file(self, local_path: str, open_after: bool = False) -> bool:
        if not self.online:
            return False
        transfer_id = secrets.token_hex(8)
        threading.Thread(
            target=self._push_file_worker,
            args=(local_path, open_after, transfer_id),
            daemon=True,
            name=f"MasterFilePush-{transfer_id}",
        ).start()
        return True

    def _push_file_worker(
        self, local_path: str, open_after: bool, transfer_id: str
    ) -> None:
        try:
            size = os.path.getsize(local_path)
            filename = os.path.basename(local_path)
            if not self._send(
                MsgType.FILE_PUSH_BEGIN,
                {
                    "transfer_id": transfer_id,
                    "filename": filename,
                    "size": size,
                    "open_after": open_after,
                },
            ):
                self.file_pushed_ack.emit(
                    self.computer.id, False, "Соединение закрыто"
                )
                return
            sent = 0
            with open(local_path, "rb") as file_obj:
                while True:
                    chunk = file_obj.read(FILE_CHUNK_SIZE)
                    if not chunk:
                        break
                    if not self._send(
                        MsgType.FILE_PUSH_CHUNK,
                        {"transfer_id": transfer_id, "offset": sent},
                        chunk,
                    ):
                        raise ConnectionError("Соединение закрыто")
                    sent += len(chunk)
                    self.file_transfer_progress.emit(
                        self.computer.id, "push", sent, size
                    )
            self._send(MsgType.FILE_PUSH_END, {"transfer_id": transfer_id})
        except Exception as e:
            logger.warning("File push %s failed: %s", local_path, e)
            self._send(MsgType.FILE_CANCEL, {"transfer_id": transfer_id})
            self.file_pushed_ack.emit(self.computer.id, False, str(e))

    def list_files(self, remote_path: str = "") -> None:
        self._send(MsgType.FILE_LIST_REQ, {"path": remote_path})

    def pull_file(self, remote_path: str) -> None:
        self._send(
            MsgType.FILE_PULL_REQ,
            {
                "path": remote_path,
                "transfer_id": secrets.token_hex(8),
                "chunk_size": FILE_CHUNK_SIZE,
            },
        )

    def power_action(self, action: str) -> None:
        self._send(MsgType.POWER_ACTION, {"action": action})
