"""Controlled live Modbus scenarios and evidence packaging for the isolated lab."""

from __future__ import annotations

import csv
import hashlib
import ipaddress
import json
import signal
import shutil
import socket
import struct
import subprocess
import threading
import time
import zipfile
from datetime import datetime, timezone
from pathlib import Path


TARGET_IP = "10.20.10.10"
TARGET_PORT = 5020
SOURCE_IP = "10.20.0.20"
CAPTURE_INTERFACE = "eth1"
UNIT_ID = 1
LIVE_LOCK = threading.Lock()
TELEMETRY_ATTACK_SECONDS = 25


class LiveLabError(RuntimeError):
    pass


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def receive_exact(sock: socket.socket, size: int) -> bytes:
    data = bytearray()
    while len(data) < size:
        chunk = sock.recv(size - len(data))
        if not chunk:
            raise LiveLabError("Modbus connection closed before the complete response arrived")
        data.extend(chunk)
    return bytes(data)


def modbus_exchange(function_code: int, payload: bytes) -> bytes:
    transaction_id = time.time_ns() & 0xFFFF
    pdu = bytes([function_code]) + payload
    request = struct.pack(">HHHB", transaction_id, 0, len(pdu) + 1, UNIT_ID) + pdu
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(3)
        sock.bind((SOURCE_IP, 0))
        sock.connect((TARGET_IP, TARGET_PORT))
        sock.sendall(request)
        header = receive_exact(sock, 7)
        response_id, protocol_id, length, unit_id = struct.unpack(">HHHB", header)
        response = receive_exact(sock, length - 1)

    if response_id != transaction_id or protocol_id != 0 or unit_id != UNIT_ID:
        raise LiveLabError("Invalid Modbus response header")
    if not response or response[0] & 0x80:
        code = response[1] if len(response) > 1 else "unknown"
        raise LiveLabError(f"Modbus exception response: {code}")
    if response[0] != function_code:
        raise LiveLabError("Unexpected Modbus function in response")
    return response


def read_registers(address: int, count: int) -> list[int]:
    response = modbus_exchange(3, struct.pack(">HH", address, count))
    if len(response) != 2 + count * 2 or response[1] != count * 2:
        raise LiveLabError("Invalid register-read response length")
    return list(struct.unpack(">" + "H" * count, response[2:]))


def write_register(address: int, value: int) -> None:
    payload = struct.pack(">HH", address, value)
    response = modbus_exchange(6, payload)
    if response[1:] != payload:
        raise LiveLabError("Modbus write was not acknowledged")


def event(sequence: int, scenario: str, ground_truth: str, action: str, **fields: object) -> dict:
    return {
        "timestamp": utc_now(),
        "event_id": f"LIVE-{sequence:03d}",
        "event_type": "modbus",
        "scenario": scenario,
        "ground_truth": ground_truth,
        "action": action,
        "src_device": "KALI-SOC",
        "src_ip": SOURCE_IP,
        "dst_device": "SOC-GRID-OT",
        "dst_ip": TARGET_IP,
        "dst_port": TARGET_PORT,
        "unit_id": UNIT_ID,
        **fields,
    }


