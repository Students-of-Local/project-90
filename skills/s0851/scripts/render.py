import json
import sys

def fail(msg):
    print("FIX: " + msg)
    sys.exit(1)

def main():
    args = sys.argv[1:]
    path = None
    if len(args) >= 2 and args[0] == "--input":
        path = args[1]
    else:
        fail("run as: render.py --input <file>")
    try:
        with open(path, encoding="utf-8") as f:
            raw = f.read()
    except Exception as e:
        fail("could not read input file: " + str(e))
    text = raw.strip()
    if text.startswith("```"):
        lines = text.split("\n")
        if len(lines) >= 2:
            text = "\n".join(lines[1:])
            if text.rstrip().endswith("```"):
                text = text.rstrip()[:-3]
    try:
        data = json.loads(text)
    except Exception:
        fail("reply is not a single JSON object; output only the JSON with the six keys")
    if not isinstance(data, dict):
        fail("reply must be a JSON object")
    required = ["facility", "records_reviewed", "unauthorized_access_events", "encryption_status"]
    for k in required:
        if k not in data:
            fail("missing key: " + k)
    facility = data["facility"]
    if not isinstance(facility, str) or not facility.strip():
        fail("facility must be a non-empty string copied exactly from the header")
    try:
        records = int(data["records_reviewed"])
        unauth = int(data["unauthorized_access_events"])
    except Exception:
        fail("records_reviewed and unauthorized_access_events must be integers")
    if records < 0 or unauth < 0:
        fail("counts cannot be negative")
    enc = data["encryption_status"]
    if enc not in ("encrypted", "partially_encrypted", "unencrypted"):
        fail("encryption_status must be encrypted, partially_encrypted, or unencrypted")
    if enc == "encrypted" and unauth == 0:
        maintained = "yes"
    else:
        maintained = "no"
    enc_ok = enc == "encrypted"
    access_ok = unauth == 0
    if access_ok and enc_ok:
        remediation = "none"
    elif not access_ok and enc_ok:
        remediation = "access_review"
    elif access_ok and not enc_ok:
        remediation = "encryption_upgrade"
    else:
        remediation = "both"
    out = {
        "facility": facility,
        "records_reviewed": records,
        "unauthorized_access_events": unauth,
        "encryption_status": enc,
        "confidentiality_maintained": maintained,
        "remediation_required": remediation,
    }
    print(json.dumps(out))
    sys.exit(0)

if __name__ == "__main__":
    main()
