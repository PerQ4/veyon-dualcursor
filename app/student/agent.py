"""
Student Agent service:
  - Listens on TCP (default 11100) for Master connections
  - Authenticates via HMAC-SHA256 challenge-response
  - Runs LAN UDP discovery responder (default 11101)
  - Drives the Second Teacher Cursor overlay + DualCursorInputEngine
  - Handles all Veyon classroom commands (Monitoring, Remote Control, Screen Lock,
    Demo Mode, Messages, Run Program/URL, File Transfer, Screenshots, Power Control)
"""

import getpass
import logging
import os
import platform
import secrets
import socket
import subprocess
import threading
import time
import webbrowser
from typing import Any, Dict, List, Optional

from PyQt5.QtCore import QObject, pyqtSignal

from core import net
from core.config import AppConfig, ConfigManager
from core.discovery import DiscoveryResponder, get_local_mac
from core.input_engine import (
    DualCursorInputEngine,
    ensure_default_desktop,
    get_cursor_pos,
    get_virtual_screen_rect,
)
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
from core.screen import (
    ScreenCapturer,
    get_active_window_title,
    get_memory_load_percent,
)
from student.overlays import (
    DemoViewerWindow,
    LockScreenOverlay,
    TeacherCursorOverlay,
    TeacherMessageDialog,
)


logger = logging.getLogger(__name__)


class StudentSignals(QObject):
    """Bridges socket worker threads safely onto the Qt GUI thread."""

    cursor_state = pyqtSignal(dict)
    cursor_click_visual = pyqtSignal(int, int, str)
    lock_changed = pyqtSignal(bool, str)
    demo_started = pyqtSignal(bool)
    demo_frame = pyqtSignal(bytes)
    demo_stopped = pyqtSignal()
    message_received = pyqtSignal(str, str)
    connection_changed = pyqtSignal(int)
    power_simulated = pyqtSignal(str)
    reverse_status_changed = pyqtSignal(bool, str)


