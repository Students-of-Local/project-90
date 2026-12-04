import argparse
import hashlib
import json

TABLES = ["customer", "order_header", "shipment", "depot", "invoice", "line_item", "vendor", "purchase_order", "employee", "payroll_run", "budget_line", "gl_account", "claim", "adjustment", "route", "vehicle", "driver", "warehouse", "sku", "stock_move"]
COLUMNS = ["customer_id", "signup_date", "order_id", "total_amt", "shipment_id", "depot_code", "left_at", "is_open", "invoice_id", "vendor_id", "line_no", "unit_price", "po_id", "employee_id", "pay_period", "amount", "account_code", "claim_id", "adjustment_id", "route_id", "vehicle_id", "driver_id", "warehouse_id", "sku_id", "move_id", "status", "created_at", "notes", "qty", "rate"]
PROCESS_NAMES = ["Order Fulfilment", "Depot Reconciliation", "Shipment Load", "Invoice Matching", "Payroll Close", "Budget Review", "Claims Intake", "Stock Replenishment", "Route Planning", "Vendor Onboarding"]
OWNER_TEAMS = ["Logistics Team", "Finance Ops", "Data Team", "Billing Desk", "Payroll Group", "Procurement Unit", "Claims Unit", "Inventory Team", "Routing Desk", "Vendor Desk"]
STEP_NAMES = ["Order received", "Credit ok?", "Post invoice", "Order closed", "Extract files", "Validate rows", "Rows clean?", "Load shipment", "Done", "Match invoice", "Resolve variance", "Release payment", "Close period", "Review budget", "Approve claim", "Update stock", "Plan route", "Assign driver", "Complete run", "Archive file"]
LANES = ["Sales Desk", "Billing Clerk", "ETL Job", "Warehouse", "Finance Clerk", "Payroll Clerk", "Procurement Officer", "Claims Adjuster", "Inventory Clerk", "Routing Planner", "Vendor Manager"]

SQL_TYPES = ["integer", "decimal", "text", "date", "timestamp", "boolean"]
KEY_ROLES = ["primary_key", "foreign_key", "plain"]
NULLS = ["required", "optional"]
RPP = ["one_per_parent", "many_per_parent"]
FKN = ["required", "optional"]
CADENCES = ["nightly", "weekly", "month_end", "on_request"]
STEP_KINDS = ["start", "task", "decision", "data_update", "end"]

SQL_CUES = {"integer": ["INTEGER", "BIGINT"], "decimal": ["DECIMAL", "NUMERIC"], "text": ["VARCHAR", "TEXT"], "date": ["DATE"], "timestamp": ["TIMESTAMP"], "boolean": ["BOOLEAN"]}
KEY_CUES = {"primary_key": ["PRIMARY KEY"], "foreign_key": ["FOREIGN KEY"], "plain": ["non-key"]}
NULL_CUES = {"required": ["NOT NULL"], "optional": ["NULLABLE"]}
RPP_CUES = {"one_per_parent": ["one row per parent"], "many_per_parent": ["many rows per parent"]}
FKN_CUES = {"required": ["NOT NULL"], "optional": ["NULLABLE"]}
CAD_CUES = {"nightly": ["nightly"], "weekly": ["weekly"], "month_end": ["month-end"], "on_request": ["on request"]}
KIND_CUES = {"start": ["start event"], "task": ["activity"], "decision": ["yes/no gate"], "data_update": ["writes to table"], "end": ["end event"]}

def hbyte(h, i):
    return h[i % len(h)]

def pick(seq, h, i):
    return seq[hbyte(h, i) % len(seq)]

def cue(value, mapping, h, i):
    arr = mapping[value]
    return arr[hbyte(h, i) % len(arr)]

def make_facts(n, h):
    cols = []
    ncols = 3 + hbyte(h, 0) % 3
    for j in range(ncols):
        cols.append({
            "table": pick(TABLES, h, 1 + j),
            "column": pick(COLUMNS, h, 10 + j),
            "sql_type": SQL_TYPES[(n + j) % len(SQL_TYPES)],
            "key_role": KEY_ROLES[(n + j) % len(KEY_ROLES)],
            "nullability": NULLS[(n + j) % len(NULLS)]
        })
    rels = []
    nrels = 1 + hbyte(h, 20) % 2
    for r in range(nrels):
        c = cols[r % len(cols)]
        rels.append({
            "child_table": c["table"],
            "child_column": c["column"],
            "parent_table": pick(TABLES, h, 21 + r),
            "rows_per_parent": RPP[(n + r) % len(RPP)],
            "fk_nullability": FKN[(n + r) % len(FKN)]
        })
    procs = []
    nprocs = 1 + hbyte(h, 22) % 2
    for p in range(nprocs):
        procs.append({
            "process_name": pick(PROCESS_NAMES, h, 23 + p),
            "owner_team": pick(OWNER_TEAMS, h, 24 + p),
            "cadence": CADENCES[(n + p) % len(CADENCES)]
        })
    steps = []
    nsteps = 3 + hbyte(h, 25) % 3
    for s in range(nsteps):
        steps.append({
            "step_name": pick(STEP_NAMES, h, 26 + s),
            "lane": pick(LANES, h, 27 + s),
            "step_kind": STEP_KINDS[(n + s) % len(STEP_KINDS)]
        })
    return {"columns": cols, "relationships": rels, "processes": procs, "steps": steps}

