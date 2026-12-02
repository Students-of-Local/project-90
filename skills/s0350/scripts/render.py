import argparse
import json
import re
import sys

STATUSES = ("optimal", "degraded", "critical")


def fail(msg):
    print("FIX: " + msg)
    return 1


def is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def is_int(v):
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v.is_integer()


def parse(text):
    text = text.strip()
    if not text:
        raise ValueError("the reply is empty; output one JSON object")
    m = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    if m:
        text = m.group(1).strip()
    try:
        obj = json.loads(text)
    except Exception:
        raise ValueError("the reply is not valid JSON; output only one JSON object")
    if not isinstance(obj, dict):
        raise ValueError("the reply must be a JSON object")
    return obj


def clean_zone(z):
    z = z.strip()
    m = re.match(r"(?i)^zone\s*[:\-]?\s+(\S.*)$", z)
    if m:
        z = m.group(1).strip()
    return z


def build(d):
    for k in ("reporting_month", "network_zone"):
        if not isinstance(d.get(k), str) or not d.get(k).strip():
            raise ValueError("field %s missing; copy it as a string from the input" % k)
    if not re.fullmatch(r"\d{4}-\d{2}", d["reporting_month"].strip()):
        raise ValueError("reporting_month must look like YYYY-MM")
    for k in ("total_monitored_hours", "downtime_minutes", "total_incidents"):
        if not is_int(d.get(k)):
            raise ValueError("field %s must be an integer" % k)
    for k in ("sla_target_percent", "avg_latency_ms", "packet_loss_percent"):
        if not is_num(d.get(k)):
            raise ValueError("field %s must be a plain number (no %% sign, no quotes)" % k)
    if d.get("health_status") not in STATUSES:
        raise ValueError("health_status must be one of optimal, degraded, critical")
    hours = int(d["total_monitored_hours"])
    down = int(d["downtime_minutes"])
    if hours < 0 or down < 0:
        raise ValueError("hours and downtime must not be negative")
    total = hours * 60
    if total == 0:
        uptime = 100.0
    else:
        uptime = round((total - down) / total * 100, 4)
    sla_met = bool(uptime >= float(d["sla_target_percent"]))
    return {
        "reporting_month": d["reporting_month"].strip(),
        "network_zone": clean_zone(d["network_zone"]),
        "uptime_percent": uptime,
        "sla_met": sla_met,
        "total_incidents": int(d["total_incidents"]),
        "avg_latency_ms": round(float(d["avg_latency_ms"]), 2),
        "packet_loss_percent": round(float(d["packet_loss_percent"]), 2),
        "health_status": d["health_status"],
    }


def main():
    try:
        ap = argparse.ArgumentParser()
        ap.add_argument("--input", required=True)
        args = ap.parse_args()
        with open(args.input, encoding="utf-8") as f:
            text = f.read()
        out = build(parse(text))
        print(json.dumps(out))
        return 0
    except SystemExit:
        return fail("call render.py with --input <file>")
    except ValueError as e:
        return fail(str(e))
    except Exception as e:
        return fail("could not process the reply: %s" % e)


if __name__ == "__main__":
    try:
        code = main()
    except BaseException:
        print("FIX: unexpected error; output one valid JSON object")
        code = 1
    sys.exit(0 if code == 0 else 1)
