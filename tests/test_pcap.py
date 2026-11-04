import struct
import tempfile
import unittest
from pathlib import Path

from smartgrid_soc.pcap import PcapWriter, modbus_request, tcp_packet


class PcapTests(unittest.TestCase):
    def test_writes_valid_pcap_and_modbus_payload(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "capture.pcap"
            payload = modbus_request(1, 1, 3, 100, 2)
            packet = tcp_packet("10.20.0.10", "10.20.10.10", 40000, 502, payload, 1)
            with PcapWriter(path) as writer:
                writer.write(1_700_000_000.25, packet)
            data = path.read_bytes()
            self.assertEqual(struct.unpack("<I", data[:4])[0], 0xA1B2C3D4)
            self.assertIn(payload, data)
            self.assertGreater(len(data), 80)


if __name__ == "__main__":
    unittest.main()
