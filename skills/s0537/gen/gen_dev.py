import argparse
import hashlib
import json
import sys

STUDIES = ["Harbor Lipid Cohort", "Northfield Asthma Study", "Cedar Ridge Case-Control Panel",
           "Alder Creek Diabetes Study", "Willow Bay Cardio Study", "Granite Hills Migraine Study",
           "Lakeshore Bone Density Study"]
PLATFORMS = ["GSA v3 array", "Axiom biobank array", "TaqMan assay", "Illumina HumanCore", "targeted amplicon panel",
             "Sanger-confirmed array call"]
ALLELES = [("G", "A"), ("C", "T"), ("A", "C"), ("T", "G"), ("A", "G"), ("C", "G"), ("T", "C")]
PEOPLE = ["Dr. Lena Marsh", "Dr. Tomas Verhoeven", "Dr. Amara Quill", "Dr. Joaquin Brandt", "Dr. Priya Nandel"]
SITES = ["Eastvale Clinic", "Pinecrest Hospital", "Marlow Medical Center", "Stonebridge Institute"]
GROUPS = [("Cases", "Controls"), ("Affected (cases)", "Unaffected (controls)"),
          ("Case group", "Control group"), ("CASE", "CONTROL")]
FACTORS = [0.55, 0.7, 0.85, 1.0, 1.0, 1.15, 1.3, 1.5, 1.8, 2.1]
ASKS = [
    "Please fit an allelic association model and report the allele frequencies, the odds ratio with its 95% confidence interval, and the chi-square test.",
    "We need the minor allele frequency in each group, the odds ratio with 95% CI, and the association chi-square, plus a call on significance at 0.05.",
    "Run the case-control association test for this variant and give frequencies, odds ratio, confidence interval and chi-square.",
    "Requested output: allele frequency by group, odds ratio (95% CI), chi-square statistic, significant yes or no at the 0.05 level.",
]


def mk_rng(seed, i):
    def r(k):
        return int(hashlib.sha256(f"{seed}-{i}-{k}".encode()).hexdigest()[:12], 16)
    return r


def geno_counts(n, q, j):
    aa = round(n * q * q * (1 + j))
    het = round(2 * n * q * (1 - q) * (1 - j))
    aa = max(3, aa)
    het = max(3, het)
    ref = n - aa - het
    while ref < 3:
        if het > aa and het > 3:
            het -= 1
        elif aa > 3:
            aa -= 1
        else:
            n += 1
        ref = n - aa - het
    return ref, het, aa


def labels(s, R, A):
    if s == 0:
        return (f"{R}/{R} hom ref", f"{R}/{A} het", f"{A}/{A} hom alt"), ""
    if s == 1:
        return ("0/0 (ref hom)", "0/1 (het)", "1/1 (alt hom)"), f"Genotype coding: 0 = reference allele {R}, 1 = alternate allele {A}."
    if s == 2:
        return ("homozygous reference", "heterozygous", "homozygous alternate"), f"Reference allele is {R}, alternate allele is {A}."
    return ("RR", "RA", "AA"), f"Here R denotes the reference allele {R} and A the alternate allele {A}."


