import json
import sys

REQUIRED = ["vehicle_id", "cargo_name", "cargo_weight_kg", "max_capacity_kg",
            "securing_points", "required_securing_points",
            "stability_factor", "min_stability_factor"]


def fail(msg):
    print("FIX: " + msg)
    sys.exit(1)


def main():
    try:
        path = sys.argv[sys.argv.index("--input") + 1]
    except (ValueError, IndexError):
        fail("missing --input argument")
    try:
        with open(path, encoding="utf-8") as fh:
            text = fh.read().strip()
    except OSError as exc:
        fail("cannot read input: %s" % exc)
    if text.startswith("```"):
        text = text.strip("`").strip()
        if text.startswith("json"):
            text = text[4:].strip()
    try:
        data = json.loads(text)
    except ValueError:
        fail("reply must be one JSON object with the listed fields")
    if not isinstance(data, dict):
        fail("reply must be a JSON object")
    missing = [k for k in REQUIRED if k not in data]
    if missing:
        fail("missing fields: " + ", ".join(missing))
    try:
        weight = float(data["cargo_weight_kg"])
        cap = float(data["max_capacity_kg"])
        sp = int(data["securing_points"])
        rsp = int(data["required_securing_points"])
        sf = float(data["stability_factor"])
        msf = float(data["min_stability_factor"])
    except (TypeError, ValueError):
        fail("numeric fields must be numbers")
    vehicle_id = str(data["vehicle_id"])
    cargo_name = str(data["cargo_name"])
    capacity_ok = weight <= cap
    securing_ok = sp >= rsp
    stability_ok = sf >= msf
    transportable = capacity_ok and securing_ok and stability_ok
    result = {
        "vehicle_id": vehicle_id,
        "cargo_name": cargo_name,
        "capacity_ok": capacity_ok,
        "securing_ok": securing_ok,
        "stability_ok": stability_ok,
        "transportable": transportable,
    }
    print(json.dumps(result))
    sys.exit(0)


if __name__ == "__main__":
    main()
