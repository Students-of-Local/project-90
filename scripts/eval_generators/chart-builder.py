#!/usr/bin/env python3
"""Deterministic heldout generator for the chart-builder Project 90 skill.

Each case starts as a business record (metric, unit, categories, values, source). The
card is projected from that record here, in this file, and never by importing or
running the skill or its checker. The card is both the request payload and the
expected answer, so the split cannot drift from its records.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

SEED = 20261213
CASE_COUNT = 18
CHARTS = {
    "bar",
    "line",
    "area",
    "scatter",
    "pie",
    "histogram",
    "stacked_bar",
    "grouped_bar",
}


def _series(name, categories, values, color=None):
    assert len(categories) == len(values), (name, categories, values)
    return {
        "name": name,
        "color": color,
        "points": [{"x": str(x), "y": float(y)} for x, y in zip(categories, values)],
    }


def _card(
    chart, title, subtitle, x_label, y_label, unit, source, series, annotations=None
):
    return {
        "chart": chart,
        "title": title,
        "subtitle": subtitle,
        "x_label": x_label,
        "y_label": y_label,
        "unit": unit,
        "source": source,
        "series": series,
        "annotations": annotations or [],
    }


def records() -> list:
    q = ["Q1", "Q2", "Q3", "Q4"]
    m = ["Jan", "Feb", "Mar", "Apr", "May", "Jun"]
    return [
        _card(
            "bar",
            "Churn fell to 1.8% by Q4",
            "Enterprise accounts, monthly average",
            "Quarter",
            "Monthly churn",
            "%",
            "Retention report, 15 Jan 2026",
            [_series("Churn", q, [2.6, 2.4, 2.1, 1.8])],
            [{"x": "Q4", "text": "Target was 2.0%"}],
        ),
        _card(
            "bar",
            "Qualified leads grew every month since March",
            "Inbound marketing, all segments",
            "Month",
            "Qualified leads",
            None,
            "Marketing ops, 2 Jul 2026",
            [_series("Leads", m, [420, 468, 512, 579, 634, 701])],
            [{"x": "Jun", "text": "New scoring model"}],
        ),
        _card(
            "line",
            "Gross margin held above 70% all year",
            "Subscription and services blended",
            "Month",
            "Gross margin",
            "%",
            "Finance close, 12 Jan 2026",
            [_series("Margin", m, [71.2, 70.8, 71.6, 72.1, 70.9, 71.4])],
            [{"x": "May", "text": "Hosting repricing"}],
        ),
        _card(
            "line",
            "Self-serve trials outgrew sales-led trials",
            "New trials per month",
            "Month",
            "Trials",
            None,
            "Pipeline report, 5 May 2026",
            [
                _series("Self-serve", m, [1240, 1380, 1465, 1580, 1712, 1904]),
                _series("Sales-led", m, [810, 842, 879, 918, 964, 1012]),
            ],
            [],
        ),
        _card(
            "area",
            "Monthly recurring revenue passed $900k",
            None,
            "Month",
            "MRR",
            "$k",
            "Finance close, 3 Aug 2026",
            [_series("MRR", m, [640, 690, 742, 798, 856, 912])],
            [{"x": "Jun", "text": "900k crossed"}],
        ),
        _card(
            "area",
            "Data storage grew 2.4 times in six months",
            "Production buckets only",
            "Month",
            "Stored data",
            "TB",
            "Infra report, 2 Jul 2026",
            [_series("Stored", m, [24.1, 29.5, 36.2, 44.8, 52.3, 58.9])],
            [],
        ),
        _card(
            "scatter",
            "Checkout errors spike above 1,200 sessions a minute",
            "Peak-hour load test",
            "Sessions per minute",
            "Checkout errors",
            "per 1k",
            "Load test, 18 Mar 2026",
            [
                _series(
                    "Errors",
                    ["300", "500", "700", "900", "1200", "1500"],
                    [0.4, 0.6, 0.9, 1.6, 4.8, 8.2],
                )
            ],
            [{"x": "1200", "text": "Error budget spent"}],
        ),
        _card(
            "scatter",
            "Desktop converts better than mobile at every spend level",
            "Paid search, four-week cohorts",
            "Ad spend ($k)",
            "Conversion rate",
            "%",
            "Growth review, 22 Apr 2026",
            [
                _series(
                    "Desktop", ["5", "10", "15", "20", "25"], [3.4, 3.8, 4.1, 4.4, 4.6]
                ),
                _series(
                    "Mobile", ["5", "10", "15", "20", "25"], [2.1, 2.3, 2.5, 2.7, 2.8]
                ),
            ],
            [],
        ),
        _card(
            "pie",
            "Organic search brings 44% of new visitors",
            "Traffic mix, last 90 days",
            "Channel",
            "Visitors",
            None,
            "Analytics export, 1 May 2026",
            [
                _series(
                    "Visitors",
                    ["Organic", "Paid", "Referral", "Social", "Direct"],
                    [52800, 26400, 18000, 14400, 8400],
                )
            ],
            [],
        ),
        _card(
            "pie",
            "Two plans account for 81% of subscriptions",
            "Active subscriptions, March",
            "Plan",
            "Share",
            "%",
            "Billing report, 4 Apr 2026",
            [_series("Share", ["Basic", "Pro", "Team", "Enterprise"], [45, 36, 14, 5])],
            [],
        ),
        _card(
            "histogram",
            "Half of orders land between $50 and $100",
            "116,000 orders, last quarter",
            "Order value",
            "Orders",
            None,
            "Commerce report, 9 Apr 2026",
            [
                _series(
                    "Orders",
                    ["0-25", "25-50", "50-75", "75-100", "100-150", "150+"],
                    [1200, 2400, 3100, 2600, 1700, 600],
                )
            ],
            [{"x": "50-75", "text": "Peak bin"}],
        ),
        _card(
            "histogram",
            "Sessions cluster around 3 to 6 minutes",
            "Product usage, 34,000 sessions",
            "Session length",
            "Sessions",
            None,
            None,
            [
                _series(
                    "Sessions",
                    [
                        "0-1 min",
                        "1-3 min",
                        "3-6 min",
                        "6-10 min",
                        "10-20 min",
                        "20+ min",
                    ],
                    [4200, 8800, 12400, 6100, 2100, 500],
                )
            ],
            [],
        ),
        _card(
            "stacked_bar",
            "Subscriptions grew in all three regions",
            "Active subscriptions by region",
            "Quarter",
            "Subscriptions",
            None,
            "Subscriptions report, 11 Jan 2026",
            [
                _series("Americas", q, [8200, 8640, 9120, 9680]),
                _series("EMEA", q, [5400, 5860, 6240, 6710]),
                _series("APAC", q, [3100, 3380, 3560, 3890]),
            ],
            [],
        ),
        _card(
            "stacked_bar",
            "Cloud revenue now leads every quarter",
            "Revenue by product line",
            "Quarter",
            "Revenue",
            "$k",
            "Finance close, 19 Jan 2026",
            [
                _series("Cloud", q, [412, 468, 515, 574]),
                _series("License", q, [380, 372, 361, 350]),
                _series("Services", q, [210, 218, 224, 231]),
            ],
            [],
        ),
        _card(
            "grouped_bar",
            "Actual beat plan in Q3 and Q4",
            "Revenue against the annual operating plan",
            "Quarter",
            "Revenue",
            "$M",
            "Finance close, 20 Jan 2026",
            [
                _series("Actual", q, [12.4, 13.1, 14.8, 16.2]),
                _series("Plan", q, [12.8, 13.4, 14.0, 15.0]),
            ],
            [{"x": "Q3", "text": "First beat"}],
        ),
        _card(
            "grouped_bar",
            "Retail beat wholesale in every month",
            "Units shipped by channel",
            "Month",
            "Units",
            None,
            "Logistics report, 6 Jul 2026",
            [
                _series("Retail", m, [4820, 5100, 5340, 5680, 6010, 6420]),
                _series("Wholesale", m, [4210, 4390, 4520, 4680, 4810, 4980]),
            ],
            [],
        ),
        _card(
            "bar",
            "Refund rate doubled after the May release",
            "Monthly refunds, all plans",
            "Month",
            "Refund rate",
            "%",
            "Payments report, 12 Jun 2026",
            [_series("Refund rate", m, [1.1, 1.0, 1.2, 1.1, 2.3, 2.4], "#A23B2A")],
            [{"x": "May", "text": "Release 4.2"}],
        ),
        _card(
            "line",
            "Onboarding time fell to 9 minutes",
            "Median time to first dashboard",
            "Month",
            "Minutes",
            None,
            "Product analytics, 2 Aug 2026",
            [_series("Median time", m, [22, 19, 16, 13, 11, 9], "#2F5D8A")],
            [{"x": "Apr", "text": "Guided setup"}],
        ),
    ]


def _validate(record: dict) -> None:
    """Generator-side structural checks, independent of the skill."""
    assert record["chart"] in CHARTS, record["chart"]
    for key in ("title", "x_label", "y_label"):
        assert isinstance(record[key], str) and record[key].strip(), key
    for key in ("subtitle", "unit", "source"):
        assert record[key] is None or (
            isinstance(record[key], str) and record[key].strip()
        ), key
    assert 1 <= len(record["series"]) <= 6
    colors = {item["color"] for item in record["series"] if item["color"]}
    assert len(colors) <= 1, colors
    xs = []
    for item in record["series"]:
        assert item["name"].strip()
        assert item["color"] is None or (
            len(item["color"]) == 7
            and item["color"][0] == "#"
            and all(ch in "0123456789abcdefABCDEF" for ch in item["color"][1:])
        )
        assert 1 <= len(item["points"]) <= 12
        for point in item["points"]:
            assert isinstance(point["x"], str) and point["x"].strip()
            assert isinstance(point["y"], float)
            if point["x"] not in xs:
                xs.append(point["x"])
    assert len(xs) <= 8, xs
    for note in record["annotations"]:
        assert note["x"] in xs, note
        assert note["text"].strip()
    if record["chart"] == "pie":
        assert len(record["series"]) == 1
        assert all(point["y"] >= 0 for point in record["series"][0]["points"])


def build(seed: int = SEED, count: int = CASE_COUNT) -> list:
    _ = (seed, count)
    rows = []
    for index, record in enumerate(records(), start=1):
        _validate(record)
        path = f"/tmp/charts/heldout-{index:02d}.svg"
        rows.append(
            {
                "id": f"chart-held-{index:02d}",
                "input": "OUT: " + path + "\n" + json.dumps(record),
                "expected": record,
            }
        )
    return rows


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=None)
    ap.add_argument("--seed", type=int, default=SEED)
    ap.add_argument("--count", type=int, default=CASE_COUNT)
    args = ap.parse_args()
    out = (
        Path(args.out)
        if args.out
        else Path(__file__).resolve().parents[2]
        / "skills"
        / "chart-builder"
        / "evals"
        / "heldout.jsonl"
    )
    rows = build(args.seed, args.count)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"wrote {len(rows)} heldout cases to {out}")


if __name__ == "__main__":
    main()
