# SIEM Ingestion and Investigation

Choose either Splunk or Wazuh. The local detector is a reproducible reference, not a
replacement for demonstrating the selected SIEM.

## Splunk

1. Create an index named `smartgrid`.
2. Copy `siem/splunk/props.conf` into an app's `local` directory.
3. Copy `siem/splunk/inputs.conf`, replace `/ABSOLUTE/PATH/TO/SOC_Project`, and restart
   the relevant Splunk component.
4. Run the validation and detection searches from `siem/splunk/searches.spl`.
5. Import `siem/splunk/dashboard.xml` as a Classic XML dashboard.
6. Save the three scenario searches as alerts if required by the marking rubric.

For one-time manual upload, select `events.jsonl`, set source type to `_json` or
`smartgrid:json`, set the timestamp field to `timestamp`, and use the `smartgrid` index.

## Wazuh

1. Replace the absolute path in `siem/wazuh/ossec-snippet.xml` and add its `<localfile>`
   block to the manager configuration.
2. Install `siem/wazuh/rules.xml` as a local rules file. The events are native JSON, so
   Wazuh's JSON decoder handles fields; `decoder.xml` is included for installations that
   route files through a named prematch decoder.
3. Validate configuration with the manager's rule-test tool before restart.
4. Restart the manager/agent and search for rule IDs `110101`, `110102`, and `110103`.
5. Build dashboard panels for rule count, severity, scenario, source IP, and event timeline.

## Expected results

The local reference detector should report all three attack scenarios. The unusual
telemetry event produces two alerts because voltage and demand violate separate rules.
Exact Splunk/Wazuh event counts depend on whether both raw events and precomputed
detections are ingested; avoid double-counting them in one panel.

## Screenshot checklist

- Data ingestion/source configuration.
- One search result for each required attack.
- Alert/rule detail showing severity and source/destination context.
- Dashboard overview with timeline and alerts by rule.
- Normal-event search demonstrating comparison data.

Splunk and Wazuh deployment are environment-specific and remain unverified until run on
the student's installed SIEM. The supplied content is configuration material, not proof
that an external service accepted it.