def t0(f, h):
    out = ["WAREHOUSE SUPPORT PACKET", "Metadata extract"]
    for i, c in enumerate(f["columns"]):
        out.append(f"{c['table']}.{c['column']} {cue(c['sql_type'], SQL_CUES, h, 30 + i)} {cue(c['key_role'], KEY_CUES, h, 40 + i)} {cue(c['nullability'], NULL_CUES, h, 50 + i)}")
    out.append("Relationship notes")
    for i, r in enumerate(f["relationships"]):
        out.append(f"{r['child_table']}.{r['child_column']} -> {r['parent_table']}; {cue(r['rows_per_parent'], RPP_CUES, h, 60 + i)}; {cue(r['fk_nullability'], FKN_CUES, h, 70 + i)}")
    out.append("Process register")
    for i, p in enumerate(f["processes"]):
        out.append(f"{p['process_name']} | owner {p['owner_team']} | {cue(p['cadence'], CAD_CUES, h, 80 + i)}")
    out.append("Flow transcript")
    for i, s in enumerate(f["steps"]):
        out.append(f"{i + 1}) {s['step_name']} [{s['lane']}] {cue(s['step_kind'], KIND_CUES, h, 90 + i)}")
    return "\n".join(out)

def t1(f, h):
    out = ["DATA DICTIONARY CHANGE LOG"]
    for i, c in enumerate(f["columns"]):
        out.append(f"{c['table']} / {c['column']} :: type={cue(c['sql_type'], SQL_CUES, h, 30 + i)}; key={cue(c['key_role'], KEY_CUES, h, 40 + i)}; null={cue(c['nullability'], NULL_CUES, h, 50 + i)}")
    out.append("Foreign key notes")
    for i, r in enumerate(f["relationships"]):
        out.append(f"FK {r['child_table']}.{r['child_column']} -> {r['parent_table']} ({cue(r['rows_per_parent'], RPP_CUES, h, 60 + i)}; {cue(r['fk_nullability'], FKN_CUES, h, 70 + i)})")
    out.append("Process list")
    for i, p in enumerate(f["processes"]):
        out.append(f"Process: {p['process_name']}; owner: {p['owner_team']}; cadence: {cue(p['cadence'], CAD_CUES, h, 80 + i)}")
    out.append("Flow steps")
    for i, s in enumerate(f["steps"]):
        out.append(f"Step {i + 1}: {s['step_name']} — lane {s['lane']} — {cue(s['step_kind'], KIND_CUES, h, 90 + i)}")
    return "\n".join(out)

def t2(f, h):
    out = ["ERD REVIEW MINUTES", "Relationships"]
    for i, r in enumerate(f["relationships"]):
        out.append(f"{r['child_table']}.{r['child_column']} references {r['parent_table']} ({cue(r['rows_per_parent'], RPP_CUES, h, 60 + i)}, {cue(r['fk_nullability'], FKN_CUES, h, 70 + i)})")
    out.append("Column listing")
    for i, c in enumerate(f["columns"]):
        out.append(f"{c['table']}.{c['column']} {cue(c['sql_type'], SQL_CUES, h, 30 + i)} {cue(c['key_role'], KEY_CUES, h, 40 + i)} {cue(c['nullability'], NULL_CUES, h, 50 + i)}")
    out.append("Process register")
    for i, p in enumerate(f["processes"]):
        out.append(f"{p['process_name']} / {p['owner_team']} / {cue(p['cadence'], CAD_CUES, h, 80 + i)}")
    out.append("Process flow")
    for i, s in enumerate(f["steps"]):
        out.append(f"{s['step_name']} @ {s['lane']} [{cue(s['step_kind'], KIND_CUES, h, 90 + i)}]")
    return "\n".join(out)

