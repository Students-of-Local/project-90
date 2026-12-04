"""Answer key for s0311: metadata, entity relationship and process flow documentation."""
from __future__ import annotations


def _column_class(col):
    if col["key_role"] in ("primary_key", "foreign_key"):
        return "key"
    if col["sql_type"] in ("integer", "decimal"):
        return "measure"
    if col["sql_type"] in ("date", "timestamp"):
        return "time"
    return "attribute"


def answer(facts):
    metadata = []
    for col in facts["columns"]:
        required = "yes" if (col["key_role"] == "primary_key" or col["nullability"] == "required") else "no"
        metadata.append({
            "table_name": col["table_name"],
            "column_name": col["column_name"],
            "column_class": _column_class(col),
            "required": required,
        })

    relationships = []
    for rel in facts["relationships"]:
        relationships.append({
            "parent_table": rel["parent_table"],
            "child_table": rel["child_table"],
            "cardinality": "one_to_one" if rel["fk_uniqueness"] == "unique" else "one_to_many",
            "parent_participation": "mandatory" if rel["fk_nullability"] == "required" else "optional",
        })

    steps = facts["process_steps"]
    order = sorted(range(len(steps)), key=lambda i: (steps[i]["sequence_no"], i))
    flow = [None] * len(steps)
    for rank, idx in enumerate(order):
        if rank == 0:
            change = "start"
        else:
            prev = steps[order[rank - 1]]
            change = "same_lane" if prev["lane"] == steps[idx]["lane"] else "handoff"
        flow[idx] = {
            "step_name": steps[idx]["step_name"],
            "flow_position": rank + 1,
            "lane_change": change,
        }

    return {
        "process_name": facts["process_name"],
        "metadata": metadata,
        "relationships": relationships,
        "process_flow": flow,
    }
