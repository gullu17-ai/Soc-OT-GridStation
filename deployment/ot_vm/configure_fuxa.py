#!/usr/bin/env python3
import argparse
import json
import time
from pathlib import Path
from urllib.error import URLError
from urllib.request import Request, urlopen


DEVICE_ID = "d_smart_grid"
DEVICE_NAME = "Grid Modbus"
VIEW_ID = "smart-grid-overview"
ATTACK_STATUS_ID = "HXS_attack_status"

TAGS = [
    ("voltage", "Voltage", 1, 10, "Substation voltage", "V"),
    ("frequency", "Frequency", 2, 100, "Grid frequency", "Hz"),
    ("demand", "Demand", 3, 10, "Active demand", "kW"),
    ("current", "Current", 4, 100, "Calculated current", "A"),
    ("breaker", "Breaker", 5, 1, "Breaker state", ""),
    ("alarm", "Alarm", 6, 1, "Process alarm", ""),
    ("telemetry-mode", "TelemetryMode", 21, 1, "Controlled anomaly mode", ""),
    ("voltage-setpoint", "VoltageSetpoint", 31, 10, "Voltage setpoint", "V"),
]


def request_json(endpoint: str, method: str = "GET", payload: dict | None = None) -> dict:
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    request = Request(
        endpoint,
        data=data,
        method=method,
        headers={"Content-Type": "application/json"},
    )
    with urlopen(request, timeout=10) as response:
        body = response.read().decode("utf-8").strip()
        return json.loads(body) if body else {}


def wait_for_fuxa(base_url: str) -> None:
    for _ in range(45):
        try:
            request_json(f"{base_url}/api/version")
            return
        except (OSError, URLError, json.JSONDecodeError):
            time.sleep(1)
    raise RuntimeError("FUXA did not become ready")


def tag_definition(tag_id: str, name: str, address: int, divisor: int, description: str) -> dict:
    return {
        "id": tag_id,
        "name": name,
        "type": "UInt16",
        "memaddress": "400000",
        "address": address,
        "divisor": divisor,
        "daq": {"enabled": False, "interval": 60, "changed": False, "restored": False},
        "description": description,
    }


def value_item(item_id: str, tag_id: str, name: str, unit: str) -> dict:
    ranges = []
    if unit:
        ranges.append({"type": "unit", "min": -1_000_000, "max": 1_000_000, "color": "", "stroke": "", "text": unit})
    return {
        "id": item_id,
        "type": "svg-ext-value",
        "name": f"{name} value",
        "property": {
            "events": [],
            "actions": [],
            "variable": name,
            "variableSrc": DEVICE_ID,
            "variableId": tag_id,
            "alarmId": "",
            "alarmSrc": "",
            "alarm": "",
            "alarmColor": "",
            "ranges": ranges,
        },
        "label": "Value",
    }


def attack_status_item(tag: dict) -> dict:
    return {
        "id": ATTACK_STATUS_ID,
        "type": "svg-ext-html_select",
        "name": "Live attack status",
        "property": {
            "events": [],
            "actions": [],
            "variable": tag["name"],
            "variableSrc": DEVICE_ID,
            "variableId": f"{DEVICE_ID}^~^{tag['id']}",
            "alarmId": "",
            "alarmSrc": "",
            "alarm": "",
            "alarmColor": "",
            "ranges": [
                {"type": "step", "min": 0, "max": 0, "text": "SYSTEM NORMAL", "color": "#16a34a"},
                {"type": "step", "min": 1, "max": 1, "text": "LIVE ATTACK IN PROGRESS", "color": "#dc2626"},
            ],
        },
        "label": "HtmlSelect",
    }


def value_group(item_id: str, text_id: str, x: int, y: int, size: int = 32, color: str = "#132238") -> str:
    return (
        f'<g id="{item_id}" type="svg-ext-value" fill="{color}" stroke="{color}" '
        f'font-size="{size}" stroke-width="0" font-family="sans-serif" text-anchor="start">'
        f'<text stroke-width="0" id="{text_id}" fill="{color}" stroke="{color}" font-size="{size}" '
        f'font-family="sans-serif" font-weight="700" text-anchor="start" xml:space="preserve" '
        f'x="{x}" y="{y}">--</text></g>'
    )