def t3(f, h):
    out = ["PROCESS INVENTORY AND FLOW NOTES"]
    for i, p in enumerate(f["processes"]):
        out.append(f"{p['process_name']} (owner {p['owner_team']}) {cue(p['cadence'], CAD_CUES, h, 80 + i)}")
    out.append("Flow")
    for i, s in enumerate(f["steps"]):
        out.append(f"{i + 1}. {s['step_name']} / {s['lane']} / {cue(s['step_kind'], KIND_CUES, h, 90 + i)}")
    out.append("Columns")
    for i, c in enumerate(f["columns"]):
        out.append(f"{c['table']}.{c['column']} :: {cue(c['sql_type'], SQL_CUES, h, 30 + i)} :: {cue(c['key_role'], KEY_CUES, h, 40 + i)} :: {cue(c['nullability'], NULL_CUES, h, 50 + i)}")
    out.append("Links")
    for i, r in enumerate(f["relationships"]):
        out.append(f"{r['child_table']}.{r['child_column']} -> {r['parent_table']} [{cue(r['rows_per_parent'], RPP_CUES, h, 60 + i)}; {cue(r['fk_nullability'], FKN_CUES, h, 70 + i)}]")
    return "\n".join(out)

def t4(f, h):
    out = ["METADATA HANDOFF"]
    for i, c in enumerate(f["columns"]):
        out.append(f"{c['table']} | {c['column']} | {cue(c['sql_type'], SQL_CUES, h, 30 + i)} | {cue(c['key_role'], KEY_CUES, h, 40 + i)} | {cue(c['nullability'], NULL_CUES, h, 50 + i)}")
    out.append("Relationships")
    for i, r in enumerate(f["relationships"]):
        out.append(f"{r['child_table']}.{r['child_column']} -> {r['parent_table']} ({cue(r['rows_per_parent'], RPP_CUES, h, 60 + i)}; {cue(r['fk_nullability'], FKN_CUES, h, 70 + i)})")
    out.append("Processes")
    for i, p in enumerate(f["processes"]):
        out.append(f"{p['process_name']} — {p['owner_team']} — {cue(p['cadence'], CAD_CUES, h, 80 + i)}")
    out.append("Steps")
    for i, s in enumerate(f["steps"]):
        out.append(f"{s['step_name']} ({s['lane']}) {cue(s['step_kind'], KIND_CUES, h, 90 + i)}")
    return "\n".join(out)

def t5(f, h):
    out = ["SUPPORT ARTIFACT BUNDLE", "Flow first"]
    for i, s in enumerate(f["steps"]):
        out.append(f"{i + 1}) {s['step_name']} [{s['lane']}] {cue(s['step_kind'], KIND_CUES, h, 90 + i)}")
    out.append("Processes")
    for i, p in enumerate(f["processes"]):
        out.append(f"{p['process_name']} | owner {p['owner_team']} | {cue(p['cadence'], CAD_CUES, h, 80 + i)}")
    out.append("Relationships")
    for i, r in enumerate(f["relationships"]):
        out.append(f"{r['child_table']}.{r['child_column']} -> {r['parent_table']}; {cue(r['rows_per_parent'], RPP_CUES, h, 60 + i)}; {cue(r['fk_nullability'], FKN_CUES, h, 70 + i)}")
    out.append("Columns")
    for i, c in enumerate(f["columns"]):
        out.append(f"{c['table']}.{c['column']} {cue(c['sql_type'], SQL_CUES, h, 30 + i)} {cue(c['key_role'], KEY_CUES, h, 40 + i)} {cue(c['nullability'], NULL_CUES, h, 50 + i)}")
    return "\n".join(out)

def t6(f, h):
    out = ["WAREHOUSE DOCUMENTATION DRAFT"]
    for i, c in enumerate(f["columns"]):
        out.append(f"{c['table']}.{c['column']} :: {cue(c['sql_type'], SQL_CUES, h, 30 + i)}; {cue(c['key_role'], KEY_CUES, h, 40 + i)}; {cue(c['nullability'], NULL_CUES, h, 50 + i)}")
    out.append("Process register")
    for i, p in enumerate(f["processes"]):
        out.append(f"{p['process_name']} / owner {p['owner_team']} / {cue(p['cadence'], CAD_CUES, h, 80 + i)}")
    out.append("Relationships")
    for i, r in enumerate(f["relationships"]):
        out.append(f"{r['child_table']}.{r['child_column']} -> {r['parent_table']} ({cue(r['rows_per_parent'], RPP_CUES, h, 60 + i)}; {cue(r['fk_nullability'], FKN_CUES, h, 70 + i)})")
    out.append("Flow")
    for i, s in enumerate(f["steps"]):
        out.append(f"{i + 1}. {s['step_name']} — {s['lane']} — {cue(s['step_kind'], KIND_CUES, h, 90 + i)}")
    return "\n".join(out)

