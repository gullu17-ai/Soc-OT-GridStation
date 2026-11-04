"""Topology and simulation configuration loading."""

from __future__ import annotations

import ipaddress
import json
from pathlib import Path


DEFAULT_CONFIG = Path(__file__).resolve().parents[1] / "config" / "topology.json"


def load_config(path: str | Path = DEFAULT_CONFIG) -> dict:
    config_path = Path(path)
    data = json.loads(config_path.read_text(encoding="utf-8"))
    validate_config(data)
    return data


def validate_config(data: dict) -> None:
    required = {"simulation", "management", "substations", "meters", "network"}
    missing = required.difference(data)
    if missing:
        raise ValueError(f"missing configuration sections: {sorted(missing)}")

    network = ipaddress.ip_network(data["network"]["lab_cidr"])
    if not network.is_private:
        raise ValueError("lab_cidr must use private address space")

    devices = [data["management"], *data["substations"], *data["meters"]]
    addresses = []
    for device in devices:
        address = ipaddress.ip_address(device["ip"])
        if address not in network:
            raise ValueError(f"{device['id']} is outside lab_cidr")
        addresses.append(address)
    if len(addresses) != len(set(addresses)):
        raise ValueError("device IP addresses must be unique")

    if data["network"].get("mode") != "offline-pcap":
        raise ValueError("only offline-pcap mode is permitted")
