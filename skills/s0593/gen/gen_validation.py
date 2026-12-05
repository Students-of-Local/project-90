import argparse
import hashlib
import json
import sys


NAMES = [
    "Dorn Fielding", "Mira Okafor", "Tessa Lindqvist", "Bram Alderton",
    "Noor Halvorsen", "Casper Ijeoma", "Rhea Castellano", "Vance Mbeki",
    "Linnea Varga", "Osei Danforth", "Priya Solheim", "Marta Quintero",
    "Elias Thornbury", "Yara Nkemelu", "Soren Vestergaard", "Ada Fairweather",
]

CLAIM_TYPES = [
    "Medical Reimbursement", "Property Damage", "Lost Wages",
    "Travel Reimbursement", "Equipment Repair", "Relocation Costs",
    "Utility Assistance", "Emergency Housing",
]

RULE_IDS = [
    "Rule 7.2(b)", "Rule 4.1(a)", "Rule 9.3(c)", "Rule 2.5",
    "Rule 11.4(d)", "Rule 6.8(a)", "Rule 3.3(b)", "Rule 12.1",
]

ELIG_CUES = {
    "eligible": ["eligible", "qualifies", "meets the criteria"],
    "ineligible": ["ineligible", "does not qualify", "excluded"],
}
EVID_CUES = {
    "complete": ["all documents received", "file complete"],
    "incomplete": ["documents missing", "file incomplete"],
}

TEMPLATES = [
    "COUNTY ADMINISTRATIVE TRIBUNAL\nCLAIM INTAKE DOCKET \u2014 TERM 4\n\nClaimant of record: {claimant}\nDocket reference: {cid}\nCategory as filed: {ctype}\nCompensation sought: {camt}\n\nAuthority the claimant relies on: {rid}, {rkey}.\nThe tribunal's checklist marks this category {elig}; a claim must\ncarry documentation of at least {minamt} to proceed.\n\nEvidence clerk's tally of receipts and vouchers on hand: {docamt}.\nClerk's disposition note reads: {evid}.\n\nMediator's settlement worksheet from the last conference:\nthe compromise was tendered at {opct} applied to an offered base of {obase}.",

    "Office of Administrative Review\nRe: claim submission and request for determination\n\nTo the reviewing officer,\n\nI, {claimant}, submit {cid} in the category {ctype} and ask the\ntribunal to fix the amount at {camt}. My counsel cites {rid}\n({rkey}) as controlling; the digest entry states the category is\n{elig} and sets a documentation floor of {minamt}.\n\nAttached please find my vouchers; the intake stamp records them\nat {docamt} in total, and the file note says {evid}.\n\nFor settlement I have authorized {opct} of an offered base of {obase}.\nRespectfully submitted for the officer's recommendation.",

    "STATE CLAIMS REGISTER \u2014 ADJUDICATION QUEUE (extract)\ncolumns: reference | claimant | category | amount | authority | floor | documented | file | offer\n\n{cid} | {claimant} | {ctype} | {camt} | {rid} {rkey} | {minamt} | {docamt} | {evid} | {opct} of {obase}\n\nRegister annotation: the cited rule treats this category as {elig}.",

    "MEMORANDUM \u2014 SETTLEMENT CONFERENCE\nRe: {cid}, {claimant}\n\nThe claimant seeks {camt} under {ctype}. The governing provision is\n{rid}, {rkey}; its text makes the claim {elig} and requires\ndocumented proof of no less than {minamt}.\n\nProof submitted to the exhibit desk sums to {docamt}, and the desk\nhas logged the file as {evid}.\n\nAt conference the parties floated a compromise of {opct} on an\noffered base of {obase}. Officer to recommend acceptance or rejection.",

    "EXHIBIT INDEX AND RECEIPT LOG\nMatter: {claimant} \u2014 {cid}\nClaim category: {ctype}\nAmount claimed: {camt}\n\n-- receipts logged --\nline after line of vouchers entered; running total {docamt}.\nIndex status: {evid}.\n\n-- authority sheet --\n{rid} \u2014 {rkey}. Category status under the rule: {elig}.\nDocumentation threshold: {minamt}.\n\n-- compromise term sheet --\nsettlement percentage {opct}; offered base {obase}.",

    "CMS EXPORT \u2014 ADJUDICATION RECORD\nrecord_id: {cid}\nrule_citation: {rid}\nrule_shortname: {rkey}\nminimum_documented: {minamt}\neligibility_flag: {elig}\nclaimant_full_name: {claimant}\nevidence_total: {docamt}\nevidence_flag: {evid}\nclaim_category: {ctype}\noffer_ratio: {opct}\noffer_base: {obase}\namount_claimed: {camt}",

    "HEARING PACKET \u2014 COVER SHEET\nBefore the Administrative Law Judge in the matter of {claimant}.\n\n1. Claim. Reference {cid}, filed as {ctype}, in the sum of {camt}.\n2. Governing law. {rid} ({rkey}); the provision is {elig} as to\n   this category, with a minimum documented amount of {minamt}.\n3. Evidence. The record reflects {docamt} in receipts; status {evid}.\n4. Compromise. Offer of {opct} computed on an offered base of {obase}.\n\nSubmitted for the judge's recommendation on acceptance or rejection.",

    "ADJUDICATION REFERRAL FORM\nSection A \u2014 Claimant and claim\n  Name: {claimant}\n  Claim no.: {cid}\n  Type: {ctype}\n  Dollar amount claimed: {camt}\nSection B \u2014 Authority\n  Cite: {rid}\n  Title: {rkey}\n  Category ruled {elig}\n  Required documented minimum: {minamt}\nSection C \u2014 Evidence on hand\n  Total documented: {docamt}\n  File status: {evid}\nSection D \u2014 Proposed compromise\n  Percent offered: {opct}\n  Base for the offer: {obase}",
]


