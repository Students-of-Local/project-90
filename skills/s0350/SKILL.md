# Monthly Network Report (Task 19012)

Generate the monthly network summary report JSON from given performance facts.

## Output Schema
```json
{
  "reporting_month": "YYYY-MM",
  "network_zone": "<zone-name>",
  "uptime_percent": 99.8958,
  "sla_met": false,
  "total_incidents": 3,
  "avg_latency_ms": 14.25,
  "packet_loss_percent": 0.05,
  "health_status": "optimal"
}
```

## Steps
1. Copy `reporting_month` and `network_zone` directly from the facts.
2. Compute uptime percentage:
   - Total monitored minutes = `total_monitored_hours * 60`.
   - If total monitored minutes is 0, uptime_percent = 100.0.
   - Otherwise, `uptime_percent = round((total_monitored_minutes - downtime_minutes) / total_monitored_minutes * 100, 4)`.
3. Compute `sla_met`: `true` if `uptime_percent >= sla_target_percent`, else `false`.
4. Set `total_incidents` = `incident_count` (integer).
5. Set `avg_latency_ms` = `round(avg_latency_ms, 2)`.
6. Set `packet_loss_percent` = `round(packet_loss_percent, 2)`.
7. Copy `health_status` directly (`"optimal"`, `"degraded"`, or `"critical"`).
8. Output only valid JSON without markdown fences or extra text.

## Example
Input:
- reporting_month: "2026-03"
- network_zone: "East-DC-Core"
- total_monitored_hours: 720
- downtime_minutes: 45
- incident_count: 3
- sla_target_percent: 99.9%
- avg_latency_ms: 14.25
- packet_loss_percent: 0.05%
- health_status: optimal

Output:
{"reporting_month": "2026-03", "network_zone": "East-DC-Core", "uptime_percent": 99.8958, "sla_met": false, "total_incidents": 3, "avg_latency_ms": 14.25, "packet_loss_percent": 0.05, "health_status": "optimal"}
