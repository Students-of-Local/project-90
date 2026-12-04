import argparse
import hashlib
import json
import sys

GAMES = [
    ("Ember Reach", "0.9.14"),
    ("Harbor Lights", "1.2.0"),
    ("Clockwork Vale", "2.4.7"),
    ("Stormglass Tide", "0.3.2"),
    ("Lantern Hollow", "1.0.5"),
]

FEATURE_NAMES = [
    "Dash Cancel Combo", "Inventory Sort Button", "Seasonal Shop Rotation",
    "Ranked Matchmaking Queue", "Boss Theme Crossfade", "Cloud Save Merge",
    "Quest Log Filter", "Crafting Bench Upgrade", "Enemy Patrol Routes",
    "Co-op Revive Timer", "Currency Rounding Fix", "Subtitle Line Wrap",
]

AREAS = ["combat", "interface", "audio", "multiplayer", "economy", "save_data"]
AREA_CUES = {
    "combat": ["combat", "weapons", "enemy AI"],
    "interface": ["menu", "HUD", "interface"],
    "audio": ["audio", "sound", "music"],
    "multiplayer": ["multiplayer", "matchmaking", "online co-op"],
    "economy": ["economy", "shop", "currency"],
    "save_data": ["save data", "save file", "cloud save"],
}
CHANGES = ["new_feature", "rework", "bug_fix"]
CHANGE_CUES = {
    "new_feature": ["new feature", "newly added"],
    "rework": ["reworked", "redesigned"],
    "bug_fix": ["bug fix", "defect fix"],
}
RISKS = ["high", "medium", "low"]
RISK_CUES = {"high": "high risk", "medium": "medium risk", "low": "low risk"}
SCOPES = ["in_build", "deferred"]
SCOPE_CUES = {"in_build": ["in build", "included in this build"],
              "deferred": ["deferred", "cut from this build"]}


def h(seed, n, tag):
    return int(hashlib.sha256(f"{seed}-{n}-{tag}".encode()).hexdigest(), 16)


def pick(seq, seed, n, tag):
    return seq[h(seed, n, tag) % len(seq)]


def fmt_num(v, n):
    if v >= 1000 and n % 2 == 0:
        return f"{v:,}"
    return str(v)


def build_feature(seed, n, i):
    fid = f"FT-{100 + (h(seed, n, f'id{i}') % 900)}"
    name = pick(FEATURE_NAMES, seed, n, f"name{i}")
    area = pick(AREAS, seed, n * 7 + i, "area")
    change = pick(CHANGES, seed, n * 5 + i, "chg")
    risk = pick(RISKS, seed, n * 3 + i, "risk")
    scope = pick(SCOPES, seed, n * 11 + i, "scope")
    crit = 1 + h(seed, n, f"crit{i}") % 6
    plat = 1 + h(seed, n, f"plat{i}") % 4
    return {
        "feature_id": fid, "feature_name": name, "area": area,
        "change_type": change, "risk": risk, "scope_status": scope,
        "criteria_count": crit, "platform_count": plat,
    }


def render(facts, n):
    style = n % 3
    lines = []
    title, build = facts["game_title"], facts["build_number"]
    if style == 0:
        lines.append(f"{title} change list for build {build}.")
        for f in facts["features"]:
            lines.append(
                f"{f['feature_id']} | {f['feature_name']} | area {AREA_CUES[f['area']][0]} | "
                f"{CHANGE_CUES[f['change_type']][0]} | {RISK_CUES[f['risk']]} | "
                f"{SCOPE_CUES[f['scope_status']][0]} | acceptance criteria {fmt_num(f['criteria_count'], n)} | "
                f"platforms {fmt_num(f['platform_count'], n)}"
            )
    elif style == 1:
        lines.append(f"Design packet for {title}, build {build}.")
        for f in facts["features"]:
            lines.append(
                f"Feature {f['feature_name']} ({f['feature_id']}) belongs to the {AREA_CUES[f['area']][1]} system; "
                f"it is a {CHANGE_CUES[f['change_type']][1]} item, {RISK_CUES[f['risk']]}, "
                f"{SCOPE_CUES[f['scope_status']][1]}. It has {fmt_num(f['criteria_count'], n)} acceptance criteria "
                f"and must run on {fmt_num(f['platform_count'], n)} platforms."
            )
    else:
        lines.append(f"Build {build} QA notes -- {title}")
        lines.append("ID | Feature | Criteria | Platforms | Scope")
        for f in facts["features"]:
            lines.append(
                f"{f['feature_id']} | {f['feature_name']} | {fmt_num(f['criteria_count'], n)} | "
                f"{fmt_num(f['platform_count'], n)} | {SCOPE_CUES[f['scope_status']][0]}; "
                f"{RISK_CUES[f['risk']]}; {AREA_CUES[f['area']][2]}; {CHANGE_CUES[f['change_type']][0]}"
            )
    return "\n".join(lines)


def make_case(seed, n):
    gi = h(seed, n, "game") % len(GAMES)
    title, build = GAMES[gi]
    count = 2 + h(seed, n, "count") % 4
    feats = [build_feature(seed, n, i) for i in range(count)]
    facts = {"game_title": title, "build_number": build, "features": feats}
    return render(facts, n), facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    seen = set()
    out = []
    sample_no = 317
    n = 0
    while len(out) < args.per_task:
        text, facts = make_case(args.seed, n)
        key = " ".join(text.lower().split())
        n += 1
        if key in seen:
            continue
        seen.add(key)
        idx = len(out)
        out.append({
            "id": f"d-s{args.seed}-t773-{idx:02d}",
            "sample_no": sample_no,
            "input": text,
            "facts": facts,
        })
    for row in out:
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
