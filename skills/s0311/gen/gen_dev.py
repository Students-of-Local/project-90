import argparse
import hashlib
import json


def H(seed, n, tag):
    return int(hashlib.sha256(f"{seed}-{n}-{tag}".encode()).hexdigest()[:12], 16)


DOMAINS = [
    {
        "systems": ["Harbor Supply Co", "Kestrel Wholesale Ltd", "Brightwater Foods Inc"],
        "processes": ["Order Fulfillment", "Order to Delivery"],
        "steps": ["Receive Order", "Check Credit", "Pick Order", "Pack Order", "Ship Order", "Send Invoice"],
        "tables": [
            ("customer", [("customer_id", "INT"), ("customer_name", "VARCHAR"), ("signup_date", "DATE"), ("credit_limit", "DECIMAL")], []),
            ("order_header", [("order_id", "INT"), ("order_date", "DATE"), ("order_total", "DECIMAL"), ("status_code", "VARCHAR")], [("customer", "multiple")]),
            ("product", [("product_id", "INT"), ("product_name", "VARCHAR"), ("unit_price", "DECIMAL")], []),
            ("order_line", [("line_id", "INT"), ("quantity", "INT"), ("line_amount", "DECIMAL")], [("order_header", "multiple"), ("product", "multiple")]),
            ("shipment", [("shipment_id", "INT"), ("shipped_at", "TIMESTAMP"), ("carrier_name", "VARCHAR")], [("order_header", "single")]),
        ],
    },
    {
        "systems": ["Lakeview Clinic Group", "Northgate Health Partners"],
        "processes": ["Patient Admission", "Outpatient Intake"],
        "steps": ["Register Patient", "Verify Coverage", "Triage Patient", "Assign Room", "Record Vitals", "Discharge Patient"],
        "tables": [
            ("patient", [("patient_id", "INT"), ("patient_name", "VARCHAR"), ("birth_date", "DATE")], []),
            ("admission", [("admission_id", "INT"), ("admitted_at", "TIMESTAMP"), ("room_number", "VARCHAR")], [("patient", "multiple")]),
            ("provider", [("provider_id", "INT"), ("provider_name", "VARCHAR"), ("specialty", "VARCHAR")], []),
            ("billing_charge", [("charge_id", "INT"), ("charge_amount", "DECIMAL"), ("posted_date", "DATE")], [("admission", "multiple"), ("provider", "multiple")]),
            ("discharge_summary", [("summary_id", "INT"), ("discharged_at", "TIMESTAMP"), ("summary_text", "VARCHAR")], [("admission", "single")]),
        ],
    },
    {
        "systems": ["Cedar Ridge Manufacturing", "Redfield Logistics LLC"],
        "processes": ["Payroll Processing", "Monthly Payroll Close"],
        "steps": ["Collect Timesheets", "Approve Hours", "Calculate Gross Pay", "Apply Deductions", "Issue Payment", "Post Ledger"],
        "tables": [
            ("department", [("department_id", "INT"), ("department_name", "VARCHAR"), ("budget_amount", "DECIMAL")], []),
            ("employee", [("employee_id", "INT"), ("full_name", "VARCHAR"), ("hire_date", "DATE"), ("hourly_rate", "DECIMAL")], [("department", "multiple")]),
            ("timesheet", [("timesheet_id", "INT"), ("work_date", "DATE"), ("hours_worked", "DECIMAL")], [("employee", "multiple")]),
            ("employee_bank", [("bank_id", "INT"), ("bank_name", "VARCHAR"), ("account_token", "VARCHAR")], [("employee", "single")]),
            ("pay_run", [("pay_run_id", "INT"), ("run_timestamp", "TIMESTAMP"), ("gross_total", "DECIMAL")], [("department", "multiple")]),
        ],
    },
    {
        "systems": ["Maple Hollow Public Library", "Stonebridge University Library"],
        "processes": ["Book Lending", "Interlibrary Loan"],
        "steps": ["Receive Request", "Locate Item", "Check Out Item", "Notify Borrower", "Return Item", "Reshelve Item"],
        "tables": [
            ("member", [("member_id", "INT"), ("member_name", "VARCHAR"), ("joined_date", "DATE")], []),
            ("member_card", [("card_id", "INT"), ("issued_date", "DATE"), ("card_status", "VARCHAR")], [("member", "single")]),
            ("title", [("title_id", "INT"), ("title_text", "VARCHAR"), ("publish_year", "INT")], []),
            ("copy", [("copy_id", "INT"), ("barcode", "VARCHAR"), ("purchase_price", "DECIMAL")], [("title", "multiple")]),
            ("loan", [("loan_id", "INT"), ("loaned_at", "TIMESTAMP"), ("due_date", "DATE")], [("member", "multiple"), ("copy", "multiple")]),
        ],
    },
    {
        "systems": ["Skyline Freight Group", "Tidewater Cargo Lines"],
        "processes": ["Freight Booking", "Cargo Dispatch"],
        "steps": ["Accept Booking", "Assign Vehicle", "Load Cargo", "Dispatch Vehicle", "Confirm Delivery", "Close Booking"],
        "tables": [
            ("carrier", [("carrier_id", "INT"), ("carrier_name", "VARCHAR"), ("fleet_size", "INT")], []),
            ("vehicle", [("vehicle_id", "INT"), ("plate_number", "VARCHAR"), ("capacity_kg", "DECIMAL")], [("carrier", "multiple")]),
            ("booking", [("booking_id", "INT"), ("booked_at", "TIMESTAMP"), ("freight_charge", "DECIMAL")], [("carrier", "multiple")]),
            ("delivery", [("delivery_id", "INT"), ("delivered_date", "DATE"), ("receiver_name", "VARCHAR")], [("booking", "single"), ("vehicle", "multiple")]),
        ],
    },
    {
        "systems": ["Pinecrest Mutual Insurance", "Aldergate Assurance Co"],
        "processes": ["Claim Settlement", "Claims Handling"],
        "steps": ["Log Claim", "Assign Adjuster", "Inspect Damage", "Approve Payout", "Issue Payout", "Close Claim"],
        "tables": [
            ("policy_holder", [("holder_id", "INT"), ("holder_name", "VARCHAR"), ("birth_date", "DATE")], []),
            ("policy", [("policy_id", "INT"), ("start_date", "DATE"), ("annual_premium", "DECIMAL")], [("policy_holder", "multiple")]),
            ("adjuster", [("adjuster_id", "INT"), ("adjuster_name", "VARCHAR")], []),
            ("claim", [("claim_id", "INT"), ("filed_at", "TIMESTAMP"), ("claim_amount", "DECIMAL")], [("policy", "multiple"), ("adjuster", "multiple")]),
            ("payout", [("payout_id", "INT"), ("payout_date", "DATE"), ("payout_amount", "DECIMAL")], [("claim", "single")]),
        ],
    },
]