def build_view(tags: dict[str, dict]) -> dict:
    items = {ATTACK_STATUS_ID: attack_status_item(tags["telemetry-mode"])}
    groups = []
    positions = {
        "voltage": (62, 218, 38),
        "frequency": (298, 218, 38),
        "demand": (534, 218, 38),
        "current": (770, 218, 38),
        "breaker": (62, 616, 31),
        "alarm": (306, 616, 31),
        "telemetry-mode": (550, 616, 31),
        "voltage-setpoint": (794, 616, 31),
    }
    units = {entry[0]: entry[5] for entry in TAGS}
    for key, (x, y, size) in positions.items():
        item_id = f"VAL_{key}"
        tag = tags[key]
        items[item_id] = value_item(item_id, tag["id"], tag["name"], units[key])
        groups.append(value_group(item_id, f"TXT_{key}", x, y, size))

    svg = f'''<svg width="1024" height="768" viewBox="0 0 1024 768" xmlns="http://www.w3.org/2000/svg">
  <rect width="1024" height="768" fill="#f5f8fc"/>
  <rect x="0" y="0" width="1024" height="92" fill="#ffffff"/>
  <rect x="0" y="91" width="1024" height="1" fill="#dce5f0"/>
  <circle cx="54" cy="45" r="24" fill="#e8f1ff"/>
  <path d="M51 18 L39 48 H50 L45 70 L69 38 H56 L62 18 Z" fill="#2f6fe4"/>
  <text x="92" y="42" font-family="sans-serif" font-size="25" font-weight="700" fill="#132238">Smart Grid Process</text>
  <text x="92" y="66" font-family="sans-serif" font-size="13" fill="#64748b">FUXA HMI · Live Modbus telemetry · Unit 1</text>
  <rect x="786" y="27" width="194" height="38" rx="19" fill="#eaf8ef"/>
  <circle cx="808" cy="46" r="6" fill="#24a85a"/>
  <text x="824" y="51" font-family="sans-serif" font-size="13" font-weight="600" fill="#187a42">PROCESS CONNECTED</text>

  <text x="42" y="127" font-family="sans-serif" font-size="12" font-weight="700" letter-spacing="2" fill="#64748b">LIVE ELECTRICAL TELEMETRY</text>
  <g id="{ATTACK_STATUS_ID}" type="svg-ext-html_select" fill="#ffffff" font-family="sans-serif" font-size="14" text-anchor="middle">
    <rect id="BG_{ATTACK_STATUS_ID}" x="698" y="102" width="284" height="34" rx="8" fill="#fff7ed" stroke="#fdba74"/>
    <foreignObject id="H-{ATTACK_STATUS_ID}" x="698" y="102" width="284" height="34">
      <SELECT xmlns="http://www.w3.org/1999/xhtml" id="S-{ATTACK_STATUS_ID}" style="width:100%;height:100%;border:1px solid #fdba74;border-radius:8px;background:#fff7ed;color:#c2410c;text-align:center;font:700 13px sans-serif;pointer-events:none;appearance:none;"><OPTION/></SELECT>
    </foreignObject>
  </g>
  <rect x="42" y="146" width="214" height="116" rx="12" fill="#ffffff" stroke="#dce5f0"/>
  <rect x="278" y="146" width="214" height="116" rx="12" fill="#ffffff" stroke="#dce5f0"/>
  <rect x="514" y="146" width="214" height="116" rx="12" fill="#ffffff" stroke="#dce5f0"/>
  <rect x="750" y="146" width="232" height="116" rx="12" fill="#ffffff" stroke="#dce5f0"/>
  <text x="62" y="177" font-family="sans-serif" font-size="13" fill="#64748b">VOLTAGE</text>
  <text x="298" y="177" font-family="sans-serif" font-size="13" fill="#64748b">FREQUENCY</text>
  <text x="534" y="177" font-family="sans-serif" font-size="13" fill="#64748b">ACTIVE DEMAND</text>
  <text x="770" y="177" font-family="sans-serif" font-size="13" fill="#64748b">CURRENT</text>
  {groups[0]}{groups[1]}{groups[2]}{groups[3]}
  <text x="62" y="244" font-family="sans-serif" font-size="12" fill="#24a85a">Normal range 207–253 V</text>
  <text x="298" y="244" font-family="sans-serif" font-size="12" fill="#24a85a">Nominal 50 Hz</text>
  <text x="534" y="244" font-family="sans-serif" font-size="12" fill="#64748b">Changing process load</text>
  <text x="770" y="244" font-family="sans-serif" font-size="12" fill="#64748b">Derived measurement</text>

  <rect x="42" y="292" width="940" height="188" rx="12" fill="#ffffff" stroke="#dce5f0"/>
  <text x="66" y="327" font-family="sans-serif" font-size="16" font-weight="700" fill="#132238">Electrical distribution overview</text>
  <rect x="86" y="365" width="170" height="68" rx="10" fill="#edf4ff" stroke="#9fc2f4"/>
  <text x="171" y="393" text-anchor="middle" font-family="sans-serif" font-size="14" font-weight="700" fill="#1f4f94">GRID MANAGEMENT</text>
  <text x="171" y="416" text-anchor="middle" font-family="sans-serif" font-size="12" fill="#64748b">10.20.0.20</text>
  <path d="M256 399 H414" stroke="#72a7e7" stroke-width="3"/>
  <circle cx="334" cy="399" r="5" fill="#2f6fe4"/>
  <rect x="414" y="350" width="196" height="98" rx="10" fill="#f4f8fe" stroke="#2f6fe4" stroke-width="2"/>
  <text x="512" y="385" text-anchor="middle" font-family="sans-serif" font-size="16" font-weight="700" fill="#132238">SUBSTATION 01</text>
  <text x="512" y="410" text-anchor="middle" font-family="sans-serif" font-size="12" fill="#64748b">10.20.10.10 · MODBUS/TCP</text>
  <circle cx="512" cy="429" r="6" fill="#24a85a"/>
  <path d="M610 399 H760" stroke="#72a7e7" stroke-width="3"/>
  <path d="M685 399 V368 M685 399 V430" stroke="#72a7e7" stroke-width="3"/>
  <rect x="760" y="337" width="158" height="52" rx="9" fill="#ffffff" stroke="#b7c8dc"/>
  <rect x="760" y="409" width="158" height="52" rx="9" fill="#ffffff" stroke="#b7c8dc"/>
  <text x="839" y="368" text-anchor="middle" font-family="sans-serif" font-size="13" font-weight="600" fill="#132238">METER GROUP A</text>
  <text x="839" y="440" text-anchor="middle" font-family="sans-serif" font-size="13" font-weight="600" fill="#132238">METER GROUP B</text>

  <text x="42" y="516" font-family="sans-serif" font-size="12" font-weight="700" letter-spacing="2" fill="#64748b">PROCESS STATE</text>
  <rect x="42" y="530" width="224" height="112" rx="12" fill="#ffffff" stroke="#dce5f0"/>
  <rect x="286" y="530" width="224" height="112" rx="12" fill="#ffffff" stroke="#dce5f0"/>
  <rect x="530" y="530" width="224" height="112" rx="12" fill="#ffffff" stroke="#dce5f0"/>
  <rect x="774" y="530" width="208" height="112" rx="12" fill="#ffffff" stroke="#dce5f0"/>
  <text x="62" y="562" font-family="sans-serif" font-size="12" fill="#64748b">BREAKER STATE</text>
  <text x="306" y="562" font-family="sans-serif" font-size="12" fill="#64748b">PROCESS ALARM</text>
  <text x="550" y="562" font-family="sans-serif" font-size="12" fill="#64748b">TELEMETRY MODE</text>
  <text x="794" y="562" font-family="sans-serif" font-size="12" fill="#64748b">VOLTAGE SETPOINT</text>
  {groups[4]}{groups[5]}{groups[6]}{groups[7]}
  <text x="62" y="634" font-family="sans-serif" font-size="11" fill="#64748b">1 = closed · 0 = open</text>
  <text x="306" y="634" font-family="sans-serif" font-size="11" fill="#64748b">0 = clear · 1 = active</text>
  <text x="550" y="634" font-family="sans-serif" font-size="11" fill="#64748b">0 = normal · 1 = test</text>
  <text x="794" y="634" font-family="sans-serif" font-size="11" fill="#64748b">Normal: 230 V</text>
  <rect x="42" y="674" width="940" height="56" rx="10" fill="#edf4ff"/>
  <text x="66" y="697" font-family="sans-serif" font-size="13" font-weight="700" fill="#1f4f94">Controlled lab only</text>
  <text x="66" y="716" font-family="sans-serif" font-size="12" fill="#64748b">Attack mode remains visible for 25 seconds. Registers 20 and 30 are restored automatically.</text>
</svg>'''
    return {
        "id": VIEW_ID,
        "name": "MainView",
        "profile": {
            "width": 1024,
            "height": 768,
            "bkcolor": "#f5f8fcff",
            "margin": 0,
            "align": "topCenter",
            "gridType": "fixed",
            "viewRenderDelay": 0,
        },
        "items": items,
        "variables": {},
        "svgcontent": svg,
        "type": "svg",
    }


