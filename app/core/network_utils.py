"""
Windows LAN interface inspection, Windows Firewall helper, and network diagnostics.
"""

import ctypes
import ctypes.wintypes as wt
import ipaddress
import os
import socket
import subprocess
import sys
from dataclasses import dataclass
from typing import List, Tuple


VIRTUAL_KEYWORDS = (
    "vmware",
    "virtualbox",
    "vbox",
    "hyper-v",
    "vethernet",
    "loopback",
    "tap-",
    "tun",
    "zerotier",
    "hamachi",
    "radmin",
    "wsl",
)


@dataclass
class LanInterface:
    ip: str
    mask: str
    broadcast: str
    network_cidr: str
    description: str
    is_virtual: bool


class _MIB_IPADDRROW(ctypes.Structure):
    _fields_ = [
        ("dwAddr", ctypes.c_uint32),
        ("dwIndex", ctypes.c_uint32),
        ("dwMask", ctypes.c_uint32),
        ("dwBCastAddr", ctypes.c_uint32),
        ("dwReasmSize", ctypes.c_uint32),
        ("unused1", ctypes.c_uint16),
        ("wType", ctypes.c_uint16),
    ]


class _MIB_IFROW(ctypes.Structure):
    _fields_ = [
        ("wszName", ctypes.c_wchar * 256),
        ("dwIndex", ctypes.c_uint32),
        ("dwType", ctypes.c_uint32),
        ("dwMtu", ctypes.c_uint32),
        ("dwSpeed", ctypes.c_uint32),
        ("dwPhysAddrLen", ctypes.c_uint32),
        ("bPhysAddr", ctypes.c_ubyte * 8),
        ("dwAdminStatus", ctypes.c_uint32),
        ("dwOperStatus", ctypes.c_uint32),
        ("dwLastChange", ctypes.c_uint32),
        ("dwInOctets", ctypes.c_uint32),
        ("dwInUcastPkts", ctypes.c_uint32),
        ("dwInNUcastPkts", ctypes.c_uint32),
        ("dwInDiscards", ctypes.c_uint32),
        ("dwInErrors", ctypes.c_uint32),
        ("dwInUnknownProtos", ctypes.c_uint32),
        ("dwOutOctets", ctypes.c_uint32),
        ("dwOutUcastPkts", ctypes.c_uint32),
        ("dwOutNUcastPkts", ctypes.c_uint32),
        ("dwOutDiscards", ctypes.c_uint32),
        ("dwOutErrors", ctypes.c_uint32),
        ("dwOutQLen", ctypes.c_uint32),
        ("dwDescrLen", ctypes.c_uint32),
        ("bDescr", ctypes.c_char * 256),
    ]


def get_lan_interfaces() -> List[LanInterface]:
    """Enumerate active IPv4 interfaces on Windows using iphlpapi (locale-independent)."""
    results: List[LanInterface] = []
    try:
        iphlpapi = ctypes.WinDLL("iphlpapi")
        sz = wt.DWORD(0)
        iphlpapi.GetIpAddrTable(None, ctypes.byref(sz), False)
        if sz.value <= 4:
            return results
        buf = (ctypes.c_ubyte * sz.value)()
        if iphlpapi.GetIpAddrTable(buf, ctypes.byref(sz), False) != 0:
            return results
        count = ctypes.cast(buf, ctypes.POINTER(wt.DWORD)).contents.value
        rows = ctypes.cast(
            ctypes.addressof(buf) + 4, ctypes.POINTER(_MIB_IPADDRROW * count)
        ).contents

        for row in rows:
            ip = socket.inet_ntoa(row.dwAddr.to_bytes(4, "little"))
            mask = socket.inet_ntoa(row.dwMask.to_bytes(4, "little"))
            if ip.startswith("127.") or ip == "0.0.0.0":
                continue

            desc = ""
            try:
                ifrow = _MIB_IFROW()
                ifrow.dwIndex = row.dwIndex
                if iphlpapi.GetIfEntry(ctypes.byref(ifrow)) == 0:
                    dlen = min(255, int(ifrow.dwDescrLen))
                    desc = bytes(ifrow.bDescr[:dlen]).decode("cp1251", errors="ignore").strip("\x00 ")
            except Exception:
                pass

            try:
                net = ipaddress.IPv4Network(f"{ip}/{mask}", strict=False)
                bcast = str(net.broadcast_address)
                cidr = str(net)
            except Exception:
                bcast = "255.255.255.255"
                cidr = f"{ip}/24"

            low_desc = desc.lower()
            is_virtual = ip.startswith("169.254.") or any(k in low_desc for k in VIRTUAL_KEYWORDS)
            results.append(
                LanInterface(
                    ip=ip,
                    mask=mask,
                    broadcast=bcast,
                    network_cidr=cidr,
                    description=desc or "Сетевой адаптер",
                    is_virtual=is_virtual,
                )
            )
    except Exception:
        pass

    # Real physical/Wi-Fi interfaces first
    results.sort(key=lambda x: (x.is_virtual, x.ip))
    return results


