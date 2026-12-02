# Monthly Network Report

Extract the facts from the input text into one JSON object. A script (render.py) does all the arithmetic and builds the final report, so do NOT compute uptime yourself.

The input may be a sentence or a pipe-separated line such as:
`Zone Central-Campus-LAN | month 2025-11 | hours monitored 672 | downtime 338 minutes | incident count 6 | SLA target 99.5 percent | avg latency 27.40 ms | packet loss 0.66% | status: urgent escalation`

## Output shape (JSON only, no extra text)
```json
{
  "reporting_month": "YYYY-MM",
  "network_zone": "<zone-name>",
  "total_monitored_hours": 672,
  "downtime_minutes": 498,
  "sla_target_percent": 99.95,
  "uptime_percent": 0,
  "sla_met": false,
  "total_incidents": 7,
  "avg_latency_ms": 43.08,
  "packet_loss_percent": 2.53,
  "health_status": "critical"
}
```

## Steps
1. `reporting_month`: copy the YYYY-MM month exactly.
2. `network_zone`: the zone NAME only. The word "Zone" before the name is just a label, NOT part of the name: "Zone Central-Campus-LAN" -> "Central-Campus-LAN". Never include the word "Zone".
3. `total_monitored_hours`: the monitored/hours number (integer).
4. `downtime_minutes`: the downtime in minutes (integer), not hours.
5. `sla_target_percent`: the SLA target as a plain number (99.9% -> 99.9; "99.5 percent" -> 99.5).
6. `total_incidents`: the incident count (integer).
7. `avg_latency_ms`: the latency number in ms.
8. `packet_loss_percent`: the packet loss as a plain number (2.53% -> 2.53).
9. `health_status`: one of `optimal`, `degraded`, `critical`. Map the wording (after "status:" or "Assessment:"):
   - optimal: optimal, healthy, normal operations
   - degraded: degraded, performance warning, elevated latency
   - critical: critical, severe outage, urgent escalation
10. `uptime_percent` and `sla_met` are placeholders: always write `0` and `false`. The script computes the real values.
11. Output only the JSON object.

## Worked example 1
Input: "Monthly network report for East-DC-Core, period 2026-03. Monitored hours 720, downtime 45 minutes, incidents logged 3. SLA target 99.9%, average latency 14.25 ms, packet loss 0.05%. Assessment: healthy."

Output:
{"reporting_month": "2026-03", "network_zone": "East-DC-Core", "total_monitored_hours": 720, "downtime_minutes": 45, "sla_target_percent": 99.9, "uptime_percent": 0, "sla_met": false, "total_incidents": 3, "avg_latency_ms": 14.25, "packet_loss_percent": 0.05, "health_status": "optimal"}

## Worked example 2 (pipe format, note the zone has no "Zone" prefix)
Input: "Zone North-Branch-Net | month 2025-08 | hours monitored 672 | downtime 20 minutes | incident count 2 | SLA target 99.9 percent | avg latency 5.69 ms | packet loss 0.41% | status: urgent escalation"

Output:
{"reporting_month": "2025-08", "network_zone": "North-Branch-Net", "total_monitored_hours": 672, "downtime_minutes": 20, "sla_target_percent": 99.9, "uptime_percent": 0, "sla_met": false, "total_incidents": 2, "avg_latency_ms": 5.69, "packet_loss_percent": 0.41, "health_status": "critical"}

If the script replies with a FIX line, correct the named field and answer again.
