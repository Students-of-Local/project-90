import argparse
import hashlib
import json

T = [
    ("gene_expression", ["Harbor Genomics DB", "Coastal Expression Atlas"],
     [("gene_symbol", "TEXT"), ("tissue", "TEXT"), ("fold_change", "REAL"), ("sample_id", "INTEGER"), ("p_value", "REAL")]),
    ("variant_calls", ["Variant Registry", "Northfield Variant Store"],
     [("variant_id", "INTEGER"), ("read_depth", "INTEGER"), ("chrom", "TEXT"), ("quality_score", "REAL"), ("ref_allele", "TEXT")]),
    ("protein_assays", ["Proteome Bench DB", "Lakeside Assay Archive"],
     [("protein_name", "TEXT"), ("assay_id", "INTEGER"), ("concentration", "REAL"), ("buffer", "TEXT"), ("ph_value", "REAL")]),
    ("sequencing_runs", ["Sequencing Core Records", "Ridgeway Run Tracker"],
     [("run_id", "INTEGER"), ("instrument", "TEXT"), ("read_length", "INTEGER"), ("gc_content", "REAL"), ("lab_site", "TEXT")]),
    ("sample_inventory", ["Freezer Inventory DB", "Biobank Stockroom"],
     [("sample_code", "TEXT"), ("species", "TEXT"), ("freezer_id", "INTEGER"), ("volume_ul", "REAL"), ("storage_temp", "INTEGER")]),
    ("blast_hits", ["Homology Search DB", "Orchard Alignment Store"],
     [("query_id", "TEXT"), ("subject_species", "TEXT"), ("e_value", "REAL"), ("alignment_length", "INTEGER"), ("bit_score", "REAL")]),
    ("clinical_cohort", ["Cohort Outcomes DB", "Meadowbrook Study Data"],
     [("patient_code", "TEXT"), ("diagnosis", "TEXT"), ("age_years", "INTEGER"), ("biomarker_level", "REAL"), ("visit_count", "INTEGER")]),
    ("metabolite_levels", ["Metabolomics Hub", "Summit Mass Spec DB"],
     [("metabolite", "TEXT"), ("pathway", "TEXT"), ("intensity", "REAL"), ("replicate", "INTEGER"), ("retention_time", "REAL")]),
]
TV = {
    "tissue": ["liver", "kidney", "brain", "lung"],
    "chrom": ["chr7", "chr12", "chrX", "chr2"],
    "buffer": ["PBS", "Tris", "HEPES"],
    "instrument": ["NovaSeq", "MiSeq", "HiSeq"],
    "species": ["mouse", "zebrafish", "yeast"],
    "subject_species": ["human", "mouse", "maize"],
    "diagnosis": ["asthma", "diabetes", "anemia"],
    "pathway": ["glycolysis", "Krebs", "urea"],
    "lab_site": ["north", "east", "annex"],
    "ref_allele": ["A", "G", "T"],
}
INTS = ["5", "10", "12", "20", "25", "30", "40", "50", "75", "100", "150"]
REALS = ["0.05", "0.01", "0.5", "1.5", "2.0", "2.5", "0.75", "10.5", "0.001"]
AGGS = ["none", "count", "average", "none", "maximum", "minimum"]
CMPS = ["equal", "greater", "at_least", "less", "at_most"]
SORTS = ["ascending", "descending", "unsorted"]
CC = {
    "equal": ["is exactly", "equals"],
    "greater": ["is above", "is greater than"],
    "at_least": ["is at least", "or more"],
    "less": ["is below", "is less than"],
    "at_most": ["is at most", "or less"],
}
AGC = {
    "average": ["average of", "mean of"],
    "maximum": ["largest single value of", "maximum of"],
    "minimum": ["smallest single value of", "minimum of"],
}
DC = {"ascending": ["smallest first", "ascending"], "descending": ["largest first", "descending"]}
TYPE = {"TEXT": "text", "INTEGER": "integer", "REAL": "real"}
PEOPLE = ["Imani Okafor", "Lars Whitfield", "Mei Tanaka", "Rafael Duarte", "Priya Nandakumar", "Selin Aydin", "Tomas Breuer", "Noor Haddad"]
NOTES = ["curated", "from pipeline v2", "nullable", "imported weekly", "indexed", "legacy field", "validated by QC", "filled by robot"]


def H(key, tag, m):
    return int(hashlib.sha256((key + "-" + tag).encode()).hexdigest(), 16) % m


def pick(key, tag, lst):
    return lst[H(key, tag, len(lst))]


