#!/usr/bin/env python3
# Dev case generator for family s0317.
import argparse
import hashlib
import json
import sys

FAMILY = "s0317"
SAMPLE_NO = 317

FEATURES = [
    "Harbor Trade Route",
    "Crafting Durability Loop",
    "Stealth Detection Meter",
    "Co-op Revive Mechanic",
    "Dynamic Weather System",
    "Inventory Weight Limit",
    "Quest Journal Filter",
    "Mount Stamina Regen",
]

PRIORITY_CUES = {
    "critical": ["critical", "blocker", "must ship"],
    "high": ["high priority", "high"],
    "medium": ["medium", "normal"],
    "low": ["low priority", "low", "nice to have"],
}
PRIORITIES = ["critical", "high", "medium", "low"]

TC_NAMES = [
    ("Action succeeds on valid input", "Valid target in range", "Trigger the action on the valid target", "Action completes and HUD confirms"),
    ("Action rejects invalid input", "Invalid target selected", "Trigger the action on the invalid target", "Error message shown; no state change"),
    ("Limit boundary respected", "Counter one below the limit", "Increment the counter once", "Counter reaches limit and stops"),
    ("Persistence across reload", "Feature state saved in slot 1", "Reload the save file", "Feature state matches the saved state"),
    ("Multiplayer sync", "Two clients connected to one session", "Client A performs the action", "Client B sees the same result within 1 second"),
    ("Cooldown enforced", "Action used once just now", "Trigger the action again immediately", "Action is blocked until cooldown ends"),
    ("UI feedback shown", "Feature available on screen", "Open the feature menu", "Menu displays current feature status"),
    ("Cancel restores state", "Action in progress", "Cancel the action midway", "Original state is restored with no residue"),
]


def h(seed, n, salt=""):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def build(seed, n):
    feature = FEATURES[h(seed, n, "f") % len(FEATURES)]
    # vary feature name lightly with a suffix to avoid duplicates across rows
    suffix_pool = ["", " v2", " (beta)", " Mk II"]
    feature = feature + suffix_pool[h(seed, n, "s") % len(suffix_pool)]
    prio = PRIORITIES[h(seed, n, "p") % len(PRIORITIES)]
    cue_list = PRIORITY_CUES[prio]
    cue = cue_list[h(seed, n, "pc") % len(cue_list)]
    count = 2 + (h(seed, n, "c") % 4)  # 2..5 test cases
    start = h(seed, n, "o") % len(TC_NAMES)
    cases = []
    for i in range(count):
        nm, pre, act, exp = TC_NAMES[(start + i) % len(TC_NAMES)]
        cases.append({"name": nm, "precondition": pre, "action": act, "expected_result": exp})

    name_first = h(seed, n, "nf") % 2 == 0
    use_commas = h(seed, n, "cm") % 2 == 0
    abbrev = h(seed, n, "ab") % 2 == 0

    lines = []
    if name_first:
        lines.append(f"{feature} - QA handoff. Priority: {cue}.")
    else:
        lines.append(f"QA handoff for the feature. Priority: {cue}. Feature under test is {feature}.")
    lines.append(f"Test cases in scope: {count}." if not use_commas else f"Test cases in scope: {count} (ids 1,000 onward reserved).")
    if abbrev:
        lines.append("Spec (TS) follows; each case lists precondition (PRE), action (ACT) and expected result (EXP).")
    for i, c in enumerate(cases, 1):
        lines.append(f"Case {i}: {c['name']}. PRE: {c['precondition']}. ACT: {c['action']}. EXP: {c['expected_result']}.")
    text = "\n".join(lines)

    facts = {
        "feature_name": feature,
        "priority_label": prio,
        "test_cases": cases,
    }
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    seen = set()
    for n in range(args.per_task):
        text, facts = build(args.seed, n)
        key = " ".join(text.lower().split())
        if key in seen:
            continue
        seen.add(key)
        row = {
            "id": f"d-s{args.seed}-t{SAMPLE_NO}-{n:02d}",
            "sample_no": SAMPLE_NO,
            "input": text,
            "facts": facts,
        }
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
