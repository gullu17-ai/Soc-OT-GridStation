"""Deterministic detections for the three required scenarios."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path


def detect_event(event: dict, config: dict) -> list[dict]:
    alerts = []
    management_ip = config["management"]["ip"]
    substation_ips = {item["ip"] for item in config["substations"]}
    meter_ips = {item["ip"] for item in config["meters"]}

    def alert(rule_id: str, name: str, severity: str, reason: str) -> None:
        alerts.append({
            "alert_id": f"ALERT-{event['event_id']}-{rule_id}",
            "event_id": event["event_id"],
            "timestamp": event["timestamp"],
            "rule_id": rule_id,
            "name": name,
            "severity": severity,
            "reason": reason,
            "scenario": event["scenario"],
        })

    if (
        event["event_type"] == "network"
        and event.get("dst_ip") in substation_ips
        and event.get("dst_port") == 502
        and event.get("src_ip") != management_ip
    ):
        alert("SG001", "Abnormal device-to-substation communication", "high",
              "Modbus traffic reached a substation from a non-management source")

    if (
        event["event_type"] == "configuration"
        and event.get("action") == "write_register"
        and (event.get("src_ip") != management_ip or event.get("auth_result") != "success")
    ):
        alert("SG002", "Unauthorized configuration change", "critical",
              "A protected register write was not made by the authorized management host")

    if (
        event["event_type"] == "authentication"
        and event.get("auth_result") == "failure"
        and event.get("src_ip") == config["controlled_attack_sources"]["unauthorized_engineering"]
    ):
        alert("SG005", "Unauthorized engineering authentication", "high",
              "The controlled unauthorized engineering source failed authentication")

    if event["event_type"] == "telemetry" and event.get("src_ip") in meter_ips:
        if not 207 <= event.get("voltage_v", 0) <= 253:
            alert("SG003", "Unusual voltage telemetry", "high",
                  "Meter voltage is outside the configured 230 V ±10% envelope")
        if not 0 <= event.get("demand_kw", 0) <= 25:
            alert("SG004", "Unusual demand telemetry", "high",
                  "Meter demand is outside its configured physical range")
    return alerts


def run_detection(events_path: str | Path, output_path: str | Path, config: dict) -> dict:
    alerts = []
    with Path(events_path).open(encoding="utf-8") as source:
        for line in source:
            if line.strip():
                alerts.extend(detect_event(json.loads(line), config))
    output = Path(output_path)
    with output.open("w", encoding="utf-8") as target:
        for item in alerts:
            target.write(json.dumps(item, sort_keys=True) + "\n")
    return {
        "alert_count": len(alerts),
        "by_rule": dict(sorted(Counter(item["rule_id"] for item in alerts).items())),
        "detected_scenarios": sorted({item["scenario"] for item in alerts}),
    }
