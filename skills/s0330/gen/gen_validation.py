import argparse
import hashlib
import json
import sys

TICKET_PREFIXES = ["BIO", "GX", "SEQ", "LAB", "CORE", "GEN", "RNA", "DNA", "QC", "LIB"]
TABLES = ["sample_registry", "variant_calls", "assay_runs", "specimen_log", "qc_metrics", "library_preps", "flow_results", "batch_records", "marker_panel", "read_counts", "sample_intake", "run_manifest"]
COLUMNS = ["sample_id", "collected_on", "site", "read_count", "gene", "quality", "filter_status", "call_id", "batch", "operator", "run_date", "score", "status", "panel", "concentration", "volume", "notes", "replicate"]
REQUESTERS = ["M. Alvarez", "J. Chen", "R. Patel", "S. Okafor", "L. Nguyen", "T. Brooks", "A. Silva", "K. Ito", "D. Mensah", "P. Rossi"]

TEXT_VALUES = ["Harbor Genomics Core", "North Bay Lab", "PASS", "FAIL", "archived", "pending", "screening", "confirmed"]
INTEGER_VALUES = ["5000", "30", "100", "250", "1200", "75"]
REAL_VALUES = ["30.5", "1.61", "4.24", "0.85", "12.0", "3.14"]
DATE_VALUES = ["2024-01-15", "2024-02-03", "2023-11-20", "2024-03-08", "2023-12-01", "2024-04-12"]

TEXT_OPS = ["equals", "not_equals", "contains"]
NUM_OPS = ["equals", "not_equals", "greater_than", "at_least", "less_than", "at_most"]
DATE_OPS = ["equals", "not_equals", "greater_than", "at_least", "less_than", "at_most"]

OP_CUES = {
    "equals": ["is exactly", "equal to"],
    "not_equals": ["is not", "other than"],
    "greater_than": ["greater than", "more than"],
    "at_least": ["at least", "no less than"],
    "less_than": ["less than", "below"],
    "at_most": ["at most", "no more than"],
    "contains": ["contains", "includes the text"]
}

LANG_CUES = {"python": "Python script", "sql_script": "plain SQL script"}
ENGINE_CUES = {"sqlite": "SQLite", "postgresql": "PostgreSQL", "mysql": "MySQL"}
KIND_CUES = {"plain_list": "list the rows with", "distinct_list": "unique values of", "count_per_group": "how many rows for each"}
JOIN_CUES = {"all": "all of the following", "any": "any one of the following"}
DIR_CUES = {"asc": ["oldest first", "smallest first", "A to Z"], "desc": ["newest first", "largest first", "Z to A"]}
OUT_CUES = {"csv": "CSV", "tsv": "tab-delimited", "json_lines": "JSON Lines"}
TYPE_CUES = {"text": "TEXT", "integer": "INTEGER", "real": "REAL", "date": "DATE"}


def h(seed, n, key):
    return hashlib.sha256(f"{seed}-{n}-{key}".encode()).digest()


def pick(pool, seed, n, key):
    d = h(seed, n, key)
    return pool[int.from_bytes(d[:4], "big") % len(pool)]


