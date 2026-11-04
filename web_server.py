#!/usr/bin/env python3
"""Serve the local smart-grid SOC dashboard and evidence API."""

from __future__ import annotations

import argparse
import ipaddress
import json
import mimetypes
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from smartgrid_soc.config import load_config
from smartgrid_soc.live_lab import LiveLabError, live_status, run_live_attacks
from smartgrid_soc.live_monitor import LiveTelemetryMonitor
from smartgrid_soc.simulator import run


ROOT = Path(__file__).resolve().parent
WEB_ROOT = ROOT / "web"
EVIDENCE_ROOT = ROOT / "evidence" / "latest"
LIVE_EVIDENCE_ROOT = ROOT / "evidence" / "live" / "latest"
LIVE_STREAM_ROOT = ROOT / "evidence" / "live" / "stream"
LIVE_MONITOR: LiveTelemetryMonitor | None = None
STATIC_FILES = {
    "/": WEB_ROOT / "index.html",
    "/index.html": WEB_ROOT / "index.html",
    "/app.js": WEB_ROOT / "app.js",
    "/light.css": WEB_ROOT / "light.css",
    "/assets/smartgrid-soc-logo.png": WEB_ROOT / "assets" / "smartgrid-soc-logo.png",
}


def read_json_lines(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def ensure_evidence() -> None:
    if not (EVIDENCE_ROOT / "events.jsonl").exists():
        run(load_config(), EVIDENCE_ROOT)


class DashboardHandler(BaseHTTPRequestHandler):
    server_version = "SmartGridSOC/1.0"

    def _json(self, data: object, status: HTTPStatus = HTTPStatus.OK) -> None:
        payload = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(payload)

    def _static(self, path: Path) -> None:
        payload = path.read_bytes()
        content_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", f"{content_type}; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-cache")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self'; script-src 'self'; img-src 'self' data:; connect-src 'self'")
        self.end_headers()
        self.wfile.write(payload)

    def _download(self, path: Path, filename: str) -> None:
        if not path.exists():
            self._json({"error": "live evidence has not been generated"}, HTTPStatus.NOT_FOUND)
            return
        payload = path.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "application/zip")
        self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        if parsed.path in STATIC_FILES:
            self._static(STATIC_FILES[parsed.path])
            return
        if parsed.path == "/api/overview":
            ensure_evidence()
            metrics = json.loads((EVIDENCE_ROOT / "metrics.json").read_text(encoding="utf-8"))
            self._json({"metrics": metrics, "topology": load_config()})
            return
        if parsed.path == "/api/events":
            ensure_evidence()
            query = parse_qs(parsed.query)
            limit = min(max(int(query.get("limit", ["100"])[0]), 1), 500)
            scenario = query.get("scenario", [""])[0]
            events = read_json_lines(EVIDENCE_ROOT / "events.jsonl")
            if scenario:
                events = [item for item in events if item.get("scenario") == scenario]
            self._json(events[-limit:])
            return
        if parsed.path == "/api/detections":
            ensure_evidence()
            self._json(read_json_lines(EVIDENCE_ROOT / "detections.jsonl"))
            return
        if parsed.path == "/api/manifest":
            ensure_evidence()
            self._json(json.loads((EVIDENCE_ROOT / "sha256_manifest.json").read_text(encoding="utf-8")))
            return
        if parsed.path == "/api/live/status":
            self._json(live_status(LIVE_EVIDENCE_ROOT))
            return
        if parsed.path == "/api/live/stream":
            query = parse_qs(parsed.query)
            try:
                limit = min(max(int(query.get("limit", ["120"])[0]), 1), 500)
            except ValueError:
                self._json({"error": "limit must be an integer"}, HTTPStatus.BAD_REQUEST)
                return
            if LIVE_MONITOR is None:
                self._json({
                    "status": {
                        "connected": False,
                        "running": False,
                        "total_events": 0,
                        "attack_events": 0,
                        "last_error": "Live monitor is not running",
                    },
                    "events": [],
                })
                return
            self._json(LIVE_MONITOR.snapshot(limit))
            return
        if parsed.path == "/api/live/evidence":
            events = read_json_lines(LIVE_EVIDENCE_ROOT / "live_events.jsonl")
            detections = read_json_lines(LIVE_EVIDENCE_ROOT / "live_detections.jsonl")
            pcap = LIVE_EVIDENCE_ROOT / "smart_grid_live.pcap"
            metadata_path = LIVE_EVIDENCE_ROOT / "run_metadata.json"
            metadata = (
                json.loads(metadata_path.read_text(encoding="utf-8"))
                if metadata_path.exists()
                else None
            )
            self._json({
                "events": events,
                "detections": detections,
                "pcap_bytes": pcap.stat().st_size if pcap.exists() else 0,
                "metadata": metadata,
            })
            return
        if parsed.path == "/api/live/download":
            self._download(
                LIVE_EVIDENCE_ROOT / "smart-grid-live-evidence.zip",
                "smart-grid-live-evidence.zip",
            )
            return
        self._json({"error": "not found"}, HTTPStatus.NOT_FOUND)

    def do_POST(self) -> None:  # noqa: N802
        path = urlparse(self.path).path
        if path == "/api/live/run":
            try:
                result = run_live_attacks(LIVE_EVIDENCE_ROOT, ROOT)
                self._json(result)
            except LiveLabError as exc:
                self._json({"status": "error", "message": str(exc)}, HTTPStatus.BAD_GATEWAY)
            except Exception as exc:
                self._json({"status": "error", "message": str(exc)}, HTTPStatus.INTERNAL_SERVER_ERROR)
            return
        if path != "/api/simulation/run":
            self._json({"error": "not found"}, HTTPStatus.NOT_FOUND)
            return
        try:
            metrics = run(load_config(), EVIDENCE_ROOT)
            self._json({"status": "complete", "metrics": metrics})
        except Exception as exc:
            self._json({"status": "error", "message": str(exc)}, HTTPStatus.INTERNAL_SERVER_ERROR)

    def log_message(self, message: str, *args: object) -> None:
        print(f"[dashboard] {self.address_string()} {message % args}")


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(description=__doc__)
    result.add_argument("--host", default="127.0.0.1", help="Loopback by default for lab safety")
    result.add_argument("--port", type=int, default=8080)
    return result


def validate_host(host: str) -> None:
    try:
        address = ipaddress.ip_address(host)
    except ValueError as exc:
        raise ValueError("dashboard host must be a loopback IP address") from exc
    if not address.is_loopback:
        raise ValueError("dashboard may only bind to a loopback IP address")


def main() -> int:
    global LIVE_MONITOR
    args = parser().parse_args()
    validate_host(args.host)
    ensure_evidence()
    LIVE_MONITOR = LiveTelemetryMonitor(LIVE_STREAM_ROOT / "live_events.jsonl")
    LIVE_MONITOR.start()
    server = ThreadingHTTPServer((args.host, args.port), DashboardHandler)
    print(f"Smart Grid SOC dashboard: http://{args.host}:{args.port}")
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        LIVE_MONITOR.stop()
        LIVE_MONITOR = None
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
