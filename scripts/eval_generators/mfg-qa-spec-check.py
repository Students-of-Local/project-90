#!/usr/bin/env python3
"""Deterministic generator for the mfg-qa-spec-check heldout split.

Each record below is a real-world inspection scenario (CNC first piece, CMM log,
incoming AQL sample, plating coupon, structural torque, jobsite framing, electromechanical
angle check).  The sheet text is built from the record, and the expected inspection report
is computed from the same record with exact Decimal arithmetic implemented here -- never by
running the skill or its checker.  Writes skills/mfg-qa-spec-check/evals/heldout.jsonl.
"""

from __future__ import annotations

import json
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "skills" / "mfg-qa-spec-check" / "evals" / "heldout.jsonl"

YIELD_QUANT = Decimal("0.01")
MEAN_QUANT = Decimal("0.0001")


def fmt(value: Decimal) -> str:
    text = format(value.normalize(), "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return "0" if text in {"", "-0", "-"} else text


def parse_fraction(text: str) -> Decimal:
    if "/" in text:
        whole, _, frac = text.partition(" ")
        if frac:
            numerator, denominator = frac.split("/")
            return Decimal(whole) + Decimal(numerator) / Decimal(denominator)
        numerator, denominator = text.split("/")
        return Decimal(numerator) / Decimal(denominator)
    return Decimal(text)


def expected_report(record: dict) -> dict:
    nominal = parse_fraction(record["nominal"])
    tol_plus = abs(parse_fraction(record["tol_plus"]))
    tol_minus = abs(parse_fraction(record["tol_minus"]))
    usl = nominal + tol_plus
    lsl = nominal - tol_minus
    samples = []
    values = []
    for sample_id, measured in record["rows"]:
        value = parse_fraction(measured)
        values.append(value)
        if value > usl:
            status = "OOS_HIGH"
        elif value < lsl:
            status = "OOS_LOW"
        else:
            status = "PASS"
        samples.append(
            {"sample_id": sample_id, "measured": fmt(value), "status": status}
        )
    total = Decimal(len(values))
    pass_count = sum(1 for row in samples if row["status"] == "PASS")
    fail_count = len(samples) - pass_count
    yield_pct = (Decimal(100) * Decimal(pass_count) / total).quantize(
        YIELD_QUANT, rounding=ROUND_HALF_UP
    )
    mean = (sum(values, Decimal(0)) / total).quantize(
        MEAN_QUANT, rounding=ROUND_HALF_UP
    )
    return {
        "lot_id": record["lot"],
        "part_number": record["part"],
        "unit": record["unit"],
        "nominal": fmt(nominal),
        "tol_plus": fmt(tol_plus),
        "tol_minus": fmt(tol_minus),
        "usl": fmt(usl),
        "lsl": fmt(lsl),
        "samples": samples,
        "pass_count": pass_count,
        "fail_count": fail_count,
        "yield_pct": fmt(yield_pct),
        "mean": fmt(mean),
        "min_val": fmt(min(values)),
        "max_val": fmt(max(values)),
        "lot_disposition": "ACCEPT" if fail_count == 0 else "QUARANTINE",
    }


def tol_text(record: dict) -> str:
    if record["tol_plus"] == record["tol_minus"]:
        return f"\u00b1{record['tol_plus']}"
    return f"+{record['tol_plus']} / -{record['tol_minus']}"


def sheet_first_piece(record: dict) -> str:
    rows = "\n".join(f"{sid:<9}{value}" for sid, value in record["rows"])
    return (
        "FIRST PIECE INSPECTION REPORT\n"
        f"Work Order: {record['wo']}        Machine: {record['machine']}\n"
        f"Operator: {record['operator']}        Inspector: {record['inspector']}        "
        f"Date: {record['date']}\n"
        f"Gage: {record['gage']}\n"
        "\n"
        f"PART NUMBER: {record['part']}\n"
        f"LOT NO.: {record['lot']}\n"
        f"CHARACTERISTIC: {record['characteristic']}\n"
        f"DRAWING CALL OUT: {record['nominal']} {record['unit']}  {tol_text(record)}\n"
        "\n"
        f"SAMPLE   READING ({record['unit']})\n"
        f"{rows}\n"
    )


def sheet_cmm(record: dict) -> str:
    rows = "\n".join(f"{sid:<9}{value}" for sid, value in record["rows"])
    return (
        f"CMM INSPECTION LOG - PROGRAM {record['program']}\n"
        f"Run: {record['run']}        Date: {record['date']}\n"
        f"Part: {record['part']}        Lot: {record['lot']}\n"
        f"Feature: {record['characteristic']}\n"
        f"SPEC: {record['nominal']} {record['unit']}  {tol_text(record)}\n"
        "\n"
        f"POINT   ACTUAL ({record['unit']})\n"
        f"{rows}\n"
    )


def sheet_incoming(record: dict) -> str:
    rows = "\n".join(f"{sid:<9}{value}" for sid, value in record["rows"])
    return (
        "INCOMING INSPECTION RECORD\n"
        f"Supplier: {record['supplier']}        Receiving date: {record['date']}\n"
        f"Part: {record['part']}        Lot: {record['lot']}\n"
        f"Spec: {record['nominal']} {record['unit']}  {tol_text(record)}\n"
        "Samples pulled per ANSI/ASQ Z1.4, normal inspection, level II.\n"
        "\n"
        f"SAMPLE   {record['characteristic'].upper()} ({record['unit']})\n"
        f"{rows}\n"
    )


def sheet_jobsite(record: dict) -> str:
    rows = "\n".join(f"{sid:<9}{value}" for sid, value in record["rows"])
    return (
        f"{record['site']} INSPECTION REPORT\n"
        f"Project: {record['project']}        Date: {record['date']}\n"
        f"Superintendent: {record['superintendent']}        Inspector: {record['inspector']}\n"
        f"Location: {record['location']}\n"
        f"Item: {record['part']}\n"
        f"Lot: {record['lot']}\n"
        f"Spec: {record['characteristic']} {record['nominal']} {record['unit']}  {tol_text(record)}\n"
        "\n"
        f"POINT   {record['characteristic'].upper()} ({record['unit']})\n"
        f"{rows}\n"
    )


def rec(**kwargs) -> dict:
    base = {
        "wo": "WO-0",
        "machine": "Haas VF-2",
        "operator": "J. Marsh",
        "inspector": "P. Osei",
        "date": "2026-12-01",
        "gage": "calibrated gage",
        "characteristic": "bore diameter",
        "program": "PART-1",
        "run": "09:15",
        "supplier": "Northline Polymers",
        "site": "FRAMING",
        "project": "Project",
        "superintendent": "R. Diaz",
        "location": "level 1",
    }
    base.update(kwargs)
    return base


RECORDS = [
    rec(
        wo="WO-22814",
        machine="Haas ST-20 #2",
        operator="R. Alvarez",
        inspector="T. Okafor",
        date="2026-11-18",
        gage="micrometer 25-50 mm, cal 2027-03",
        part="SHF-3310-C",
        lot="LOT-90115",
        characteristic="journal diameter",
        nominal="25.40",
        tol_plus="0.10",
        tol_minus="0.05",
        unit="mm",
        rows=[
            ("S-01", "25.44"),
            ("S-02", "25.52"),
            ("S-03", "25.50"),
            ("S-04", "25.34"),
            ("S-05", "25.38"),
            ("S-06", "25.55"),
            ("S-07", "25.41"),
            ("S-08", "25.47"),
        ],
    ),
    rec(
        wo="WO-22903",
        machine="Mazak QT-250",
        operator="L. Chen",
        inspector="M. Duarte",
        date="2026-11-19",
        gage="bore gage 0.3-0.4 in, cal 2026-10",
        part="BUSH-7712-A",
        lot="26-11-421",
        characteristic="pilot bore diameter",
        nominal="0.3750",
        tol_plus="0.0025",
        tol_minus="0.0025",
        unit="in",
        rows=[
            ("1", "0.3742"),
            ("2", "0.3775"),
            ("3", "0.3761"),
            ("4", "0.3730"),
            ("5", "0.3750"),
            ("6", "0.3790"),
        ],
    ),
    rec(
        wo="WO-23011",
        machine="Okuma LB-3000",
        operator="A. Petrov",
        inspector="S. Whitcomb",
        date="2026-11-20",
        gage="plug gage set, cal 2027-01",
        part="SPACER-9021",
        lot="HT-2026-884",
        characteristic="overall thickness",
        nominal="12.00",
        tol_plus="0.00",
        tol_minus="0.20",
        unit="mm",
        rows=[
            ("P1", "11.98"),
            ("P2", "11.92"),
            ("P3", "12.01"),
            ("P4", "11.88"),
            ("P5", "11.95"),
            ("P6", "11.84"),
            ("P7", "11.90"),
        ],
    ),
    rec(
        wo="WO-23088",
        machine="Haas UMC-750",
        operator="D. Whitfield",
        inspector="K. Bello",
        date="2026-11-21",
        gage="pin gage set, cal 2026-09",
        part="BRK-8841-02",
        lot="FAI-2601-19",
        characteristic="mounting hole diameter",
        nominal="2.000",
        tol_plus="0.015",
        tol_minus="0.000",
        unit="in",
        rows=[
            ("12-A", "2.0042"),
            ("12-B", "2.0149"),
            ("12-C", "1.9998"),
            ("12-D", "2.0000"),
            ("12-E", "2.0170"),
            ("12-F", "2.0080"),
        ],
    ),
    rec(
        wo="WO-23120",
        machine="Okamoto grinder",
        operator="H. Sato",
        inspector="Y. Mori",
        date="2026-11-22",
        gage="Mitutoyo SJ-210, cal 2027-01",
        part="MANDREL-4410",
        lot="SF-2026-455",
        characteristic="surface roughness Ra",
        nominal="1.6",
        tol_plus="0.4",
        tol_minus="0.4",
        unit="um",
        rows=[
            ("R1", "1.58"),
            ("R2", "1.94"),
            ("R3", "2.01"),
            ("R4", "1.62"),
            ("R5", "1.20"),
        ],
    ),
    rec(
        wo="WO-23155",
        machine="Chemline 3",
        operator="B. Nwosu",
        inspector="C. Ibarra",
        date="2026-11-23",
        gage="XRF XD-3, cal due 2027-02",
        part="PANEL-5521",
        lot="PCB-26-208-A",
        characteristic="copper plating thickness",
        nominal="3.5",
        tol_plus="0.5",
        tol_minus="0.5",
        unit="mil",
        rows=[
            ("C1", "3.48"),
            ("C2", "3.62"),
            ("C3", "3.51"),
            ("C4", "3.99"),
            ("C5", "3.20"),
            ("C6", "3.55"),
            ("C7", "4.01"),
        ],
    ),
    rec(
        wo="WO-23202",
        machine="Torque cell 2",
        operator="G. Ramos",
        inspector="J. Whitaker",
        date="2026-11-24",
        gage="Norbar 300 ft-lb, cal 2026-08",
        part="COL-ANCHOR-B",
        lot="TQ-9981",
        characteristic="bolt torque",
        nominal="90",
        tol_plus="5",
        tol_minus="5",
        unit="ft-lb",
        rows=[
            ("B-1", "92"),
            ("B-2", "88"),
            ("B-3", "85"),
            ("B-4", "96"),
            ("B-5", "90"),
            ("B-6", "84"),
        ],
    ),
    rec(
        wo="WO-23244",
        machine="Rotary table 4",
        operator="E. Kowalski",
        inspector="N. Adeyemi",
        date="2026-11-25",
        gage="digital inclinometer, cal 2027-05",
        part="FIXTURE-330",
        lot="ANG-2026-032",
        characteristic="fixture angle",
        nominal="45.0",
        tol_plus="0.5",
        tol_minus="0.5",
        unit="deg",
        rows=[
            ("A1", "45.2"),
            ("A2", "44.6"),
            ("A3", "45.0"),
            ("A4", "44.4"),
            ("A5", "45.5"),
            ("A6", "45.9"),
        ],
    ),
    rec(
        wo="WO-23301",
        machine="Brother S700",
        operator="M. Silva",
        inspector="P. Osei",
        date="2026-11-26",
        gage="bore micrometer, cal 2027-02",
        part="VALVE-1120-03",
        lot="LOT-91208",
        characteristic="spool bore diameter",
        nominal="8.000",
        tol_plus="0.025",
        tol_minus="0.010",
        unit="mm",
        rows=[
            ("1", "8.004"),
            ("2", "7.995"),
            ("3", "8.012"),
            ("4", "7.988"),
            ("5", "8.025"),
            ("6", "8.001"),
            ("7", "7.979"),
            ("8", "8.019"),
            ("9", "8.010"),
        ],
    ),
    rec(
        site="FRAMING",
        project="Maple Ridge Lot 14",
        superintendent="D. Whitfield",
        inspector="K. Bello",
        location="second floor, wall line C",
        date="2026-11-27",
        part="WALL-C",
        lot="JOB-2214-FRM",
        characteristic="stud spacing",
        nominal="16",
        tol_plus="1/2",
        tol_minus="1/2",
        unit="in",
        rows=[
            ("N-1", "16 1/8"),
            ("N-2", "15 3/4"),
            ("N-3", "16 1/2"),
            ("N-4", "15 1/2"),
            ("N-5", "16 5/8"),
            ("N-6", "16 3/8"),
            ("N-7", "15 7/8"),
            ("N-8", "16 1/4"),
        ],
    ),
    rec(
        site="MASONRY",
        project="Benson Rd Addition",
        superintendent="H. Torres",
        inspector="L. Fields",
        location="north foundation wall",
        date="2026-11-28",
        part="BLOCK-COURSE-A",
        lot="JOB-2298-MSN",
        characteristic="mortar joint thickness",
        nominal="3/8",
        tol_plus="1/16",
        tol_minus="1/16",
        unit="in",
        rows=[
            ("J-1", "7/16"),
            ("J-2", "3/8"),
            ("J-3", "5/16"),
            ("J-4", "1/2"),
            ("J-5", "13/32"),
            ("J-6", "11/32"),
        ],
    ),
    rec(
        wo="WO-23388",
        machine="DMG MORI NLX",
        operator="T. Brennan",
        inspector="S. Whitcomb",
        date="2026-11-29",
        gage="laser micrometer, cal 2027-03",
        part="ROLLER-8801",
        lot="LOT-91344",
        characteristic="outer diameter",
        nominal="150.00",
        tol_plus="0.50",
        tol_minus="0.50",
        unit="mm",
        rows=[
            ("R-01", "150.20"),
            ("R-02", "149.60"),
            ("R-03", "150.50"),
            ("R-04", "149.51"),
            ("R-05", "150.00"),
            ("R-06", "150.61"),
            ("R-07", "149.88"),
            ("R-08", "150.12"),
            ("R-09", "149.74"),
            ("R-10", "150.35"),
        ],
    ),
    rec(
        wo="WO-23410",
        machine="Haas Mini Mill",
        operator="K. Lund",
        inspector="M. Duarte",
        date="2026-11-30",
        gage="dial indicator, cal 2026-12",
        part="SHIM-2204",
        lot="LOT-91402",
        characteristic="shim thickness",
        nominal="0.125",
        tol_plus="0.005",
        tol_minus="0.005",
        unit="in",
        rows=[
            ("1", "0.1248"),
            ("2", "0.1301"),
            ("3", "0.1199"),
            ("4", "0.1250"),
            ("5", "0.1272"),
        ],
    ),
    rec(
        wo="WO-23466",
        machine="Chemline 1",
        operator="B. Nwosu",
        inspector="C. Ibarra",
        date="2026-12-01",
        gage="XRF XD-1, cal due 2027-04",
        part="PANEL-6602",
        lot="PCB-26-215-C",
        characteristic="solder mask thickness",
        nominal="1.8",
        tol_plus="0.2",
        tol_minus="0.2",
        unit="mil",
        rows=[
            ("C1", "1.84"),
            ("C2", "1.72"),
            ("C3", "1.80"),
            ("C4", "1.96"),
            ("C5", "1.65"),
            ("C6", "1.90"),
        ],
    ),
    rec(
        wo="WO-23501",
        machine="Torque cell 1",
        operator="G. Ramos",
        inspector="J. Whitaker",
        date="2026-12-02",
        gage="Norbar 600 ft-lb, cal 2026-07",
        part="TOWER-BOLT-SET",
        lot="TQ-10044",
        characteristic="anchor bolt torque",
        nominal="250",
        tol_plus="25",
        tol_minus="25",
        unit="ft-lb",
        rows=[
            ("B-1", "210"),
            ("B-2", "205"),
            ("B-3", "215"),
            ("B-4", "200"),
            ("B-5", "220"),
            ("B-6", "208"),
        ],
    ),
    rec(
        wo="WO-23544",
        machine="Citizen L20",
        operator="H. Sato",
        inspector="Y. Mori",
        date="2026-12-03",
        gage="pin gage set, cal 2027-01",
        part="PIN-4471-B",
        lot="LOT-91518",
        characteristic="pin diameter",
        nominal="4.75",
        tol_plus="0.03",
        tol_minus="0.03",
        unit="mm",
        rows=[
            ("1", "4.762"),
            ("2", "4.741"),
            ("3", "4.780"),
            ("4", "4.720"),
            ("5", "4.750"),
            ("6", "4.769"),
            ("7", "4.731"),
            ("8", "4.758"),
            ("9", "4.744"),
            ("10", "4.772"),
            ("11", "4.719"),
            ("12", "4.751"),
        ],
    ),
    rec(
        wo="WO-23590",
        machine="Optical comparator",
        operator="A. Petrov",
        inspector="N. Adeyemi",
        date="2026-12-04",
        gage="vision system, cal 2027-02",
        part="NOZZLE-7788",
        lot="LOT-91620",
        characteristic="orifice diameter",
        nominal="0.8",
        tol_plus="0.2",
        tol_minus="0.0",
        unit="um",
        rows=[
            ("N1", "0.80"),
            ("N2", "0.95"),
            ("N3", "1.00"),
            ("N4", "0.88"),
            ("N5", "1.01"),
            ("N6", "0.84"),
        ],
    ),
    rec(
        site="MECHANICAL",
        project="Stone Quarry Rd Retrofit",
        superintendent="R. Diaz",
        inspector="L. Fields",
        location="roof curb unit 3",
        date="2026-12-05",
        part="CURB-3",
        lot="JOB-2301-MECH",
        characteristic="duct angle",
        nominal="90.0",
        tol_plus="1.0",
        tol_minus="1.0",
        unit="deg",
        rows=[
            ("PT-1", "90.4"),
            ("PT-2", "91.6"),
            ("PT-3", "89.2"),
            ("PT-4", "90.0"),
            ("PT-5", "88.9"),
        ],
    ),
]

TEMPLATES = (sheet_first_piece, sheet_cmm, sheet_incoming, sheet_jobsite)


def build_cases() -> list[dict]:
    cases = []
    for index, record in enumerate(RECORDS, start=1):
        builder = TEMPLATES[(index - 1) % len(TEMPLATES)]
        cases.append(
            {
                "id": f"heldout-{index:02d}-{record['part'].lower()}",
                "input": builder(record),
                "expected": expected_report(record),
            }
        )
    return cases


def main() -> int:
    cases = build_cases()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(
        "\n".join(json.dumps(c, ensure_ascii=False) for c in cases) + "\n",
        encoding="utf-8",
    )
    print(f"wrote {len(cases)} heldout cases to {OUT}")
    for case in cases:
        print(
            case["id"],
            case["expected"]["yield_pct"],
            case["expected"]["lot_disposition"],
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
