import argparse
import hashlib
import json
import sys

HOLDERS = ["Mara Lindqvist", "Tomasz Verhoeven", "Dana Okonkwo", "Priya Ramaswamy", "Callum Brennan", "Ines Duarte", "Yusuf Adeyemi", "Helena Strand", "Rafael Ocampo", "Noor Haddad"]
BRANCHES = ["Harbor Supply Co", "Eastgate Branch Office", "Northfield Credit Union", "Riverside Main", "Cedar Hollow", "Summit Street"]
TYPES = [("checking", "checking"), ("savings", "savings"), ("money_market", "money market")]
DOC_NAMES = ["Signature card", "Privacy disclosure", "Account agreement", "W-9 form", "Beneficiary designation", "Overdraft disclosure", "Identity verification form", "Fee schedule"]
DOC_KIND = {"Signature card": "form", "Privacy disclosure": "document", "Account agreement": "document", "W-9 form": "form", "Beneficiary designation": "form", "Overdraft disclosure": "document", "Identity verification form": "form", "Fee schedule": "document"}
KIND_CUE = {"form": "form", "document": "document"}

def h(s):
    return hashlib.sha256(s.encode()).digest()

def pick(seq, key, n):
    return seq[h(key)[n % 32] % len(seq)]

def build(seed, n):
    key = f"{seed}-{n}"
    holder = pick(HOLDERS, key + "h", 0)
    ttype, tcue = pick(TYPES, key + "t", 1)
    acct = str(300000 + (h(key + "a")[0] * 997 + h(key + "a")[1] * 31) % 699999)
    month = 1 + h(key + "m")[0] % 12
    day = 1 + h(key + "d")[0] % 28
    year = 2025 + h(key + "y")[0] % 2
    opened = f"{year:04d}-{month:02d}-{day:02d}"
    branch = pick(BRANCHES, key + "b", 2)
    k = 1 + h(key + "k")[0] % 3
    docs = []
    used = set()
    for i in range(k):
        name = pick(DOC_NAMES, key + f"doc{i}", i)
        if name in used:
            continue
        used.add(name)
        docs.append({"name": name, "kind": DOC_KIND[name]})
    facts = {"account_holder": holder, "account_type": ttype, "account_number": acct,
             "opened_on": opened, "branch": branch, "documents": docs}
    layout = n % 3
    doc_list = "; ".join(f"{d['name']} ({KIND_CUE[d['kind']]})" for d in docs)
    if layout == 0:
        text = (f"Intake register\nAccount holder: {holder}\nProduct: {tcue} account\n"
                f"Account no.: {acct}\nOpened: {opened}\nBranch: {branch}\n"
                f"Packet items for filing: {doc_list}\n")
    elif layout == 1:
        text = (f"New account opened on {opened} at {branch}. Customer {holder} opened a {tcue} "
                f"account numbered {acct}. Items to file: {doc_list}.")
    else:
        lines = [f"Packet item: {d['name']} - a {KIND_CUE[d['kind']]} to file" for d in docs]
        text = (f"Intake packet, {branch}.\n" + "\n".join(lines) +
                f"\nAccount {acct} for {holder}, {tcue}, opened {opened}.")
    return {"id": f"d-s{seed}-t1152-{n:02d}", "sample_no": 1152, "input": text, "facts": facts}

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--seed", type=int, required=True)
    p.add_argument("--per-task", type=int, required=True)
    a = p.parse_args()
    for n in range(a.per_task):
        sys.stdout.write(json.dumps(build(a.seed, n)) + "\n")

if __name__ == "__main__":
    main()
