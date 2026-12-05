import argparse
import datetime
import hashlib
import json
import sys


def _digest(seed, *parts):
    raw = "-".join([str(seed)] + [str(p) for p in parts])
    return hashlib.sha256(raw.encode("utf-8")).digest()


def _num(seed, *parts):
    return int.from_bytes(_digest(seed, *parts)[:8], "big")


def _choose(seed, options, *parts):
    return options[_num(seed, *parts) % len(options)]


PREFIXES = ["HV", "RC", "WB", "TR", "AL", "DV", "PK", "MN", "GT", "ZS", "CF", "LR"]

CUES = {
    "item_type": {
        "claim": ["Request type: Claim", "benefit claim", "initial claim"],
        "compromise_settlement": [
            "Request type: Compromise settlement",
            "compromise settlement",
            "offer in compromise",
        ],
    },
    "coverage": {
        "covered": ["covered benefit", "within the covered schedule", "coverage: covered"],
        "excluded": ["excluded", "not within the covered schedule", "coverage: excluded"],
    },
    "documentation": {
        "complete": ["all required documents received", "documentation complete"],
        "incomplete": ["required documents missing", "documentation incomplete"],
    },
}


def _money(seed, i, val, salt):
    style = _num(seed, i, "money", salt) % 3
    if style == 0:
        return "$" + format(val, ",")
    if style == 1:
        return str(val) + " dollars"
    return "USD " + format(val, ",")


def _claim_number(seed, i):
    prefix = PREFIXES[i % len(PREFIXES)]
    year = 2027 + _num(seed, i, "cn_year") % 6
    style = _num(seed, i, "cn_style") % 3
    if style == 0:
        return "%s-%d-%05d" % (prefix, year, _num(seed, i, "cn_a") % 100000)
    if style == 1:
        return "%s-%02d-%04d" % (prefix, year % 100, _num(seed, i, "cn_b") % 10000)
    return "%s-%d-%d" % (prefix, year, 1000 + _num(seed, i, "cn_c") % 9000)


def _dates(seed, i):
    year = 2027 + _num(seed, i, "d_year") % 6
    month = 1 + _num(seed, i, "d_month") % 12
    day = 1 + _num(seed, i, "d_day") % 28
    filed = datetime.date(year, month, day)
    if _num(seed, i, "d_late") % 4 == 0:
        delta = -(1 + _num(seed, i, "d_latedelta") % 25)
    else:
        delta = 5 + _num(seed, i, "d_delta") % 60
    deadline = filed + datetime.timedelta(days=delta)
    return filed.isoformat(), deadline.isoformat()


def _settlement_line(seed, i, item_type, settlement_amount):
    if item_type == "claim":
        variant = _num(seed, i, "set0") % 3
        if variant == 0:
            return "Proposed settlement: none, $0."
        if variant == 1:
            return "No settlement proposed; settlement offer $0."
        return "Settlement offer on file: none ($0)."
    amt = _money(seed, i, settlement_amount, "set")
    variant = _num(seed, i, "set1") % 3
    if variant == 0:
        return "Proposed compromise settlement: " + amt + "."
    if variant == 1:
        return "Offer in compromise on the table: " + amt + "."
    return "Settlement proposed at " + amt + "."


def _build_facts(seed, i):
    item_type = ["claim", "compromise_settlement"][(i + _num(seed, "itshift") % 2) % 2]
    coverage = ["covered", "excluded"][(i + _num(seed, "covshift") % 2) % 2]
    documentation = ["complete", "incomplete"][(i + _num(seed, "docshift") % 2) % 2]
    date_filed, filing_deadline = _dates(seed, i)
    amount_claimed = 1000 + _num(seed, i, "ac") % 40000
    benefit_cap = 1000 + _num(seed, i, "cap") % 30000
    if item_type == "claim":
        settlement_amount = 0
    else:
        settlement_amount = 500 + _num(seed, i, "set") % 15000
    precedent_low = 500 + _num(seed, i, "plow") % 10000
    precedent_high = precedent_low + 500 + _num(seed, i, "phigh") % 12000
    return {
        "claim_number": _claim_number(seed, i),
        "item_type": item_type,
        "date_filed": date_filed,
        "filing_deadline": filing_deadline,
        "coverage": coverage,
        "documentation": documentation,
        "amount_claimed": amount_claimed,
        "benefit_cap": benefit_cap,
        "settlement_amount": settlement_amount,
        "precedent_low": precedent_low,
        "precedent_high": precedent_high,
    }


