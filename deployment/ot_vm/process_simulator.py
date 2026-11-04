#!/usr/bin/env python3
"""Safe, dependency-free Modbus/TCP process simulator for the OT lab."""

import json
import math
import socketserver
import struct
import threading
import time


HOST = "0.0.0.0"
PORT = 5020
REGISTER_COUNT = 100
UNIT_IDS = (1, 2)


def emit(event, **fields):
    print(json.dumps({"event": event, "timestamp": time.time(), **fields}), flush=True)


class ProcessModel:
    def __init__(self):
        self.lock = threading.Lock()
        self.registers = {unit_id: [0] * REGISTER_COUNT for unit_id in UNIT_IDS}
        self.last_config = {unit_id: 2300 for unit_id in UNIT_IDS}
        for values in self.registers.values():
            values[0:6] = [2300, 5000, 600, 260, 1, 0]
            values[20] = 0
            values[30] = 2300

    def read(self, unit_id, address, count):
        with self.lock:
            values = self.registers.get(unit_id)
            if values is None or address < 0 or count < 1 or address + count > len(values):
                raise ValueError("invalid register range")
            return values[address : address + count]

    def write(self, unit_id, address, values, source):
        with self.lock:
            registers = self.registers.get(unit_id)
            if registers is None or address < 0 or address + len(values) > len(registers):
                raise ValueError("invalid register range")
            registers[address : address + len(values)] = values
        emit(
            "modbus_write",
            source=source,
            unit_id=unit_id,
            address=address,
            values=values,
        )

    def update(self):
        started = time.monotonic()
        last_status = 0.0
        while True:
            elapsed = time.monotonic() - started
            with self.lock:
                for unit_id, registers in self.registers.items():
                    mode = registers[20]
                    config_setpoint = registers[30]
                    if config_setpoint != self.last_config[unit_id]:
                        emit(
                            "configuration_changed",
                            unit_id=unit_id,
                            register=30,
                            old_value=self.last_config[unit_id],
                            new_value=config_setpoint,
                        )
                        self.last_config[unit_id] = config_setpoint

                    if mode == 1:
                        readings = [4000, 4750, 9990, 2498, 1, 1]
                    else:
                        phase = elapsed / 8.0 + unit_id
                        voltage = round(2300 + 18 * math.sin(phase))
                        frequency = round(5000 + 4 * math.sin(phase / 2.0))
                        demand = round(600 + 90 * math.sin(phase / 3.0))
                        current = max(0, round(demand * 1000 / max(voltage, 1)))
                        readings = [voltage, frequency, demand, current, 1, 0]
                    registers[0:6] = readings

            if time.monotonic() - last_status >= 5:
                emit(
                    "process_status",
                    units=list(UNIT_IDS),
                    mode_register=20,
                    configuration_register=30,
                )
                last_status = time.monotonic()
            time.sleep(1)


MODEL = ProcessModel()


def receive_exact(sock, size):
    data = bytearray()
    while len(data) < size:
        chunk = sock.recv(size - len(data))
        if not chunk:
            return None
        data.extend(chunk)
    return bytes(data)


def exception_pdu(function_code, exception_code):
    return bytes([function_code | 0x80, exception_code])


def process_request(unit_id, pdu, source):
    if not pdu:
        return exception_pdu(0, 3)
    function_code = pdu[0]
    try:
        if function_code in (3, 4) and len(pdu) == 5:
            address, count = struct.unpack(">HH", pdu[1:5])
            if count > 125:
                raise ValueError("too many registers")
            values = MODEL.read(unit_id, address, count)
            return bytes([function_code, len(values) * 2]) + struct.pack(
                ">" + "H" * len(values), *values
            )
        if function_code == 6 and len(pdu) == 5:
            address, value = struct.unpack(">HH", pdu[1:5])
            MODEL.write(unit_id, address, [value], source)
            return pdu
        if function_code == 16 and len(pdu) >= 6:
            address, count, byte_count = struct.unpack(">HHB", pdu[1:6])
            if count < 1 or count > 123 or byte_count != count * 2 or len(pdu) != 6 + byte_count:
                raise ValueError("invalid multiple-register write")
            values = list(struct.unpack(">" + "H" * count, pdu[6:]))
            MODEL.write(unit_id, address, values, source)
            return bytes([function_code]) + struct.pack(">HH", address, count)
    except (ValueError, struct.error):
        return exception_pdu(function_code, 2)
    return exception_pdu(function_code, 1)


class ModbusHandler(socketserver.BaseRequestHandler):
    def handle(self):
        source = self.client_address[0]
        emit("client_connected", source=source)
        while True:
            header = receive_exact(self.request, 7)
            if header is None:
                break
            transaction_id, protocol_id, length, unit_id = struct.unpack(">HHHB", header)
            if protocol_id != 0 or length < 2 or length > 254:
                break
            pdu = receive_exact(self.request, length - 1)
            if pdu is None:
                break
            response_pdu = process_request(unit_id, pdu, source)
            response_header = struct.pack(">HHHB", transaction_id, 0, len(response_pdu) + 1, unit_id)
            self.request.sendall(response_header + response_pdu)
        emit("client_disconnected", source=source)


class ThreadedServer(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def main():
    threading.Thread(target=MODEL.update, daemon=True).start()
    emit("server_started", host=HOST, port=PORT, unit_ids=list(UNIT_IDS))
    with ThreadedServer((HOST, PORT), ModbusHandler) as server:
        server.serve_forever()


if __name__ == "__main__":
    main()
