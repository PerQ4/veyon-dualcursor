"""Transport facade for the required native Rust sockets.

The PyQt application uses these classes through `core.net`; the transport is
required and has no Python socket fallback.
"""

from core import native

PacketSocket = native.PACKET_SOCKET
PacketListener = native.PACKET_LISTENER
HAS_NATIVE_TRANSPORT = native.HAS_NATIVE_TRANSPORT

__all__ = ["PacketSocket", "PacketListener", "HAS_NATIVE_TRANSPORT"]