def _render(seed, i, f):
    cn = f["claim_number"]
    item_cue = _choose(seed, CUES["item_type"][f["item_type"]], i, "cue_item")
    cov_cue = _choose(seed, CUES["coverage"][f["coverage"]], i, "cue_cov")
    doc_cue = _choose(seed, CUES["documentation"][f["documentation"]], i, "cue_doc")
    m_ac = _money(seed, i, f["amount_claimed"], "ac")
    m_cap = _money(seed, i, f["benefit_cap"], "cap")
    m_low = _money(seed, i, f["precedent_low"], "low")
    m_high = _money(seed, i, f["precedent_high"], "high")
    settle = _settlement_line(seed, i, f["item_type"], f["settlement_amount"])
    df = f["date_filed"]
    fd = f["filing_deadline"]
    t = i % 5
    if t == 0:
        return (
            "STATE BENEFITS TRIBUNAL\n"
            "Office of Administrative Adjudication - Claim Review Packet\n\n"
            "Docket reference: " + cn + "\n"
            "- " + item_cue + "\n"
            "Date the agency received the filing: " + df + "\n"
            "Last day allowed to file under the governing statute: " + fd + "\n\n"
            "ELIGIBILITY REVIEW\n"
            "Coverage determination: " + cov_cue + ".\n"
            "Supporting-file status: " + doc_cue + ".\n\n"
            "RELIEF SOUGHT AND STATUTORY LIMITS\n"
            "Amount demanded by the claimant: " + m_ac + ".\n"
            "Maximum payable under the regulation for this claim: " + m_cap + ".\n"
            + settle + "\n\n"
            "PRECEDENT DECISIONS OF RECORD\n"
            "Comparable awards in the cited decisions run from " + m_low + " to " + m_high + "."
        )
    if t == 1:
        return (
            "DAILY ADJUDICATION DOCKET - INTAKE AND REVIEW LOG\n"
            "Entry " + cn + "\n"
            "Classification: " + item_cue + "\n"
            "Received: " + df + "   |   Filing cutoff: " + fd + "\n"
            "Eligibility screen: " + cov_cue + "\n"
            "File check: " + doc_cue + "\n"
            "Claimant demand: " + m_ac + "   |   Statutory cap for this claim: " + m_cap + "\n"
            "Settlement position: " + settle + "\n"
            "Award history (precedent decisions): low " + m_low + ", high " + m_high
        )
    if t == 2:
        return (
            "MEMORANDUM TO THE ADJUDICATING OFFICER\n"
            "Re: " + cn + "\n"
            "- " + item_cue + "\n"
            "The agency took in this matter on " + df + "; the statutory bar date is " + fd + ".\n"
            "On the coverage question the record shows " + cov_cue + "; as to the file, " + doc_cue + ".\n"
            "The claimant seeks " + m_ac + ", and the regulation caps recovery on this claim at " + m_cap + ". " + settle + "\n"
            "For calibration, the precedent decisions on point have produced awards of " + m_low + " at the low end and " + m_high + " at the high end."
        )
    if t == 3:
        return (
            "CASE FILE COVER SHEET\n"
            "File no. " + cn + "\n"
            "- " + item_cue + "\n"
            "Filed/received: " + df + "\n"
            "Deadline for filing: " + fd + "\n\n"
            "Coverage: " + cov_cue + "\n"
            "Documents: " + doc_cue + "\n\n"
            "Demand: " + m_ac + "\n"
            "Benefit ceiling: " + m_cap + "\n"
            + settle + "\n\n"
            "Precedent band (comparable decisions): " + m_low + " to " + m_high
        )
    return (
        "HEARING OFFICER WORKSHEET\n"
        "Matter: " + cn + "\n"
        "- " + item_cue + "\n"
        "Date lodged with the agency: " + df + "\n"
        "Statutory filing deadline: " + fd + "\n"
        "Eligibility/coverage result: " + cov_cue + "\n"
        "Documentation: " + doc_cue + "\n"
        "Amount in controversy (claimant demand): " + m_ac + "\n"
        "Regulatory maximum for this claim: " + m_cap + "\n"
        + settle + "\n"
        "Comparable precedent awards: " + m_low + " to " + m_high
    )


def main(argv):
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", type=int, required=True, dest="per_task")
    args = parser.parse_args(argv)
    seed = args.seed
    n = args.per_task
    sample_no = 593
    out = sys.stdout
    for i in range(n):
        facts = _build_facts(seed, i)
        text = _render(seed, i, facts)
        row = {
            "id": "v-f593-%02d" % i,
            "sample_no": sample_no,
            "input": text,
            "facts": facts,
        }
        out.write(json.dumps(row, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main(sys.argv[1:])