KEY = {"primary_key": "PRIMARY KEY", "foreign_key": "FOREIGN KEY", "no_key": "no key"}
NUL = {"not_null": "NOT NULL", "nullable": "nullable"}
CARD = {"single": "one row per parent", "multiple": "many rows per parent"}
OWNERS = ["warehouse", "finance", "front office", "data steward", "operations", "service desk"]


def fmt_num(v, comma):
    return f"{v:,}" if comma else str(v)


def make(seed, n):
    def r(tag, m):
        return H(seed, n, tag) % m

    dom = DOMAINS[(n + seed * 4) % len(DOMAINS)]
    system = dom["systems"][r("sys", len(dom["systems"]))]
    process = dom["processes"][r("proc", len(dom["processes"]))]
    tabs = dom["tables"]
    k = 2 + r("k", len(tabs) - 1)
    chosen = tabs[:k]
    pkname = {t[0]: t[1][0][0] for t in tabs}
    ticket = 1000 + r("tk", 9000)

    entities = []
    rels = []
    fkcols = []
    rows = {}
    for ti, (tname, cols, parents) in enumerate(chosen):
        pk = cols[0]
        others = cols[1:]
        drop = r(f"drop{ti}", 2)
        m = max(1, len(others) - drop)
        others = others[:m]
        pkc = {"name": pk[0], "source_type": pk[1], "key_constraint": "primary_key"}
        fkc = [{"name": pkname[p], "source_type": "INT", "key_constraint": "foreign_key"} for p, _ in parents]
        oth = [{"name": c, "source_type": t, "key_constraint": "no_key"} for c, t in others]
        if r(f"fkpos{ti}", 2) == 0:
            clist = [pkc] + fkc + oth
        else:
            clist = [pkc] + oth + fkc
        entities.append({"name": tname, "columns": clist})
        for pi, (p, cr) in enumerate(parents):
            nl = "nullable" if r(f"nl{ti}{pi}", 3) == 0 else "not_null"
            rels.append({"child_entity": tname, "parent_entity": p, "fk_nullability": nl, "child_rows": cr})
            fkcols.append(pkname[p])
        base = 1 + r(f"rb{tname}", 9)
        mag = 10 ** (1 + r(f"rm{tname}", 5))
        rows[tname] = fmt_num(base * mag, r(f"cm{tname}", 2) == 0)

    ms = 4 + r("ms", len(dom["steps"]) - 3)
    names = dom["steps"][:ms]
    order = sorted(range(ms), key=lambda i: H(seed, n, f"step{i}"))
    if order == list(range(ms)):
        order = order[1:] + order[:1]
    steps = []
    for i in order:
        steps.append({"name": names[i], "follows": "(start)" if i == 0 else names[i - 1]})
    owners = {s["name"]: OWNERS[r("own" + s["name"], len(OWNERS))] for s in steps}

    facts = {
        "system_name": system,
        "process_name": process,
        "entities": entities,
        "relationships": rels,
        "process_steps": steps,
    }

    lay = (n + seed) % 3
    if lay == 0:
        text = render_a(r, system, process, ticket, entities, rels, fkcols, rows, steps, owners)
    elif lay == 1:
        text = render_b(r, system, process, ticket, entities, rels, fkcols, rows, steps)
    else:
        text = render_c(r, system, process, ticket, entities, rels, fkcols, rows, steps)
    return facts, text


