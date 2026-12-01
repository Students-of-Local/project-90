import argparse
import hashlib
import json

TASK_SAMPLE = 12
PER_TASK_DEFAULT = 10

EXPENDITURES = [
    "kitchen knives", "walk-in cooler repair", "produce delivery", "dish machine detergent",
    "catering linens", "espresso grinder", "pest control contract", "storage racks",
    "printer toner", "uniform aprons", "cutting boards", "ice machine filter",
]
AUTH_YES = ["authorized by", "approved by"]
AUTH_NO = ["not authorized", "no approval"]
NAMES = ["M. Okafor", "R. Delgado", "L. Haverford", "S. Tanaka", "J. Brennan", "P. Nwosu"]


def h(seed, n, salt=""):
    d = hashlib.sha256(f"{seed}-{n}{salt}".encode()).digest()
    return int.from_bytes(d[:8], "big")


def build(seed, n):
    k = h(seed, n)
    exp = EXPENDITURES[k % len(EXPENDITURES)]
    amount = 50 + (h(seed, n, "a") % 4000)
    remaining = 200 + (h(seed, n, "r") % 5000)
    authorized = "yes" if (h(seed, n, "u") % 3) != 0 else "no"
    if authorized == "yes":
        cue = AUTH_YES[h(seed, n, "c") % len(AUTH_YES)]
    else:
        cue = AUTH_NO[h(seed, n, "c") % len(AUTH_NO)]
    name = NAMES[h(seed, n, "m") % len(NAMES)]
    style = h(seed, n, "s") % 3
    if style == 0:
        text = (f"Food service ledger entry: {exp}, amount ${amount:,}, budget remaining "
                f"${remaining:,} before this item. Status: {cue} {name}.")
    elif style == 1:
        text = (f"Expenditure {exp} for ${amount:,} against a remaining budget of "
                f"${remaining:,}; this line is {cue} {name}.")
    else:
        text = (f"{exp} | amount ${amount:,} | budget_remaining ${remaining:,} | "
                f"{cue} {name}")
    facts = {
        "expenditure": exp,
        "amount": float(amount),
        "budget_remaining": float(remaining),
        "authorized": authorized,
    }
    return text, facts


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--seed", type=int, required=True)
    p.add_argument("--per-task", type=int, default=PER_TASK_DEFAULT)
    a = p.parse_args()
    for n in range(a.per_task):
        text, facts = build(a.seed, n)
        row = {
            "id": f"d-s{a.seed}-t{TASK_SAMPLE}-{n:02d}",
            "sample_no": TASK_SAMPLE,
            "input": text,
            "facts": facts,
        }
        print(json.dumps(row))


if __name__ == "__main__":
    main()
