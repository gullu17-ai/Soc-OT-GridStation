import tempfile
import unittest
from pathlib import Path

from smartgrid_soc.live_monitor import LiveTelemetryMonitor
from smartgrid_soc.live_lab import TELEMETRY_ATTACK_SECONDS


class LiveTelemetryMonitorTests(unittest.TestCase):
    def test_live_attack_has_visible_demo_window(self):
        self.assertGreaterEqual(TELEMETRY_ATTACK_SECONDS, 20)
        self.assertLessEqual(TELEMETRY_ATTACK_SECONDS, 30)

    def test_normal_sample_is_persisted(self):
        values = {0: [2300, 5000, 600, 260, 1, 0], 20: [0], 30: [2300]}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "live_events.jsonl"
            monitor = LiveTelemetryMonitor(path, reader=lambda address, count: values[address])
            event = monitor.sample_once()
            snapshot = monitor.snapshot()
            persisted = path.read_text(encoding="utf-8")

        self.assertEqual(event["ground_truth"], "normal")
        self.assertEqual(event["voltage_v"], 230.0)
        self.assertEqual(snapshot["status"]["total_events"], 1)
        self.assertIn("STREAM-000001", persisted)

    def test_attack_mode_labels_unusual_telemetry(self):
        values = {0: [4000, 5000, 9990, 2498, 1, 1], 20: [1], 30: [2300]}
        with tempfile.TemporaryDirectory() as directory:
            monitor = LiveTelemetryMonitor(
                Path(directory) / "live_events.jsonl",
                reader=lambda address, count: values[address],
            )
            event = monitor.sample_once()
            snapshot = monitor.snapshot()

        self.assertEqual(event["scenario"], "attack_unusual_telemetry")
        self.assertEqual(event["ground_truth"], "attack")
        self.assertEqual(snapshot["status"]["attack_events"], 1)


if __name__ == "__main__":
    unittest.main()