def render_a(r, system, process, ticket, entities, rels, fkcols, rows, steps, owners):
    hv = r("hdrA", 3)
    if hv == 0:
        head = f"{system} - source documentation request {ticket}\nBusiness process to document: {process}"
    elif hv == 1:
        head = f"Request {ticket} (data governance): document the {process} process for {system}."
    else:
        head = f"Ticket {ticket}. Source system: {system}. Business process: {process}."
    TL = ["type", "declared type", "datatype"][r("tl", 3)]
    KL = ["key", "constraint", "key marking"][r("kl", 3)]
    RL = ["est. rows", "row count", "approx. rows"][r("rl", 3)]
    lab = {"table": "table", "column": "column", "type": TL, "key": KL, "rows": RL}
    orders = [["table", "column", "type", "key", "rows"],
              ["table", "column", "key", "type", "rows"],
              ["column", "table", "type", "key", "rows"]]
    od = orders[r("ordA", 3)]
    lines = [head, "", "DATA DICTIONARY EXTRACT", " | ".join(lab[f] for f in od)]
    for e in entities:
        for ci, c in enumerate(e["columns"]):
            cell = {"table": e["name"], "column": c["name"], "type": c["source_type"],
                    "key": KEY[c["key_constraint"]], "rows": rows[e["name"]] if ci == 0 else "-"}
            lines.append(" | ".join(cell[f] for f in od))
    lines.append("")
    lines.append("FK LIST")
    fl = {"child": ["child table", "FK holder"][r("fl1", 2)],
          "parent": ["parent table", "references"][r("fl2", 2)],
          "fkcol": "fk column",
          "null": ["null rule", "nullability"][r("fl3", 2)],
          "card": ["cardinality note", "relationship"][r("fl4", 2)]}
    fo = [["child", "fkcol", "parent", "null", "card"], ["parent", "child", "fkcol", "card", "null"]][r("fo", 2)]
    lines.append(" | ".join(fl[f] for f in fo))
    for rel, fc in zip(rels, fkcols):
        cell = {"child": rel["child_entity"], "parent": rel["parent_entity"], "fkcol": fc,
                "null": NUL[rel["fk_nullability"]], "card": CARD[rel["child_rows"]]}
        lines.append(" | ".join(cell[f] for f in fo))
    lines.append("")
    lines.append("PROCESS STEPS (as listed by the business analysts)")
    FL = ["follows", "previous step", "preceded by"][r("fol", 3)]
    if r("so", 2) == 0:
        lines.append(f"step | {FL} | owner")
        for s in steps:
            lines.append(f"{s['name']} | {s['follows']} | {owners[s['name']]}")
    else:
        lines.append(f"owner | step | {FL}")
        for s in steps:
            lines.append(f"{owners[s['name']]} | {s['name']} | {s['follows']}")
    return "\n".join(lines)


