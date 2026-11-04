# Implementation and Verification Status

| Component | Status | Evidence |
|---|---|---|
| Smart meters, substations, management simulation | Implemented | `config/topology.json`, `smartgrid_soc/simulator.py` |
| Normal telemetry, reads, authentication logs | Implemented | `evidence/latest/events.jsonl` after run |
| Three controlled attack scenarios | Implemented | Events, PCAP, and scenario documentation |
| Ground-truth labels and integrity hashes | Implemented | CSV labels and SHA-256 manifest |
| Local deterministic detections | Implemented | `detections.jsonl`, `metrics.json`, tests |
| Local SOC website | Implemented | Loopback-only dashboard, evidence API, simulation control |
| Dashboard-triggered live attacks | Implemented and live-verified | Three fixed Modbus scenarios ran from Kali to `10.20.10.10:5020`; safe register values were restored |
| Downloadable live evidence bundle | Implemented and browser-verified | ZIP contains live PCAP, JSONL events/detections, ground truth, hashes, import notes, and SIEM content |
| Ubuntu live-lab deployment files | Implemented and deployed | `deployment/ot_vm`, `docs/live-lab-guide.md` |
| Live Modbus process and FUXA HMI | Implemented and live-verified | Eight live tags display normal telemetry, the `400 V` / `999 kW` attack state, and automatic recovery |
| Offline Wireshark PCAP | Implemented and CLI-verified | TShark decoded all 67 frames and all 34 Modbus/TCP frames |
| Automated tests | Implemented | Standard-library unit tests |
| Splunk ingestion/searches/dashboard | Implemented and externally verified | Splunk Enterprise indexed 69 events and five detections across three scenarios; screenshots are under `docs/report-assets/splunk` |
| Wazuh ingestion/decoder/rules | Supplied, externally unverified | Requires a running Wazuh manager |
| Wireshark screenshots | Captured and verified | Normal traffic and all three controlled attacks are under `docs/report-assets/wireshark` |
| SIEM screenshots/results | Captured and verified | Normal activity, attack searches, five detections and dashboard panels are under `docs/report-assets/splunk` |
| Physical grid/process behavior | Out of scope | No physical equipment or production traffic used |

Splunk was loaded and evidenced in the target product. Do not describe the optional Wazuh
configuration as deployed unless it is separately tested on a Wazuh manager.
