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
| Splunk ingestion/searches/dashboard | Supplied, externally unverified | Requires a running Splunk installation |
| Wazuh ingestion/decoder/rules | Supplied, externally unverified | Requires a running Wazuh manager |
| Wireshark screenshots | Not yet captured | Must be captured in the student's GUI |
| SIEM screenshots/results | Not yet captured | Must be captured after import |
| Physical grid/process behavior | Out of scope | No physical equipment or production traffic used |

Do not describe supplied external configurations as successfully deployed until they have
been loaded and evidenced in the target product.
