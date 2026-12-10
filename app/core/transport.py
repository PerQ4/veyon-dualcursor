"""Transport facade for the future Rust socket migration.

Current PyQt code still uses Python `socket.socket`. New code and the eventual
Rust agent can use these classes without changing the packet protocol.
"""

from core import native

PacketSocket = native.PACKET_SOCKET
PacketListener = native.PACKET_LISTENER
HAS_NATIVE_TRANSPORT = native.HAS_NATIVE_TRANSPORT

__all__ = ["PacketSocket", "PacketListener", "HAS_NATIVE_TRANSPORT"]