def build_data(seed, n):
    ticket = pick(TICKET_PREFIXES, seed, n, "ticket") + "-" + f"{1000 + (n * 137 + int.from_bytes(h(seed, n, 'num')[:2], 'big')) % 9000:04d}"
    table = pick(TABLES, seed, n, "table")
    lang = ["python", "sql_script"][n % 2]
    engine = ["sqlite", "postgresql", "mysql"][n % 3]
    kind = ["plain_list", "distinct_list", "count_per_group"][n % 3]
    join = ["all", "any"][n % 2]
    sort_dir = ["asc", "desc"][n % 2]
    output = ["csv", "tsv", "json_lines"][n % 3]
    page_size = 10 + (n * 7 + int.from_bytes(h(seed, n, 'ps')[:2], 'big')) % 90
    start_page = 1 + n % 4
    page_count = 1 + n % 3

    offset = (n * 3) % len(COLUMNS)
    names = [COLUMNS[(offset + i) % len(COLUMNS)] for i in range(4)]
    types = ["text", "integer", "real", "date"]
    schema = [{"name": names[i], "data_type": types[(n + i) % 4]} for i in range(4)]

    sel_count = 1 + n % 2
    select = [{"name": schema[i]["name"]} for i in range(sel_count)]

    cond_count = 1 + n % 2
    conditions = []
    for j in range(cond_count):
        col = schema[(n + j) % 4]
        t = col["data_type"]
        if t == "text":
            ops = TEXT_OPS
            vals = TEXT_VALUES
        elif t == "integer":
            ops = NUM_OPS
            vals = INTEGER_VALUES
        elif t == "real":
            ops = NUM_OPS
            vals = REAL_VALUES
        else:
            ops = DATE_OPS
            vals = DATE_VALUES
        op = ops[(n + j) % len(ops)]
        val = vals[(n + j) % len(vals)]
        conditions.append({"column": col["name"], "operator": op, "value": val})

    sort_col = schema[(n + 2) % 4]["name"]
    requester = pick(REQUESTERS, seed, n, "req")

    schema_block = "\n".join(f"  {c['name']} {TYPE_CUES[c['data_type']]}" for c in schema)
    select_names = ", ".join(c["name"] for c in select)
    request_phrase = f"{KIND_CUES[kind]} {select_names}"
    cond_str = "; ".join(
        f"{c['column']} {pick(OP_CUES[c['operator']], seed, n, f'op{j}')} {c['value']}"
        for j, c in enumerate(conditions)
    )
    sort_phrase = f"{sort_col} {pick(DIR_CUES[sort_dir], seed, n, 'dir')}"
    page_phrase = f"page {start_page}, {page_size} rows per page, {page_count} pages"

    return {
        "ticket": ticket,
        "table": table,
        "lang": lang,
        "engine": engine,
        "kind": kind,
        "join": join,
        "sort_dir": sort_dir,
        "output": output,
        "page_size": page_size,
        "start_page": start_page,
        "page_count": page_count,
        "schema": schema,
        "select": select,
        "conditions": conditions,
        "sort_col": sort_col,
        "requester": requester,
        "schema_block": schema_block,
        "request_phrase": request_phrase,
        "cond_str": cond_str,
        "sort_phrase": sort_phrase,
        "page_phrase": page_phrase,
        "lang_phrase": LANG_CUES[lang],
        "engine_phrase": ENGINE_CUES[engine],
        "join_phrase": JOIN_CUES[join],
        "output_phrase": OUT_CUES[output]
    }


def t1(d):
    return f"""Subject: Query request {d['ticket']}
From: {d['requester']}
To: Bioinformatics Core

We need a {d['lang_phrase']} against the {d['engine_phrase']} table {d['table']}. The schema excerpt we have is:

{d['schema_block']}

Please {d['request_phrase']}. Keep only rows matching {d['cond_str']}. Apply {d['join_phrase']} of the following. Sort by {d['sort_phrase']}. Fetch {d['page_phrase']}. Write the result to {d['output_phrase']}.

Thanks,
{d['requester']}"""


def t2(d):
    return f"""DATA REQUEST TICKET {d['ticket']}
Requester: {d['requester']}
Target table: {d['table']}
Database engine: {d['engine_phrase']}
Deliverable: {d['lang_phrase']}

Schema excerpt:
{d['schema_block']}

What we need: {d['request_phrase']}
Row filters: {d['cond_str']}
Combine filters using: {d['join_phrase']}
Sort order: {d['sort_phrase']}
Paging: {d['page_phrase']}
Output file: {d['output_phrase']}"""


def t3(d):
    return f"""Hey team, {d['requester']} here. Ticket {d['ticket']} is asking for a {d['lang_phrase']} on {d['engine_phrase']}. The table is {d['table']}.

Schema:
{d['schema_block']}

Can you {d['request_phrase']}? Only rows where {d['cond_str']}. Use {d['join_phrase']} of the following. Order by {d['sort_phrase']}. Page {d['page_phrase']}. Save as {d['output_phrase']}.

Thanks!"""


