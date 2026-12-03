import argparse
import hashlib
import json
import sys


class R:
    def __init__(self, seed, n):
        self.seed = seed
        self.n = n
        self.k = 0

    def u(self, m):
        h = hashlib.sha256(f"{self.seed}-{self.n}-{self.k}".encode()).digest()
        self.k += 1
        return int.from_bytes(h[:8], "big") % m

    def pick(self, seq):
        return seq[self.u(len(seq))]

    def chance(self, pct):
        return self.u(100) < pct

    def shuffle(self, seq):
        a = list(seq)
        for i in range(len(a) - 1, 0, -1):
            j = self.u(i + 1)
            a[i], a[j] = a[j], a[i]
        return a


TABLES = [
    ("sample_registry", [
        ("sample_id", "text", "code", ("SMP-", 1000, 9999)),
        ("collected_on", "date", "date", (2019, 2024)),
        ("site", "text", "pool", ["Harbor Genomics Core", "Northfield Biobank", "Lakeside Sequencing Unit", "Cedar Ridge Clinic", "Eastgate Research Lab"]),
        ("organism", "text", "pool", ["Homo sapiens", "Mus musculus", "Danio rerio", "Rattus norvegicus"]),
        ("tissue", "text", "pool", ["liver", "lung", "blood", "kidney", "cortex"]),
        ("read_count", "integer", "int", (500, 250000)),
    ]),
    ("variant_calls", [
        ("call_id", "integer", "int", (1, 90000)),
        ("gene", "text", "pool", ["BRCA1", "TP53", "EGFR", "KRAS", "CFTR", "APOB", "NOTCH1"]),
        ("chrom", "text", "pool", ["chr1", "chr7", "chr12", "chr17", "chrX"]),
        ("position", "integer", "int", (10000, 240000000)),
        ("quality", "real", "real", (5, 99, 1)),
        ("filter_status", "text", "pool", ["PASS", "LowQual", "LowDepth", "StrandBias"]),
        ("called_on", "date", "date", (2020, 2025)),
    ]),
    ("expression_counts", [
        ("gene_symbol", "text", "pool", ["MYC", "IL6", "GAPDH", "VEGFA", "SOX2", "FOXP3"]),
        ("sample_id", "text", "code", ("EXP-", 100, 8999)),
        ("tpm", "real", "real", (0, 500, 2)),
        ("log2_fold_change", "real", "real", (-6, 6, 2)),
        ("run_date", "date", "date", (2018, 2024)),
        ("condition_label", "text", "pool", ["treated", "control", "vehicle", "knockdown"]),
    ]),
    ("sequencing_runs", [
        ("run_id", "text", "code", ("RUN-", 2000, 9999)),
        ("instrument", "text", "pool", ["NovaSeq 6000", "MiSeq i100", "NextSeq 2000", "PromethION"]),
        ("started_on", "date", "date", (2021, 2025)),
        ("total_reads", "integer", "int", (1000000, 900000000)),
        ("q30_pct", "real", "real", (70, 99, 1)),
        ("lab_tech", "text", "pool", ["Imani Okafor", "Tomas Lindqvist", "Priya Raman", "Kofi Duarte"]),
    ]),
    ("protein_hits", [
        ("accession", "text", "code", ("XP_", 100000, 999999)),
        ("species", "text", "pool", ["Arabidopsis thaliana", "Escherichia coli", "Bos taurus", "Zea mays"]),
        ("evalue", "real", "real", (0, 10, 3)),
        ("bit_score", "real", "real", (20, 900, 1)),
        ("hit_length", "integer", "int", (30, 2500)),
        ("annotated_on", "date", "date", (2017, 2024)),
        ("description", "text", "pool", ["kinase domain protein", "ribosomal subunit", "transporter family member", "hypothetical protein", "zinc finger protein"]),
    ]),
    ("assay_results", [
        ("plate_id", "text", "code", ("PL-", 300, 4999)),
        ("well", "text", "pool", ["A01", "B07", "C12", "D03", "H09"]),
        ("compound", "text", "pool", ["CMP-204", "CMP-318", "Rapamycin", "Staurosporine", "DMSO control"]),
        ("signal", "real", "real", (0, 5000, 1)),
        ("viability_pct", "real", "real", (0, 120, 1)),
        ("read_on", "date", "date", (2019, 2025)),
        ("replicate", "integer", "int", (1, 6)),
    ]),
]

TYPE_CUES = {
    "text": ["TEXT", "VARCHAR"],
    "integer": ["INTEGER", "BIGINT"],
    "real": ["REAL", "DOUBLE"],
    "date": ["DATE"],
}

OP_CUES = {
    "equals": ["is exactly", "equal to"],
    "not_equals": ["is not", "other than"],
    "greater_than": ["greater than", "more than"],
    "at_least": ["at least"],
    "less_than": ["less than", "below"],
    "at_most": ["at most"],
    "contains": ["contains"],
}

ENGINE_CUE = {"sqlite": "SQLite", "postgresql": "PostgreSQL", "mysql": "MySQL"}
FORMAT_CUE = {"csv": "CSV", "tsv": "tab-delimited", "json_lines": "JSON Lines"}
KINDS = ["plain_list", "distinct_list", "count_per_group"]

