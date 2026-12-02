import argparse
import hashlib
import json

ZONES = ["East-DC-Core", "West-Edge-01", "North-Branch-Net", "South-WAN-Hub", "Central-Campus-LAN"]
HEALTH_CUES = {
    "optimal": ["optimal", "healthy", "normal operations"],
    "degraded": ["degraded", "performance warning", "elevated latency"],
    "critical": ["critical", "severe outage", "urgent escalation"],
}
HEALTH_VALUES = ["optimal", "degraded", "critical"]


def h(seed, n, k):
    d = hashlib.sha256(f"{seed}-{n}-{k}".encode()).digest()
    return int.from_bytes(d[:8], "big")


def build(seed, sample_no, n):
    r = lambda k, m: h(seed, n, k) % m
    month = 1 + r("mo", 12)
    year = 2024 + r("yr", 3)
    month_s = f"{year}-{month:02d}"
    zone = ZONES[r("zone", len(ZONES))]
    hours = 672 + 24 * r("hr", 2)
    downtime = r("dt", 600)
    incidents = r("inc", 12)
    sla = [99.0, 99.5, 99.9, 99.95][r("sla", 4)]
    latency_x100 = 500 + r("lat", 4000)
    latency = latency_x100 / 100.0
    loss_x100 = r("loss", 300)
    loss = loss_x100 / 100.0
    health = HEALTH_VALUES[(n + r("h", 3)) % 3]
    cue = HEALTH_CUES[health][r("cue", len(HEALTH_CUES[health]))]
    loss_s = f"{loss:.2f}"
    lat_s = f"{latency:.2f}"
    styles = [
        f"Monthly network report for {zone}, period {month_s}. Monitored hours {hours}, downtime {downtime} minutes, incidents logged {incidents}. SLA target {sla}%, average latency {lat_s} ms, packet loss {loss_s}%. Assessment: {cue}.",
        f"Zone {zone} | month {month_s} | hours monitored {hours} | downtime {downtime} minutes | incident count {incidents} | SLA target {sla} percent | avg latency {lat_s} ms | packet loss {loss_s}% | status: {cue}",
        f"Please prepare the {month_s} summary for the {zone} zone. We monitored {hours} hours with {downtime} minutes of downtime across {incidents} incidents. Our uptime SLA target is {sla}%. Average latency came in at {lat_s} milliseconds and packet loss at {loss_s}%. Overall the zone was {cue}.",
    ]
    text = styles[r("style", len(styles))]
    facts = {
        "reporting_month": month_s,
        "network_zone": zone,
        "total_monitored_hours": hours,
        "downtime_minutes": downtime,
        "incident_count": incidents,
        "sla_target_percent": sla,
        "avg_latency_ms": latency,
        "packet_loss_percent": loss,
        "health_status": health,
    }
    return {
        "id": f"d-s{seed}-t773-{n:02d}",
        "sample_no": sample_no,
        "input": text,
        "facts": facts,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    for n in range(a.per_task):
        row = build(a.seed, 350, n)
        print(json.dumps(row, ensure_ascii=False))


if __name__ == "__main__":
    main()
