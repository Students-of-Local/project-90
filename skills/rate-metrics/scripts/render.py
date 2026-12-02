import json
import re
import sys
from decimal import Decimal, ROUND_HALF_UP


def fail(msg):
    print("FIX: " + msg)
    sys.exit(1)


def main():
    args = sys.argv[1:]
    if len(args) != 2 or args[0] != "--input":
        fail("invalid invocation")
    try:
        with open(args[1], "r", encoding="utf-8") as f:
            raw = f.read()
    except Exception:
        fail("cannot read input file")

    text = raw.strip()
    if text.startswith("```"):
        text = re.sub(r"^```[a-zA-Z]*\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    try:
        obj = json.loads(text)
    except Exception:
        fail("reply must be one JSON object with metric_id, metric_type, numerator, denominator")
    if not isinstance(obj, dict):
        fail("reply must be a JSON object")

    mid = obj.get("metric_id")
    mtype = obj.get("metric_type")
    num = obj.get("numerator")
    den = obj.get("denominator")
    if not isinstance(mid, str) or not mid:
        fail("metric_id must be a non-empty string copied from the input")
    if mtype not in ("on_time_delivery_rate", "order_fulfillment_rate", "inventory_turns",
                     "defect_percentage", "average_defects_per_unit"):
        fail("metric_type must be one of the allowed metric types")
    try:
        num = Decimal(str(num))
        den = Decimal(str(den))
    except Exception:
        fail("numerator and denominator must be numbers")
    if den == 0:
        fail("denominator must not be zero")

    if mtype in ("on_time_delivery_rate", "order_fulfillment_rate", "defect_percentage"):
        val = num / den * 100
        unit = "percent"
    elif mtype == "inventory_turns":
        val = num / den
        unit = "turns"
    else:
        val = num / den
        unit = "defects_per_unit"

    val = val.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    out = {"metric_id": mid, "metric_type": mtype, "metric_value": float(val), "unit": unit}
    print(json.dumps(out))
    sys.exit(0)


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as e:
        print("FIX: unexpected error, check the reply JSON")
        sys.exit(1)
