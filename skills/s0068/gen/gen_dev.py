import argparse
import hashlib
import json

STORES = ["Harbor Point", "Cedar Mill", "Ridge Market", "Lakeside Depot", "North Gate", "Old Mill Shop", "Bay Street", "Pine Hollow"]
REGISTERS = ["R-4", "Lane 2", "Till 7", "R-12", "Lane 9", "Till 3", "R-1", "Front 5"]
EXC = {
    "void": ["voided transactions", "voids"],
    "refund": ["refunds without receipt", "refunds"],
    "no_sale": ["no-sale drawer opens", "no-sale"],
    "discount_override": ["manual discount overrides", "discount overrides"],
}
EXC_KEYS = list(EXC.keys())


def h(seed, n, tag):
    return int(hashlib.sha256(f"{seed}-{n}-{tag}".encode()).hexdigest(), 16)


def money(x):
    return f"{x:,.2f}"


def make_row(seed, n, idx):
    store = STORES[h(seed, n, "s") % len(STORES)]
    register = REGISTERS[h(seed, n, "r") % len(REGISTERS)]
    exc = EXC_KEYS[(h(seed, n, "e") + idx) % len(EXC_KEYS)]
    cue_list = EXC[exc]
    cue = cue_list[h(seed, n, "c") % len(cue_list)]
    expected = round(200 + (h(seed, n, "x") % 90000) / 100.0, 2)
    delta_cents = (h(seed, n, "d") % 4001) - 2000
    counted = round(expected + delta_cents / 100.0, 2)
    tolerance = float([5, 10, 15, 20, 25][h(seed, n, "t") % 5])
    exc_count = h(seed, n, "n") % 12
    exc_limit = 1 + h(seed, n, "l") % 8
    style = h(seed, n, "y") % 3
    if style == 0:
        text = (f"Store {store}, register {register}. Expected cash ${money(expected)}, "
                f"counted cash ${money(counted)}, cash tolerance ${money(tolerance)}. "
                f"Exception report lists {exc_count} {cue}; the limit is {exc_limit}.")
    elif style == 1:
        text = (f"Loss prevention report | {store} | {register}\n"
                f"expected {expected:.2f} / counted {counted:.2f} / tolerance {tolerance:.0f}\n"
                f"{cue}: {exc_count} (limit {exc_limit})")
    else:
        text = (f"{store} ({register}) register audit. We expected {money(expected)} in cash and "
                f"counted {money(counted)}. Tolerance is {money(tolerance)} dollars. "
                f"Count of {cue}: {exc_count}, allowed maximum {exc_limit}.")
    facts = {
        "store": store,
        "register": register,
        "exception_type": exc,
        "expected_cash": expected,
        "counted_cash": counted,
        "tolerance": tolerance,
        "exception_count": exc_count,
        "exception_limit": exc_limit,
    }
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    for n in range(a.per_task):
        text, facts = make_row(a.seed, n, n)
        row = {
            "id": f"d-s{a.seed}-t68-{n:02d}",
            "sample_no": 68,
            "input": text,
            "facts": facts,
        }
        print(json.dumps(row))


if __name__ == "__main__":
    main()
