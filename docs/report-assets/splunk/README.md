# Splunk Report Evidence

| File | Evidence | Status | Verification |
| --- | --- | --- | --- |
| `00-splunk-enterprise-interface.png` | Splunk Enterprise interface | Verified | Shows the local Splunk Enterprise deployment and Search & Reporting application. |
| `01-normal-activity.png` | Normal smart-grid activity | Verified | Shows normal authentication, telemetry and Modbus response events from the approved laboratory sources. |
| `02-abnormal-communication.png` | Abnormal device communication | Verified | Shows `EVT-0066`, source `ROGUE-METER-SIM` / `10.20.20.50`, destination `SUBSTATION-B`, function 3 and an abnormal register count of 40. |
| `03-unauthorized-configuration.png` | Unauthorized configuration | Verified | Shows failed authentication `EVT-0067` and unauthorized register write `EVT-0068`, including register 40101 and value 1450. |
| `04-unusual-telemetry.png` | Unusual telemetry | Verified | Shows `EVT-0069`, meter `METER-003`, voltage `400.0`, demand `999.0`, and frequency `46.2`. |
| `05-telemetry-detection-alerts.png` | Telemetry detection alerts | Verified | Shows `SG003` unusual voltage and `SG004` unusual demand alerts for `EVT-0069`. |
| `06-all-detections.png` | All detection results | Verified | Shows five alerts covering abnormal communication, unauthorized configuration and unusual telemetry. |
| `07-dashboard-overview.png` | SOC dashboard overview | Verified | Shows 69 ingested events, five alerts, three detected scenarios, alerts by rule and attack events by scenario. |
| `08-dashboard-comparison-and-evidence.png` | Dashboard comparison and evidence | Verified | Shows normal-versus-attack event counts and the detection evidence table with original source timestamps. |

## Timestamp Note

The detection screenshots display Splunk `_time`, which reflects ingestion time for the manually uploaded detection file. The original event time remains available in the JSON `timestamp` field. If exact source timestamps are required in the report, use:

```spl
index=smartgrid_detections
| table timestamp severity rule_id name event_id scenario reason
| sort timestamp
```

Splunk renders the raw `timestamp` field as a wrapped multivalue in the dashboard and may show a trailing `none`. This is a cosmetic display artifact; the ISO-8601 source timestamp shown above it is the verified event time.

## Report Captions

1. Splunk Enterprise interface used for laboratory SIEM investigation.
2. Normal smart-grid authentication, telemetry and Modbus activity ingested into Splunk.
3. Abnormal device-to-substation request from the rogue simulated meter, reading 40 registers.
4. Failed engineering authentication followed by an unauthorized write to protected register 40101.
5. Telemetry outlier from METER-003 with 400 V, 999 kW demand and 46.2 Hz frequency.
6. SG003 and SG004 alerts generated from the unusual telemetry event.
7. Five SIEM detections covering all three controlled attack scenarios.
8. SOC dashboard overview showing complete ingestion and detection coverage.
9. Normal-versus-attack comparison and detailed detection evidence with source timestamps.
