import argparse
import json
import re
import sys
from decimal import Decimal, ROUND_HALF_UP, InvalidOperation

KINDS = {
    "on_time": ("on-time delivery rate", "on_time / total * 100", "percent", True),
    "fulfillment": ("order fulfillment rate", "shipped / ordered * 100", "percent", True),
    "inventory_turns": ("inventory turns", "cost_of_goods_sold / average_inventory", "turns", False),
    "defect": ("defect percentage", "defective / total * 100", "percent", True),
    "average": ("average", "sum / count", None, False),
}
ALIASES = {
    "ontime": "on_time", "on-time": "on_time", "on_time_delivery": "on_time",
    "fill": "fulfillment", "fill_rate": "fulfillment", "order_fulfillment": "fulfillment",
    "turns": "inventory_turns", "inventory": "inventory_turns",
    "defects": "defect", "defect_percentage": "defect",
    "avg": "average", "mean": "average",
    "json": "given", "structured": "given",
}


class Bad(Exception):
    pass


def to_dec(v, name):
    if isinstance(v, bool):
        raise Bad("%s must be a number" % name)
    if isinstance(v, (int, float)):
        return Decimal(str(v))
    if isinstance(v, str):
        s = v.strip().replace(",", "").replace("$", "")
        try:
            return Decimal(s)
        except InvalidOperation:
            pass
    raise Bad("%s must be a JSON number" % name)


def num_out(d, as_float):
    if as_float:
        return float(d)
    if d == d.to_integral_value():
        return int(d)
    return float(d)


def fmt(d):
    if d == d.to_integral_value():
        return str(int(d))
    return format(d.normalize(), "f")


def parse(text):
    t = text.strip()
    if not t:
        raise Bad("reply is empty; reply with one JSON object")
    t = re.sub(r"^```(?:json)?\s*", "", t)
    t = re.sub(r"\s*```$", "", t)
    try:
        obj = json.loads(t)
    except Exception:
        i, j = t.find("{"), t.rfind("}")
        if i < 0 or j <= i:
            raise Bad("reply is not a JSON object")
        try:
            obj = json.loads(t[i:j + 1])
        except Exception:
            raise Bad("reply is not valid JSON")
    if not isinstance(obj, dict):
        raise Bad("reply must be a JSON object")
    return obj


def build(obj):
    for k in ("kind", "metric", "numerator", "denominator", "unit"):
        if k not in obj:
            raise Bad('missing key "%s"; reply needs kind, metric, numerator, denominator, unit' % k)
    kind = str(obj["kind"]).strip().lower()
    kind = ALIASES.get(kind, kind)
    if kind != "given" and kind not in KINDS:
        raise Bad('kind must be one of given, on_time, fulfillment, inventory_turns, defect, average')
    num = to_dec(obj["numerator"], "numerator")
    den = to_dec(obj["denominator"], "denominator")
    metric = obj["metric"]
    unit = obj["unit"]
    if not isinstance(metric, str) or not isinstance(unit, str):
        raise Bad("metric and unit must be strings")
    if kind == "given":
        name = metric.replace("-", "\u2011")
        formula = "%s/%s" % (fmt(num), fmt(den))
        mult = Decimal(1)
        out_unit = unit
        as_float = False
    else:
        name, formula, out_unit, pct = KINDS[kind]
        if kind == "defect":
            base = obj.get("base")
            if isinstance(base, str) and base.strip().lower() == "inspected":
                formula = "defective / inspected * 100"
        mult = Decimal(100) if pct else Decimal(1)
        if out_unit is None:
            out_unit = unit.strip() or "value"
        as_float = True
    if den == 0:
        result = 0.0
        formula = "undefined: denominator is zero"
    else:
        r = (num / den * mult).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        result = float(r)
    return {
        "metric": name,
        "formula": formula,
        "numerator": num_out(num, as_float),
        "denominator": num_out(den, as_float),
        "result": result,
        "unit": out_unit,
    }


def main():
    try:
        ap = argparse.ArgumentParser()
        ap.add_argument("--input", required=True)
        a = ap.parse_args()
        with open(a.input, encoding="utf-8") as f:
            text = f.read()
        out = build(parse(text))
        sys.stdout.write(json.dumps(out, ensure_ascii=True) + "\n")
        return 0
    except Bad as e:
        print("FIX: %s" % e)
        return 1
    except BaseException as e:
        print("FIX: could not process reply (%s); reply with one JSON object with keys kind, metric, numerator, denominator, unit" % type(e).__name__)
        return 1


if __name__ == "__main__":
    try:
        code = main()
    except BaseException:
        print("FIX: unexpected error; reply with one JSON object")
        code = 1
    sys.exit(1 if code else 0)
