"""
LAN auto-discovery (multi-interface UDP broadcast + parallel TCP subnet sweep)
and Wake-on-LAN utilities.
"""

import getpass
import ipaddress
import platform
import socket
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from typing import Dict, List, Optional

from core import native
from core.network_utils import get_lan_interfaces
from core.protocol import MsgType, recv_packet

_NATIVE = native.get()

DISCOVERY_MAGIC = _NATIVE.DISCOVERY_MAGIC
DISCOVERY_REPLY_MAGIC = _NATIVE.DISCOVERY_REPLY_MAGIC


def get_local_mac() -> str:
    mac_int = uuid.getnode()
    return ":".join(f"{(mac_int >> ele) & 0xFF:02X}" for ele in range(40, -1, -8))


def send_wake_on_lan(mac_address: str, broadcast_ip: str = "255.255.255.255", port: int = 9) -> bool:
    cleaned = mac_address.replace(":", "").replace("-", "").replace(".", "").strip()
    if len(cleaned) != 12:
        return False
    try:
        mac_bytes = bytes.fromhex(cleaned)
    except ValueError:
        return False
    magic_packet = b"\xff" * 6 + mac_bytes * 16
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        s.sendto(magic_packet, (broadcast_ip, port))
        for iface in get_lan_interfaces():
            if not iface.is_virtual:
                try:
                    s.sendto(magic_packet, (iface.broadcast, port))
                except OSError:
                    pass
    return True


class DiscoveryResponder:
    """Runs on the Student PC to answer LAN discovery broadcasts from Master."""

    def __init__(self, discovery_port: int, tcp_port: int, agent_name: str = ""):
        self.discovery_port = discovery_port
        self.tcp_port = tcp_port
        self.agent_name = agent_name or socket.gethostname()
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._sock: Optional[socket.socket] = None

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run, daemon=True, name="DiscoveryResponder")
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        if self._sock:
            try:
                self._sock.close()
            except Exception:
                pass

    def _run(self) -> None:
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            sock.bind(("0.0.0.0", self.discovery_port))
            sock.settimeout(0.8)
            self._sock = sock
        except Exception:
            return

        while not self._stop_event.is_set():
            try:
                data, addr = sock.recvfrom(2048)
                msg = data.decode("utf-8", errors="ignore").strip()
                if msg == DISCOVERY_MAGIC:
                    reply_text = _NATIVE.build_discovery_reply(
                        self.agent_name,
                        getpass.getuser(),
                        self.tcp_port,
                        get_local_mac(),
                        f"{platform.system()} {platform.release()}",
                    )
                    sock.sendto(reply_text.encode("utf-8"), addr)
            except socket.timeout:
                continue
            except OSError:
                break
            except Exception:
                continue


def _probe_tcp_student(ip: str, tcp_port: int, timeout: float = 0.3) -> Optional[Dict]:
    """Probes a single IP:port for a Veyon DualCursor Student Agent."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.settimeout(timeout)
            if s.connect_ex((ip, tcp_port)) != 0:
                return None
            s.settimeout(1.0)
            pkt = recv_packet(s)
            if not pkt or pkt[0] != MsgType.AUTH_CHALLENGE:
                return None
            _, hdr, _ = pkt
            return {
                "host": ip,
                "tcp_port": tcp_port,
                "hostname": hdr.get("hostname", ip),
                "username": hdr.get("username", ""),
                "mac": hdr.get("mac", ""),
                "os": hdr.get("os", ""),
                "via": "TCP",
            }
    except Exception:
        return None


def discover_students(
    discovery_port: int,
    tcp_port: int = 11100,
    timeout: float = 1.4,
    include_tcp_sweep: bool = True,
) -> List[Dict]:
    """
    Finds Student Agents on the LAN using:
      1) Multi-interface UDP broadcasts (directed + 255.255.255.255 + 127.0.0.1)
      2) Fast parallel TCP sweep across real /24 LAN subnets (works even when UDP
         broadcasts are dropped by switches/routers).
    """
    found: Dict[str, Dict] = {}
    ifaces = get_lan_interfaces()
    real_ifaces = [i for i in ifaces if not i.is_virtual]

    # 1. Multi-interface UDP broadcasts
    def _udp_probe_on_ip(bind_ip: str, targets: List[str]) -> None:
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
                sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
                sock.settimeout(0.25)
                if bind_ip:
                    sock.bind((bind_ip, 0))
                payload = DISCOVERY_MAGIC.encode("utf-8")
                for t in targets:
                    try:
                        sock.sendto(payload, (t, discovery_port))
                    except OSError:
                        pass
                deadline = time.monotonic() + min(1.0, timeout)
                while time.monotonic() < deadline:
                    try:
                        data, addr = sock.recvfrom(4096)
                        text = data.decode("utf-8", errors="ignore")
                        parsed = _NATIVE.parse_discovery_reply(text)
                        if not parsed:
                            continue
                        hostname, username, tcp_port, mac, os_name = parsed
                        info = {
                            "magic": DISCOVERY_REPLY_MAGIC,
                            "hostname": hostname,
                            "username": username,
                            "tcp_port": tcp_port,
                            "mac": mac,
                            "os": os_name,
                        }
                        host_ip = addr[0]
                        key = f"{host_ip}:{info.get('tcp_port')}"
                        info["host"] = host_ip
                        info["via"] = "UDP"
                        found[key] = info
                    except socket.timeout:
                        continue
                    except Exception:
                        continue
        except Exception:
            pass

    udp_threads: List[threading.Thread] = []
    t_local = threading.Thread(
        target=_udp_probe_on_ip, args=("", ["127.0.0.1", "255.255.255.255"]), daemon=True
    )
    t_local.start()
    udp_threads.append(t_local)

    for iface in real_ifaces:
        th = threading.Thread(
            target=_udp_probe_on_ip,
            args=(iface.ip, [iface.broadcast, "255.255.255.255"]),
            daemon=True,
        )
        th.start()
        udp_threads.append(th)

    for th in udp_threads:
        th.join(timeout=timeout + 0.3)

    # 2. Fast parallel TCP sweep across real /24 subnets
    if include_tcp_sweep:
        candidates: List[str] = ["127.0.0.1"]
        seen_ips = {"127.0.0.1"}
        for iface in real_ifaces:
            try:
                net = ipaddress.IPv4Network(iface.network_cidr, strict=False)
                if net.num_addresses <= 512:
                    for host in net.hosts():
                        hs = str(host)
                        if hs not in seen_ips:
                            seen_ips.add(hs)
                            candidates.append(hs)
            except Exception:
                pass

        # Remove IPs already found via UDP
        already_hosts = {v["host"] for v in found.values()}
        to_scan = [ip for ip in candidates if ip not in already_hosts]

        if to_scan:
            with ThreadPoolExecutor(max_workers=64) as pool:
                for res in pool.map(lambda ip: _probe_tcp_student(ip, tcp_port, 0.25), to_scan):
                    if res:
                        key = f"{res['host']}:{res['tcp_port']}"
                        found[key] = res

    return list(found.values())
