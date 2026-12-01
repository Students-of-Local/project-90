import json
import sys
from decimal import Decimal, ROUND_HALF_UP


def fail(msg):
    print("FIX: " + msg)
    sys.exit(1)


def run():
    args = sys.argv[1:]
    if len(args) != 2 or args[0] != "--input":
        fail("usage: render.py --input <file>")
    try:
        with open(args[1], "r", encoding="utf-8") as fh:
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
        fail('reply must be one JSON object like {"lines": ["sale 10.00", ...]}')
    if not isinstance(data, dict):
        fail("reply must be a JSON object with key lines")
    if "lines" not in data:
        fail("missing key: lines")
    if not isinstance(data["lines"], list):
        fail("lines must be a list of strings, one per input line")

    sales = []
    refunds = []
    expenses = []
    seen = 0
    for item in data["lines"]:
        if not isinstance(item, str):
            fail("every entry of lines must be a string copied from the input")
        parts = item.split()
        if not parts:
            continue
        kind = parts[0].lower()
        if kind == "other":
            seen += 1
            continue
        if kind not in ("sale", "refund", "expense"):
            fail("line must start with sale, refund, expense or other: " + item)
        if len(parts) < 2:
            fail("line has no amount: " + item)
        amt = parts[1].replace("$", "").replace(",", "")
        try:
            val = Decimal(amt)
            if not val.is_finite():
                raise ValueError
        except Exception:
            fail("amount is not a number in line: " + item)
        seen += 1
        if kind == "sale":
            sales.append(val)
        elif kind == "refund":
            refunds.append(val)
        else:
            expenses.append(val)
    if seen == 0:
        fail("lines is empty: copy every non-blank input line into lines")

    revenue = sum(sales, Decimal("0")) - sum(refunds, Decimal("0"))
    expense_total = sum(expenses, Decimal("0"))
    net = revenue - expense_total

    def fmt(d):
        q = d.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        f = float(q)
        return 0.0 if f == 0 else f

    out = {
        "revenue": fmt(revenue),
        "sales_count": len(sales),
        "expenses": fmt(expense_total),
        "net": fmt(net),
    }
    print(json.dumps(out))
    sys.exit(0)


def main():
    try:
        run()
    except SystemExit:
        raise
    except BaseException:
        print("FIX: could not process the reply; output one JSON object {\"lines\": [...]}")
        sys.exit(1)


if __name__ == "__main__":
    main()
