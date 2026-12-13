#!/usr/bin/env python3
"""Deterministic heldout generator for the editorial-chart-spec Project 90 skill.

Each record holds the real editorial facts: the chart request, a finding headline, a
subtitle, both axis titles with units, a source line, a brand accent, the category labels
and the data rows. The generator renders the brief text from that record and projects the
record onto the card keys to make `expected`, so expected never comes from running the
skill, its renderer, or its checker.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

SEED = 20261213
PALETTE = (
    "#1F6F5C",
    "#A3471F",
    "#2F4B7C",
    "#3F6B3A",
    "#6B3F73",
    "#8A6D1F",
    "#2B6E8C",
    "#7A3E4A",
)

RECORDS = [
    {
        "chart_type": "line",
        "title": "Downtown footfall recovered to its 2019 level",
        "subtitle": "Average weekly visits by district, 2026",
        "x_label": "Month",
        "y_label": "Weekly visits (thousands)",
        "source_note": "Source: City transport survey, 2026-11-02",
        "categories": ["Apr", "May", "Jun", "Jul", "Aug", "Sep"],
        "series": [
            ("Downtown", [88.4, 91.2, 96.5, 101.3, 104.8, 108.1]),
            ("Harbour", [61.2, 62.8, 64.1, 66.0, 65.4, 66.9]),
        ],
    },
    {
        "chart_type": "line",
        "title": "Cloud spend overtook on-premise before year end",
        "subtitle": "Infrastructure spend by type, fiscal 2026",
        "x_label": "Quarter",
        "y_label": "Spend (USD millions)",
        "source_note": "Source: IT finance report, 2026-10-21",
        "categories": ["Q1", "Q2", "Q3", "Q4"],
        "series": [
            ("Cloud", [7.8, 9.4, 11.6, 13.9]),
            ("On-premise", [12.1, 11.4, 10.2, 8.6]),
        ],
    },
    {
        "chart_type": "bar",
        "title": "Inbound calls peaked on Monday mornings",
        "subtitle": "Calls answered per weekday, October 2026",
        "x_label": "Weekday",
        "y_label": "Calls answered (count)",
        "source_note": "Source: Contact centre report, 2026-11-05",
        "categories": ["Mon", "Tue", "Wed", "Thu", "Fri"],
        "series": [("Calls", [4820, 4310, 3980, 3760, 3120])],
    },
    {
        "chart_type": "bar",
        "title": "Batch failures concentrated in the largest tenants",
        "subtitle": "Failed batch jobs in November 2026",
        "x_label": "Tenant tier",
        "y_label": "Failed jobs (count)",
        "source_note": "Source: Platform on-call review, 2026-12-01",
        "categories": ["Tier 1", "Tier 2", "Tier 3", "Tier 4"],
        "series": [("Failed jobs", [146, 58, 21, 6])],
    },
    {
        "chart_type": "grouped_bar",
        "title": "Q4 promotions beat Q3 in both sales regions",
        "subtitle": "Promotion revenue by region and quarter",
        "x_label": "Quarter",
        "y_label": "Promotion revenue (USD millions)",
        "source_note": "Source: Commercial review, 2026-01-12",
        "categories": ["Q1", "Q2", "Q3", "Q4"],
        "series": [
            ("North", [2.8, 3.1, 3.6, 4.9]),
            ("South", [2.1, 2.4, 2.7, 3.8]),
        ],
    },
    {
        "chart_type": "grouped_bar",
        "title": "Agencies won more pitches on every channel",
        "subtitle": "Pitch win rate by channel, 2026",
        "x_label": "Channel",
        "y_label": "Win rate (percent)",
        "source_note": "Source: Growth ops tracker, 2026-09-30",
        "categories": ["Search", "Social", "Email", "Display", "Video"],
        "series": [
            ("Agency", [38.4, 31.2, 27.5, 22.1, 19.8]),
            ("In-house", [29.6, 24.8, 21.3, 17.4, 14.2]),
            ("Freelance", [18.2, 15.6, 13.9, 11.2, 9.4]),
        ],
    },
    {
        "chart_type": "stacked_bar",
        "title": "Mobile became the largest traffic source",
        "subtitle": "Sessions by device, first half 2026",
        "x_label": "Month",
        "y_label": "Sessions (thousands)",
        "source_note": "Source: Analytics warehouse, 2026-07-14",
        "categories": ["Jan", "Feb", "Mar", "Apr", "May", "Jun"],
        "series": [
            ("Mobile", [410, 455, 512, 588, 640, 705]),
            ("Desktop", [380, 372, 361, 344, 330, 318]),
            ("Tablet", [64, 61, 58, 55, 52, 49]),
        ],
    },
    {
        "chart_type": "stacked_bar",
        "title": "Payroll and cloud drove the cost increase",
        "subtitle": "Operating cost by category, 2026",
        "x_label": "Quarter",
        "y_label": "Operating cost (USD millions)",
        "source_note": "Source: Management accounts, 2026-10-08",
        "categories": ["Q1", "Q2", "Q3", "Q4"],
        "series": [
            ("Payroll", [8.4, 8.9, 9.6, 10.2]),
            ("Cloud", [2.1, 2.6, 3.2, 3.9]),
            ("Facilities", [1.8, 1.8, 1.9, 2.0]),
        ],
    },
    {
        "chart_type": "scatter",
        "title": "Larger teams shipped fewer defects per release",
        "subtitle": "Team size against defect rate, 2026",
        "x_label": "Team size (engineers)",
        "y_label": "Defects per release (count)",
        "source_note": "Source: Engineering quality review, 2026-08-22",
        "categories": ["4", "6", "8", "10", "12", "14", "16"],
        "series": [("Teams", [6.8, 6.1, 5.4, 5.0, 4.4, 4.1, 3.7])],
    },
    {
        "chart_type": "scatter",
        "title": "Longer onboarding calls tracked with higher renewal",
        "subtitle": "Onboarding call length against renewal rate",
        "x_label": "Call length (minutes)",
        "y_label": "Renewal rate (percent)",
        "source_note": "Source: Customer success study, 2026-06-18",
        "categories": ["20", "30", "40", "50", "60", "70"],
        "series": [("Accounts", [61.2, 66.8, 71.4, 76.9, 81.2, 85.6])],
    },
    {
        "chart_type": "area",
        "title": "Grocery orders rose every month of the year",
        "subtitle": "Online grocery orders, 2026",
        "x_label": "Month",
        "y_label": "Orders (thousands)",
        "source_note": "Source: Retail ops dashboard, 2026-12-02",
        "categories": ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug"],
        "series": [("Orders", [312, 328, 341, 355, 372, 388, 401, 426])],
    },
    {
        "chart_type": "area",
        "title": "Library visits returned to their summer peak",
        "subtitle": "Visits per month, 2026",
        "x_label": "Month",
        "y_label": "Visits (count)",
        "source_note": "Source: Library service report, 2026-11-19",
        "categories": ["Mar", "Apr", "May", "Jun", "Jul", "Aug"],
        "series": [("Visits", [18400, 19800, 21600, 24300, 26100, 25400])],
    },
    {
        "chart_type": "histogram",
        "title": "Most invoices were paid within ten days",
        "subtitle": "Days to payment across 8,900 invoices",
        "x_label": "Days to payment (bin)",
        "y_label": "Invoices (count)",
        "source_note": "Source: Accounts receivable report, 2026-09-11",
        "categories": ["0-5", "5-10", "10-15", "15-20", "20-25", "25-30"],
        "series": [("Invoices", [3400, 2900, 1500, 700, 280, 120])],
    },
    {
        "chart_type": "histogram",
        "title": "Delivery delays clustered at two to four days",
        "subtitle": "Delay length across 5,600 shipments",
        "x_label": "Delay (days)",
        "y_label": "Shipments (count)",
        "source_note": "Source: Carrier scorecard, 2026-05-27",
        "categories": ["0-1", "1-2", "2-3", "3-4", "4-5", "5-6"],
        "series": [("Shipments", [620, 1140, 1580, 1310, 640, 310])],
    },
    {
        "chart_type": "waterfall",
        "title": "Price rises more than offset customer losses",
        "subtitle": "Annual recurring revenue bridge, 2026",
        "x_label": "Driver",
        "y_label": "ARR (USD millions)",
        "source_note": "Source: Revenue bridge pack, 2026-11-28",
        "categories": ["Opening", "Price", "Churn", "Upsell", "Close"],
        "series": [("ARR", [128.0, 24.0, -31.0, 12.0, 133.0])],
    },
    {
        "chart_type": "waterfall",
        "title": "Cost programme lifted operating margin by 4 points",
        "subtitle": "Margin bridge, fiscal 2026",
        "x_label": "Driver",
        "y_label": "Operating margin (percent)",
        "source_note": "Source: Finance board pack, 2026-10-30",
        "categories": ["Opening", "Procurement", "Cloud", "Headcount", "Close"],
        "series": [("Margin", [18.4, 3.1, -1.2, 2.6, 22.9])],
    },
    {
        "chart_type": "heatmap",
        "title": "Tuesday mornings carried the highest call load",
        "subtitle": "Calls by day and hour, Q1 2026",
        "x_label": "Hour of day",
        "y_label": "Day of week",
        "source_note": "Source: Contact centre export, 2026-04-06",
        "categories": ["08", "10", "12", "14", "16", "18"],
        "series": [
            ("Mon", [48, 66, 58, 52, 44, 30]),
            ("Tue", [52, 74, 63, 57, 47, 33]),
            ("Thu", [41, 58, 54, 49, 40, 27]),
            ("Sat", [12, 19, 22, 20, 16, 9]),
        ],
    },
    {
        "chart_type": "heatmap",
        "title": "Weekends ran the lowest desk occupancy",
        "subtitle": "Desk occupancy by day, Q4 2026",
        "x_label": "Week",
        "y_label": "Floor",
        "source_note": "Source: Facilities badge data, 2026-12-04",
        "categories": ["W40", "W41", "W42", "W43", "W44"],
        "series": [
            ("Floor 2", [62, 58, 55, 61, 49]),
            ("Floor 3", [71, 68, 64, 70, 57]),
            ("Floor 4", [44, 41, 39, 43, 33]),
        ],
    },
]
assert len(RECORDS) >= 15


def brief(card: dict) -> str:
    lines = [
        f"CHART: {card['chart_type']}",
        f"HEADLINE: {card['title']}",
        f"SUBTITLE: {card['subtitle']}",
        f"X AXIS: {card['x_label']}",
        f"Y AXIS: {card['y_label']}",
        f"SOURCE: {card['source_note']}",
        f"ACCENT: {card['accent_color']}",
        "CATEGORIES: " + ", ".join(card["categories"]),
        "DATA:",
    ]
    for entry in card["series"]:
        lines.append(
            f"{entry['name']}: " + ", ".join(str(value) for value in entry["values"])
        )
    return "\n".join(lines)


def unit_of(label: str) -> str:
    if "(" in label and label.endswith(")"):
        return label.split("(")[-1][:-1]
    return ""


def build_cases() -> list[dict]:
    cases = []
    for index, record in enumerate(RECORDS, start=1):
        card = {
            "chart_type": record["chart_type"],
            "title": record["title"],
            "subtitle": record["subtitle"],
            "x_label": record["x_label"],
            "y_label": record["y_label"],
            "source_note": record["source_note"],
            "accent_color": PALETTE[(index * 3) % len(PALETTE)],
            "categories": list(record["categories"]),
            "series": [
                {"name": name, "values": list(values)}
                for name, values in record["series"]
            ],
        }
        expected = json.loads(json.dumps(card))
        expected["unit"] = unit_of(card["y_label"])
        cases.append(
            {"id": f"heldout-{index:02d}", "input": brief(card), "expected": expected}
        )
    return cases


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--out",
        default=str(
            Path(__file__).resolve().parents[2]
            / "skills"
            / "editorial-chart-spec"
            / "evals"
            / "heldout.jsonl"
        ),
    )
    args = parser.parse_args()
    cases = build_cases()
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        "\n".join(json.dumps(case, ensure_ascii=False) for case in cases) + "\n",
        encoding="utf-8",
    )
    kinds = sorted({case["expected"]["chart_type"] for case in cases})
    print(f"wrote {len(cases)} cases to {out}")
    print("chart types:", ", ".join(kinds))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
