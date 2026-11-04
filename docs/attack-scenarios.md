# Controlled Attack Scenarios

All scenarios are generated offline by `python3 run_simulation.py`. They do not connect to
any device. Run normal and attack activity together so each attack has a direct baseline.

## Scenario 1: Abnormal device communication

**Procedure:** the simulator assigns `ROGUE-METER-SIM` the private test address
`10.20.20.50` and creates a Modbus function-3 request to `SUBSTATION-B` on TCP/502.

**Expected indicators:**

- A meter-zone address initiates traffic to a substation-zone address.
- Destination port is TCP/502 and the application is Modbus/TCP.
- The source is not the authorized management host (`10.20.0.10`).
- Local rule `SG001` and the matching Splunk/Wazuh content alert.

**Normal comparison:** function-3 reads originate from `GRID-MGMT-01` only.

## Scenario 2: Unauthorized configuration change

**Procedure:** `UNAUTHORIZED-ENGINEERING-SIM` at `10.20.30.66` produces a failed SSH
login followed by a Modbus function-6 write to `SUBSTATION-B`. The event records register
`40101`, value `1450`, failed authorization, and no change ticket.

**Expected indicators:**

- Failed authentication and configuration events share the same source address.
- Modbus function code 6 targets TCP/502.
- `action=write_register`, `auth_result=failure`, and `change_ticket=none`.
- Local rule `SG005` alerts on the failed login and `SG002` alerts on the write;
  matching Splunk/Wazuh content supports correlation.

**Normal comparison:** the baseline contains read-only Modbus function 3 and a successful
operator login; it contains no write operations.

## Scenario 3: Unusual telemetry values

**Procedure:** `METER-003` sends a labeled telemetry report containing 400 V, 999 kW,
and 46.2 Hz to the normal management destination.

**Expected indicators:**

- Voltage exceeds the 207–253 V envelope.
- Demand exceeds the 0–25 kW meter envelope.
- Local rules `SG003` and `SG004` alert on the same event.
- Wireshark packet bytes contain the readable anomalous JSON values.

**Normal comparison:** seeded readings remain near 230 V, 50 Hz, and ordinary household
demand values.

## Ground truth and evidence handling

`ground_truth_labels.csv` labels every event as `normal` or `attack` and names its
scenario. `sha256_manifest.json` records hashes after generation. Capture screenshots
before editing any evidence. If evidence is regenerated, use the new manifest and record
the run date in the report.
