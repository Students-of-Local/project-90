import argparse
import hashlib
import json
import sys

POLICY_PREFIXES = ["POL"]

RATINGS = ["acceptable", "marginal", "poor"]
RATING_CUES = {
    "acceptable": ["acceptable risk"],
    "marginal": ["marginal risk"],
    "poor": ["poor risk"],
}
HAZARDS = ["fire", "flood", "theft"]

TEMPLATES = [
    "Underwriting note for policy {pol}. Coverage limit {limit}, base premium {prem}. Underwriter rates this as {cue}. Main hazard: {haz}.",
    "Policy {pol}: limit ${limit}, annual premium ${prem}. Review shows {cue}; primary concern is {haz}.",
    "File {pol} - {cue} on review. Current limit is {limit} with a premium of {prem}. Hazard noted: {haz}.",
    "Note for {pol}\nCoverage limit: {limit}\nBase premium: {prem}\nRating: {cue}\nHazard: {haz}",
    "Re-underwrite {pol}. The property shows {cue}. Limit currently {limit}, premium {prem}, main hazard {haz}.",
]


def h(seed, n):
    return int(hashlib.sha256(f"{seed}-{n}".encode()).hexdigest(), 16)


def make_row(seed, sample_no, k):
    x = h(seed, f"{sample_no}-{k}")
    pol_num = 10000 + (x % 90000)
    pol = f"POL-{pol_num}"
    limit = 100000 + ((x >> 8) % 40) * 10000
    prem = 500 + ((x >> 16) % 300) * 10
    rating = RATINGS[(x >> 24) % 3]
    hazard = HAZARDS[(x >> 28) % 3]
    cue = RATING_CUES[rating][0]
    tmpl = TEMPLATES[(x >> 32) % len(TEMPLATES)]
    style = (x >> 36) % 3
    if style == 0:
        limit_s = f"{limit:,}"
        prem_s = f"{prem:,}"
    elif style == 1:
        limit_s = f"${limit:,}"
        prem_s = f"${prem:,}"
    else:
        limit_s = str(limit)
        prem_s = str(prem)
    text = tmpl.format(pol=pol, limit=limit_s, prem=prem_s, cue=cue, haz=hazard)
    facts = {
        "policy_number": pol,
        "coverage_limit": limit,
        "base_premium": prem,
        "risk_rating": rating,
        "hazard": hazard,
    }
    return {
        "id": f"d-s{seed}-t773-{k:02d}",
        "sample_no": sample_no,
        "input": text,
        "facts": facts,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    sample_nos = [116]
    for sn in sample_nos:
        for k in range(a.per_task):
            row = make_row(a.seed, sn, k)
            sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
