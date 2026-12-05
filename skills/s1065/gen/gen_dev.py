import argparse
import hashlib
import json

EMPLOYEES = ["Dana Whitfield", "Marcus Oyelaran", "Priya Natarajan", "Tomas Kowalski", "Lena Fairbanks", "Ibrahim Haddad", "Greta Lindqvist", "Owen Mackenzie", "Sofia Ramirez", "Kenji Watanabe"]


def h(seed, n):
    return hashlib.sha256(f"{seed}-{n}".encode()).hexdigest()


def num(hx, i, lo, hi):
    return lo + int(hx[i * 4:(i * 4) + 4], 16) % (hi - lo + 1)


def money(v):
    return f"${v:,}"


def build(seed, n):
    hx = h(seed, n)
    emp = EMPLOYEES[num(hx, 0, 0, len(EMPLOYEES) - 1)]
    day = num(hx, 1, 1, 14)
    start = f"2026-03-{day:02d}"
    end = f"2026-03-{day + 13:02d}"
    rate = num(hx, 2, 15, 60)
    base_hours = num(hx, 3, 70, 90)
    style = num(hx, 4, 0, 2)
    kind_pick = num(hx, 5, 0, 2)

    sheet = base_hours
    chart = base_hours
    comp_hours = base_hours
    comp_rate = rate
    if kind_pick == 0:
        chart = base_hours - num(hx, 6, 2, 9)
    elif kind_pick == 1:
        comp_rate = rate - num(hx, 7, 1, 5)
    else:
        sheet = base_hours + num(hx, 8, 1, 6)
        comp_hours = base_hours - num(hx, 9, 1, 4)

    rate_s = f"{rate}.00"
    if style == 0:
        text = (f"Payroll packet for {emp}, period {start} to {end}. "
                f"Contracted hourly rate {rate_s} dollars. "
                f"Time sheet shows {sheet} hours. Work chart shows {chart} hours. "
                f"Wage computation used {comp_hours} hours at rate {comp_rate}.00.")
    elif style == 1:
        text = (f"Timekeeping review. Employee: {emp}. Pay period {start} through {end}.\n"
                f"Rate per hour: {money(rate)}\n"
                f"Time sheet hours: {sheet}\nWork chart hours: {chart}\n"
                f"Wage computation (hours {comp_hours}, rate {money(comp_rate)})")
    else:
        text = (f"Row: {emp} | {start} - {end} | contract {money(rate)}/hr\n"
                f"TS {sheet} h; WC {chart} h; computed {comp_hours} h at {money(comp_rate)}")

    facts = {
        "employee": emp,
        "period_start": start,
        "period_end": end,
        "hourly_rate": float(rate),
        "sheet_hours": float(sheet),
        "chart_hours": float(chart),
        "computed_hours": float(comp_hours),
        "computed_rate": float(comp_rate),
    }
    return {"id": f"d-s{seed}-t1065-{n:02d}", "sample_no": 1065,
            "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    for n in range(a.per_task):
        print(json.dumps(build(a.seed, n), ensure_ascii=False))


if __name__ == "__main__":
    main()