def gen(seed, n):
    key = "%d-%d" % (seed, n)
    k = seed * 10 + n
    table, dbs, cols0 = T[k % 8]
    db = pick(key, "db", dbs)
    cols = sorted(cols0, key=lambda c: H(key, "o" + c[0], 1000))
    lang = ["sql", "python"][(k + k // 2) % 2]
    agg = AGGS[(k + k // 6) % 6]
    cmp_ = CMPS[(k + k // 5) % 5]
    sortd = "unsorted" if agg != "none" else SORTS[(k + k // 3) % 3]
    numer = [c for c in cols if c[1] != "TEXT"]
    textf = [c for c in cols if c[0] in TV]
    if cmp_ == "equal" and textf and H(key, "ft", 2) == 0:
        fc = pick(key, "fc", textf)
        fv = pick(key, "fv", TV[fc[0]])
    else:
        fc = pick(key, "fc", numer)
        fv = pick(key, "fv", INTS if fc[1] == "INTEGER" else REALS)
    roles = {c[0]: "unused" for c in cols}
    roles[fc[0]] = "filter"
    rest = [c for c in cols if c is not fc]
    sc = None
    if sortd != "unsorted":
        sc = pick(key, "sc", rest)
        roles[sc[0]] = "sort"
    pool = [c for c in rest if c is not sc]
    if agg == "none":
        r = 1 + H(key, "nr", 2)
        rets = sorted(pool, key=lambda c: H(key, "r" + c[0], 1000))[:r]
    elif agg == "count":
        rets = [pick(key, "rc", pool)]
    else:
        rets = [pick(key, "rc", [c for c in pool if c[1] != "TEXT"])]
    for c in rets:
        roles[c[0]] = "return"
    unused = [c[0] for c in cols if roles[c[0]] == "unused"]

    cue = pick(key, "cc", CC[cmp_])
    if cue in ("or more", "or less"):
        cond = "%s %s %s" % (fc[0], fv, cue)
    else:
        cond = "%s %s %s" % (fc[0], cue, fv)
    rv = pick(key, "rv", ["report", "show me", "return"])
    names = ", ".join(c[0] for c in rets)
    sents = []
    if lang == "sql":
        sents.append(pick(key, "ls", ["Please write a plain SQL script.", "Deliver it as a .sql file.", "I would like a plain SQL script for this."]))
    else:
        sents.append(pick(key, "ls", ["Please write a Python script.", "Please write it as python with sqlite3.", "A Python script is what our pipeline expects."]))
    if agg == "none":
        sents.append("%s, and %s %s." % (pick(key, "ag", ["Please list the rows", "Please list each row"]), rv, names))
    elif agg == "count":
        if H(key, "ag", 2) == 0:
            sents.append("Please count the rows that match, and %s %s as the counted column." % (rv, names))
        else:
            sents.append("Tell me how many rows match, and %s %s as the counted column." % (rv, names))
    else:
        sents.append("Please %s the %s %s." % (rv, pick(key, "ag", AGC[agg]), names))
    sents.append("%s %s." % (pick(key, "fl", ["Keep only rows where", "Please restrict to rows where"]), cond))
    if sc is not None:
        sents.append("Please %s %s %s." % (pick(key, "so", ["sort by", "order by"]), sc[0], pick(key, "dc", DC[sortd])))
    else:
        sents.append(pick(key, "so", ["The rows can come in any order.", "Note: no sorting needed."]))
    if unused:
        if H(key, "un", 2) == 0:
            sents.append("Please ignore %s." % ", ".join(unused))
        else:
            sents.append("%s %s not needed." % (", ".join(unused), "is" if len(unused) == 1 else "are"))
    order = sorted(range(len(sents)), key=lambda i: H(key, "ord%d" % i, 1000))
    sents = [sents[i] for i in order]

    person = pick(key, "pe", PEOPLE)
    tid = "LIMS-%d" % (1000 + H(key, "tid", 9000))
    date = "2024-%02d-%02d" % (1 + H(key, "mo", 12), 1 + H(key, "dy", 28))
    pri = pick(key, "pri", ["low", "normal", "urgent"])
    nrows = 2000 + H(key, "nr2", 90000)
    nrs = "{:,}".format(nrows) if H(key, "cm", 2) else str(nrows)
    days = 2 + H(key, "dd", 12)
    notes = {c[0]: pick(key, "n" + c[0], NOTES) for c in cols}
    lay = (k + k // 8) % 3
    if lay == 0:
        lines = ["%s - lab ticket %s" % (db, tid),
                 "Requested by %s on %s, priority %s." % (person, date, pri), "",
                 "Schema for table %s, about %s rows loaded:" % (table, nrs),
                 "| column | type | notes |", "|---|---|---|"]
        for c in cols:
            lines.append("| %s | %s | %s |" % (c[0], c[1], notes[c[0]]))
        lines += ["", "Request from the researcher:"] + ["- " + s for s in sents]
        lines.append("Needed within %d days." % days)
        text = "\n".join(lines)
    elif lay == 1:
        desc = ", ".join("%s (%s)" % (c[0], c[1]) for c in cols)
        v = H(key, "st", 3)
        if v == 0:
            start = "%s is the table I need queried in the %s database." % (table, db)
        elif v == 1:
            start = "Hi, %s here. In the %s database there is a table called %s." % (person, db, table)
        else:
            start = "%s: please help with table %s." % (db, table)
        text = "%s Its columns are %s. We loaded %s rows last quarter. %s Ticket %s, no rush before %s." % (
            start, desc, nrs, " ".join(sents), tid, date)
    else:
        dl = pick(key, "dl", ["Database", "Data source"])
        ddl = []
        for i, c in enumerate(cols):
            ddl.append("  %s %s%s  -- %s" % (c[0], c[1], "," if i < len(cols) - 1 else "", notes[c[0]]))
        text = ("=== TICKET %s ===\n%s: %s\nPriority: %s\nOpened: %s, approx %s rows\n"
                "=== SCHEMA ===\nCREATE TABLE %s (\n%s\n);\n"
                "=== MESSAGE FROM %s ===\n%s\n=== LAB NOTE ===\nTurnaround target %d days.") % (
            tid, dl, db, pri, date, nrs, table, "\n".join(ddl), person, " ".join(sents), days)
    facts = {
        "database": db,
        "table": table,
        "script_language": lang,
        "aggregate": agg,
        "comparison": cmp_,
        "filter_value": fv,
        "sort_direction": sortd,
        "columns": [{"name": c[0], "data_type": TYPE[c[1]], "role": roles[c[0]]} for c in cols],
    }
    return {"id": "d-s%d-t330-%02d" % (seed, n), "sample_no": 330, "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    for n in range(a.per_task):
        print(json.dumps(gen(a.seed, n)))


main()
