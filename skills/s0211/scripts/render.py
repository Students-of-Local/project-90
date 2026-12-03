import json
import sys


def fail(msg):
    print("FIX: " + msg)
    sys.exit(1)


def main():
    try:
        path = sys.argv[sys.argv.index("--input") + 1]
    except (ValueError, IndexError):
        fail("missing --input file")
    try:
        with open(path, encoding="utf-8") as f:
            raw = f.read()
    except OSError:
        fail("cannot read input file")
    try:
        obj = json.loads(raw)
    except Exception:
        fail("reply must be one JSON object with keys report_id, claim_count, paid_amounts, status")
    if not isinstance(obj, dict):
        fail("reply must be a JSON object")
    try:
        report_id = obj["report_id"]
        claim_count = obj["claim_count"]
        paid = obj["paid_amounts"]
        status = obj["status"]
    except KeyError as e:
        fail("missing key " + str(e))
    if not isinstance(report_id, str) or not report_id:
        fail("report_id must be a non-empty string copied exactly")
    if not isinstance(claim_count, int) or isinstance(claim_count, bool):
        fail("claim_count must be an integer")
    if not isinstance(paid, list) or not all(
        isinstance(x, (int, float)) and not isinstance(x, bool) for x in paid
    ):
        fail("paid_amounts must be a list of numbers with commas removed")
    if status not in ("submitted", "pending"):
        fail("status must be submitted or pending")
    total = round(sum(float(x) for x in paid), 2)
    out = {
        "report_id": report_id,
        "claim_count": claim_count,
        "total_paid": total,
        "status": status,
    }
    print(json.dumps(out))
    sys.exit(0)


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as e:
        print("FIX: unexpected error: " + str(e))
        sys.exit(1)
