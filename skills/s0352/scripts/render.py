import argparse
import json
import re
import sys
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

CHANGE_TYPES = ["schema_migration", "index_rebuild", "query_optimization", "engine_upgrade"]


class Bad(Exception):
    pass


def parse_reply(text):
    text = text.strip()
    if not text:
        raise Bad("the reply is empty; output one JSON object")
    m = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    if m:
        text = m.group(1).strip()
    try:
        obj = json.loads(text)
    except Exception:
        i = text.find("{")
        j = text.rfind("}")
        if i < 0 or j <= i:
            raise Bad("the reply is not valid JSON; output one JSON object only")
        try:
            obj = json.loads(text[i:j + 1])
        except Exception:
            raise Bad("the reply is not valid JSON; output one JSON object only")
    if not isinstance(obj, dict):
        raise Bad("the reply must be a JSON object")
    return obj


def num(obj, name):
    if name not in obj:
        raise Bad("missing field %s" % name)
    v = obj[name]
    if isinstance(v, bool) or v is None:
        raise Bad("field %s must be a number" % name)
    try:
        if isinstance(v, (int, float)):
            d = Decimal(str(v))
        elif isinstance(v, str):
            d = Decimal(v.strip().lower().replace("ms", "").strip())
        else:
            raise Bad("field %s must be a number" % name)
    except InvalidOperation:
        raise Bad("field %s must be a number copied from the input" % name)
    if not d.is_finite():
        raise Bad("field %s must be a finite number" % name)
    return d


def text_field(obj, name):
    v = obj.get(name)
    if not isinstance(v, str) or not v.strip():
        raise Bad("missing or empty string field %s (copy it from the input)" % name)
    return v.strip()


def build(obj):
    cid = text_field(obj, "change_id")
    tsys = text_field(obj, "target_system")
    ctype = obj.get("change_type")
    if ctype not in CHANGE_TYPES:
        raise Bad("change_type must be one of %s" % ", ".join(CHANGE_TYPES))
    base = num(obj, "baseline_p99_latency_ms")
    post = num(obj, "post_change_p99_latency_ms")
    limit = num(obj, "max_allowed_latency_ms")
    errs = num(obj, "error_count")
    rows = num(obj, "row_discrepancy_count")
    delta = (post - base).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    dval = float(delta)
    lat = "PASS" if post <= limit else "FAIL"
    integ = "PASS" if rows == 0 else "FAIL"
    err = "PASS" if errs == 0 else "FAIL"
    ok = lat == "PASS" and integ == "PASS" and err == "PASS"
    return {
        "change_id": cid,
        "target_system": tsys,
        "change_type": ctype,
        "latency_delta_ms": dval,
        "latency_status": lat,
        "data_integrity_status": integ,
        "error_status": err,
        "overall_result": "PASSED" if ok else "FAILED",
        "rollback_required": "NO" if ok else "YES",
        "deployment_action": "APPROVE_PROMOTION" if ok else "TRIGGER_ROLLBACK",
    }


def main():
    try:
        ap = argparse.ArgumentParser()
        ap.add_argument("--input", required=True)
        args = ap.parse_args()
        with open(args.input, encoding="utf-8") as f:
            text = f.read()
        out = build(parse_reply(text))
        print(json.dumps(out, indent=2))
        return 0
    except Bad as e:
        print("FIX: %s" % e)
        return 1
    except SystemExit:
        print("FIX: could not read the reply file")
        return 1
    except Exception as e:
        print("FIX: the reply could not be processed (%s); output one JSON object with the required fields" % type(e).__name__)
        return 1


if __name__ == "__main__":
    sys.exit(main())
