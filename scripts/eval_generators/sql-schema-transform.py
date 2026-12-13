#!/usr/bin/env python3
"""Deterministic generator for the sql-schema-transform heldout split.

Builds realistic TABLES and analytics questions, then computes the expected result
rows with an independent in-memory sqlite3 oracle (never by running the skill or its
checker).  Writes skills/sql-schema-transform/evals/heldout.jsonl.
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "skills" / "sql-schema-transform" / "evals" / "heldout.jsonl"

SHIPMENTS = [
    {
        "shipment_id": 1001,
        "carrier_id": 1,
        "weight_kg": 120.5,
        "status": "delivered",
        "ship_date": "2026-02-11",
    },
    {
        "shipment_id": 1002,
        "carrier_id": 2,
        "weight_kg": 80.0,
        "status": "delivered",
        "ship_date": "2026-02-12",
    },
    {
        "shipment_id": 1003,
        "carrier_id": 1,
        "weight_kg": 45.25,
        "status": "in_transit",
        "ship_date": "2026-02-14",
    },
    {
        "shipment_id": 1004,
        "carrier_id": 3,
        "weight_kg": 200.0,
        "status": "delivered",
        "ship_date": "2026-02-15",
    },
    {
        "shipment_id": 1005,
        "carrier_id": 1,
        "weight_kg": 60.0,
        "status": "delivered",
        "ship_date": "2026-02-17",
    },
    {
        "shipment_id": 1006,
        "carrier_id": 2,
        "weight_kg": 95.5,
        "status": "delayed",
        "ship_date": "2026-02-18",
    },
]
CARRIERS = [
    {"id": 1, "carrier_name": "SwiftLine", "region": "West"},
    {"id": 2, "carrier_name": "CargoNest", "region": "East"},
    {"id": 3, "carrier_name": "RailPoint", "region": "South"},
]

COURSES = [
    {
        "course_id": "CS101",
        "title": "Intro Programming",
        "department": "CS",
        "credits": 3,
    },
    {
        "course_id": "MA201",
        "title": "Linear Algebra",
        "department": "Math",
        "credits": 4,
    },
    {
        "course_id": "CS210",
        "title": "Data Structures",
        "department": "CS",
        "credits": 4,
    },
    {"course_id": "PH150", "title": "Physics I", "department": "Physics", "credits": 3},
]
ENROLLMENTS = [
    {"enroll_id": 1, "course_id": "CS101", "student_id": 11, "score": 88},
    {"enroll_id": 2, "course_id": "MA201", "student_id": 11, "score": 92},
    {"enroll_id": 3, "course_id": "CS101", "student_id": 12, "score": 75},
    {"enroll_id": 4, "course_id": "CS210", "student_id": 13, "score": 81},
    {"enroll_id": 5, "course_id": "CS210", "student_id": 12, "score": 64},
    {"enroll_id": 6, "course_id": "PH150", "student_id": 14, "score": 90},
]

INVENTORY = [
    {
        "item_id": "P-01",
        "supplier_id": 21,
        "quantity": 140,
        "unit_cost": 12.5,
        "category": "fasteners",
    },
    {
        "item_id": "P-02",
        "supplier_id": 22,
        "quantity": 60,
        "unit_cost": 8.75,
        "category": "seals",
    },
    {
        "item_id": "P-03",
        "supplier_id": 21,
        "quantity": 300,
        "unit_cost": 3.2,
        "category": "fasteners",
    },
    {
        "item_id": "P-04",
        "supplier_id": 23,
        "quantity": 25,
        "unit_cost": 150.0,
        "category": "electronics",
    },
    {
        "item_id": "P-05",
        "supplier_id": 22,
        "quantity": 90,
        "unit_cost": 22.0,
        "category": "seals",
    },
]
SUPPLIERS = [
    {"id": 21, "supplier_name": "Ironworks Ltd", "country": "USA"},
    {"id": 22, "supplier_name": "SealPro", "country": "Canada"},
    {"id": 23, "supplier_name": "VoltSource", "country": "Mexico"},
]

EVENTS = [
    {
        "event_id": 7001,
        "user_id": 101,
        "event_type": "click",
        "duration_sec": 12,
        "country": "US",
    },
    {
        "event_id": 7002,
        "user_id": 102,
        "event_type": "view",
        "duration_sec": 45,
        "country": "CA",
    },
    {
        "event_id": 7003,
        "user_id": 101,
        "event_type": "click",
        "duration_sec": 8,
        "country": "US",
    },
    {
        "event_id": 7004,
        "user_id": 103,
        "event_type": "purchase",
        "duration_sec": 120,
        "country": "GB",
    },
    {
        "event_id": 7005,
        "user_id": 102,
        "event_type": "click",
        "duration_sec": 30,
        "country": "CA",
    },
    {
        "event_id": 7006,
        "user_id": 101,
        "event_type": "view",
        "duration_sec": 95,
        "country": "US",
    },
]

# (case id, tables, question, intended SQL, ordered result?)
CASES = [
    (
        "heldout-01-shipment-status",
        {"shipments": SHIPMENTS},
        "Show shipment_id and weight_kg from shipments where status equals 'delivered'.",
        "SELECT shipment_id, weight_kg FROM shipments WHERE status='delivered' ORDER BY shipments.rowid",
        False,
    ),
    (
        "heldout-02-shipment-weight",
        {"shipments": SHIPMENTS},
        "Show shipment_id, carrier_id and weight_kg from shipments where weight_kg greater than 90.",
        "SELECT shipment_id, carrier_id, weight_kg FROM shipments WHERE weight_kg>90 ORDER BY shipments.rowid",
        False,
    ),
    (
        "heldout-03-topn-weight",
        {"shipments": SHIPMENTS},
        "Return the top 3 rows from shipments by weight_kg descending. Show shipment_id and weight_kg.",
        "SELECT shipment_id, weight_kg FROM shipments ORDER BY weight_kg DESC LIMIT 3",
        True,
    ),
    (
        "heldout-04-carrier-count",
        {"shipments": SHIPMENTS},
        "For each carrier_id in shipments, show carrier_id and COUNT(*) as shipment_count, "
        "ordered by shipment_count descending.",
        "SELECT carrier_id, COUNT(*) FROM shipments GROUP BY carrier_id ORDER BY COUNT(*) DESC",
        True,
    ),
    (
        "heldout-05-join-region",
        {"shipments": SHIPMENTS, "carriers": CARRIERS},
        "Join shipments to carriers on carrier_id = id. Show carrier_name and weight_kg "
        "where region equals 'West'.",
        "SELECT carriers.carrier_name, shipments.weight_kg FROM shipments "
        "JOIN carriers ON shipments.carrier_id=carriers.id WHERE carriers.region='West' "
        "ORDER BY shipments.rowid",
        False,
    ),
    (
        "heldout-06-join-sum-weight",
        {"shipments": SHIPMENTS, "carriers": CARRIERS},
        "Join shipments to carriers on carrier_id = id. For each carrier_name, show carrier_name "
        "and SUM(weight_kg) as total_weight, ordered by total_weight descending.",
        "SELECT carriers.carrier_name, SUM(shipments.weight_kg) FROM shipments "
        "JOIN carriers ON shipments.carrier_id=carriers.id GROUP BY carriers.carrier_name "
        "ORDER BY SUM(shipments.weight_kg) DESC",
        True,
    ),
    (
        "heldout-07-score-filter",
        {"enrollments": ENROLLMENTS},
        "Show enroll_id, course_id and score from enrollments where score greater than 80.",
        "SELECT enroll_id, course_id, score FROM enrollments WHERE score>80 ORDER BY enrollments.rowid",
        False,
    ),
    (
        "heldout-08-topn-score",
        {"enrollments": ENROLLMENTS},
        "Return the top 3 rows from enrollments by score descending. Show student_id and score.",
        "SELECT student_id, score FROM enrollments ORDER BY score DESC LIMIT 3",
        True,
    ),
    (
        "heldout-09-join-avg-score",
        {"enrollments": ENROLLMENTS, "courses": COURSES},
        "Join enrollments to courses on course_id = course_id. For each department, show department "
        "and AVG(score) as average_score, ordered by average_score descending.",
        "SELECT courses.department, AVG(enrollments.score) FROM enrollments "
        "JOIN courses ON enrollments.course_id=courses.course_id GROUP BY courses.department "
        "ORDER BY AVG(enrollments.score) DESC",
        True,
    ),
    (
        "heldout-10-join-sum-credits",
        {"enrollments": ENROLLMENTS, "courses": COURSES},
        "Join enrollments to courses on course_id = course_id. For each department, show department "
        "and SUM(credits) as total_credits, ordered by total_credits descending.",
        "SELECT courses.department, SUM(courses.credits) FROM enrollments "
        "JOIN courses ON enrollments.course_id=courses.course_id GROUP BY courses.department "
        "ORDER BY SUM(courses.credits) DESC",
        True,
    ),
    (
        "heldout-11-course-max-score",
        {"enrollments": ENROLLMENTS},
        "For each course_id in enrollments, show course_id and MAX(score) as best_score, "
        "ordered by best_score descending.",
        "SELECT course_id, MAX(score) FROM enrollments GROUP BY course_id ORDER BY MAX(score) DESC",
        True,
    ),
    (
        "heldout-12-unit-cost-filter",
        {"inventory": INVENTORY},
        "Show item_id, category and unit_cost from inventory where unit_cost greater than 10.",
        "SELECT item_id, category, unit_cost FROM inventory WHERE unit_cost>10 ORDER BY inventory.rowid",
        False,
    ),
    (
        "heldout-13-topn-unit-cost",
        {"inventory": INVENTORY},
        "Return the top 2 rows from inventory by unit_cost descending. Show item_id and unit_cost.",
        "SELECT item_id, unit_cost FROM inventory ORDER BY unit_cost DESC LIMIT 2",
        True,
    ),
    (
        "heldout-14-category-sum-quantity",
        {"inventory": INVENTORY},
        "For each category in inventory, show category and SUM(quantity) as total_quantity, "
        "ordered by total_quantity descending.",
        "SELECT category, SUM(quantity) FROM inventory GROUP BY category ORDER BY SUM(quantity) DESC",
        True,
    ),
    (
        "heldout-15-join-canada",
        {"inventory": INVENTORY, "suppliers": SUPPLIERS},
        "Join inventory to suppliers on supplier_id = id. Show supplier_name and quantity "
        "where country equals 'Canada'.",
        "SELECT suppliers.supplier_name, inventory.quantity FROM inventory "
        "JOIN suppliers ON inventory.supplier_id=suppliers.id WHERE suppliers.country='Canada' "
        "ORDER BY inventory.rowid",
        False,
    ),
    (
        "heldout-16-duration-filter",
        {"events": EVENTS},
        "Show event_id, event_type and duration_sec from events where duration_sec greater than 40.",
        "SELECT event_id, event_type, duration_sec FROM events WHERE duration_sec>40 ORDER BY events.rowid",
        False,
    ),
    (
        "heldout-17-topn-duration",
        {"events": EVENTS},
        "Return the top 3 rows from events by duration_sec descending. Show event_id and duration_sec.",
        "SELECT event_id, duration_sec FROM events ORDER BY duration_sec DESC LIMIT 3",
        True,
    ),
    (
        "heldout-18-event-count",
        {"events": EVENTS},
        "For each event_type in events, show event_type and COUNT(*) as event_count, "
        "ordered by event_count descending.",
        "SELECT event_type, COUNT(*) FROM events GROUP BY event_type ORDER BY COUNT(*) DESC",
        True,
    ),
]


def expected_rows(tables: dict, sql: str) -> list[list]:
    con = sqlite3.connect(":memory:")
    for name, rows in tables.items():
        cols = list(rows[0].keys())
        con.execute(f'CREATE TABLE "{name}" (' + ",".join(f'"{c}"' for c in cols) + ")")
        con.executemany(
            f'INSERT INTO "{name}" VALUES (' + ",".join("?" for _ in cols) + ")",
            [[row[c] for c in cols] for row in rows],
        )
    rows = [list(row) for row in con.execute(sql).fetchall()]
    con.close()
    return rows


def build_cases() -> list[dict]:
    cases = []
    for case_id, tables, question, sql, ordered in CASES:
        cases.append(
            {
                "id": case_id,
                "input": "TABLES:\n" + json.dumps(tables) + "\nQUESTION: " + question,
                "expected": {"rows": expected_rows(tables, sql), "ordered": ordered},
            }
        )
    return cases


def main() -> int:
    cases = build_cases()
    OUT.write_text("\n".join(json.dumps(c) for c in cases) + "\n", encoding="utf-8")
    print(f"wrote {len(cases)} heldout cases to {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