TEAMS = ["Translational Genomics", "Clinical Pathology", "Microbiome Group", "Oncology Research", "Core Informatics"]
FIRST = ["Imani", "Tomas", "Priya", "Lena", "Kofi", "Mira", "Ahmed", "Sofia"]
LAST = ["Okafor", "Lindqvist", "Raman", "Duarte", "Nakamura", "Hale", "Brandt", "Ito"]
TOPICS = ["cohort QC", "batch release", "audit", "pipeline validation"]


def gen_value(col, r):
    name, typ, kind, spec = col
    if kind == "pool":
        return r.pick(spec)
    if kind == "code":
        return spec[0] + str(spec[1] + r.u(spec[2] - spec[1] + 1))
    if kind == "int":
        return str(spec[0] + r.u(spec[1] - spec[0] + 1))
    if kind == "real":
        lo, hi, d = spec
        p = 10 ** d
        lo_i, hi_i = lo * p, hi * p
        x = lo_i + r.u(hi_i - lo_i + 1)
        s = f"{abs(x) // p}.{abs(x) % p:0{d}d}"
        return ("-" if x < 0 else "") + s
    y = spec[0] + r.u(spec[1] - spec[0] + 1)
    return f"{y}-{1 + r.u(12):02d}-{1 + r.u(28):02d}"


def ops_for(col):
    name, typ, kind, spec = col
    if typ == "text":
        if kind == "code":
            return ["equals", "not_equals"]
        return ["equals", "not_equals", "contains"]
    if typ == "integer":
        return ["equals", "not_equals", "greater_than", "at_least", "less_than", "at_most"]
    if typ == "real":
        return ["greater_than", "at_least", "less_than", "at_most"]
    return ["equals", "greater_than", "at_least", "less_than", "at_most"]


def dir_cue(typ, direction):
    if typ == "date":
        return "oldest first" if direction == "asc" else "newest first"
    if typ in ("integer", "real"):
        return "smallest first" if direction == "asc" else "largest first"
    return "A to Z" if direction == "asc" else "Z to A"


