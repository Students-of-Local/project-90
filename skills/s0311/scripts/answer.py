"""Answer key for s0311."""
from __future__ import annotations

CLASS = {"VARCHAR": "text", "INT": "integer", "DATE": "date_time", "TIMESTAMP": "date_time", "DECIMAL": "decimal"}


def _positions(steps):
    n = len(steps)
    pos = {}
    cur = "(start)"
    k = 0
    while k < n:
        nxt = [i for i, s in enumerate(steps) if s["follows"] == cur and i not in pos]
        if not nxt:
            break
        i = nxt[0]
        k += 1
        pos[i] = k
        cur = steps[i]["name"]
    for i in range(n):
        if i not in pos:
            k += 1
            pos[i] = k
    return pos


def answer(facts):
    entities = []
    for e in facts["entities"]:
        cols = []
        for c in e["columns"]:
            dc = CLASS[c["source_type"]]
            if c["key_constraint"] in ("primary_key", "foreign_key"):
                role = "key"
            elif dc in ("integer", "decimal"):
                role = "measure"
            else:
                role = "descriptor"
            cols.append({"name": c["name"], "data_class": dc, "warehouse_role": role})
        entities.append({"name": e["name"], "columns": cols})
    rels = []
    for r in facts["relationships"]:
        rels.append({
            "child_entity": r["child_entity"],
            "parent_entity": r["parent_entity"],
            "cardinality": "one_to_one" if r["child_rows"] == "single" else "one_to_many",
            "parent_link": "mandatory" if r["fk_nullability"] == "not_null" else "optional",
        })
    steps = facts["process_steps"]
    pos = _positions(steps)
    n = len(steps)
    flow = []
    for i, s in enumerate(steps):
        p = pos[i]
        kind = "start" if p == 1 else ("end" if p == n else "middle")
        flow.append({"step": s["name"], "position": p, "step_kind": kind})
    return {
        "system_name": facts["system_name"],
        "process_name": facts["process_name"],
        "entities": entities,
        "relationships": rels,
        "process_flow": flow,
    }
