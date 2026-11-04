"""Deterministic smart-grid activity and attack evidence generator."""

from __future__ import annotations

import csv
import hashlib
import json
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .detector import run_detection
from .pcap import PcapWriter, modbus_read_response, modbus_request, tcp_packet, udp_packet


SCENARIOS = {
    "normal": ("normal", "Normal operations"),
    "attack_abnormal_communication": ("attack", "Abnormal device communication"),
    "attack_unauthorized_configuration": ("attack", "Unauthorized configuration change"),
    "attack_unusual_telemetry": ("attack", "Unusual telemetry values"),
}


class Simulation:
    def __init__(self, config: dict, output_dir: str | Path):
        self.config = config
        self.output_dir = Path(output_dir)
        self.random = random.Random(config["simulation"]["seed"])
        self.start = datetime.fromisoformat(
            config["simulation"]["start_time"].replace("Z", "+00:00")
        ).astimezone(timezone.utc)
        self.offset = 0.0
        self.sequence = 1000
        self.events: list[dict] = []
        self.packets: list[tuple[float, bytes]] = []

    def _time(self, advance: float = 0.25) -> tuple[str, float]:
        self.offset += advance
        moment = self.start + timedelta(seconds=self.offset)
        return moment.isoformat(timespec="milliseconds").replace("+00:00", "Z"), moment.timestamp()

    def _event(self, scenario: str, event_type: str, **fields: object) -> dict:
        timestamp, epoch = self._time()
        event = {
            "event_id": f"EVT-{len(self.events) + 1:04d}",
            "timestamp": timestamp,
            "epoch": epoch,
            "scenario": scenario,
            "ground_truth": SCENARIOS[scenario][0],
            "event_type": event_type,
            **fields,
        }
        self.events.append(event)
        return event

    def _tcp(self, event: dict, payload: bytes, sport: int, dport: int) -> None:
        self.sequence += 1
        packet = tcp_packet(
            event["src_ip"], event["dst_ip"], sport, dport, payload, self.sequence
        )
        self.packets.append((event["epoch"], packet))

    def _udp(self, event: dict, payload: bytes, sport: int, dport: int) -> None:
        self.sequence += 1
        packet = udp_packet(
            event["src_ip"], event["dst_ip"], sport, dport, payload, self.sequence
        )
        self.packets.append((event["epoch"], packet))

    def generate_normal(self) -> None:
        management = self.config["management"]
        substations = self.config["substations"]
        meters = self.config["meters"]
        telemetry_port = self.config["network"]["telemetry_port"]
        modbus_port = self.config["network"]["modbus_port"]

        self._event(
            "normal", "authentication", host=management["id"], src_ip=management["ip"],
            user="grid.operator", action="login", auth_result="success", protocol="local",
        )
        for cycle in range(self.config["simulation"]["normal_cycles"]):
            for meter_index, meter in enumerate(meters):
                voltage = round(229.0 + self.random.uniform(-4.0, 4.0), 2)
                demand = round(4.0 + meter_index * 1.5 + self.random.uniform(-0.8, 0.8), 2)
                event = self._event(
                    "normal", "telemetry", src_ip=meter["ip"], dst_ip=management["ip"],
                    src_device=meter["id"], dst_device=management["id"], protocol="SG-Telemetry/JSON",
                    src_port=31000 + meter_index, dst_port=telemetry_port,
                    voltage_v=voltage, demand_kw=demand, frequency_hz=round(50 + self.random.uniform(-0.04, 0.04), 3),
                    cycle=cycle + 1,
                )
                payload = json.dumps({
                    "meter": meter["id"], "voltage_v": voltage, "demand_kw": demand,
                    "frequency_hz": event["frequency_hz"], "cycle": cycle + 1,
                }, separators=(",", ":")).encode()
                self._udp(event, payload, event["src_port"], telemetry_port)

            for substation_index, substation in enumerate(substations):
                transaction = cycle * len(substations) + substation_index + 1
                source_port = 40000 + cycle * 10 + substation_index
                event = self._event(
                    "normal", "network", src_ip=management["ip"], dst_ip=substation["ip"],
                    src_device=management["id"], dst_device=substation["id"], protocol="Modbus/TCP",
                    src_port=source_port, dst_port=modbus_port, function_code=3,
                    action="read_holding_registers", register=100, count=2,
                )
                self._tcp(event, modbus_request(transaction, substation["unit_id"], 3, 100, 2),
                          event["src_port"], modbus_port)
                response = self._event(
                    "normal", "network", src_ip=substation["ip"], dst_ip=management["ip"],
                    src_device=substation["id"], dst_device=management["id"], protocol="Modbus/TCP",
                    src_port=modbus_port, dst_port=event["src_port"], function_code=3,
                    action="read_response", register_value=230 + substation_index,
                )
                self._tcp(response, modbus_read_response(transaction, substation["unit_id"],
                                                          response["register_value"]),
                          modbus_port, response["dst_port"])

    def generate_attacks(self) -> None:
        management = self.config["management"]
        substation = self.config["substations"][1]
        sources = self.config["controlled_attack_sources"]
        modbus_port = self.config["network"]["modbus_port"]
        telemetry_port = self.config["network"]["telemetry_port"]

        abnormal = self._event(
            "attack_abnormal_communication", "network",
            src_ip=sources["abnormal_device"], dst_ip=substation["ip"],
            src_device="ROGUE-METER-SIM", dst_device=substation["id"], protocol="Modbus/TCP",
            src_port=45550, dst_port=modbus_port, function_code=3,
            action="read_holding_registers", register=0, count=40,
        )
        self._tcp(abnormal, modbus_request(900, substation["unit_id"], 3, 0, 40),
                  abnormal["src_port"], modbus_port)

        self._event(
            "attack_unauthorized_configuration", "authentication",
            host=substation["id"], src_ip=sources["unauthorized_engineering"],
            user="maintenance", action="login", auth_result="failure", protocol="ssh",
            reason="invalid_credentials",
        )
        write = self._event(
            "attack_unauthorized_configuration", "configuration",
            src_ip=sources["unauthorized_engineering"], dst_ip=substation["ip"],
            src_device="UNAUTHORIZED-ENGINEERING-SIM", dst_device=substation["id"],
            protocol="Modbus/TCP", src_port=46660, dst_port=modbus_port,
            function_code=6, action="write_register", register=40101, value=1450,
            auth_result="failure", change_ticket="none",
        )
        self._tcp(write, modbus_request(901, substation["unit_id"], 6, 100, 1450),
                  write["src_port"], modbus_port)

        meter = self.config["meters"][2]
        unusual = self._event(
            "attack_unusual_telemetry", "telemetry",
            src_ip=meter["ip"], dst_ip=management["ip"], src_device=meter["id"],
            dst_device=management["id"], protocol="SG-Telemetry/JSON",
            src_port=31002, dst_port=telemetry_port, voltage_v=400.0,
            demand_kw=999.0, frequency_hz=46.2, cycle=99,
        )
        payload = json.dumps({
            "meter": meter["id"], "voltage_v": 400.0, "demand_kw": 999.0,
            "frequency_hz": 46.2, "cycle": 99,
        }, separators=(",", ":")).encode()
        self._udp(unusual, payload, unusual["src_port"], telemetry_port)

    def write(self) -> dict:
        self.output_dir.mkdir(parents=True, exist_ok=True)
        events_path = self.output_dir / "events.jsonl"
        with events_path.open("w", encoding="utf-8") as target:
            for event in self.events:
                target.write(json.dumps(event, sort_keys=True) + "\n")

        labels_path = self.output_dir / "ground_truth_labels.csv"
        with labels_path.open("w", encoding="utf-8", newline="") as target:
            writer = csv.writer(target)
            writer.writerow(["event_id", "timestamp", "scenario", "class", "description"])
            for event in self.events:
                event_class, description = SCENARIOS[event["scenario"]]
                writer.writerow([event["event_id"], event["timestamp"], event["scenario"],
                                 event_class, description])

        pcap_path = self.output_dir / "smart_grid_traffic.pcap"
        with PcapWriter(pcap_path) as writer:
            for timestamp, packet in self.packets:
                writer.write(timestamp, packet)

        detections_path = self.output_dir / "detections.jsonl"
        metrics = run_detection(events_path, detections_path, self.config)
        attack_events = [event for event in self.events if event["ground_truth"] == "attack"]
        detected_ids = {
            json.loads(line)["event_id"]
            for line in detections_path.read_text(encoding="utf-8").splitlines() if line
        }
        metrics.update({
            "total_events": len(self.events),
            "network_packets": len(self.packets),
            "ground_truth_attack_events": len(attack_events),
            "attack_event_recall": round(
                len({event["event_id"] for event in attack_events}.intersection(detected_ids))
                / len(attack_events), 3
            ),
        })
        (self.output_dir / "metrics.json").write_text(
            json.dumps(metrics, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        self._write_manifest()
        return metrics

    def _write_manifest(self) -> None:
        names = ["events.jsonl", "ground_truth_labels.csv", "smart_grid_traffic.pcap",
                 "detections.jsonl", "metrics.json"]
        manifest = {
            name: hashlib.sha256((self.output_dir / name).read_bytes()).hexdigest()
            for name in names
        }
        (self.output_dir / "sha256_manifest.json").write_text(
            json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )


def run(config: dict, output_dir: str | Path) -> dict:
    simulation = Simulation(config, output_dir)
    simulation.generate_normal()
    simulation.generate_attacks()
    return simulation.write()
