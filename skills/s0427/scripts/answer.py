from __future__ import annotations


def answer(facts):
    backups = []
    for item in facts["items"]:
        status = "failed_checksum" if item["checksum_ok"] == "no" else "verified"
        backups.append({
            "name": item["name"],
            "kind": item["kind"],
            "revision": int(item["revision"]),
            "status": status,
        })
    return {"controller": facts["controller"], "backups": backups}
