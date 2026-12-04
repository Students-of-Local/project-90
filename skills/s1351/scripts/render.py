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
        fail("expected --input <file>")
    try:
        with open(path, "r", encoding="utf-8") as f:
            raw = f.read()
    except Exception:
        fail("could not read input file")
    try:
        data = json.loads(raw.strip())
    except Exception:
        fail("reply must be a single JSON object with the required fields")
    if not isinstance(data, dict):
        fail("reply must be a JSON object")
    required = ["customer_name", "service_type", "scheduled_day", "scheduled_hour", "work_order_status", "house_requisition_count", "stock_order_count"]
    for k in required:
        if k not in data:
            fail("missing field " + k)
    try:
        hour = int(data["scheduled_hour"])
        house = int(data["house_requisition_count"])
        stock = int(data["stock_order_count"])
    except Exception:
        fail("numeric fields must be integers")
    if hour < 8 or hour > 17:
        fail("scheduled_hour must be between 8 and 17")
    if house < 0 or stock < 0:
        fail("counts must be non-negative")
    out = {
        "customer_name": str(data["customer_name"]),
        "service_type": str(data["service_type"]),
        "scheduled_day": str(data["scheduled_day"]),
        "scheduled_hour": hour,
        "work_order_status": str(data["work_order_status"]),
        "house_requisition_count": house,
        "stock_order_count": stock,
    }
    print(json.dumps(out))
    sys.exit(0)

if __name__ == "__main__":
    main()
