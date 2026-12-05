import json
import sys


def fail(msg):
    print("FIX: " + msg)
    sys.exit(1)


def main():
    args = sys.argv[1:]
    if len(args) != 2 or args[0] != "--input":
        fail("invoke as: render.py --input <file>")
    try:
        with open(args[1], "r", encoding="utf-8") as fh:
            raw = fh.read()
    except Exception:
        fail("could not read the input file")
    text = raw.strip()
    if text.startswith("```"):
        lines = [ln for ln in text.splitlines() if not ln.strip().startswith("```")]
        text = "\n".join(lines).strip()
    try:
        data = json.loads(text)
    except Exception:
        fail("reply must be one JSON object with shipment_id, received_count and rejected_count")
    if not isinstance(data, dict):
        fail("reply must be a JSON object")
    sid = data.get("shipment_id")
    rec = data.get("received_count")
    rej = data.get("rejected_count")
    if not isinstance(sid, str) or not sid:
        fail("shipment_id must be a non-empty string copied exactly from the input")
    if isinstance(rec, bool) or not isinstance(rec, int):
        fail("received_count must be an integer with commas removed")
    if isinstance(rej, bool) or not isinstance(rej, int):
        fail("rejected_count must be an integer")
    if rec <= 0:
        fail("received_count must be positive")
    if rej < 0 or rej > rec:
        fail("rejected_count must be between 0 and received_count")
    usable = rec - rej
    pct = round(usable * 100.0 / rec, 1)
    out = {"shipment_id": sid, "usable_count": usable, "usable_percent": pct}
    print(json.dumps(out))
    sys.exit(0)


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception:
        print("FIX: reply must be one JSON object with shipment_id, received_count and rejected_count")
        sys.exit(1)
