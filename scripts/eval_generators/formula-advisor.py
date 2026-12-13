#!/usr/bin/env python3
"""Deterministic heldout generator for the formula-advisor Project 90 skill.

Each case is built from a record this script owns: it draws the grid, computes the
answer with plain Python arithmetic, and writes the expected formula from the same
record. It never imports or runs the skill, its checker, or its renderer.
"""

from __future__ import annotations

import argparse
import json
import random
from pathlib import Path

SEED = 20261213
REGIONS = ["West", "East", "North"]
QUARTERS = ["Q1", "Q2"]


def last_row(rows: list[list[object]]) -> int:
    return len(rows) + 1


def card(
    intent: str,
    headers: list[str],
    rows: list[list[object]],
    rng: str,
    user=None,
    cell=None,
) -> str:
    data: dict[str, object] = {
        "intent": intent,
        "grid": {"headers": headers, "rows": rows},
        "range": rng,
        "user_formula": user,
    }
    if cell is not None:
        data["cell"] = cell
    return json.dumps(data, separators=(",", ":"))


def amount(rng: random.Random) -> int:
    return rng.randrange(4, 120) * 5


def build(rng: random.Random) -> list[dict[str, object]]:
    cases: list[dict[str, object]] = []

    def add(
        case_id: str, input_text: str, formula: str, result: object, explanation: str
    ) -> None:
        reference = json.dumps(
            {"formula": formula, "result": result, "explanation": explanation},
            separators=(",", ":"),
        )
        cases.append(
            {
                "id": case_id,
                "input": input_text,
                "expected": {"formula": formula, "result": result},
                "reference_output": reference,
            }
        )

    # 1-3: SUMIF on a one-condition grid
    for idx in range(3):
        if idx == 2:
            headers = ["territory", "sales"]
        else:
            headers = ["region", "revenue"]
        count = rng.randrange(3, 6)
        rows = []
        for _ in range(count):
            rows.append([rng.choice(REGIONS), amount(rng)])
        target = rng.choice(REGIONS)
        rows[rng.randrange(count)][0] = target
        rows[rng.randrange(count)][0] = target
        rng.shuffle(rows)
        end = last_row(rows)
        label = headers[1]
        word = "territory" if headers[0] == "territory" else "region"
        intent = f"sum {label} for the {target} {word}"
        total = sum(int(row[1]) for row in rows if row[0] == target)
        formula = f'=SUMIF(A2:A{end},"{target}",B2:B{end})'
        add(
            f"heldout-sumif-{idx + 1}",
            card(intent, headers, rows, f"B2:B{end}"),
            formula,
            total,
            f"Adds {label} for the rows whose {word} is {target}.",
        )

    # 4-5: SUMIFS with region and quarter
    for idx in range(2):
        count = rng.randrange(4, 7)
        rows = []
        for _ in range(count):
            rows.append([rng.choice(REGIONS), rng.choice(QUARTERS), amount(rng)])
        target = rng.choice(REGIONS)
        quarter = rng.choice(QUARTERS)
        rows[0][0], rows[0][1] = target, quarter
        rows[1][0], rows[1][1] = target, quarter
        rng.shuffle(rows)
        end = last_row(rows)
        intent = f"sum revenue for the {target} region in {quarter}"
        total = sum(
            int(row[2]) for row in rows if row[0] == target and row[1] == quarter
        )
        formula = f'=SUMIFS(C2:C{end},A2:A{end},"{target}",B2:B{end},"{quarter}")'
        add(
            f"heldout-sumifs-{idx + 1}",
            card(intent, ["region", "quarter", "revenue"], rows, f"C2:C{end}"),
            formula,
            total,
            f"Adds revenue for {target} in {quarter} only.",
        )

    # 6-7: COUNTIF
    for idx in range(2):
        count = rng.randrange(3, 6)
        rows = [[rng.choice(REGIONS), amount(rng)] for _ in range(count)]
        target = rng.choice(REGIONS)
        rows[rng.randrange(count)][0] = target
        rows[rng.randrange(count)][0] = target
        rng.shuffle(rows)
        end = last_row(rows)
        hits = sum(1 for row in rows if row[0] == target)
        formula = f'=COUNTIF(A2:A{end},"{target}")'
        add(
            f"heldout-countif-{idx + 1}",
            card(
                f"count orders from the {target} region",
                ["region", "revenue"],
                rows,
                f"B2:B{end}",
            ),
            formula,
            hits,
            f"Counts the rows whose region is {target}.",
        )

    # 8-9: VLOOKUP
    for idx in range(2):
        count = rng.randrange(3, 6)
        rows = [[rng.choice(REGIONS), amount(rng)] for _ in range(count)]
        target = rng.choice(REGIONS)
        rows[rng.randrange(count)][0] = target
        end = last_row(rows)
        first = next(int(row[1]) for row in rows if row[0] == target)
        formula = f'=VLOOKUP("{target}",A2:B{end},2,FALSE)'
        add(
            f"heldout-vlookup-{idx + 1}",
            card(
                f"look up the revenue for the {target} region",
                ["region", "revenue"],
                rows,
                f"B2:B{end}",
            ),
            formula,
            first,
            f"Finds the first {target} row and returns its revenue.",
        )

    # 10-11: INDEX/MATCH
    for idx in range(2):
        count = rng.randrange(3, 6)
        rows = [[rng.choice(REGIONS), amount(rng)] for _ in range(count)]
        target = rng.choice(REGIONS)
        rows[rng.randrange(count)][0] = target
        end = last_row(rows)
        first = next(int(row[1]) for row in rows if row[0] == target)
        formula = f'=INDEX(B2:B{end},MATCH("{target}",A2:A{end},0))'
        add(
            f"heldout-index-match-{idx + 1}",
            card(
                f"find the revenue for the {target} region using INDEX and MATCH",
                ["region", "revenue"],
                rows,
                f"B2:B{end}",
            ),
            formula,
            first,
            f"Finds the {target} row and returns its revenue.",
        )

    # 12-13: IFERROR default for a missing region
    for idx in range(2):
        count = rng.randrange(3, 6)
        present = [rng.choice(REGIONS) for _ in range(count)]
        rows = [[present[i], amount(rng)] for i in range(count)]
        missing = next(
            region
            for region in ["South", "West", "East", "North"]
            if region not in present
        )
        end = last_row(rows)
        formula = f'=IFERROR(VLOOKUP("{missing}",A2:B{end},2,FALSE),0)'
        add(
            f"heldout-iferror-{idx + 1}",
            card(
                f"look up the revenue for the {missing} region, defaulting to 0 if it is missing",
                ["region", "revenue"],
                rows,
                f"B2:B{end}",
            ),
            formula,
            0,
            f"Looks up {missing} revenue and returns zero when missing.",
        )

    # 14-15: percent of total from clean grids (distinct from dev.jsonl)
    percent_grids = [
        [["West", 180], ["East", 60], ["West", 60]],
        [["West", 150], ["East", 50], ["North", 50]],
        [["West", 80], ["East", 120], ["West", 40], ["North", 160]],
        [["West", 75], ["East", 125], ["West", 50], ["North", 250]],
    ]
    for idx in range(2):
        rows = [
            list(row)
            for row in percent_grids[
                (idx + rng.randrange(len(percent_grids))) % len(percent_grids)
            ]
        ]
        target = "West"
        end = last_row(rows)
        part = sum(int(row[1]) for row in rows if row[0] == target)
        total = sum(int(row[1]) for row in rows)
        formula = f'=SUMIF(A2:A{end},"{target}",B2:B{end})/SUM(B2:B{end})'
        add(
            f"heldout-percent-{idx + 1}",
            card(
                f"what percent of total revenue comes from the {target} region",
                ["region", "revenue"],
                rows,
                f"B2:B{end}",
            ),
            formula,
            part / total,
            f"Divides {target} revenue by total revenue.",
        )

    # 16: running total at a middle row
    rows = [[rng.choice(REGIONS), amount(rng)] for _ in range(5)]
    cell_row = 5
    end = last_row(rows)
    running = sum(int(row[1]) for row in rows[: cell_row - 1])
    add(
        "heldout-running-total",
        card(
            f"running total of revenue through row {cell_row} in column C",
            ["region", "revenue"],
            rows,
            f"C2:C{end}",
            cell=f"C{cell_row}",
        ),
        f"=SUM($B$2:B{cell_row})",
        running,
        f"Adds revenue from the first row through row {cell_row}.",
    )

    # 17: rank of the first data row
    values = rng.sample(range(10, 200, 10), 4)
    rows = [[REGIONS[i % len(REGIONS)], values[i]] for i in range(4)]
    end = last_row(rows)
    rank = 1 + sum(1 for value in values if value > values[0])
    add(
        "heldout-rank",
        card(
            "rank the first region by revenue (1 = highest)",
            ["region", "revenue"],
            rows,
            f"C2:C{end}",
            cell="C2",
        ),
        f'=COUNTIF($B$2:$B${end},">"&B2)+1',
        rank,
        "Counts how many revenues are higher, then adds one.",
    )

    # 18: conditional flag on the first data row
    values = [amount(rng) for _ in range(4)]
    rows = [[REGIONS[i % len(REGIONS)], values[i]] for i in range(4)]
    end = last_row(rows)
    threshold = rng.choice([50, 100, 150])
    flag = "Yes" if values[0] >= threshold else "No"
    add(
        "heldout-flag",
        card(
            f"flag the first order when revenue is at least {threshold}",
            ["order", "revenue"],
            [[f"SO-{1000 + idx}", value] for idx, value in enumerate(values)],
            f"C2:C{end}",
            cell="C2",
        ),
        f'=IF(B2>={threshold},"Yes","No")',
        flag,
        f"Marks the first order Yes when revenue is at least {threshold}.",
    )

    # 19-20: user-supplied formulas, copied exactly and evaluated here
    rows = [[rng.choice(REGIONS), amount(rng)] for _ in range(4)]
    target = rng.choice(REGIONS)
    rows[0][0] = target
    end = last_row(rows)
    user_sumif = f'=SUMIF(A2:A{end},"{target}",B2:B{end})'
    total = sum(int(row[1]) for row in rows if row[0] == target)
    add(
        "heldout-user-sumif",
        card(
            f"use my formula to sum revenue for the {target} region",
            ["region", "revenue"],
            rows,
            f"B2:B{end}",
            user=user_sumif,
        ),
        user_sumif,
        total,
        "Uses the user's own formula on the grid.",
    )

    rows = [[rng.choice(REGIONS), amount(rng)] for _ in range(4)]
    target = rng.choice(REGIONS)
    rows[1][0] = target
    end = last_row(rows)
    user_countif = f'=COUNTIF(A2:A{end},"{target}")'
    hits = sum(1 for row in rows if row[0] == target)
    add(
        "heldout-user-countif",
        card(
            f"count the {target} region rows with my formula",
            ["region", "revenue"],
            rows,
            f"B2:B{end}",
            user=user_countif,
        ),
        user_countif,
        hits,
        "Counts matches with the user's own formula.",
    )

    return cases


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    root = Path(__file__).resolve().parents[2]
    out = (
        Path(args.out)
        if args.out
        else root / "skills" / "formula-advisor" / "evals" / "heldout.jsonl"
    )
    cases = build(random.Random(SEED))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        "\n".join(json.dumps(case) for case in cases) + "\n", encoding="utf-8"
    )
    print(f"wrote {len(cases)} cases to {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