def t4(d):
    return f"""[JIRA {d['ticket']}] {d['requester']} requested a {d['lang_phrase']} for {d['engine_phrase']}.
Table: {d['table']}
Schema:
{d['schema_block']}
Acceptance: {d['request_phrase']}; {d['cond_str']}; {d['join_phrase']}; sort {d['sort_phrase']}; {d['page_phrase']}; {d['output_phrase']}."""


def t5(d):
    return f"""WORK ORDER {d['ticket']}
Client: {d['requester']}
System: {d['engine_phrase']}
Table: {d['table']}
Language: {d['lang_phrase']}

Schema:
{d['schema_block']}

Scope: {d['request_phrase']}
Filters: {d['cond_str']}
Filter logic: {d['join_phrase']}
Ordering: {d['sort_phrase']}
Pagination: {d['page_phrase']}
Format: {d['output_phrase']}"""


def t6(d):
    return f"""From: {d['requester']}
To: Data Engineering
Re: {d['ticket']}

We are migrating {d['table']} on {d['engine_phrase']}. Please send a {d['lang_phrase']}.

Columns:
{d['schema_block']}

The ask: {d['request_phrase']}. We only want rows where {d['cond_str']}. That is {d['join_phrase']} of the following. Sort by {d['sort_phrase']}. Return {d['page_phrase']}. The file should be {d['output_phrase']}."""


def t7(d):
    return f"""{d['requester']} opened {d['ticket']}.
Need: {d['lang_phrase']} for {d['table']} ({d['engine_phrase']}).
Schema:
{d['schema_block']}
Query: {d['request_phrase']}
Where: {d['cond_str']}
Logic: {d['join_phrase']}
Sort: {d['sort_phrase']}
Pages: {d['page_phrase']}
Output: {d['output_phrase']}"""


def t8(d):
    return f"""Service desk note {d['ticket']}
Caller: {d['requester']}
Asset: {d['engine_phrase']} / {d['table']}
Requested script: {d['lang_phrase']}

Schema:
{d['schema_block']}

Please {d['request_phrase']}. Filter: {d['cond_str']}. Use {d['join_phrase']} of the following. Sort {d['sort_phrase']}. Fetch {d['page_phrase']}. Deliver {d['output_phrase']}."""


def t9(d):
    return f"""MEMO {d['ticket']}
To: Bioinformatics
From: {d['requester']}
Subject: {d['table']} extract

We need a {d['lang_phrase']} for the {d['engine_phrase']} database. Table schema:

{d['schema_block']}

Deliverable: {d['request_phrase']}
Conditions: {d['cond_str']}
Condition combination: {d['join_phrase']}
Sort: {d['sort_phrase']}
Pagination: {d['page_phrase']}
File type: {d['output_phrase']}"""


def t10(d):
    return f"""{d['requester']} via {d['ticket']}
Target: {d['engine_phrase']} {d['table']}
Ask: {d['lang_phrase']}

Schema:
{d['schema_block']}

Please {d['request_phrase']}. Keep rows where {d['cond_str']}. {d['join_phrase']} of the following. Sort by {d['sort_phrase']}. {d['page_phrase']}. Output {d['output_phrase']}."""


TEMPLATES = [t1, t2, t3, t4, t5, t6, t7, t8, t9, t10]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", required=True)
    ap.add_argument("--per-task", type=int, default=10)
    args = ap.parse_args()
    n_rows = args.per_task
    for n in range(n_rows):
        d = build_data(args.seed, n)
        input_text = TEMPLATES[n % len(TEMPLATES)](d)
        facts = {
            "ticket_id": d["ticket"],
            "table_name": d["table"],
            "language": d["lang"],
            "engine": d["engine"],
            "schema_columns": d["schema"],
            "request_kind": d["kind"],
            "select_columns": d["select"],
            "conditions": d["conditions"],
            "join_mode": d["join"],
            "sort_column": d["sort_col"],
            "sort_direction": d["sort_dir"],
            "page_size": d["page_size"],
            "start_page": d["start_page"],
            "page_count": d["page_count"],
            "output_format": d["output"]
        }
        row = {
            "id": f"v-val-{n:02d}",
            "sample_no": 330,
            "input": input_text,
            "facts": facts
        }
        sys.stdout.write(json.dumps(row, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
