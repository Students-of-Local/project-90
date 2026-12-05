"""Reference answer for family s0317: QA test specification handoff."""
from __future__ import annotations

TEAM = {
    "combat": "gameplay_qa",
    "multiplayer": "network_qa",
    "menus": "ui_qa",
    "audio": "media_qa",
    "rendering": "media_qa",
}

TEST_TYPE = {
    "new": "full_functional",
    "modified": "regression",
    "bugfix": "fix_verification",
}


def answer(facts):
    specs = []
    total = 0
    p1 = 0
    for f in facts["features"]:
        crashes = int(f["open_crash_bugs"])
        platforms = int(f["platform_count"])
        change = f["change_type"]
        if crashes >= 1:
            priority = "P1"
        elif change in ("new", "modified"):
            priority = "P2"
        else:
            priority = "P3"
        passes = platforms * 2 if priority == "P1" else platforms
        if priority == "P1":
            p1 += 1
        total += passes
        specs.append({
            "feature_id": f["feature_id"],
            "priority": priority,
            "test_type": TEST_TYPE[change],
            "qa_team": TEAM[f["area"]],
            "test_passes": passes,
        })
    return {
        "build_label": facts["build_label"],
        "qa_lead": facts["qa_lead"],
        "specs": specs,
        "total_test_passes": total,
        "p1_count": p1,
    }