class ClientSession(threading.Thread):
    def __init__(
        self,
        sock: socket.socket,
        addr,
        agent: "StudentAgent",
        is_reverse: bool = False,
        on_reverse_end=None,
    ):
        super().__init__(daemon=True, name=f"StudentSession-{addr[0]}")
        self.sock = sock
        self.addr = addr
        self.agent = agent
        self.is_reverse = is_reverse
        self.on_reverse_end = on_reverse_end
        self._send_lock = threading.Lock()
        self._stop_event = threading.Event()
        self._streaming = False
        self._stream_fps = 20
        self._stream_quality = 70
        self._stream_max_width = 0
        self._stream_monitor = 0
        self._stream_thread: Optional[threading.Thread] = None
        self._incoming_push: Dict[str, Dict[str, Any]] = {}

    def send(self, msg_type: MsgType, header: Optional[dict] = None, binary: bytes = b"") -> bool:
        with self._send_lock:
            try:
                send_packet(self.sock, msg_type, header, binary)
                return True
            except Exception:
                return False

    def close(self) -> None:
        self._stop_event.set()
        self._streaming = False
        for info in list(self._incoming_push.values()):
            try:
                info["file"].close()
            except Exception:
                pass
            try:
                os.remove(info["temp"])
            except OSError:
                pass
        self._incoming_push.clear()
        net.shutdown(self.sock)
        net.close(self.sock)

    def run(self) -> None:
        ensure_default_desktop()
        authenticated = False
        try:
            configure_socket(self.sock)
            net.set_timeout(self.sock, 15.0)
            vx, vy, vw, vh = get_virtual_screen_rect()

            if self.is_reverse:
                # Reverse mode: Teacher listens, sends AUTH_CHALLENGE, Student replies with HMAC + metadata
                pkt = recv_packet(self.sock, max_payload=AUTH_MAX_PACKET_SIZE)
                if not pkt or pkt[0] != MsgType.AUTH_CHALLENGE:
                    raise ConnectionError("Ожидался AUTH_CHALLENGE от учителя")
                if not is_protocol_compatible(pkt[1]):
                    raise ConnectionError("Несовместимая версия протокола учителя")
                nonce = pkt[1].get("nonce", "")
                sig = compute_hmac(self.agent.config.auth_key, nonce)
                self.send(
                    MsgType.AUTH_RESPONSE,
                    {
                        "hmac": sig,
                        "proto": PROTOCOL_VERSION,
                        "hostname": socket.gethostname(),
                        "username": getpass.getuser(),
                        "os": f"{platform.system()} {platform.release()}",
                        "mac": get_local_mac(),
                        "tcp_port": self.agent.config.listen_port,
                        "screen": {"x": vx, "y": vy, "w": vw, "h": vh},
                    },
                )
                resp = recv_packet(self.sock, max_payload=AUTH_MAX_PACKET_SIZE)
                if not resp:
                    raise ConnectionError("Учитель разорвал соединение")
                if resp[0] == MsgType.AUTH_FAIL:
                    raise ConnectionError(resp[1].get("reason", "Неверный ключ доступа"))
                if resp[0] != MsgType.AUTH_OK:
                    raise ConnectionError("Ошибка авторизации")
                authenticated = True
                net.set_timeout(self.sock, None)
                self.agent.register_session(self)
                logger.info("Reverse session established with %s", self.addr[0])
                self.agent.signals.reverse_status_changed.emit(
                    True, f"Подключено к учителю ({self.addr[0]}:{self.addr[1]})"
                )
            else:
                # Normal mode: Teacher connects to Student's listening port
                nonce = secrets.token_hex(24)
                self.send(
                    MsgType.AUTH_CHALLENGE,
                    {
                        "nonce": nonce,
                        "proto": PROTOCOL_VERSION,
                        "hostname": socket.gethostname(),
                        "username": getpass.getuser(),
                        "os": f"{platform.system()} {platform.release()}",
                        "mac": get_local_mac(),
                        "screen": {"x": vx, "y": vy, "w": vw, "h": vh},
                    },
                )

                pkt = recv_packet(self.sock, max_payload=AUTH_MAX_PACKET_SIZE)
                if not pkt:
                    return
                msg_type, header, _ = pkt
                if msg_type != MsgType.AUTH_RESPONSE:
                    self.send(MsgType.AUTH_FAIL, {"reason": "Expected AUTH_RESPONSE"})
                    return
                if not is_protocol_compatible(header):
                    self.send(
                        MsgType.AUTH_FAIL,
                        {"reason": "Несовместимая версия протокола"},
                    )
                    return

                sig = header.get("hmac", "")
                if not verify_hmac(self.agent.config.auth_key, nonce, sig):
                    self.send(MsgType.AUTH_FAIL, {"reason": "Invalid authentication key"})
                    logger.warning("Direct auth failed from %s", self.addr[0])
                    return

                authenticated = True
                net.set_timeout(self.sock, None)
                self.agent.register_session(self)
                logger.info("Direct session established with %s", self.addr[0])
                self.send(
                    MsgType.AUTH_OK,
                    {
                        "proto": PROTOCOL_VERSION,
                        "hostname": socket.gethostname(),
                        "username": getpass.getuser(),
                        "screen": {"x": vx, "y": vy, "w": vw, "h": vh},
                    },
                )

            # Show teacher cursor automatically if configured
            if self.agent.config.auto_show_cursor_on_connect:
                self.agent.signals.cursor_state.emit(
                    {
                        "active": True,
                        "visible": True,
                        "x": vx + vw // 2,
                        "y": vy + vh // 2,
                        "color": self.agent.config.cursor_color,
                        "label": self.agent.config.cursor_label,
                        "size": self.agent.config.cursor_size,
                        "show_ripple": self.agent.config.show_click_ripple,
                    }
                )

            while not self._stop_event.is_set():
                pkt = recv_packet(self.sock)
                if pkt is None:
                    break
                mtype, hdr, data = pkt
                self._handle_packet(mtype, hdr, data)

        except Exception as e:
            if self.is_reverse and not authenticated:
                self.agent.signals.reverse_status_changed.emit(False, f"Ошибка: {e}")
            logger.debug("Session with %s ended: %s", self.addr[0], e)
        finally:
            self._streaming = False
            if authenticated:
                logger.info("Session with %s closed", self.addr[0])
                self.agent.unregister_session(self)
            self.close()
            if self.on_reverse_end:
                self.on_reverse_end()

    def _start_stream(
        self,
        fps: int,
        quality: int,
        max_width: int = 0,
        monitor: int = 0,
    ) -> None:
        self._stream_fps = max(1, min(40, fps))
        self._stream_quality = max(25, min(95, quality))
        self._stream_max_width = max(0, int(max_width))
        self._stream_monitor = max(0, int(monitor))
        if self._streaming and self._stream_thread and self._stream_thread.is_alive():
            return
        self._streaming = True
        self._stream_thread = threading.Thread(target=self._stream_loop, daemon=True)
        self._stream_thread.start()

    def _stream_loop(self) -> None:
        ensure_default_desktop()
        target_frame_time = 1.0 / self._stream_fps
        min_quality = 35
        max_quality = self._stream_quality
        quality = max_quality
        while self._streaming and not self._stop_event.is_set():
            t0 = time.monotonic()
            try:
                jpeg, ox, oy, ow, oh, cx, cy = self.agent.capturer.capture_jpeg(
                    quality=quality,
                    max_width=self._stream_max_width or None,
                    monitor_index=self._stream_monitor,
                )
                ok = self.send(
                    MsgType.FRAME_RESP,
                    {
                        "origin_x": ox,
                        "origin_y": oy,
                        "width": ow,
                        "height": oh,
                        "cursor_x": cx,
                        "cursor_y": cy,
                        "is_stream": True,
                        "quality": quality,
                    },
                    jpeg,
                )
                if not ok:
                    break
            except Exception:
                logger.debug("Stream frame failed", exc_info=True)
                break
            dt = time.monotonic() - t0
            # Adaptive quality: lower it when capture+send exceeds the frame budget.
            if dt > target_frame_time * 1.25 and quality > min_quality:
                quality = max(min_quality, quality - 5)
            elif dt < target_frame_time * 0.65 and quality < max_quality:
                quality = min(max_quality, quality + 2)
            time.sleep(max(0.005, target_frame_time - dt))

    def _handle_packet(self, msg_type: MsgType, header: Dict[str, Any], data: bytes) -> None:
        if msg_type == MsgType.PING:
            self.send(MsgType.PONG, {})
            return

        if msg_type == MsgType.STATUS_REQ:
            vx, vy, vw, vh = get_virtual_screen_rect()
            sx, sy = get_cursor_pos()
            self.send(
                MsgType.STATUS_RESP,
                {
                    "hostname": socket.gethostname(),
                    "username": getpass.getuser(),
                    "active_window": get_active_window_title(),
                    "ram_percent": get_memory_load_percent(),
                    "locked": self.agent.is_locked,
                    "demo_active": self.agent.is_demo_active,
                    "teacher_cursor_active": self.agent.is_cursor_active,
                    "screen": {"x": vx, "y": vy, "w": vw, "h": vh},
                    "student_cursor": {"x": sx, "y": sy},
                },
            )
            return

        if msg_type == MsgType.FRAME_REQ:
            max_w = header.get("max_width")
            quality = int(header.get("quality", self.agent.config.jpeg_quality))
            monitor = int(header.get("monitor", 0))
            jpeg, ox, oy, ow, oh, cx, cy = self.agent.capturer.capture_jpeg(
                quality=quality, max_width=max_w, monitor_index=monitor
            )
            self.send(
                MsgType.FRAME_RESP,
                {
                    "origin_x": ox,
                    "origin_y": oy,
                    "width": ow,
                    "height": oh,
                    "cursor_x": cx,
                    "cursor_y": cy,
                    "is_stream": False,
                },
                jpeg,
            )
            return

        if msg_type == MsgType.STREAM_START:
            self._start_stream(
                int(header.get("fps", self.agent.config.remote_fps)),
                int(header.get("quality", self.agent.config.jpeg_quality)),
                int(header.get("max_width", 0) or 0),
                int(header.get("monitor", 0) or 0),
            )
            return

        if msg_type == MsgType.STREAM_STOP:
            self._streaming = False
            return

        if msg_type == MsgType.CURSOR_STATE:
            self.agent.is_cursor_active = bool(header.get("active", True))
            self.agent.signals.cursor_state.emit(header)
            if "x" in header and "y" in header:
                self.agent.input_engine.drag_move(int(header["x"]), int(header["y"]))
            return

        if msg_type == MsgType.CURSOR_CLICK:
            tx = int(header.get("x", 0))
            ty = int(header.get("y", 0))
            button = header.get("button", "left")
            action = header.get("action", "click")
            mode = header.get("mode", "atomic")
            restore_focus = bool(
                header.get("restore_focus", self.agent.config.restore_student_focus)
            )
            self.agent.signals.cursor_click_visual.emit(tx, ty, button)
            self.agent.input_engine.click(
                tx, ty, button=button, action=action, mode=mode, restore_focus=restore_focus
            )
            return

        if msg_type == MsgType.CURSOR_SCROLL:
            tx = int(header.get("x", 0))
            ty = int(header.get("y", 0))
            dx = int(header.get("dx", 0))
            dy = int(header.get("dy", 0))
            mode = header.get("mode", "atomic")
            self.agent.input_engine.scroll(tx, ty, dx=dx, dy=dy, mode=mode)
            return

        if msg_type == MsgType.KEY_EVENT:
            self.agent.input_engine.send_key(
                vk=int(header.get("vk", 0)),
                action=header.get("action", "press"),
                text=header.get("text", ""),
            )
            return

        if msg_type == MsgType.LOCK_SCREEN:
            locked = bool(header.get("locked", False))
            msg = header.get("message", "")
            self.agent.is_locked = locked
            self.agent.signals.lock_changed.emit(locked, msg)
            return

        if msg_type == MsgType.DEMO_START:
            fullscreen = bool(header.get("fullscreen", True))
            self.agent.is_demo_active = True
            self.agent.signals.demo_started.emit(fullscreen)
            return

        if msg_type == MsgType.DEMO_FRAME:
            if self.agent.is_demo_active:
                self.agent.signals.demo_frame.emit(data)
            return

        if msg_type == MsgType.DEMO_STOP:
            self.agent.is_demo_active = False
            self.agent.signals.demo_stopped.emit()
            return

        if msg_type == MsgType.MESSAGE:
            self.agent.signals.message_received.emit(
                header.get("title", "Сообщение от учителя"),
                header.get("text", ""),
            )
            return

        if msg_type == MsgType.RUN_COMMAND:
            cmd = header.get("command", "").strip()
            is_url = bool(header.get("is_url", False))
            if cmd:
                try:
                    if is_url or cmd.startswith(("http://", "https://")):
                        webbrowser.open(cmd)
                    else:
                        subprocess.Popen(cmd, shell=True)
                except Exception:
                    pass
            return

        if msg_type == MsgType.SCREENSHOT_REQ:
            png_bytes, w, h = self.agent.capturer.capture_png()
            self.send(
                MsgType.SCREENSHOT_RESP,
                {"width": w, "height": h, "hostname": socket.gethostname()},
                png_bytes,
            )
            return

        if msg_type == MsgType.FILE_PUSH_BEGIN:
            self._push_begin(header)
            return

        if msg_type == MsgType.FILE_PUSH_CHUNK:
            self._push_chunk(header, data)
            return

        if msg_type == MsgType.FILE_PUSH_END:
            self._push_end(header)
            return

        if msg_type == MsgType.FILE_CANCEL:
            self._push_cancel(header)
            return

        if msg_type == MsgType.FILE_LIST_REQ:
            req_path = header.get("path") or self.agent.config.student_files_dir
            if not os.path.isdir(req_path):
                req_path = os.path.expanduser("~")
            entries: List[Dict[str, Any]] = []
            try:
                for name in sorted(os.listdir(req_path)):
                    full = os.path.join(req_path, name)
                    try:
                        is_dir = os.path.isdir(full)
                        size = 0 if is_dir else os.path.getsize(full)
                        entries.append({"name": name, "is_dir": is_dir, "size": size, "path": full})
                    except OSError:
                        pass
            except Exception:
                pass
            self.send(MsgType.FILE_LIST_RESP, {"path": req_path, "entries": entries})
            return

        if msg_type == MsgType.FILE_PULL_REQ:
            fpath = header.get("path", "")
            transfer_id = str(header.get("transfer_id", ""))
            if not transfer_id:
                return
            chunk_size = int(header.get("chunk_size", FILE_CHUNK_SIZE) or FILE_CHUNK_SIZE)
            chunk_size = max(64 * 1024, min(4 * 1024 * 1024, chunk_size))
            threading.Thread(
                target=self._send_file_chunks,
                args=(transfer_id, fpath, chunk_size),
                daemon=True,
                name=f"StudentFilePull-{transfer_id}",
            ).start()
            return

        if msg_type == MsgType.POWER_ACTION:
            action = header.get("action", "")
            self._handle_power_action(action)
            return

    def _push_begin(self, header: Dict[str, Any]) -> None:
        transfer_id = str(header.get("transfer_id", ""))
        if not transfer_id:
            return
        filename = os.path.basename(header.get("filename", "file.bin")) or "file.bin"
        dest_dir = self.agent.config.student_files_dir
        os.makedirs(dest_dir, exist_ok=True)
        final_path = os.path.join(dest_dir, filename)
        temp_path = f"{final_path}.{transfer_id}.part"
        try:
            file_obj = open(temp_path, "wb")
        except Exception as e:
            self.send(
                MsgType.FILE_PUSH_ACK,
                {
                    "ok": False,
                    "error": str(e),
                    "transfer_id": transfer_id,
                    "final": True,
                },
            )
            return
        self._incoming_push[transfer_id] = {
            "file": file_obj,
            "path": final_path,
            "temp": temp_path,
            "received": 0,
            "size": int(header.get("size", 0) or 0),
            "open_after": bool(header.get("open_after", False)),
        }

    def _push_chunk(self, header: Dict[str, Any], data: bytes) -> None:
        transfer_id = str(header.get("transfer_id", ""))
        info = self._incoming_push.get(transfer_id)
        if not info:
            return
        try:
            offset = int(header.get("offset", info["received"]))
            if offset != info["received"]:
                info["file"].seek(offset)
            info["file"].write(data)
            info["received"] = offset + len(data)
        except Exception as e:
            self._abort_push(transfer_id, str(e))

    def _push_end(self, header: Dict[str, Any]) -> None:
        transfer_id = str(header.get("transfer_id", ""))
        info = self._incoming_push.pop(transfer_id, None)
        if not info:
            return
        try:
            info["file"].close()
            os.replace(info["temp"], info["path"])
            if info["open_after"] and hasattr(os, "startfile"):
                os.startfile(info["path"])
            self.send(
                MsgType.FILE_PUSH_ACK,
                {
                    "ok": True,
                    "path": info["path"],
                    "transfer_id": transfer_id,
                    "final": True,
                },
            )
        except Exception as e:
            self._abort_push(transfer_id, str(e), info=info)

    def _push_cancel(self, header: Dict[str, Any]) -> None:
        transfer_id = str(header.get("transfer_id", ""))
        info = self._incoming_push.pop(transfer_id, None)
        if info:
            try:
                info["file"].close()
            except Exception:
                pass
            try:
                os.remove(info["temp"])
            except OSError:
                pass
        self.send(
            MsgType.FILE_PUSH_ACK,
            {
                "ok": False,
                "error": "Передача отменена",
                "transfer_id": transfer_id,
                "final": True,
            },
        )

    def _abort_push(
        self, transfer_id: str, error: str, info: Optional[Dict[str, Any]] = None
    ) -> None:
        info = info or self._incoming_push.pop(transfer_id, None)
        if info:
            try:
                info["file"].close()
            except Exception:
                pass
            try:
                os.remove(info["temp"])
            except OSError:
                pass
        self.send(
            MsgType.FILE_PUSH_ACK,
            {
                "ok": False,
                "error": error,
                "transfer_id": transfer_id,
                "final": True,
            },
        )

    def _send_file_chunks(self, transfer_id: str, fpath: str, chunk_size: int) -> None:
        try:
            size = os.path.getsize(fpath)
            if not self.send(
                MsgType.FILE_PULL_BEGIN,
                {
                    "transfer_id": transfer_id,
                    "filename": os.path.basename(fpath),
                    "size": size,
                },
            ):
                return
            sent = 0
            with open(fpath, "rb") as file_obj:
                while True:
                    chunk = file_obj.read(chunk_size)
                    if not chunk:
                        break
                    if not self.send(
                        MsgType.FILE_PULL_CHUNK,
                        {"transfer_id": transfer_id, "offset": sent},
                        chunk,
                    ):
                        raise ConnectionError("Соединение закрыто")
                    sent += len(chunk)
            self.send(
                MsgType.FILE_PULL_END,
                {"transfer_id": transfer_id, "ok": True},
            )
        except Exception as e:
            logger.warning("File pull %s failed: %s", fpath, e)
            self.send(
                MsgType.FILE_PULL_END,
                {"transfer_id": transfer_id, "ok": False, "error": str(e)},
            )

    def _handle_power_action(self, action: str) -> None:
        peer_ip = self.addr[0]
        is_local = peer_ip in ("127.0.0.1", "::1")
        if is_local and self.agent.config.safe_power_localhost:
            self.agent.signals.power_simulated.emit(action)
            return

        try:
            if action == "shutdown":
                subprocess.Popen(["shutdown", "/s", "/t", "5"])
            elif action == "reboot":
                subprocess.Popen(["shutdown", "/r", "/t", "5"])
            elif action == "logout":
                subprocess.Popen(["shutdown", "/l"])
            elif action == "lock_session":
                import ctypes
                ctypes.windll.user32.LockWorkStation()
            elif action == "sleep":
                subprocess.Popen(["rundll32.exe", "powrprof.dll,SetSuspendState", "0,1,0"])
        except Exception:
            pass