def build(seed, n):
    r = R(seed, n)
    tname, cols = TABLES[(n + 3 * seed) % len(TABLES)]
    names = [c[0] for c in cols]
    cmap = {c[0]: c for c in cols}

    language = r.pick(["python", "sql_script"])
    engine = r.pick(["sqlite", "postgresql", "mysql"])
    fmt = r.pick(["csv", "tsv", "json_lines"])
    kind = r.pick(KINDS)
    tid = r.pick(["BIO", "GX", "SEQ", "LAB", "DRQ", "OMX"]) + "-" + str(1000 + r.u(9000))

    # selected columns
    if kind == "plain_list":
        k = 1 + r.u(min(4, len(names)))
        sel = r.shuffle(names)[:k]
        sort_col = r.pick(names)
    else:
        cand = [c[0] for c in cols if c[1] in ("text", "date") and c[2] != "code"]
        k = 1 + r.u(2)
        sel = r.shuffle(cand)[:k]
        sort_col = r.pick(sel)
    direction = r.pick(["asc", "desc"])

    # conditions
    kc = r.pick([1, 2, 2, 2, 3, 3])
    join = "any" if r.u(100) < 35 else "all"
    if join == "any" and kc == 1:
        kc = 2
    ccols = r.shuffle(names)[:kc]
    quote = r.chance(50)
    conds = []
    cond_lines = []
    for cn in ccols:
        col = cmap[cn]
        op = r.pick(ops_for(col))
        val = gen_value(col, r)
        if op == "contains":
            words = [w for w in val.split() if len(w) >= 4 and any(ch.isalpha() for ch in w)]
            val = r.pick(words) if words else val
        cue = r.pick(OP_CUES[op])
        shown = val
        if quote and col[1] in ("text", "date"):
            shown = '"' + val + '"'
        conds.append({"column": cn, "operator": op, "value": val})
        cond_lines.append(f"{cn} {cue} {shown}")

    ps = r.pick([10, 20, 25, 50, 100, 200, 250, 500, 1000, 2000, 5000])
    sp = 1 + r.u(6)
    pc = 1 + r.u(5)
    ps_txt = f"{ps:,}" if ps >= 1000 and r.chance(50) else str(ps)

    # header
    team = r.pick(TEAMS)
    who = r.pick(FIRST) + " " + r.pick(LAST)
    hs = r.u(4)
    if hs == 0:
        header = f"{tid} - data request from the {team} team"
    elif hs == 1:
        header = f"Subject: query script needed (ref {tid})\nRequested by: {who}"
    elif hs == 2:
        header = f"Helpdesk ticket\nRequest ID: {tid}\nRequested by: {who} ({team})"
    else:
        header = f"{tname} extract request\nTicket: {tid}\nRequested by: {who}"

    noise = []
    if r.chance(60):
        noise.append(f"Background: feeds the quarterly {r.pick(TOPICS)} review")
    if r.chance(50):
        noise.append(r.pick(["Priority: routine", "Priority: high", "Needed by end of next week"]))
    if r.chance(40):
        noise.append(f"Cohort size: about {r.pick(['1,200', '980', '14,500', '3200'])} samples")

    es = r.u(3)
    E = ENGINE_CUE[engine]
    if es == 0:
        eng_line = f"Source: {E} database, table {tname}"
    elif es == 1:
        eng_line = f"The data sits in a {E} database (table {tname})"
    else:
        eng_line = f"Database engine: {E}\nTable: {tname}"

    if language == "python":
        lang_line = r.pick(["Deliverable: a Python script that runs the query",
                            "We need a python program that runs the query",
                            "Please write it as a Python script"])
    else:
        lang_line = r.pick(["Deliverable: a plain SQL script I can run as is",
                            "Please send it as a .sql file",
                            "We want a plain SQL script for this"])

    # schema
    def tcue(c):
        return r.pick(TYPE_CUES[c[1]])

    fs = r.u(3)
    if fs == 0:
        lines = [f"CREATE TABLE {tname} ("]
        for i, c in enumerate(cols):
            lines.append(f"  {c[0]} {tcue(c)}" + ("," if i < len(cols) - 1 else ""))
        lines.append(");")
        schema = "Schema excerpt:\n" + "\n".join(lines)
    elif fs == 1:
        lines = [f"Schema excerpt for {tname}:", "  column | type"]
        for c in cols:
            lines.append(f"  {c[0]} | {tcue(c)}")
        schema = "\n".join(lines)
    else:
        items = ", ".join(f"{c[0]} ({tcue(c)})" for c in cols)
        schema = f"Columns of {tname}: {items}"

    # request
    P = r.pick(["Please", "We need you to", "I would like you to"])
    cols_txt = ", ".join(sel)
    if kind == "plain_list":
        req = f"{P} {r.pick(['list the rows with', 'pull the rows with'])} the columns {cols_txt}"
    elif kind == "distinct_list":
        if len(sel) > 1 and r.chance(50):
            req = f"{P} return each distinct combination of {cols_txt}"
        else:
            req = f"{P} return the unique values of {cols_txt}"
    else:
        if r.chance(50):
            req = f"{P} report how many rows for each {cols_txt}"
        else:
            req = f"{P} report the count of rows per {cols_txt}"
    req = "Request: " + req if r.chance(40) else req

    # filters
    bullet = r.pick(["- ", "* "])
    if join == "all":
        if r.chance(70):
            intro = "Keep only the rows that meet all of the following:"
        else:
            intro = "Filter the rows on every condition below:"
    else:
        if kc == 2 and r.chance(50):
            intro = "Keep a row when either condition below holds:"
        else:
            intro = "Keep a row if it meets any one of the following:"
    filt = intro + "\n" + "\n".join(bullet + s for s in cond_lines)

    sc = dir_cue(cmap[sort_col][1], direction)
    sort_line = r.pick([f"Sort the output by {sort_col}, {sc}",
                        f"Order the rows by {sort_col} ({sc})",
                        f"Sorting: {sort_col}, {sc}"])

    pv = r.u(3)
    if pv == 0:
        page_line = f"Paging: page size {ps_txt}, first page {sp}, number of pages {pc}"
    elif pv == 1:
        page_line = f"Fetch it in pages of {ps_txt} rows each, starting at page {sp}, and fetch {pc} pages in total"
    else:
        page_line = f"Paging: pg size {ps_txt} / start pg {sp} / pg count {pc}"

    fc = FORMAT_CUE[fmt]
    out_line = r.pick([f"Write the result to a {fc} file",
                       f"Export format: {fc}",
                       f"Save the output as {fc}, one file per run"])

    groups = [header]
    if noise:
        groups.append("\n".join(noise))
    groups.append(eng_line + "\n" + lang_line)
    if r.chance(50):
        groups.append(schema)
        groups.append(req)
    else:
        groups.append(req)
        groups.append(schema)
    groups.append(filt)
    groups.append(sort_line + "\n" + page_line + "\n" + out_line)
    if r.chance(60):
        groups.append("Thanks,\n" + who.split()[0])
    text = "\n\n".join(groups)

    facts = {
        "ticket_id": tid,
        "table_name": tname,
        "language": language,
        "engine": engine,
        "schema_columns": [{"name": c[0], "data_type": c[1]} for c in cols],
        "request_kind": kind,
        "select_columns": [{"name": s} for s in sel],
        "conditions": conds,
        "join_mode": join,
        "sort_column": sort_col,
        "sort_direction": direction,
        "page_size": ps,
        "start_page": sp,
        "page_count": pc,
        "output_format": fmt,
    }
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    seen = set()
    for n in range(a.per_task):
        text, facts = build(a.seed, n)
        key = " ".join(text.lower().split())
        if key in seen:
            text = text + "\nRef batch " + str(n)
        seen.add(key)
        row = {"id": f"d-s{a.seed}-t330-{n:02d}", "sample_no": 330, "input": text, "facts": facts}
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
