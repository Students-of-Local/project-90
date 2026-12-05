"""Answer key for s0427: build the robot back-up plan from the controller inventory facts."""
from __future__ import annotations


def _needs_backup(mode, modified, last_backup):
    if mode == "full":
        return True
    if last_backup == "never":
        return True
    # ISO dates compare correctly as text; same day means already current.
    return modified > last_backup


def answer(facts):
    mode = facts["backup_mode"]
    items = []
    programs = 0
    parameters = 0
    for f in facts["files"]:
        do = _needs_backup(mode, f["last_modified"], f["last_backup"])
        items.append({
            "file": f["file_name"],
            "kind": f["kind"],
            "action": "back_up" if do else "skip",
        })
        if do:
            if f["kind"] == "program":
                programs += 1
            else:
                parameters += 1
    return {
        "robot": facts["robot_name"],
        "backup_date": facts["backup_date"],
        "mode": mode,
        "items": items,
        "programs_backed_up": programs,
        "parameters_backed_up": parameters,
    }
