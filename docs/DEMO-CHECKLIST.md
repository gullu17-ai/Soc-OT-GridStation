# Demonstration and Submission Checklist

## Before the demonstration

- [ ] Power on Kali and `soc-grid-ot`.
- [ ] Confirm Kali has `10.20.0.20/16` on the isolated interface.
- [ ] Confirm Ubuntu has `10.20.10.10/16` on the isolated interface.
- [ ] Confirm TCP/5020 and TCP/1881 are reachable.
- [ ] Run `./scripts/run_demo.sh` and confirm all tests pass.
- [ ] Start the SOC dashboard.
- [ ] Open FUXA and verify changing normal values.
- [ ] Open Wireshark on the isolated interface.
- [ ] Open the selected SIEM dashboard.

## Suggested live presentation order

1. Explain the architecture and safety boundary.
2. Show normal FUXA voltage, frequency, demand and current.
3. Show the live-only SOC topology and telemetry feed.
4. Start Wireshark capture using `tcp port 5020`.
5. Press **Run live attacks**.
6. Show the SOC countdown and FUXA `LIVE ATTACK IN PROGRESS` warning.
7. Show the 400 V and 999 kW anomaly for 25 seconds.
8. Show automatic recovery to normal values.
9. Stop Wireshark and inspect the Modbus read/write packets.
10. Download the live evidence ZIP.
11. Show the three detections in Splunk or Wazuh.
12. Explain ground truth, hashes, results and mitigations.

## Required evidence

- [ ] Architecture diagram rendered in the report.
- [ ] Protocol stack discussion.
- [ ] Normal Modbus Wireshark screenshot.
- [ ] Abnormal communication screenshot.
- [ ] Unauthorized function-6 write screenshot.
- [ ] Unusual telemetry screenshot.
- [ ] Protocol Hierarchy screenshot.
- [ ] SIEM ingestion screenshot.
- [ ] One SIEM result per attack scenario.
- [ ] Final SIEM dashboard screenshot.
- [ ] Normal SIEM activity for comparison.
- [ ] Ground-truth CSV and SHA-256 manifest.
- [ ] Team member names and responsibility breakdown.

## Final report checks

- [ ] Replace all screenshot placeholders.
- [ ] Record actual packet and SIEM result counts.
- [ ] Clearly distinguish implemented, verified and unverified components.
- [ ] State that only simulated devices and authorized lab traffic were used.
- [ ] Include limitations and mitigation recommendations.
- [ ] Confirm every student can explain the complete project.
- [ ] Export the final report to the required PDF or DOCX format.

## Final repository checks

```bash
python3 -m unittest discover -s tests -v
git status
git log -1 --oneline
```

Do not commit passwords, VM snapshots, generated evidence archives, SIEM credentials or
production packet captures.
