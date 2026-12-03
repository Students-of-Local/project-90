import argparse
import hashlib
import json
import sys

SUBJECTS = ["Order Management", "Claims Processing", "Inventory Control", "Patient Scheduling", "Billing Ledger"]
PROCESSES = ["Order Fulfilment", "Claim Adjudication", "Stock Replenishment", "Appointment Booking", "Invoice Settlement"]
TABLES = ["orders", "customers", "items", "shipments", "invoices", "payments", "claims", "providers"]
COLS = ["record_id", "created_on", "amount_total", "status_code", "region_name", "reference_text", "quantity_held", "posted_at"]
TYPES = [("integer", "INTEGER"), ("decimal", "DECIMAL"), ("varchar", "VARCHAR"), ("date", "DATE"), ("timestamp", "TIMESTAMP")]
KEYS = [("primary", "primary key"), ("foreign", "foreign key"), ("none", "no key")]
NULLS = [("not_null", "NOT NULL"), ("nullable", "NULLABLE")]
UNIQ = [("unique", "unique index"), ("plain", "plain index")]
KINDS = [("start", "start event"), ("task", "task"), ("decision", "decision gateway"), ("end", "end event")]
OWNERS = ["Order Desk", "Warehouse Team", "Dispatch", "Finance Team", "Claims Unit"]
STEPS = ["Request received", "Check record", "Validate details", "Approve request", "Update ledger", "Notify requester", "Archive file", "Close case"]


def h(seed, n, salt):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def pick(seq, seed, n, salt):
    return seq[h(seed, n, salt) % len(seq)]


def build(seed, n):
    subj = pick(SUBJECTS, seed, n, "subj")
    proc = pick(PROCESSES, seed, n, "proc")
    t1 = pick(TABLES, seed, n, "t1")
    t2 = pick(TABLES, seed, n, "t2")
    if t2 == t1:
        t2 = TABLES[(TABLES.index(t1) + 1) % len(TABLES)]
    columns = []
    for i in range(3):
        tbl = t1 if i < 2 else t2
        col = pick(COLS, seed, n, f"c{i}") + f"_{i}"
        st, sc = pick(TYPES, seed, n, f"ty{i}")
        kr, kc = KEYS[i % 3] if i == 0 else pick(KEYS, seed, n, f"k{i}")
        nr, nc = pick(NULLS, seed, n, f"nu{i}")
        columns.append({"table_name": tbl, "column_name": col, "sql_type": st, "key_role": kr, "nullability": nr, "_sc": sc, "_kc": kc, "_nc": nc})
    columns[0]["key_role"] = "primary"
    columns[0]["_kc"] = "primary key"
    columns[2]["key_role"] = "foreign"
    columns[2]["_kc"] = "foreign key"
    fku, fkc = pick(UNIQ, seed, n, "fu")
    fkn, fknc = pick(NULLS, seed, n, "fn")
    rel = {"child_table": t1, "parent_table": t2, "fk_column": columns[2]["column_name"], "fk_nullability": fkn, "uniqueness": fku, "_uc": fkc, "_nc": fknc}
    nsteps = 4 + h(seed, n, "ns") % 3
    steps = []
    names = []
    for i in range(nsteps):
        names.append(STEPS[(h(seed, n, f"sn{i}") + i) % len(STEPS)] + f" {i}")
    for i in range(nsteps):
        if i == 0:
            kind, kc = "start", "start event"
        elif i == nsteps - 1:
            kind, kc = "end", "end event"
        elif i == 2:
            kind, kc = "decision", "decision gateway"
        else:
            kind, kc = "task", "task"
        nxt = names[i + 1] if i + 1 < nsteps else "none"
        steps.append({"step_name": names[i], "owner": pick(OWNERS, seed, n, f"ow{i}"), "step_kind": kind, "next_step": nxt, "_kc": kc})
    facts = {
        "subject_area": subj,
        "process_name": proc,
        "columns": [{k: v for k, v in c.items() if not k.startswith("_")} for c in columns],
        "relationships": [{k: v for k, v in rel.items() if not k.startswith("_")}],
        "steps": [{k: v for k, v in s.items() if not k.startswith("_")} for s in steps],
    }
    comma = (h(seed, n, "comma") % 2 == 0)
    lines = []
    if h(seed, n, "order") % 2 == 0:
        lines.append(f"Subject area: {subj}")
        lines.append(f"Process name: {proc}")
    else:
        lines.append(f"Process name: {proc}")
        lines.append(f"Subject area: {subj}")
    lines.append("Source columns:")
    for c, raw in zip(facts["columns"], columns):
        lines.append(f"- {c['table_name']}.{c['column_name']} | type {raw['_sc']} | {raw['_kc']} | {raw['_nc']}")
    lines.append("Foreign keys:")
    lines.append(f"- {rel['child_table']} references {rel['parent_table']} via {rel['fk_column']} | {fkc} | {fknc}")
    lines.append("Process steps:")
    for s in steps:
        lines.append(f"- {s['step_name']} | owner {s['owner']} | {s['_kc']} | next {s['next_step']}")
    text = "\n".join(lines)
    if comma:
        text = text.replace("type decimal", "type DECIMAL")
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    for n in range(a.per_task):
        text, facts = build(a.seed, n)
        row = {"id": f"d-s{a.seed}-t311-{n:02d}", "sample_no": 311, "input": text, "facts": facts}
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
