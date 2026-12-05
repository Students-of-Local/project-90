import argparse
import hashlib
import json

ASSAYS = ["microarray", "proteomics", "sequencing"]
ASSAY_CUES = {
    "microarray": ["microarray", "probe set"],
    "proteomics": ["proteomics", "mass spectrometry"],
    "sequencing": ["RNA-seq", "sequencing"],
}
CALL_CUES = {
    "present": ["present", "detected above background"],
    "absent": ["absent", "below background"],
}
CUTS = [0.58, 0.75, 0.85, 1.25, 0.65, 1.15, 0.45, 0.95, 0.35, 1.5, 0.5, 1.2]
PS = [500, 100, 1000, 10, 250, 200, 50]
TISSUES = ["Kidney", "Liver", "Plasma", "Lung", "Cortex", "Colon", "Spleen", "Muscle", "Retina", "Serum", "Thyroid", "Marrow"]
KINDS = ["Panel", "Cohort", "Screen", "Study", "Series", "Trial"]
PREFIX = ["CDK", "MAP", "SLC", "TNF", "IL", "FOX", "KRT", "ZNF", "HSP", "ABC", "RAB", "SOX", "GAD", "CYP", "COL", "PDE", "NR", "BCL"]
ANNOT = ["kinase", "transporter", "transcription factor", "receptor", "structural", "metabolic enzyme", "chaperone", "cytokine", "ion channel", "phosphatase"]
ALNUM = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"


class R:
    def __init__(self, seed, n):
        self.s = seed
        self.n = n
        self.k = 0

    def int(self, m):
        self.k += 1
        d = hashlib.sha256(f"{self.s}-{self.n}-{self.k}".encode()).digest()
        return int.from_bytes(d[:8], "big") % m

    def pick(self, l):
        return l[self.int(len(l))]

    def shuffle(self, l):
        l = list(l)
        for i in range(len(l) - 1, 0, -1):
            j = self.int(i + 1)
            l[i], l[j] = l[j], l[i]
        return l


def f2(x):
    return f"{x // 100}.{x % 100:02d}"


def pstr(n):
    return str(float(f"{n / 10000:.4f}"))


def mk_ds(r):
    t = r.pick(TISSUES)
    k = r.pick(KINDS)
    num = 1 + r.int(40)
    form = r.int(4)
    if form == 0:
        return f"{t} {k} {num}"
    if form == 1:
        return f"{t} {k} Batch {num}"
    if form == 2:
        return f"{t} {k} {LETTERS[r.int(6)]}{num}"
    return f"{t} Run {num}"


def mk_ids(r, assay, nfeat):
    ids = []
    seen = set()
    style = r.int(10)
    while len(ids) < nfeat:
        if assay == "microarray":
            if style < 6:
                x = f"{200000 + r.int(799999)}_at"
            else:
                x = f"{r.pick(PREFIX)}{1 + r.int(60)}"
        elif assay == "proteomics":
            x = r.pick("OPQ") + str(r.int(10)) + r.pick(ALNUM) + r.pick(ALNUM) + r.pick(ALNUM) + str(r.int(10))
        else:
            if style < 7:
                x = f"{r.pick(PREFIX)}{1 + r.int(60)}"
            else:
                x = f"ENSG{r.int(99999):011d}"
        if x not in seen:
            seen.add(x)
            ids.append(x)
    return ids


def scen_values(r, sc, m, pn):
    def sign():
        return 1 if r.int(2) == 0 else -1

    def small_p():
        return 1 + r.int(max(1, pn - 1))

    def big_p():
        return pn + 1 + r.int(min(5000, 9998 - pn))

    clear = m + 10 + r.int(150)
    if sc == "up":
        return clear, small_p(), "present"
    if sc == "down":
        return -clear, small_p(), "present"
    if sc == "ns_p":
        return sign() * clear, big_p(), "present"
    if sc == "ns_fc":
        return sign() * r.int(m), small_p(), "present"
    if sc == "excl_up":
        return clear, (small_p() if r.int(2) else big_p()), "absent"
    if sc == "excl_down":
        return -clear, (small_p() if r.int(2) else big_p()), "absent"
    if sc == "edge_fc_up":
        return m, small_p(), "present"
    if sc == "edge_fc_down":
        return -m, small_p(), "present"
    if sc == "edge_p_up":
        return m + 10 + r.int(100), pn, "present"
    if sc == "edge_p_down":
        return -(m + 10 + r.int(100)), pn, "present"
    if sc == "near_below":
        return sign() * (m - 1), small_p(), "present"
    return sign() * (m + 1), small_p(), "present"


FORCED = ["up", "down", "excl_up", "ns_p", "ns_fc"]
OTHERS = ["excl_down", "edge_fc_up", "edge_fc_down", "edge_p_up", "edge_p_down", "near_below", "near_above"]


