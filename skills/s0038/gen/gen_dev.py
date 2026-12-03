import argparse
import hashlib
import json
import sys

TASK_SAMPLE = 38
N_DEFAULT = 10

COMPANIES = [
    "Harbor Supply Co", "Northfield Metal Works", "Bluestone Dental Group",
    "Ridgeway Logistics LLC", "Pine Hollow Bakery", "Summit Print & Sign",
    "Crestline Auto Parts", "Lakeside Clinic PA",
]
FIRST = ["Dana", "Luis", "Priya", "Marcus", "Elena", "Tomas", "Amara", "Jonah",
         "Ruth", "Kenji", "Olivia", "Samir"]
LAST = ["Whitfield", "Okafor", "Brandt", "Nakamura", "Lindqvist", "Ferreira",
        "Adeyemi", "Costa", "Hart", "Mbeki", "Doyle", "Ivanova"]

BRACKETS = [
    (0, 400, 0, 0), (400, 600, 20, 10), (600, 800, 42, 24), (800, 1000, 66, 42),
    (1000, 1200, 92, 62), (1200, 1500, 126, 90), (1500, 2000, 180, 138),
    (2000, 3000, 270, 220),
]


def h(seed, n, salt=""):
    d = hashlib.sha256(f"{seed}-{n}-{salt}".encode()).digest()
    return int.from_bytes(d[:8], "big")


def fmt_money(v, commas):
    if commas and abs(v) >= 1000:
        return f"${v:,.2f}"
    return f"${v:.2f}"


def build(seed, n):
    r = lambda salt, mod: h(seed, n, salt) % mod
    company = COMPANIES[r("c", len(COMPANIES))]
    commas = r("comma", 2) == 0
    ss_rate = 6.2
    medi_rate = 1.45
    state_rate = [2.5, 3, 4.25, 5][r("st", 4)]
    wage_base = 168600
    n_emp = 2 + r("ne", 3)
    employees = []
    for i in range(n_emp):
        name = f"{FIRST[r(f'f{i}', len(FIRST))]} {LAST[r(f'l{i}', len(LAST))]}"
        if any(e["name"] == name for e in employees):
            name = name + " Jr"
        status = ["single", "married"][r(f"fs{i}", 2)]
        gross = round(400 + r(f"g{i}", 240000) / 100, 2)
        ret = [0, 3, 5, 8, 10][r(f"rp{i}", 5)]
        hp = [0, 45.5, 62.5, 120.0][r(f"hp{i}", 4)]
        ytd = [0, 38000, 150000, 168000][r(f"yt{i}", 4)]
        dues = [0, 12.0, 25.0][r(f"ud{i}", 3)]
        garn = [0, 0, 150.0][r(f"ga{i}", 3)]
        employees.append({
            "name": name, "filing_status": status, "gross_pay": gross,
            "retirement_percent": ret, "health_premium": hp,
            "ytd_social_security_wages": ytd, "union_dues": dues,
            "garnishment": garn,
        })
    facts = {
        "company": company,
        "social_security_rate": ss_rate,
        "social_security_wage_base": wage_base,
        "medicare_rate": medi_rate,
        "state_tax_rate": state_rate,
        "wage_table": [
            {"at_least": a, "less_than": b, "single": s, "married": m}
            for a, b, s, m in BRACKETS
        ],
        "employees": employees,
    }
    # Render the register as a document (not a pre-extracted summary).
    lines = [f"PAYROLL REGISTER - {company}", "",
             f"Employer FICA rates: Social Security {ss_rate}% on wages up to {fmt_money(wage_base, commas)} per year; Medicare {medi_rate}%.",
             f"State income tax withheld at {state_rate} percent of federal taxable wages.",
             "", "Weekly federal withholding table (wages in dollars):"]
    for a, b, s, m in BRACKETS:
        lines.append(f"  from {a} up to but not including {b}: single {s}, married {m}")
    lines.append("")
    lines.append("Employee pay rows:")
    for e in employees:
        cue = {"single": "Single", "married": "Married"}[e["filing_status"]]
        lines.append(
            f"- {e['name']}, filing {cue}, gross {fmt_money(e['gross_pay'], commas)}, "
            f"401k deferral {e['retirement_percent']}%, section 125 health premium "
            f"{fmt_money(e['health_premium'], commas)}, YTD Social Security wages "
            f"{fmt_money(e['ytd_social_security_wages'], commas)}, union dues "
            f"{fmt_money(e['union_dues'], commas)}, garnishment {fmt_money(e['garnishment'], commas)}"
        )
    text = "\n".join(lines)
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, default=N_DEFAULT)
    a = ap.parse_args()
    for n in range(a.per_task):
        text, facts = build(a.seed, n)
        row = {
            "id": f"d-s{a.seed}-t{TASK_SAMPLE}-{n:02d}",
            "sample_no": TASK_SAMPLE,
            "input": text,
            "facts": facts,
        }
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