def open_windows_firewall_ports(
    tcp_ports: Tuple[int, ...] = (11100, 11102),
    udp_ports: Tuple[int, ...] = (11101,),
    app_name: str = "VeyonDualCursor",
) -> Tuple[bool, str]:
    """
    Triggers an elevated PowerShell command (UAC prompt) to add Windows Firewall
    allow rules for Veyon TCP/UDP ports and the current executable.
    """
    tcp_list = ",".join(str(p) for p in tcp_ports)
    udp_list = ",".join(str(p) for p in udp_ports)
    exe_path = sys.executable if getattr(sys, "frozen", False) else ""

    cmds = [
        f"Remove-NetFirewallRule -DisplayName '{app_name}*' -ErrorAction SilentlyContinue",
        f"New-NetFirewallRule -DisplayName '{app_name} TCP In' -Direction Inbound -Protocol TCP -LocalPort {tcp_list} -Action Allow -Profile Any",
        f"New-NetFirewallRule -DisplayName '{app_name} UDP In' -Direction Inbound -Protocol UDP -LocalPort {udp_list} -Action Allow -Profile Any",
    ]
    if exe_path and os.path.isfile(exe_path):
        safe_exe = exe_path.replace("'", "''")
        cmds.append(
            f"New-NetFirewallRule -DisplayName '{app_name} App' -Direction Inbound -Program '{safe_exe}' -Action Allow -Profile Any"
        )

    ps_cmd = "; ".join(cmds)
    try:
        rc = ctypes.windll.shell32.ShellExecuteW(
            None,
            "runas",
            "powershell.exe",
            f'-NoProfile -ExecutionPolicy Bypass -Command "{ps_cmd}"',
            None,
            0,
        )
        if rc > 32:
            return True, "Запрос прав администратора отправлен. После подтверждения UAC порты будут открыты."
        return False, f"Не удалось запустить повышение прав (код {rc})."
    except Exception as e:
        return False, str(e)


def diagnose_host(target_ip: str, tcp_port: int = 11100, discovery_port: int = 11101) -> str:
    """Runs multi-step LAN diagnostics and returns a detailed Russian report."""
    lines: List[str] = [f"=== Диагностика подключения к {target_ip}:{tcp_port} ===\n"]

    ifaces = get_lan_interfaces()
    real_ifaces = [i for i in ifaces if not i.is_virtual]
    lines.append("1. Локальные сетевые интерфейсы этого ПК:")
    if not ifaces:
        lines.append("   • Активных IPv4-адаптеров не обнаружено.")
    for i in ifaces:
        tag = "[Виртуальный]" if i.is_virtual else "[Основная сеть]"
        lines.append(f"   • {tag} {i.ip} ({i.network_cidr}) — {i.description}")

    # Check subnet match
    try:
        target_addr = ipaddress.IPv4Address(target_ip.strip())
        same_subnet = any(
            target_addr in ipaddress.IPv4Network(i.network_cidr, strict=False)
            for i in real_ifaces
        )
        if real_ifaces and not same_subnet and not target_ip.startswith("127."):
            lines.append(
                "\n⚠ ВНИМАНИЕ: Целевой IP находится в ДРУГОЙ подсети!\n"
                "   Если ПК ученика подключён через второй роутер/свитч (в порт WAN),\n"
                "   он создаёт отдельную подсеть (NAT), и учитель не сможет подключиться напрямую.\n"
                "   РЕШЕНИЯ:\n"
                "   а) Переткните кабель от главного роутера из порта WAN в порт LAN на втором устройстве (и отключите на нём DHCP),\n"
                "   б) ИЛИ на ПК ученика в VeyonStudent нажмите «Подключиться к Учителю» (обратное подключение на порт 11102)."
            )
    except Exception:
        pass

    # Ping test
    lines.append("\n2. Проверка Ping (ICMP):")
    try:
        res = subprocess.run(
            ["ping", "-n", "1", "-w", "1000", target_ip],
            capture_output=True,
            text=True,
            encoding="cp866",
            errors="ignore",
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        if res.returncode == 0:
            lines.append("   ✔ Ping успешен (узел виден по сети).")
        else:
            lines.append(
                "   ✖ Ping не прошёл (узел недоступен или ICMP заблокирован брандмауэром Windows / свитчем)."
            )
    except Exception as e:
        lines.append(f"   Ошибка ping: {e}")

    # TCP port test
    lines.append(f"\n3. Проверка TCP порта {tcp_port} (агент ученика):")
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.settimeout(2.0)
            err = s.connect_ex((target_ip, int(tcp_port)))
        if err == 0:
            lines.append(f"   ✔ Порт {tcp_port} ОТКРЫТ! Подключение возможно.")
        elif err in (10061, 111):  # WSAECONNREFUSED
            lines.append(
                f"   ✖ Соединение отклонено (порт {tcp_port} закрыт).\n"
                "     → На компьютере ученика не запущен VeyonStudent (или указан другой порт)."
            )
        elif err in (10060, 10051, 10065):  # Timeout / Unreachable
            lines.append(
                f"   ✖ Таймаут соединения (код {err}).\n"
                "     → Чаще всего это Брандмауэр Windows на ПК ученика (сеть «Общедоступная»)\n"
                "       или изолированный порт / двойной NAT на свитче/роутере.\n"
                "     → Нажмите «Открыть порты в Брандмауэре» на ПК ученика ИЛИ\n"
                "       используйте «Подключиться к Учителю» со стороны ученика!"
            )
        else:
            lines.append(f"   ✖ Ошибка сокета: код {err}")
    except Exception as e:
        lines.append(f"   ✖ Ошибка: {e}")

    # UDP discovery probe
    lines.append(f"\n4. Проверка UDP автопоиска (порт {discovery_port}):")
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as us:
            us.settimeout(1.2)
            us.sendto(b"VEYON_DUAL_DISCOVER_V1", (target_ip, int(discovery_port)))
            data, _ = us.recvfrom(2048)
            lines.append(f"   ✔ Агент ответил по UDP: {data.decode('utf-8', errors='ignore')}")
    except socket.timeout:
        lines.append(
            f"   ✖ Нет ответа по UDP {discovery_port} (UDP заблокирован брандмауэром или другой подсетью)."
        )
    except Exception as e:
        lines.append(f"   ✖ Ошибка UDP: {e}")

    return "\n".join(lines)