def mk_features(r, assay, m, pn, nfeat):
    scs = FORCED + r.shuffle(OTHERS)
    scs = r.shuffle(scs[:nfeat])
    ids = mk_ids(r, assay, nfeat)
    lo, hi = {"microarray": (400, 1300), "proteomics": (1500, 3000), "sequencing": (200, 1500)}[assay]
    feats = []
    for i, sc in enumerate(scs):
        d, pp, call = scen_values(r, sc, m, pn)
        c = lo + r.int(hi - lo)
        for _ in range(40):
            if c % 10 != 0 and (c + d) % 10 != 0 and c + d > 0:
                break
            c += 1
        t = c + d
        feats.append({
            "feature_id": ids[i],
            "log2_control": float(f2(c)),
            "log2_treated": float(f2(t)),
            "adj_p": float(pstr(pp)),
            "call": call,
            "_c": f2(c),
            "_t": f2(t),
            "_p": pstr(pp),
        })
    return feats


def table_text(cols, nrows, sep):
    labels = [c[0] for c in cols]
    out = []
    if sep == "pipe":
        out.append("| " + " | ".join(labels) + " |")
        out.append("|" + "|".join(["---"] * len(labels)) + "|")
        for i in range(nrows):
            out.append("| " + " | ".join(c[1](i) for c in cols) + " |")
    else:
        out.append("\t".join(labels))
        for i in range(nrows):
            out.append("\t".join(c[1](i) for c in cols))
    return "\n".join(out)