class StudentAgent:
    """Main controller for the Student PC service + GUI overlays."""

    def __init__(self, config_manager: ConfigManager):
        self.config_manager = config_manager
        self.capturer = ScreenCapturer()
        self.input_engine = DualCursorInputEngine()
        self.signals = StudentSignals()

        self.is_locked = False
        self.is_demo_active = False
        self.is_cursor_active = False

        self._sessions: List[ClientSession] = []
        self._sessions_lock = threading.Lock()
        self._server_sock: Optional[socket.socket] = None
        self._accept_thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()
        self._discovery: Optional[DiscoveryResponder] = None
        self._reverse_stop = threading.Event()
        self._reverse_thread: Optional[threading.Thread] = None
        self._reverse_session: Optional[ClientSession] = None

        # GUI overlays (created on Qt main thread)
        self.cursor_overlay = TeacherCursorOverlay()
        self.lock_overlay = LockScreenOverlay(
            allow_emergency=self.config.allow_emergency_unlock,
            pin=self.config.emergency_unlock_pin,
        )
        self.demo_window = DemoViewerWindow()
        self._msg_dialogs: List[TeacherMessageDialog] = []

        self._connect_signals()

    @property
    def config(self) -> AppConfig:
        return self.config_manager.config

    def _connect_signals(self) -> None:
        self.signals.cursor_state.connect(self._on_cursor_state)
        self.signals.cursor_click_visual.connect(self._on_cursor_click_visual)
        self.signals.lock_changed.connect(self._on_lock_changed)
        self.signals.demo_started.connect(self._on_demo_started)
        self.signals.demo_frame.connect(self._on_demo_frame)
        self.signals.demo_stopped.connect(self._on_demo_stopped)
        self.signals.message_received.connect(self._on_message_received)
        self.signals.power_simulated.connect(self._on_power_simulated)
        self.lock_overlay.emergency_unlocked.connect(self._on_emergency_unlocked)

    def _on_cursor_state(self, state: dict) -> None:
        active = state.get("active", True)
        visible = state.get("visible", True)
        self.is_cursor_active = bool(active)
        self.cursor_overlay.configure(
            color=state.get("color"),
            label=state.get("label"),
            size=state.get("size"),
            laser_only=state.get("laser_only"),
            show_ripple=state.get("show_ripple"),
        )
        if active and visible:
            if "x" in state and "y" in state:
                self.cursor_overlay.move_cursor(int(state["x"]), int(state["y"]))
            else:
                self.cursor_overlay.show()
        else:
            self.cursor_overlay.hide()

    def _on_cursor_click_visual(self, tx: int, ty: int, button: str) -> None:
        self.cursor_overlay.move_cursor(tx, ty)
        self.cursor_overlay.trigger_click_ripple(button)

    def _on_lock_changed(self, locked: bool, msg: str) -> None:
        if locked:
            self.lock_overlay.lock(msg)
        else:
            self.lock_overlay.unlock()

    def _on_emergency_unlocked(self) -> None:
        self.is_locked = False

    def _on_demo_started(self, fullscreen: bool) -> None:
        self.demo_window.start_demo(fullscreen)

    def _on_demo_frame(self, jpeg_bytes: bytes) -> None:
        self.demo_window.update_frame(jpeg_bytes)

    def _on_demo_stopped(self) -> None:
        self.demo_window.stop_demo()

    def _on_message_received(self, title: str, text: str) -> None:
        dlg = TeacherMessageDialog(title, text)
        dlg.show()
        dlg.raise_()
        dlg.activateWindow()
        self._msg_dialogs = [d for d in self._msg_dialogs if d.isVisible()]
        self._msg_dialogs.append(dlg)

    def _on_power_simulated(self, action: str) -> None:
        names = {
            "shutdown": "Выключение ПК",
            "reboot": "Перезагрузка ПК",
            "logout": "Выход из сеанса",
            "lock_session": "Блокировка Windows",
            "sleep": "Спящий режим",
        }
        dlg = TeacherMessageDialog(
            "Защита локального режима (Питание)",
            f"Получена команда: «{names.get(action, action)}».\n\n"
            "Команда не выполнена, так как включена защита от выключения "
            "при локальном тестировании (127.0.0.1).",
        )
        dlg.show()
        self._msg_dialogs.append(dlg)

    def register_session(self, session: ClientSession) -> None:
        with self._sessions_lock:
            self._sessions.append(session)
            count = len(self._sessions)
        self.signals.connection_changed.emit(count)

    def unregister_session(self, session: ClientSession) -> None:
        with self._sessions_lock:
            if session in self._sessions:
                self._sessions.remove(session)
            count = len(self._sessions)
        self.signals.connection_changed.emit(count)
        if count == 0:
            # Hide active classroom overlays if all teachers disconnected
            self.signals.cursor_state.emit({"active": False, "visible": False})
            self.signals.demo_stopped.emit()
            if self.config.unlock_on_disconnect and self.is_locked:
                self.is_locked = False
                self.signals.lock_changed.emit(False, "")

    def start(self) -> bool:
        if self._accept_thread and self._accept_thread.is_alive():
            return True
        self._stop_event.clear()
        try:
            srv = net.create_listener(
                "0.0.0.0", self.config.listen_port, backlog=16
            )
            self._server_sock = srv
        except OSError as e:
            logger.error("Cannot bind student TCP port %s: %s", self.config.listen_port, e)
            return False

        self._accept_thread = threading.Thread(
            target=self._accept_loop, daemon=True, name="StudentAcceptLoop"
        )
        self._accept_thread.start()
        logger.info(
            "Student agent listening on TCP %s, UDP %s",
            self.config.listen_port,
            self.config.discovery_port,
        )

        self._discovery = DiscoveryResponder(
            discovery_port=self.config.discovery_port,
            tcp_port=self.config.listen_port,
        )
        self._discovery.start()

        return True

    def connect_to_teacher(self, host: str, port: int) -> None:
        """Starts a reverse connection loop from Student -> Teacher (works through switches/NAT)."""
        self.disconnect_teacher()
        host = host.strip()
        if not host:
            return
        self._reverse_stop.clear()
        self._reverse_thread = threading.Thread(
            target=self._reverse_loop,
            args=(host, int(port)),
            daemon=True,
            name="StudentReverseConnect",
        )
        self._reverse_thread.start()

    def disconnect_teacher(self) -> None:
        self._reverse_stop.set()
        if self._reverse_session:
            self._reverse_session.close()
            self._reverse_session = None
        if (
            self._reverse_thread
            and self._reverse_thread.is_alive()
            and threading.current_thread() is not self._reverse_thread
        ):
            self._reverse_thread.join(timeout=1.5)
        self.signals.reverse_status_changed.emit(False, "Отключено")

    def _reverse_loop(self, host: str, port: int) -> None:
        while not self._reverse_stop.is_set() and not self._stop_event.is_set():
            self.signals.reverse_status_changed.emit(
                False, f"Подключение к {host}:{port}..."
            )
            done_evt = threading.Event()
            try:
                sock = net.create_connection(host, port, 4.0)
                sess = ClientSession(
                    sock,
                    (host, port),
                    self,
                    is_reverse=True,
                    on_reverse_end=done_evt.set,
                )
                self._reverse_session = sess
                sess.start()
                while not done_evt.is_set() and not self._reverse_stop.is_set():
                    done_evt.wait(0.3)
                if self._reverse_stop.is_set():
                    sess.close()
                    break
            except Exception as e:
                self.signals.reverse_status_changed.emit(
                    False, f"Не удалось подключиться к {host}:{port} ({e})"
                )

            for _ in range(30):
                if self._reverse_stop.is_set() or self._stop_event.is_set():
                    break
                time.sleep(0.1)

    def stop(self) -> None:
        self._stop_event.set()
        self.disconnect_teacher()
        if self._discovery:
            self._discovery.stop()
        if (
            self._accept_thread
            and self._accept_thread.is_alive()
            and threading.current_thread() is not self._accept_thread
        ):
            self._accept_thread.join(timeout=1.5)
        if self._server_sock:
            net.close(self._server_sock)
            self._server_sock = None
        with self._sessions_lock:
            sessions = list(self._sessions)
            self._sessions.clear()
        for s in sessions:
            s.close()
        for s in sessions:
            if s.is_alive():
                s.join(timeout=1.0)
        self.cursor_overlay.hide()
        self.lock_overlay.unlock()
        self.demo_window.stop_demo()

    def restart(self) -> bool:
        """Rebinds TCP/UDP listeners after port changes in the configurator."""
        self.stop()
        return self.start()

    def _accept_loop(self) -> None:
        while not self._stop_event.is_set() and self._server_sock:
            try:
                conn = net.accept(self._server_sock)
                if conn is None:
                    net.poll_sleep()
                    continue
                addr = net.peer_addr(conn)
                session = ClientSession(conn, addr, self)
                session.start()
            except OSError:
                break
            except Exception:
                continue
