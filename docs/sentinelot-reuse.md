# SentinelOT Reuse Record

The existing `/home/kali/Desktop/sentinelot_POC` project was treated as a read-only design
reference. Its working tree was not copied over or modified for this project.

## Reused ideas

- Passive/out-of-band observation rather than inline control.
- Protocol-aware Modbus evidence with normal reads and controlled writes.
- Structured, machine-readable event output.
- Deterministic detection rules with transparent conditions.
- Ground-truth-aware validation and explicit limitations.

## Independent implementation

`SOC_Project` uses a new standard-library simulator, PCAP writer, event schema, topology,
rule set, tests, documentation, and SIEM content. It does not import SentinelOT modules,
databases, rules, static assets, or its virtual environment. This preserves SentinelOT and
keeps the coursework reproducible as a separate deliverable.
