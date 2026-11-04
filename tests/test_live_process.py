import importlib.util
import struct
import unittest
from pathlib import Path


MODULE_PATH = (
    Path(__file__).resolve().parents[1]
    / "deployment"
    / "ot_vm"
    / "process_simulator.py"
)
SPEC = importlib.util.spec_from_file_location("process_simulator", MODULE_PATH)
PROCESS = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(PROCESS)


class LiveProcessTests(unittest.TestCase):
    def setUp(self):
        PROCESS.MODEL = PROCESS.ProcessModel()

    def test_reads_live_registers(self):
        response = PROCESS.process_request(1, bytes([3]) + struct.pack(">HH", 0, 6), "test")
        self.assertEqual(response[:2], bytes([3, 12]))
        self.assertEqual(struct.unpack(">6H", response[2:]), (2300, 5000, 600, 260, 1, 0))

    def test_single_register_write_is_readable(self):
        request = bytes([6]) + struct.pack(">HH", 20, 1)
        self.assertEqual(PROCESS.process_request(1, request, "test"), request)
        self.assertEqual(PROCESS.MODEL.read(1, 20, 1), [1])

    def test_unknown_unit_returns_modbus_exception(self):
        response = PROCESS.process_request(99, bytes([3]) + struct.pack(">HH", 0, 1), "test")
        self.assertEqual(response, bytes([0x83, 2]))


if __name__ == "__main__":
    unittest.main()