def build_project(existing: dict) -> dict:
    tags = {
        key: tag_definition(f"t_smart_grid_{key.replace('-', '_')}", name, address, divisor, description)
        for key, name, address, divisor, description, _unit in TAGS
    }
    server = existing.get("devices", {}).get("0") or {
        "id": "0",
        "name": "FUXA Server",
        "type": "FuxaServer",
        "property": {},
        "polling": 1000,
        "enabled": True,
        "tags": {},
    }
    project = existing.copy()
    project["devices"] = {
        "0": server,
        DEVICE_ID: {
            "id": DEVICE_ID,
            "name": DEVICE_NAME,
            "enabled": True,
            "property": {
                "address": "127.0.0.1:5020",
                "port": None,
                "slot": None,
                "rack": None,
                "slaveid": "1",
                "baudrate": 9600,
                "databits": 8,
                "stopbits": 1,
                "parity": "None",
                "connectionOption": "TcpPort",
                "delay": 10,
                "forceFC16": False,
                "timeout": 2000,
            },
            "type": "ModbusTCP",
            "polling": 1000,
            "tags": {tag["id"]: tag for tag in tags.values()},
        },
    }
    project["hmi"] = {"views": [build_view(tags)]}
    project.setdefault("recipes", [])
    project.setdefault("ar", {"enabled": False, "markers": []})
    project.setdefault("version", "1.00")
    project["server"] = project["devices"]["0"]
    project["name"] = "Smart Grid HMI"
    return project


def main() -> int:
    parser = argparse.ArgumentParser(description="Configure the Smart Grid FUXA HMI")
    parser.add_argument("--url", default="http://127.0.0.1:1881")
    parser.add_argument("--backup", type=Path)
    args = parser.parse_args()
    base_url = args.url.rstrip("/")
    wait_for_fuxa(base_url)
    existing = request_json(f"{base_url}/api/project")
    if args.backup:
        args.backup.parent.mkdir(parents=True, exist_ok=True)
        args.backup.write_text(json.dumps(existing, indent=2) + "\n", encoding="utf-8")
    project = build_project(existing)
    request_json(f"{base_url}/api/project", "POST", project)
    saved = request_json(f"{base_url}/api/project")
    device = saved.get("devices", {}).get(DEVICE_ID, {})
    view = saved.get("hmi", {}).get("views", [{}])[0]
    if len(device.get("tags", {})) != len(TAGS) or view.get("id") != VIEW_ID:
        raise RuntimeError("FUXA saved an incomplete project")
    print(f"Configured {len(TAGS)} live tags and view: {view['name']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
