import unittest

from smartgrid_soc.config import load_config
from smartgrid_soc.detector import detect_event


class DetectionTests(unittest.TestCase):
    def setUp(self):
        self.config = load_config()
        self.base = {
            "event_id": "EVT-T", "timestamp": "2026-10-14T13:00:00Z",
            "scenario": "normal", "event_type": "network",
        }

    def test_normal_management_read_is_not_alerted(self):
        event = {**self.base, "src_ip": "10.20.0.10", "dst_ip": "10.20.10.10",
                 "dst_port": 502}
        self.assertEqual(detect_event(event, self.config), [])

    def test_non_management_modbus_is_alerted(self):
        event = {**self.base, "src_ip": "10.20.20.50", "dst_ip": "10.20.10.11",
                 "dst_port": 502}
        self.assertEqual(detect_event(event, self.config)[0]["rule_id"], "SG001")

    def test_unauthorized_write_is_alerted(self):
        event = {**self.base, "event_type": "configuration", "src_ip": "10.20.30.66",
                 "dst_ip": "10.20.10.11", "action": "write_register",
                 "auth_result": "failure"}
        self.assertEqual(detect_event(event, self.config)[0]["rule_id"], "SG002")

    def test_outlier_telemetry_generates_two_alerts(self):
        event = {**self.base, "event_type": "telemetry", "src_ip": "10.20.20.3",
                 "voltage_v": 400, "demand_kw": 999}
        self.assertEqual({a["rule_id"] for a in detect_event(event, self.config)},
                         {"SG003", "SG004"})

    def test_unauthorized_authentication_is_alerted(self):
        event = {**self.base, "event_type": "authentication", "src_ip": "10.20.30.66",
                 "auth_result": "failure"}
        self.assertEqual(detect_event(event, self.config)[0]["rule_id"], "SG005")


if __name__ == "__main__":
    unittest.main()