def stream(seed, n):
    k = [0]

    def nxt():
        d = hashlib.sha256(f"{seed}-{n}-{k[0]}".encode()).digest()
        k[0] += 1
        return d

    return nxt


def pick(nxt, seq):
    return seq[int.from_bytes(nxt()[:4], "big") % len(seq)]


def num(nxt, lo, hi):
    return lo + int.from_bytes(nxt()[:8], "big") % (hi - lo + 1)


def money(nxt, v):
    m = nxt()[0] % 3
    if m == 0:
        return f"{v:,}"
    if m == 1:
        return f"${v:,}"
    return str(v)


def pct(nxt, p):
    return f"{p}%" if nxt()[0] & 1 else f"{p} percent"


def build_row(seed, i):
    nxt = stream(seed, i)
    off_t = int.from_bytes(hashlib.sha256(f"{seed}-tpl".encode()).digest()[:4], "big")
    off_e = int.from_bytes(hashlib.sha256(f"{seed}-elig".encode()).digest()[:4], "big")
    off_v = int.from_bytes(hashlib.sha256(f"{seed}-evid".encode()).digest()[:4], "big")
    off_c = int.from_bytes(hashlib.sha256(f"{seed}-cid".encode()).digest()[:4], "big")

    claimant = pick(nxt, NAMES)
    ctype = pick(nxt, CLAIM_TYPES)
    rid = pick(nxt, RULE_IDS)
    rkey = ctype + " Eligibility"
    cid = f"CLM-{1000 + (off_c + i * 37) % 9000}"

    elig_val = ["eligible", "ineligible"][(i + off_e) % 2]
    evid_val = ["complete", "incomplete"][(i + off_v) % 2]
    elig = pick(nxt, ELIG_CUES[elig_val])
    evid = pick(nxt, EVID_CUES[evid_val])

    minamt = num(nxt, 500, 6000)
    if nxt()[0] & 1:
        docamt = num(nxt, 0, minamt - 1)
    else:
        docamt = num(nxt, minamt, minamt + 9000)
    claimed = num(nxt, 700, 50000)
    obase = num(nxt, 400, 45000)
    opct_v = pick(nxt, [0, 10, 20, 25, 33, 40, 50, 60, 66, 70, 75, 80, 90, 100])

    d = {
        "claimant": claimant,
        "cid": cid,
        "ctype": ctype,
        "camt": money(nxt, claimed),
        "rid": rid,
        "rkey": rkey,
        "elig": elig,
        "minamt": money(nxt, minamt),
        "docamt": money(nxt, docamt),
        "evid": evid,
        "opct": pct(nxt, opct_v),
        "obase": money(nxt, obase),
    }

    tpl = TEMPLATES[(i + off_t) % len(TEMPLATES)]
    input_text = tpl.format(**d)

    facts = {
        "claim": {
            "claim_id": cid,
            "claimant_name": claimant,
            "claim_type": ctype,
            "claimed_amount": claimed,
        },
        "rule": {
            "rule_id": rid,
            "rule_text_key": rkey,
            "eligibility": elig_val,
            "min_documented_amount": minamt,
        },
        "evidence": {
            "documented_amount": docamt,
            "evidence_status": evid_val,
        },
        "settlement": {
            "offer_percent": opct_v,
            "offered_base": obase,
        },
    }

    hid = hashlib.sha256(f"{seed}-{i}-id".encode()).hexdigest()[:4]
    row_id = f"v-593-{i:02d}-{hid}"

    return {"id": row_id, "sample_no": 593, "input": input_text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", required=True)
    ap.add_argument("--per-task", type=int, default=10)
    args = ap.parse_args()
    for i in range(args.per_task):
        row = build_row(args.seed, i)
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