def t7(f, h):
    out = ["RELATIONSHIP AND PROCESS WORKSHEET"]
    for i, r in enumerate(f["relationships"]):
        out.append(f"{r['child_table']}.{r['child_column']} -> {r['parent_table']}; {cue(r['rows_per_parent'], RPP_CUES, h, 60 + i)}; {cue(r['fk_nullability'], FKN_CUES, h, 70 + i)}")
    out.append("Steps")
    for i, s in enumerate(f["steps"]):
        out.append(f"{s['step_name']} @ {s['lane']} [{cue(s['step_kind'], KIND_CUES, h, 90 + i)}]")
    out.append("Columns")
    for i, c in enumerate(f["columns"]):
        out.append(f"{c['table']} / {c['column']} :: type={cue(c['sql_type'], SQL_CUES, h, 30 + i)}; key={cue(c['key_role'], KEY_CUES, h, 40 + i)}; null={cue(c['nullability'], NULL_CUES, h, 50 + i)}")
    out.append("Processes")
    for i, p in enumerate(f["processes"]):
        out.append(f"Process: {p['process_name']}; owner: {p['owner_team']}; cadence: {cue(p['cadence'], CAD_CUES, h, 80 + i)}")
    return "\n".join(out)

def t8(f, h):
    out = ["FLOW DIAGRAM SOURCE"]
    for i, s in enumerate(f["steps"]):
        out.append(f"{i + 1}) {s['step_name']} [{s['lane']}] {cue(s['step_kind'], KIND_CUES, h, 90 + i)}")
    out.append("Metadata")
    for i, c in enumerate(f["columns"]):
        out.append(f"{c['table']}.{c['column']} {cue(c['sql_type'], SQL_CUES, h, 30 + i)} {cue(c['key_role'], KEY_CUES, h, 40 + i)} {cue(c['nullability'], NULL_CUES, h, 50 + i)}")
    out.append("Processes")
    for i, p in enumerate(f["processes"]):
        out.append(f"{p['process_name']} | owner {p['owner_team']} | {cue(p['cadence'], CAD_CUES, h, 80 + i)}")
    out.append("Relationships")
    for i, r in enumerate(f["relationships"]):
        out.append(f"{r['child_table']}.{r['child_column']} -> {r['parent_table']}; {cue(r['rows_per_parent'], RPP_CUES, h, 60 + i)}; {cue(r['fk_nullability'], FKN_CUES, h, 70 + i)}")
    return "\n".join(out)

def t9(f, h):
    out = ["DATA PLATFORM RUNBOOK"]
    for i, p in enumerate(f["processes"]):
        out.append(f"{p['process_name']} (owner {p['owner_team']}) {cue(p['cadence'], CAD_CUES, h, 80 + i)}")
    out.append("Columns")
    for i, c in enumerate(f["columns"]):
        out.append(f"{c['table']} | {c['column']} | {cue(c['sql_type'], SQL_CUES, h, 30 + i)} | {cue(c['key_role'], KEY_CUES, h, 40 + i)} | {cue(c['nullability'], NULL_CUES, h, 50 + i)}")
    out.append("Flow")
    for i, s in enumerate(f["steps"]):
        out.append(f"{i + 1}. {s['step_name']} / {s['lane']} / {cue(s['step_kind'], KIND_CUES, h, 90 + i)}")
    out.append("Links")
    for i, r in enumerate(f["relationships"]):
        out.append(f"{r['child_table']}.{r['child_column']} -> {r['parent_table']} ({cue(r['rows_per_parent'], RPP_CUES, h, 60 + i)}; {cue(r['fk_nullability'], FKN_CUES, h, 70 + i)})")
    return "\n".join(out)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", required=True)
    ap.add_argument("--per-task", type=int, default=10)
    args = ap.parse_args()
    templates = [t0, t1, t2, t3, t4, t5, t6, t7, t8, t9]
    for n in range(args.per_task):
        h = hashlib.sha256(f"{args.seed}-{n}".encode()).digest()
        facts = make_facts(n, h)
        text = templates[n % len(templates)](facts, h)
        row = {"id": f"v-s0311-{n:02d}", "sample_no": 311, "input": text, "facts": facts}
        print(json.dumps(row, separators=(",", ":")))

if __name__ == "__main__":
    main()