def start_capture(path: Path) -> subprocess.Popen:
    tcpdump = shutil.which("tcpdump")
    if not tcpdump:
        raise LiveLabError("tcpdump is not installed")
    process = subprocess.Popen(
        [
            "sudo",
            "-n",
            tcpdump,
            "-i",
            CAPTURE_INTERFACE,
            "-U",
            "-s",
            "0",
            "-w",
            str(path),
            "host",
            TARGET_IP,
            "and",
            "tcp",
            "port",
            str(TARGET_PORT),
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        text=True,
    )
    time.sleep(0.6)
    if process.poll() is not None:
        error = process.stderr.read().strip() if process.stderr else "capture failed"
        raise LiveLabError(error)
    return process


def stop_capture(process: subprocess.Popen) -> None:
    if process.poll() is None:
        process.send_signal(signal.SIGINT)
    try:
        process.communicate(timeout=5)
    except subprocess.TimeoutExpired:
        process.kill()
        process.communicate(timeout=2)


def write_json_lines(path: Path, records: list[dict]) -> None:
    path.write_text("".join(json.dumps(item, sort_keys=True) + "\n" for item in records), encoding="utf-8")


def write_labels(path: Path, records: list[dict]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=["event_id", "timestamp", "scenario", "ground_truth", "action"],
        )
        writer.writeheader()
        for item in records:
            writer.writerow({key: item[key] for key in writer.fieldnames})


def build_detections(records: list[dict]) -> list[dict]:
    rules = {
        "attack_abnormal_communication": ("SG-LIVE-001", "Abnormal Modbus source"),
        "attack_unauthorized_configuration": ("SG-LIVE-002", "Protected register changed"),
        "attack_unusual_telemetry": ("SG-LIVE-003", "Telemetry outside physical limits"),
    }
    detections = []
    for item in records:
        if item["scenario"] not in rules:
            continue
        rule_id, name = rules[item["scenario"]]
        detections.append(
            {
                "timestamp": item["timestamp"],
                "event_id": item["event_id"],
                "rule_id": rule_id,
                "name": name,
                "severity": "critical" if rule_id != "SG-LIVE-001" else "high",
                "scenario": item["scenario"],
                "src_ip": item["src_ip"],
                "dst_ip": item["dst_ip"],
            }
        )
    return detections


def write_manifest(directory: Path, names: list[str]) -> None:
    manifest = {}
    for name in names:
        payload = (directory / name).read_bytes()
        manifest[name] = {"sha256": hashlib.sha256(payload).hexdigest(), "bytes": len(payload)}
    (directory / "sha256_manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def write_import_guide(path: Path) -> None:
    path.write_text(
        "Smart Grid SOC live evidence bundle\n"
        "===================================\n\n"
        "Splunk:\n"
        "1. Add live_events.jsonl and live_detections.jsonl as JSON sources.\n"
        "2. Select Splunk's existing _json sourcetype and index smartgrid_events.\n"
        "3. Use the supplied siem/splunk searches and dashboard.\n\n"
        "Wazuh:\n"
        "1. Place live_events.jsonl on the monitored endpoint.\n"
        "2. Configure a localfile entry with log_format json.\n"
        "3. Load the supplied decoder and rules on the manager.\n\n"
        "Wireshark:\n"
        "Open smart_grid_live.pcap and filter: tcp.port == 5020\n\n"
        "Safety:\n"
        "This evidence was generated only against 10.20.10.10:5020 in the isolated lab.\n",
        encoding="utf-8",
    )


def build_bundle(directory: Path, project_root: Path) -> Path:
    bundle = directory / "smart-grid-live-evidence.zip"
    names = [
        "live_events.jsonl",
        "live_detections.jsonl",
        "ground_truth_labels.csv",
        "smart_grid_live.pcap",
        "run_metadata.json",
        "sha256_manifest.json",
        "README_IMPORT.txt",
    ]
    with zipfile.ZipFile(bundle, "w", zipfile.ZIP_DEFLATED) as archive:
        for name in names:
            archive.write(directory / name, name)
        for product in ("splunk", "wazuh"):
            source = project_root / "siem" / product
            for path in sorted(source.rglob("*")):
                if path.is_file():
                    archive.write(path, Path("siem") / product / path.relative_to(source))
    return bundle


def run_live_attacks(output_root: Path, project_root: Path) -> dict:
    if ipaddress.ip_address(TARGET_IP) != ipaddress.ip_address("10.20.10.10"):
        raise LiveLabError("Live target does not match the fixed isolated-lab endpoint")
    if not LIVE_LOCK.acquire(blocking=False):
        raise LiveLabError("A live attack run is already active")

    try:
        if output_root.exists():
            shutil.rmtree(output_root)
        output_root.mkdir(parents=True)
        pcap_path = output_root / "smart_grid_live.pcap"
        capture = start_capture(pcap_path)
        records = []
        try:
            baseline = read_registers(0, 6)
            records.append(
                event(1, "live_baseline", "normal", "read_holding_registers", address=0, count=6, values=baseline)
            )

            abnormal = read_registers(0, 2)
            records.append(
                event(
                    2,
                    "attack_abnormal_communication",
                    "attack",
                    "unapproved_modbus_read",
                    address=0,
                    count=2,
                    values=abnormal,
                    expected_source="10.20.0.10",
                )
            )

            write_register(30, 2450)
            changed = read_registers(30, 1)[0]
            records.append(
                event(
                    3,
                    "attack_unauthorized_configuration",
                    "attack",
                    "write_single_register",
                    address=30,
                    value=changed,
                    authorized=False,
                    change_ticket=None,
                )
            )
            write_register(30, 2300)

            write_register(20, 1)
            time.sleep(TELEMETRY_ATTACK_SECONDS)
            telemetry = read_registers(0, 6)
            records.append(
                event(
                    4,
                    "attack_unusual_telemetry",
                    "attack",
                    "telemetry_outlier",
                    voltage_v=telemetry[0] / 10,
                    frequency_hz=telemetry[1] / 100,
                    demand_kw=telemetry[2] / 10,
                    current_a=telemetry[3] / 100,
                    alarm=telemetry[5],
                )
            )
            write_register(20, 0)
            time.sleep(1.1)
            restored = read_registers(0, 6)
            records.append(
                event(5, "live_recovery", "normal", "restored_normal_operation", address=0, count=6, values=restored)
            )
        finally:
            for address, value in ((20, 0), (30, 2300)):
                try:
                    write_register(address, value)
                except (OSError, LiveLabError):
                    pass
            time.sleep(0.5)
            stop_capture(capture)

        if not pcap_path.exists() or pcap_path.stat().st_size <= 24:
            raise LiveLabError("Packet capture did not contain Modbus traffic")

        detections = build_detections(records)
        write_json_lines(output_root / "live_events.jsonl", records)
        write_json_lines(output_root / "live_detections.jsonl", detections)
        write_labels(output_root / "ground_truth_labels.csv", records)
        metadata = {
            "created_at": utc_now(),
            "target": f"{TARGET_IP}:{TARGET_PORT}",
            "source": SOURCE_IP,
            "capture_interface": CAPTURE_INTERFACE,
            "scenarios": sorted({item["scenario"] for item in records if item["ground_truth"] == "attack"}),
            "cleanup": {"register_20": 0, "register_30": 2300},
            "telemetry_attack_seconds": TELEMETRY_ATTACK_SECONDS,
        }
        (output_root / "run_metadata.json").write_text(
            json.dumps(metadata, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        write_import_guide(output_root / "README_IMPORT.txt")
        evidence_names = [
            "live_events.jsonl",
            "live_detections.jsonl",
            "ground_truth_labels.csv",
            "smart_grid_live.pcap",
            "run_metadata.json",
            "README_IMPORT.txt",
        ]
        write_manifest(output_root, evidence_names)
        bundle = build_bundle(output_root, project_root)
        return {
            "status": "complete",
            "events": len(records),
            "attack_events": sum(item["ground_truth"] == "attack" for item in records),
            "detections": len(detections),
            "pcap_bytes": pcap_path.stat().st_size,
            "bundle_bytes": bundle.stat().st_size,
            "download": "/api/live/download",
            "metadata": metadata,
        }
    finally:
        LIVE_LOCK.release()


def live_status(output_root: Path) -> dict:
    reachable = False
    message = "Modbus endpoint unavailable"
    try:
        with socket.create_connection((TARGET_IP, TARGET_PORT), timeout=0.8):
            reachable = True
            message = "Live Modbus endpoint ready"
    except OSError:
        pass
    bundle = output_root / "smart-grid-live-evidence.zip"
    return {
        "available": reachable,
        "message": message,
        "target": f"{TARGET_IP}:{TARGET_PORT}",
        "source": SOURCE_IP,
        "interface": CAPTURE_INTERFACE,
        "bundle_ready": bundle.exists(),
        "download": "/api/live/download" if bundle.exists() else None,
    }
