"""Minimal dependency-free Ethernet/IPv4/TCP/UDP PCAP writer."""

from __future__ import annotations

import ipaddress
import struct
from pathlib import Path


def _checksum(data: bytes) -> int:
    if len(data) % 2:
        data += b"\x00"
    total = sum(struct.unpack(f"!{len(data) // 2}H", data))
    while total >> 16:
        total = (total & 0xFFFF) + (total >> 16)
    return (~total) & 0xFFFF


def _ip_bytes(address: str) -> bytes:
    return ipaddress.ip_address(address).packed


def _ethernet(payload: bytes, ethertype: int = 0x0800) -> bytes:
    return bytes.fromhex("020000000002020000000001") + struct.pack("!H", ethertype) + payload


def _ipv4(src: str, dst: str, protocol: int, payload: bytes, identification: int) -> bytes:
    src_bytes, dst_bytes = _ip_bytes(src), _ip_bytes(dst)
    base = struct.pack(
        "!BBHHHBBH4s4s", 0x45, 0, 20 + len(payload), identification & 0xFFFF,
        0x4000, 64, protocol, 0, src_bytes, dst_bytes,
    )
    header = base[:10] + struct.pack("!H", _checksum(base)) + base[12:]
    return header + payload


def tcp_packet(src: str, dst: str, sport: int, dport: int, payload: bytes, sequence: int) -> bytes:
    src_bytes, dst_bytes = _ip_bytes(src), _ip_bytes(dst)
    offset_flags = (5 << 12) | 0x018
    base = struct.pack("!HHIIHHHH", sport, dport, sequence, 1, offset_flags, 8192, 0, 0)
    pseudo = src_bytes + dst_bytes + struct.pack("!BBH", 0, 6, len(base) + len(payload))
    checksum = _checksum(pseudo + base + payload)
    segment = base[:16] + struct.pack("!H", checksum) + base[18:] + payload
    return _ethernet(_ipv4(src, dst, 6, segment, sequence))


def udp_packet(src: str, dst: str, sport: int, dport: int, payload: bytes, sequence: int) -> bytes:
    src_bytes, dst_bytes = _ip_bytes(src), _ip_bytes(dst)
    length = 8 + len(payload)
    base = struct.pack("!HHHH", sport, dport, length, 0)
    pseudo = src_bytes + dst_bytes + struct.pack("!BBH", 0, 17, length)
    checksum = _checksum(pseudo + base + payload) or 0xFFFF
    datagram = base[:6] + struct.pack("!H", checksum) + payload
    return _ethernet(_ipv4(src, dst, 17, datagram, sequence))


def modbus_request(transaction: int, unit_id: int, function: int, address: int, value: int) -> bytes:
    pdu = struct.pack("!BHH", function, address, value)
    return struct.pack("!HHHB", transaction, 0, len(pdu) + 1, unit_id) + pdu


def modbus_read_response(transaction: int, unit_id: int, value: int) -> bytes:
    pdu = struct.pack("!BBH", 3, 2, value)
    return struct.pack("!HHHB", transaction, 0, len(pdu) + 1, unit_id) + pdu


class PcapWriter:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.handle = self.path.open("wb")
        self.handle.write(struct.pack("<IHHIIII", 0xA1B2C3D4, 2, 4, 0, 0, 65535, 1))

    def write(self, timestamp: float, packet: bytes) -> None:
        seconds = int(timestamp)
        microseconds = int(round((timestamp - seconds) * 1_000_000))
        self.handle.write(struct.pack("<IIII", seconds, microseconds, len(packet), len(packet)))
        self.handle.write(packet)

    def close(self) -> None:
        self.handle.close()

    def __enter__(self) -> "PcapWriter":
        return self

    def __exit__(self, *_: object) -> None:
        self.close()