def gen(seed, i):
    r = mk_rng(seed, i)
    layout = (i + seed) % 3
    vid = "rs" + str(10000 + r(1) % 90000000)
    big = r(2) % 5 < 2
    if big:
        ncase = 1100 + r(3) % 2400
    else:
        ncase = 60 + r(3) % 700
    ncon = max(50, int(ncase * (0.7 + (r(4) % 80) / 100)))
    qc = 0.05 + (r(5) % 3500) / 10000
    f = FACTORS[r(7) % len(FACTORS)]
    odds = qc / (1 - qc) * f
    qa = min(0.5, odds / (1 + odds))
    jc = (r(8) % 11 - 5) / 100
    jk = (r(9) % 11 - 5) / 100
    cr_h, cr_e, cr_a = geno_counts(ncase, qa, jc)
    ct_h, ct_e, ct_a = geno_counts(ncon, qc, jk)
    ncase = cr_h + cr_e + cr_a
    ncon = ct_h + ct_e + ct_a
    comma = r(6) % 2 == 0

    def F(x):
        return f"{x:,}" if (comma and x >= 1000) else str(x)

    R, A = ALLELES[r(10) % len(ALLELES)]
    study = STUDIES[r(11) % len(STUDIES)]
    plat = PLATFORMS[r(12) % len(PLATFORMS)]
    chrom = 1 + r(13) % 22
    pos = 1000000 + r(14) % 200000000
    lset = r(15) % 4
    (hr, het, ha), note = labels(lset, R, A)
    gc, gk = GROUPS[r(16) % len(GROUPS)]
    case_row = (ncase, cr_h, cr_e, cr_a)
    con_row = (ncon, ct_h, ct_e, ct_a)
    crc = f"{97 + (r(17) % 30) / 10:.1f}%"
    crk = f"{97 + (r(18) % 30) / 10:.1f}%"
    hwe = f"0.{10 + r(19) % 89}"
    ask = ASKS[r(20) % len(ASKS)]
    rev = r(21) % 2 == 1
    swap = r(22) % 3 == 0
    vid_first = r(23) % 2 == 0

    groups = [(gc, case_row, crc), (gk, con_row, crk)]
    if swap:
        groups.reverse()

    if layout == 0:
        cols = [hr, het, ha]
        idx = [1, 2, 3]
        if rev:
            cols.reverse()
            idx.reverse()
        shown = r(24) % 2 == 0
        lines = []
        if vid_first:
            lines.append(f"{vid} genotype counts by phenotype group")
            lines.append(f"Study {study} | platform {plat} | chr{chrom}:{pos} | ref allele {R}, alt allele {A}")
        else:
            lines.append(f"GENOTYPE CALL SUMMARY - {study}")
            lines.append(f"Variant {vid} | platform {plat} | chr{chrom}:{pos} | ref allele {R}, alt allele {A}")
        if note:
            lines.append(note)
        head = ["Group"] + (["N genotyped"] if shown else []) + cols + ["Call rate"]
        lines.append(" | ".join(head))
        for g, row, cr in groups:
            cells = [g] + ([F(row[0])] if shown else []) + [F(row[k]) for k in idx] + [cr]
            lines.append(" | ".join(cells))
        lines.append(f"Notes: call rate threshold 95%; HWE check in controls p = {hwe}.")
        lines.append(ask)
        text = "\n".join(lines)
    elif layout == 1:
        def sent(g, row, form):
            n, x, y, z = row
            body = f"{F(x)} {hr}, {F(y)} {het} and {F(z)} {ha}"
            if rev:
                body = f"{F(z)} {ha}, {F(y)} {het} and {F(x)} {hr}"
            if form == 0:
                return f"In the {g.lower()} ({F(n)} genotyped) the calls were {body}."
            return f"For {g.lower()}, the export lists {body}, which is {F(n)} subjects in total."
        form = r(25) % 2
        s1 = sent(groups[0][0], groups[0][1], form)
        s2 = sent(groups[1][0], groups[1][1], 1 - form)
        if vid_first:
            intro = f"{vid} was genotyped on a {plat} in the {study}, located at chr{chrom}:{pos}, with reference allele {R} and alternate allele {A}."
        else:
            intro = f"Lab note from the {study}: the variant of interest, {vid}, at chr{chrom}:{pos} on a {plat}, has reference allele {R} and alternate allele {A}."
        parts = [intro, s1, s2]
        if note:
            parts.append(note)
        parts.append(f"Call rates were {crc} and {crk}, and the control HWE p-value was {hwe}.")
        parts.append(ask)
        text = " ".join(parts)
    else:
        who = PEOPLE[r(26) % len(PEOPLE)]
        site = SITES[r(27) % len(SITES)]
        d1 = [f"[Email] From {who}"]
        if vid_first:
            d1.append(f"{vid} came out of the screen at chr{chrom}:{pos}. {ask}")
        else:
            d1.append(f"Following the screen at chr{chrom}:{pos} I would like a look at {vid}. {ask}")
        d2 = [f"[Sample sheet] {study}, recruited through {site}, {2 + r(28) % 5} sites in total.",
              f"Mean age {40 + r(29) % 30}, {35 + r(30) % 30}% female; platform {plat}; plate {1 + r(31) % 40}."]
        d3 = [f"[Genotype call export] ref allele {R} | alt allele {A}"]
        if note:
            d3.append(note)
        for g, row, cr in groups:
            n, x, y, z = row
            trip = [(hr, x), (het, y), (ha, z)]
            if rev:
                trip.reverse()
            d3.append(" | ".join([g] + [f"{lab}: {F(v)}" for lab, v in trip] + [f"call rate {cr}"]))
        d3.append(f"HWE p (controls) {hwe}")
        text = "\n".join(d1) + "\n---\n" + "\n".join(d2) + "\n---\n" + "\n".join(d3)

    facts = {
        "variant_id": vid,
        "case_hom_ref": cr_h,
        "case_het": cr_e,
        "case_hom_alt": cr_a,
        "control_hom_ref": ct_h,
        "control_het": ct_e,
        "control_hom_alt": ct_a,
    }
    return {"id": f"d-s{seed}-t537-{i:02d}", "sample_no": 537, "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    seen = set()
    for i in range(a.per_task):
        row = gen(a.seed, i)
        key = " ".join(row["input"].lower().split())
        if key in seen:
            row["input"] += f"\nReport ref {a.seed}-{i}."
        seen.add(key)
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
