"""Native TCP transport facade.

The Rust `PacketSocket`/`PacketListener` are required; there is no Python
socket fallback in this release.
"""

import time
from typing import Any, Optional, Tuple

from core.transport import HAS_NATIVE_TRANSPORT, PacketListener, PacketSocket

if not HAS_NATIVE_TRANSPORT:
    raise RuntimeError("Native packet transport is not available")


def create_connection(host: str, port: int, timeout: float = 4.0) -> Any:
    return PacketSocket.connect(host, int(port), max(1, int(timeout * 1000)))


def create_listener(host: str, port: int, backlog: int = 32, poll_timeout: float = 0.8) -> Any:
    listener = PacketListener(host, int(port))
    listener.set_nonblocking(True)
    return listener


def accept(listener: Any) -> Optional[Any]:
    return listener.accept_nowait()


def peer_addr(sock: Any) -> Tuple[str, int]:
    address = sock.peer_addr()
    if not address:
        return "", 0
    host, port = address.rsplit(":", 1)
    return host.strip("[]"), int(port)


def set_timeout(sock: Any, seconds: Optional[float]) -> None:
    sock.set_timeout(None if seconds is None else max(1, int(seconds * 1000)))


def configure(sock: Any) -> None:
    sock.set_nodelay(True)
    sock.set_keepalive(True)


def shutdown(sock: Any) -> None:
    try:
        sock.shutdown()
    except OSError:
        pass


def close(sock: Any) -> None:
    try:
        sock.close()
    except OSError:
        pass


def poll_sleep() -> None:
    time.sleep(0.05)
