import argparse
import hashlib
import json
import sys

FAMILY = "s0311"
SAMPLE_NO = 311

TABLES = ["customer", "order_header", "shipment", "depot", "invoice_line", "sku_master", "store_visit", "ticket_event"]
COLS = ["record_id", "status_code", "amount_total", "created_on", "region_key", "score_value", "flag_active", "note_text"]
TYPES = {"integer": ["INTEGER", "BIGINT"], "decimal": ["DECIMAL", "NUMERIC"], "text": ["VARCHAR", "TEXT"], "date": ["DATE"], "timestamp": ["TIMESTAMP"], "boolean": ["BOOLEAN"]}
KEYS = {"primary_key": ["PRIMARY KEY"], "foreign_key": ["FOREIGN KEY"], "plain": ["non-key"]}
NULLS = {"required": ["NOT NULL"], "optional": ["NULLABLE"]}
RPP = {"one_per_parent": ["one row per parent"], "many_per_parent": ["many rows per parent"]}
CAD = {"nightly": ["nightly"], "weekly": ["weekly"], "month_end": ["month-end"], "on_request": ["on request"]}
KIND = {"start": ["start event"], "task": ["activity"], "decision": ["yes/no gate"], "data_update": ["writes to table"], "end": ["end event"]}
PROC = ["Order Fulfilment", "Depot Reconciliation", "Shipment Load", "Claims Review", "Stock Count"]
TEAM = ["Logistics Team", "Finance Ops", "Data Team", "Claims Desk", "Stores Group"]
STEP = ["Order received", "Credit ok?", "Post invoice", "Order closed", "Extract files", "Validate rows", "Rows clean?", "Load shipment", "Done", "Review claim", "Approved?"]
LANE = ["Sales Desk", "Billing Clerk", "ETL Job", "Warehouse", "Claims Desk"]


def h(s):
    return int(hashlib.sha256(s.encode()).hexdigest(), 16)


def pick(seq, key):
    return seq[h(key) % len(seq)]


def build(seed, n):
    k = f"{seed}-{n}"
    nt = 2 + h(k + "nt") % 2
    tables = [TABLES[(h(k + str(i)) % len(TABLES))] for i in range(nt)]
    tables = list(dict.fromkeys(tables))
    if len(tables) < 2:
        tables.append("depot" if tables[0] != "depot" else "customer")
    columns = []
    for ti, t in enumerate(tables):
        for ci in range(2 + h(k + f"c{ti}") % 2):
            col = COLS[(h(k + f"{t}{ci}") % len(COLS))]
            st = pick(list(TYPES), k + t + col + "t")
            kr = "primary_key" if ci == 0 else pick(list(KEYS), k + t + col + "k")
            nl = pick(list(NULLS), k + t + col + "n")
            columns.append({"table": t, "column": col + f"_{ti}", "sql_type": st, "key_role": kr, "nullability": nl})
    relationships = []
    if len(tables) >= 2:
        relationships.append({"child_table": tables[1], "child_column": "ref_id", "parent_table": tables[0], "rows_per_parent": pick(list(RPP), k + "r"), "fk_nullability": pick(list(NULLS), k + "fn")})
    processes = []
    for i in range(1 + h(k + "np") % 2):
        processes.append({"process_name": pick(PROC, k + f"p{i}"), "owner_team": pick(TEAM, k + f"o{i}"), "cadence": pick(list(CAD), k + f"cd{i}")})
    steps = []
    kinds = ["start", "task", "decision", "data_update", "end"]
    for i in range(3 + h(k + "ns") % 3):
        kind = "start" if i == 0 else ("end" if i == 2 + h(k + "ns") % 3 - 1 else pick(kinds[1:4], k + f"sk{i}"))
        steps.append({"step_name": pick(STEP, k + f"sn{i}"), "lane": pick(LANE, k + f"l{i}"), "step_kind": kind})
    return {"columns": columns, "relationships": relationships, "processes": processes, "steps": steps}


def render(f, seed, n):
    lines = [f"Data warehouse design note (case {seed}-{n}).", "Column listing:"]
    for c in f["columns"]:
        lines.append(f"- {c['table']}.{c['column']} {TYPES[c['sql_type']][0]} {KEYS[c['key_role']][0]} {NULLS[c['nullability']][0]}")
    lines.append("Foreign keys:")
    for r in f["relationships"]:
        lines.append(f"- {r['child_table']}.{r['child_column']} references {r['parent_table']}, {RPP[r['rows_per_parent']][0]}, {NULLS[r['fk_nullability']][0]}")
    lines.append("Business processes:")
    for p in f["processes"]:
        lines.append(f"- {p['process_name']} | owner {p['owner_team']} | runs {CAD[p['cadence']][0]}")
    lines.append("Process steps:")
    for s in f["steps"]:
        lines.append(f"- {s['step_name']} | lane {s['lane']} | {KIND[s['step_kind']][0]}")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    for n in range(a.per_task):
        f = build(a.seed, n)
        row = {"id": f"d-s{a.seed}-t{SAMPLE_NO}-{n:02d}", "sample_no": SAMPLE_NO, "input": render(f, a.seed, n), "facts": f}
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
