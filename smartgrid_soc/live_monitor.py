"""Read-only live telemetry monitor for the isolated Modbus lab."""

from __future__ import annotations

import json
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from smartgrid_soc.live_lab import SOURCE_IP, TARGET_IP, TARGET_PORT, read_registers


RegisterReader = Callable[[int, int], list[int]]


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


class LiveTelemetryMonitor:
    def __init__(
        self,
        output_path: Path,
        interval: float = 1.0,
        reader: RegisterReader = read_registers,
        max_events: int = 5000,
    ) -> None:
        self.output_path = output_path
        self.interval = interval
        self.reader = reader
        self.max_events = max_events
        self._events: list[dict] = []
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._started_at: str | None = None
        self._last_sample_at: str | None = None
        self._last_error: str | None = None
        self._sequence = 0

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self.output_path.parent.mkdir(parents=True, exist_ok=True)
        self.output_path.write_text("", encoding="utf-8")
        self._started_at = utc_now()
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="live-telemetry-monitor", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=max(self.interval + 1, 3))

    def sample_once(self) -> dict:
        telemetry = self.reader(0, 6)
        mode = self.reader(20, 1)[0]
        voltage_setpoint = self.reader(30, 1)[0] / 10
        voltage = telemetry[0] / 10
        frequency = telemetry[1] / 100
        demand = telemetry[2] / 10
        current = telemetry[3] / 100
        is_attack = mode == 1 or not 207 <= voltage <= 253 or demand > 250
        timestamp = utc_now()

        with self._lock:
            self._sequence += 1
            record = {
                "timestamp": timestamp,
                "event_id": f"STREAM-{self._sequence:06d}",
                "event_type": "telemetry",
                "scenario": "attack_unusual_telemetry" if is_attack else "normal_live_telemetry",
                "ground_truth": "attack" if is_attack else "normal",
                "src_device": "KALI-SOC",
                "src_ip": SOURCE_IP,
                "dst_device": "SOC-GRID-OT",
                "dst_ip": TARGET_IP,
                "dst_port": TARGET_PORT,
                "protocol": "Modbus/TCP",
                "voltage_v": voltage,
                "frequency_hz": frequency,
                "demand_kw": demand,
                "current_a": current,
                "breaker_closed": bool(telemetry[4]),
                "alarm": telemetry[5],
                "telemetry_mode": mode,
                "voltage_setpoint_v": voltage_setpoint,
            }
            self._events.append(record)
            if len(self._events) > self.max_events:
                self._events = self._events[-self.max_events :]
            self._last_sample_at = timestamp
            self._last_error = None

        with self.output_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, sort_keys=True) + "\n")
        return record

    def snapshot(self, limit: int = 120) -> dict:
        with self._lock:
            events = list(self._events[-limit:])
            attack_events = sum(item["ground_truth"] == "attack" for item in self._events)
            status = {
                "connected": self._last_sample_at is not None and self._last_error is None,
                "running": bool(self._thread and self._thread.is_alive()),
                "started_at": self._started_at,
                "last_sample_at": self._last_sample_at,
                "last_error": self._last_error,
                "total_events": len(self._events),
                "attack_events": attack_events,
                "target": f"{TARGET_IP}:{TARGET_PORT}",
                "source": SOURCE_IP,
                "mode": "read-only",
            }
        return {"status": status, "events": events}

    def _run(self) -> None:
        while not self._stop.is_set():
            try:
                self.sample_once()
            except Exception as exc:
                with self._lock:
                    self._last_error = str(exc)
            self._stop.wait(self.interval)