def build(seed, n):
    r = R(seed, n)
    assay = ASSAYS[(n + seed) % 3]
    layout = (n + n // 3 + seed) % 3
    ds = mk_ds(r)
    mx = r.pick(CUTS)
    m = int(round(mx * 100))
    pn = r.pick(PS)
    px = float(pstr(pn))
    ms = str(mx)
    ps = str(px)
    nfeat = 5 + r.int(8)
    feats = mk_features(r, assay, m, pn, nfeat)
    cue = r.pick(ASSAY_CUES[assay])
    style = r.int(3)
    cw = []
    for f in feats:
        s = style if style < 2 else r.int(2)
        cw.append(CALL_CUES[f["call"]][s])
    raws = [100 + r.int(90000) for _ in feats]
    commas = r.int(2) == 0

    def rawfmt(v):
        return f"{v:,}" if commas else str(v)

    annots = [r.pick(ANNOT) for _ in feats]
    N = len(feats)

    fid_labels = {
        "microarray": ["Probe ID", "Feature", "Gene"],
        "proteomics": ["Accession", "Protein", "Feature"],
        "sequencing": ["Gene", "Feature", "Gene ID"],
    }[assay]
    L_fid = r.pick(fid_labels)
    L_ctl = r.pick(["Control log2", "Ctrl (log2)", "log2 control", "CTL log2 mean"])
    L_trt = r.pick(["Treated log2", "Trt (log2)", "log2 treated", "TRT log2 mean"])
    L_p = r.pick(["adj. p", "Adjusted p", "FDR-adj p", "padj"])
    L_call = r.pick(["Call", "Detection call", "Detection"])
    L_raw = r.pick(["Raw intensity", "Raw signal", "Raw counts"])
    L_ann = r.pick(["Annotation", "Description", "Class"])

    col_fid = (L_fid, lambda i: feats[i]["feature_id"])
    col_ctl = (L_ctl, lambda i: feats[i]["_c"])
    col_trt = (L_trt, lambda i: feats[i]["_t"])
    col_p = (L_p, lambda i: feats[i]["_p"])
    col_call = (L_call, lambda i: cw[i])
    col_raw = (L_raw, lambda i: rawfmt(raws[i]))
    col_ann = (L_ann, lambda i: annots[i])
    col_idx = ("#", lambda i: str(i + 1))

    cut_variants = [
        ("Cutoff - minimum absolute log2 fold change: ", "Cutoff - maximum adjusted p: "),
        ("Methods note, |log2 FC| threshold: ", "Methods note, adj. p ceiling: "),
        ("Minimum |log2FC| that counts: ", "Max adjusted p-value for significance: "),
        ("Fold-change cutoff (absolute log2): ", "Adjusted p limit: "),
    ]

    if layout == 0:
        hv = r.int(4)
        hdr = [
            f"{ds} - differential expression results",
            f"Differential expression export for {ds}",
            f"RESULTS FILE | dataset {ds} | log2 scale",
            f"{ds} :: DE table",
        ][hv]
        lines = [hdr, f"{r.pick(['Assay', 'Platform', 'Data type'])}: {cue}",
                 "Contrast: treated vs control, values are normalized log2 group means"]
        a, b = r.pick(cut_variants)
        if r.int(2):
            lines += [a + ms, b + ps]
        else:
            lines += [b + ps, a + ms]
        lines.append("")
        extras = []
        if r.int(3):
            extras.append(col_raw)
        if r.int(2):
            extras.append(col_ann)
        if r.int(3) == 0:
            extras.append(col_idx)
        if not extras:
            extras.append(col_ann)
        core = [col_ctl, col_trt, col_p, col_call] + extras
        core = r.shuffle(core)
        cols = [col_fid] + core
        if r.int(5) == 0:
            cols = r.shuffle(cols)
        lines.append(table_text(cols, N, "pipe" if r.int(2) else "tab"))
        lines.append("")
        lines.append("Normalization: quantile, log2 scale. P-values are BH-adjusted.")
        text = "\n".join(lines)
    elif layout == 1:
        intro = [
            f"{ds} is a {cue} dataset comparing treated samples against controls on the log2 scale.",
            f"Notes from the bench review of {ds} follow. The assay was {cue} and values are normalized log2 means.",
            f"The analyst's notes for this {cue} comparison cover {ds} and the contrast of treated against control.",
        ][r.int(3)]
        meth = [
            f"The methods note sets the smallest absolute log2 fold change that counts at {ms} and the largest adjusted p-value that counts as significant at {ps} for every row.",
            f"Cutoffs used here: a cap of {ps} on adjusted p and a minimum |log2 FC| of {ms} before a row is treated as changed.",
            f"Significance needs an adjusted p no larger than {ps} and a fold-change ceiling is not used, only a minimum absolute log2 fold change of {ms} in this run.",
        ][r.int(3)]
        tpls = [
            "{f} averaged {c} in control and {t} in treated on the log2 scale, with an adjusted p of {p} and a detection call of {w} for the row.",
            "For {f}, the control log2 mean is {c} and the treated log2 mean is {t}, the adj p is {p} and it was called {w} by the detection step.",
            "Row {f} lists log2 control {c} and log2 treated {t}, its FDR-adjusted p is {p} and the detection call reads {w} in the export.",
            "{f} came out at {c} for control and {t} for treated after normalization, adjusted p {p}, call {w} on that feature.",
        ]
        sents = []
        for i, f in enumerate(feats):
            tp = tpls[(i + r.int(4)) % 4]
            sents.append(tp.format(f=f["feature_id"], c=f["_c"], t=f["_t"], p=f["_p"], w=cw[i]))
        paras = [intro + " " + meth]
        k = 0
        while k < len(sents):
            step = 2 + r.int(2)
            paras.append(" ".join(sents[k:k + step]))
            k += step
        paras.append("Entries above follow the order of the results file.")
        text = "\n\n".join(paras)
    else:
        docs = []
        first = r.int(2) == 0
        samp = 3 + r.int(6)
        d1 = []
        if first:
            d1.append(f"{ds} - analysis packet")
        d1.append("=== Document 1: Run sheet ===")
        d1.append(f"Dataset: {ds}")
        d1.append(f"{r.pick(['Platform', 'Assay'])}: {cue}")
        d1.append(f"Samples: {samp} control, {samp} treated")
        d1.append("Operator note: group means were normalized and put on the log2 scale.")
        docs.append("\n".join(d1))
        a, b = r.pick([
            ("- Fold-change threshold (absolute log2): ", "- Significance ceiling (adjusted p): "),
            ("- Minimum |log2 FC|: ", "- Maximum adj. p: "),
            ("- Smallest absolute log2 fold change: ", "- Largest adjusted p-value: "),
        ])
        docs.append("=== Document 2: Analysis plan ===\n" + a + ms + "\n" + b + ps + "\nContrast: treated vs control")
        if r.int(2) == 0:
            extras = [col_raw] if r.int(2) else [col_ann]
            cols = [col_fid] + r.shuffle([col_ctl, col_trt, col_p, col_call] + extras)
            docs.append("=== Document 3: Results export ===\n" + table_text(cols, N, "tab"))
        else:
            cols1 = [col_fid] + r.shuffle([col_ctl, col_trt, col_raw])
            docs.append("=== Document 3: Group means ===\n" + table_text(cols1, N, "tab"))
            order = r.shuffle(list(range(N)))
            cols2 = [(L_fid, lambda j, o=order: feats[o[j]]["feature_id"]),
                     (L_p, lambda j, o=order: feats[o[j]]["_p"]),
                     (L_call, lambda j, o=order: cw[o[j]])]
            if r.int(2):
                cols2 = [cols2[0], cols2[2], cols2[1]]
            docs.append("=== Document 4: Test statistics ===\n" + table_text(cols2, N, "tab"))
        text = "\n\n".join(docs)

    facts = {
        "dataset_id": ds,
        "assay": assay,
        "min_abs_log2fc": mx,
        "max_adj_p": px,
        "features": [
            {k: f[k] for k in ("feature_id", "log2_control", "log2_treated", "adj_p", "call")}
            for f in feats
        ],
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
        bump = 0
        while key in seen:
            bump += 1
            text, facts = build(a.seed, n + 1000 * bump)
            key = " ".join(text.lower().split())
        seen.add(key)
        row = {"id": f"d-s{a.seed}-t533-{n:02d}", "sample_no": 533, "input": text, "facts": facts}
        print(json.dumps(row))


if __name__ == "__main__":
    main()
