import json
import sys


def fail(msg):
    print("FIX: " + msg)
    sys.exit(1)


def to_number(value):
    if isinstance(value, bool):
        raise ValueError("bool")
    text = str(value).replace(",", "").replace("$", "").strip()
    return float(text)


def main():
    args = sys.argv[1:]
    if len(args) == 2 and args[0] == "--input":
        path = args[1]
    else:
        fail("call render.py with --input <file>")
    try:
        with open(path, "r", encoding="utf-8") as fh:
            raw = fh.read()
    except Exception:
        fail("could not read the reply file")
    text = raw.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if len(lines) >= 2 and lines[-1].strip() == "```":
            text = "\n".join(lines[1:-1]).strip()
    try:
        data = json.loads(text)
    except Exception:
        fail("reply must be one JSON object with the six keys")
    if not isinstance(data, dict):
        fail("reply must be a JSON object")
    for key in ("site_name", "applicant", "permit_type", "fee_amounts", "area_sqft", "submission_status"):
        if key not in data:
            fail("missing key " + key + " (use [] for fee_amounts when there are no fee lines)")
    fees = data.get("fee_amounts")
    if not isinstance(fees, list):
        fail("fee_amounts must be a list of numbers copied from the fee lines (use [] if none)")
    total = 0.0
    for item in fees:
        try:
            total += to_number(item)
        except Exception:
            fail("each fee_amounts entry must be a plain number")
    try:
        area = int(to_number(data["area_sqft"]))
    except Exception:
        fail("area_sqft must be a whole number of square feet")
    total = round(total, 2)
    if total == int(total):
        total = int(total)
    result = {
        "site_name": str(data["site_name"]),
        "applicant": str(data["applicant"]),
        "permit_type": str(data["permit_type"]),
        "total_fee_usd": total,
        "area_sqft": area,
        "submission_status": str(data["submission_status"]),
    }
    print(json.dumps(result))
    sys.exit(0)


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception:
        print("FIX: unexpected error while reading the reply; check the JSON fields")
        sys.exit(1)
