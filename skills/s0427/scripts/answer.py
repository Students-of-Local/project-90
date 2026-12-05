from __future__ import annotations

import datetime

PROGRAM_EXT = {"TP", "LS", "SRC", "MOD", "JBI", "PRG"}
PARAM_EXT = {"SV", "VR", "IO", "DT", "CFG", "PRM"}


def _ext(name):
    n = name.strip()
    if "." not in n:
        return ""
    return n.rsplit(".", 1)[1].strip().upper()


def _category(name):
    e = _ext(name)
    if e in PROGRAM_EXT:
        return "program"
    if e in PARAM_EXT:
        return "parameter"
    return "other"


def _d(s):
    return datetime.date.fromisoformat(s.strip())


def answer(facts):
    mode = facts["mode"]
    last = _d(facts["last_backup_date"])
    run = _d(facts["run_date"])
    files_out = []
    programs = 0
    params = 0
    total = 0
    for f in facts["files"]:
        cat = _category(f["name"])
        if cat == "other":
            action = "exclude"
        elif mode == "full" or _d(f["modified"]) > last:
            action = "copy"
        else:
            action = "skip_unchanged"
        if action == "copy":
            total += int(f["size_kb"])
            if cat == "program":
                programs += 1
            else:
                params += 1
        files_out.append({"name": f["name"], "category": cat, "action": action})
    sets = facts["existing_sets"]
    keep_n = max(0, int(facts["retain_count"]) - 1)
    order = sorted(range(len(sets)), key=lambda i: _d(sets[i]["created"]), reverse=True)
    keep = set(order[:keep_n])
    old = []
    for i, s in enumerate(sets):
        old.append({"name": s["name"], "decision": "keep" if i in keep else "delete"})
    due = run + datetime.timedelta(days=int(facts["interval_days"]))
    return {
        "robot": facts["robot"],
        "backup_date": run.isoformat(),
        "mode": mode,
        "files": files_out,
        "programs_copied": programs,
        "parameters_copied": params,
        "files_copied": programs + params,
        "total_copy_kb": total,
        "space": "fits" if total <= int(facts["free_space_kb"]) else "too_large",
        "old_sets": old,
        "next_backup_due": due.isoformat(),
    }
