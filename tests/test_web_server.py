import json
import threading
import unittest
from urllib.request import urlopen

import web_server


class DashboardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = web_server.ThreadingHTTPServer(("127.0.0.1", 0), web_server.DashboardHandler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base_url = f"http://127.0.0.1:{cls.server.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)

    def test_dashboard_page(self):
        with urlopen(self.base_url, timeout=2) as response:
            body = response.read().decode()
        self.assertIn("SmartGrid SOC", body)
        self.assertIn("/assets/smartgrid-soc-logo.png", body)
        self.assertIn("Showing connected systems only", body)
        self.assertIn("Run live attacks", body)
        self.assertEqual(response.headers["X-Content-Type-Options"], "nosniff")

    def test_overview_api(self):
        with urlopen(self.base_url + "/api/overview", timeout=2) as response:
            data = json.load(response)
        self.assertEqual(data["metrics"]["detected_scenarios"], [
            "attack_abnormal_communication",
            "attack_unauthorized_configuration",
            "attack_unusual_telemetry",
        ])

    def test_loopback_only(self):
        web_server.validate_host("127.0.0.1")
        with self.assertRaisesRegex(ValueError, "loopback"):
            web_server.validate_host("0.0.0.0")

    def test_live_status_api(self):
        with urlopen(self.base_url + "/api/live/status", timeout=2) as response:
            data = json.load(response)
        self.assertEqual(data["target"], "10.20.10.10:5020")
        self.assertEqual(data["source"], "10.20.0.20")
        self.assertEqual(data["interface"], "eth1")

    def test_live_stream_api_without_monitor(self):
        previous = web_server.LIVE_MONITOR
        web_server.LIVE_MONITOR = None
        try:
            with urlopen(self.base_url + "/api/live/stream", timeout=2) as response:
                data = json.load(response)
        finally:
            web_server.LIVE_MONITOR = previous
        self.assertFalse(data["status"]["running"])
        self.assertEqual(data["events"], [])

    def test_live_evidence_api(self):
        with urlopen(self.base_url + "/api/live/evidence", timeout=2) as response:
            data = json.load(response)
        self.assertIn("events", data)
        self.assertIn("detections", data)
        self.assertIn("pcap_bytes", data)


if __name__ == "__main__":
    unittest.main()