def render_b(r, system, process, ticket, entities, rels, fkcols, rows, steps):
    iv = r("intro", 3)
    if iv == 0:
        intro = f"{system} asked us to document its source extract for the {process} process (ticket {ticket})."
    elif iv == 1:
        intro = f"Ticket {ticket}: the warehouse team has to write up the source extract that {system} sent over, covering the {process} process."
    else:
        intro = f"For the {process} process, please document the {system} source extract (ticket {ticket})."
    pat = r("cpat", 2)
    rowlab = ["about", "roughly", "approx."][r("rw", 3)]
    paras = [intro]
    tp = [f"The data dictionary lists {len(entities)} tables, in this order."]
    for e in entities:
        parts = []
        for c in e["columns"]:
            t = c["source_type"]
            kk = KEY[c["key_constraint"]]
            if pat == 0:
                parts.append(f"{c['name']} ({t}, {kk})")
            else:
                parts.append(f"{c['name']} declared {t} and marked {kk}")
        tp.append(f"Table {e['name']} ({rowlab} {rows[e['name']]} rows) has " + "; ".join(parts) + ".")
    paras.append(" ".join(tp))
    rp = ["Foreign keys, in the order the modelers listed them:"]
    rpat = r("rpat", 2)
    for rel, fc in zip(rels, fkcols):
        c, p = rel["child_entity"], rel["parent_entity"]
        nl, cd = NUL[rel["fk_nullability"]], CARD[rel["child_rows"]]
        if rpat == 0:
            rp.append(f"{c} -> {p} via {fc}: {nl}, {cd}.")
        else:
            rp.append(f"In {c}, {fc} refers to {p}; it is {nl}, with {cd}.")
    paras.append(" ".join(rp))
    sp = []
    for s in steps:
        sp.append(f"{s['name']}, which follows {s['follows']}")
    paras.append("Steps as the analysts jotted them down (not in sequence): " + "; ".join(sp) + ".")
    return "\n\n".join(paras)


def render_c(r, system, process, ticket, entities, rels, fkcols, rows, steps):
    out = []
    if r("lh", 2) == 0:
        out.append(f"{system} - BI intake packet")
    out.append("=== DOC 1: request ===")
    if out[0].startswith(system):
        out.append(f"Subject: {process} documentation (ticket {ticket})")
    else:
        out.append(f"Subject: {process} documentation for {system} (ticket {ticket})")
    out.append("Please produce column metadata, an entity relationship diagram and a process flow from the material below.")
    out.append("")
    out.append("=== DOC 2: data dictionary extract ===")
    al = r("align", 2)
    for e in entities:
        out.append(f"TABLE {e['name']} (~{rows[e['name']]} rows)")
        for c in e["columns"]:
            t = c["source_type"]
            kk = KEY[c["key_constraint"]]
            if al == 0:
                out.append(f"  {c['name']} {t} {kk}")
            else:
                out.append("  " + c["name"].ljust(20) + t.ljust(11) + kk)
    out.append("")
    out.append("=== DOC 3: foreign key links ===")
    for rel, fc in zip(rels, fkcols):
        out.append(f"{rel['child_entity']} ({fc}) -> {rel['parent_entity']}: {NUL[rel['fk_nullability']]}; {CARD[rel['child_rows']]}")
    out.append("")
    out.append("=== DOC 4: workshop notes on the process ===")
    for s in steps:
        out.append(f"- {s['name']}: after {s['follows']}")
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    for n in range(a.per_task):
        facts, text = make(a.seed, n)
        print(json.dumps({"id": f"d-s{a.seed}-t311-{n:02d}", "sample_no": 311,
                          "input": text, "facts": facts}))


if __name__ == "__main__":
    main()
