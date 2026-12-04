"""Answer key for s0317: QA test specification handoff."""
from __future__ import annotations

from typing import Any

TYPE = {
    "combat": "gameplay_functional",
    "interface": "ui_usability",
    "audio": "audio_sync",
    "multiplayer": "network_load",
    "economy": "balance_exploit",
    "save_data": "save_integrity",
}
TEAM = {
    "combat": "gameplay_qa",
    "interface": "gameplay_qa",
    "audio": "media_qa",
    "multiplayer": "online_qa",
    "economy": "systems_qa",
    "save_data": "systems_qa",
}
CHANGE = {"new_feature": 3, "rework": 2, "bug_fix": 1}
RISK = {"high": 2, "medium": 1, "low": 0}


def answer(facts: dict[str, Any]) -> dict[str, Any]:
    rows = []
    total = 0
    p1 = 0
    for f in facts["features"]:
        row = {"feature_id": f["feature_id"], "feature_name": f["feature_name"]}
        if f["scope_status"] == "deferred":
            row["test_type"] = "none"
            row["qa_team"] = "none"
            row["priority"] = "none"
            row["test_case_count"] = 0
        else:
            area = f["area"]
            score = CHANGE[f["change_type"]] + RISK[f["risk"]]
            if score >= 4:
                pr = "P1"
            elif score >= 2:
                pr = "P2"
            else:
                pr = "P3"
            count = int(f["criteria_count"]) * int(f["platform_count"])
            row["test_type"] = TYPE[area]
            row["qa_team"] = TEAM[area]
            row["priority"] = pr
            row["test_case_count"] = count
            total += count
            if pr == "P1":
                p1 += 1
        rows.append(row)
    return {
        "game_title": facts["game_title"],
        "build_number": facts["build_number"],
        "features": rows,
        "total_test_cases": total,
        "p1_feature_count": p1,
    }
