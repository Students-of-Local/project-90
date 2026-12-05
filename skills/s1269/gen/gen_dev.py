import argparse
import hashlib
import json

FN = ["Dana", "Marcus", "Priya", "Tomas", "Elena", "Wei", "Olivia", "Kwame", "Rosa", "Liam", "Hana", "Felix"]
LN = ["Whitfield", "Okafor", "Brandt", "Castillo", "Lindqvist", "Nakamura", "Pereira", "Hallworth", "Moreau", "Duarte", "Ashby", "Kowalski"]
TYPES = ["coverage_increase", "coverage_decrease", "add_driver", "remove_driver", "address_change", "vehicle_change", "no_change"]
CUES = {
    "coverage_increase": ["raise the limit", "increase coverage", "higher limit"],
    "coverage_decrease": ["lower the limit", "reduce coverage", "decrease coverage"],
    "add_driver": ["add driver", "add a driver", "new driver"],
    "remove_driver": ["remove driver", "drop driver", "remove a driver"],
    "address_change": ["new address", "moved to", "change of address"],
    "vehicle_change": ["replace vehicle", "new vehicle", "sold the vehicle"],
    "no_change": ["no change", "no changes needed", "just confirming"],
}
RATES = {
    "coverage_increase": (30, 185), "coverage_decrease": (-120, -20),
    "add_driver": (50, 250), "remove_driver": (-150, -30),
    "address_change": (-50, 80), "vehicle_change": (-100, 120), "no_change": (0, 0),
}
LIM = [25000, 50000, 100000, 250000, 300000, 500000, 750000, 1000000]
DED = [250, 500, 1000, 2500, 5000]


def build(seed, i):
    def R(k, m):
        return int(hashlib.sha256(f"{seed}-{i * 50 + k}".encode()).hexdigest()[:8], 16) % m

    ct = TYPES[(seed * 10 + i) % 7]
    name = FN[R(1, len(FN))] + " " + LN[R(2, len(LN))]
    pol = ["POL", "AUT", "HOM"][R(3, 3)] + "-" + str(10000 + R(4, 89999))
    b = 1 + R(5, len(LIM) - 2)
    if ct == "coverage_increase":
        pi = b + 1 + R(6, len(LIM) - 1 - b)
    elif ct == "coverage_decrease":
        pi = R(6, b)
    else:
        pi = b
    cur_l, pro_l = LIM[b], LIM[pi]
    cur_d = DED[R(7, 5)]
    pro_d = DED[R(8, 5)] if (ct.startswith("coverage") and R(9, 2)) else cur_d
    cents = (600 + R(10, 2400)) * 100 + R(11, 4) * 25
    lo, hi = RATES[ct]
    r10 = lo + R(16, hi - lo + 1)
    mo, dy = 1 + R(12, 12), 1 + R(13, 28)
    sk = R(14, 4)
    date = "2026-%02d-%02d" % (mo, dy)
    src = ["letter of " + date, "letter of " + date, "agent memo", "email of " + date][sk]
    cue = CUES[ct][R(15, 3)]
    eff = "2026-%02d-01" % (1 + R(17, 12))
    agent = 1000 + R(18, 8999)

    def m(x, k):
        return f"{x:,}" if R(k, 2) else str(x)

    cl, cd, pl, pd = m(cur_l, 30), m(cur_d, 31), m(pro_l, 32), m(pro_d, 33)
    prem = f"{cents / 100:,.2f}" if R(34, 2) else f"{cents / 100:.2f}"
    rate = f"{r10 / 10:.1f}" + ("%" if R(35, 2) else " percent")
    ds = "$" if R(36, 2) else ""
    dl = ["deductible", "ded."][R(24, 2)]
    pm = ["annual premium", "prem."][R(37, 2)]
    lay = i % 3
    v = R(22, 2)
    if lay == 0:
        alt = R(21, 2)
        cols = [
            (["Policy", "Pol. no."][alt], pol),
            (["Insured", "Named insured"][alt], name),
            (["Request", "Reason for contact"][alt], cue),
            (["Source", "Source doc"][alt], src),
            (["Cur limit", "Limit on file"][alt], ds + cl),
            (["Cur " + dl, "Ded. on file"][alt], ds + cd),
            (["Req limit", "Asked limit"][alt], ds + pl),
            (["Req " + dl, "Asked ded."][alt], ds + pd),
            (["Annual " + pm, "Premium/yr"][alt], ds + prem),
            (["Rate adj.", "Filed rate change"][alt], rate),
            ("Eff. date", eff),
            ("Agent code", str(agent)),
        ]
        rot = R(23, len(cols))
        cols = cols[rot:] + cols[:rot]
        head = " | ".join(c[0] for c in cols)
        row = " | ".join(c[1] for c in cols)
        return ("POLICY SERVICE REGISTER EXTRACT\n" + head + "\n" + row +
                "\nReviewer note: compare the request with the declarations before processing.")
    if lay == 1:
        if v == 0:
            return (f"{name} wrote to us about policy {pol}; the document in the file is the {src}. "
                    f"The message reads: {cue}. The declarations show a limit of {ds}{cl} with a {dl} of {ds}{cd}; "
                    f"the writer asks for a limit of {ds}{pl} and a {dl} of {ds}{pd}. "
                    f"The {pm} is currently {ds}{prem}, and the company rate file lists a {rate} rate change for this request. "
                    f"Requested effective date {eff}, agent code {agent}.")
        return (f"Underwriting file note for {pol}. The named insured is {name}. Request taken from the {src}: {cue}. "
                f"Coverage on the policy today is {ds}{cl} with a {dl} of {ds}{cd}, and the request would put it at "
                f"{ds}{pl} with a {dl} of {ds}{pd}. Current {pm} {ds}{prem}. The rate file says {rate} rate change applies. "
                f"Effective {eff}; handled under agent code {agent}.")
    if v == 0:
        first = f"{name} - claims desk packet\n"
        who = "the writer"
    else:
        first = "CLAIMS DESK PACKET\n"
        who = name
    return (first + f"=== DOC 1: {src} ===\nRegarding policy {pol}. {who} asks us to process this: {cue}. "
            f"Please set the limit at {ds}{pl} and the {dl} at {ds}{pd}. Effective {eff}.\n"
            f"=== DOC 2: Declarations page ===\nPolicy {pol}; named insured {name}; limit {ds}{cl}; {dl} {ds}{cd}; "
            f"{pm} {ds}{prem}; agent code {agent}.\n"
            f"=== DOC 3: Company rate file ===\nFiling note: a {rate} rate change applies to this change."), None


def make(seed, i):
    r = build(seed, i)
    text = r[0] if isinstance(r, tuple) else r
    return text


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    for i in range(a.per_task):
        seed = a.seed

        def R(k, m):
            return int(hashlib.sha256(f"{seed}-{i * 50 + k}".encode()).hexdigest()[:8], 16) % m

        ct = TYPES[(seed * 10 + i) % 7]
        name = FN[R(1, len(FN))] + " " + LN[R(2, len(LN))]
        pol = ["POL", "AUT", "HOM"][R(3, 3)] + "-" + str(10000 + R(4, 89999))
        b = 1 + R(5, len(LIM) - 2)
        if ct == "coverage_increase":
            pi = b + 1 + R(6, len(LIM) - 1 - b)
        elif ct == "coverage_decrease":
            pi = R(6, b)
        else:
            pi = b
        cur_d = DED[R(7, 5)]
        pro_d = DED[R(8, 5)] if (ct.startswith("coverage") and R(9, 2)) else cur_d
        cents = (600 + R(10, 2400)) * 100 + R(11, 4) * 25
        lo, hi = RATES[ct]
        r10 = lo + R(16, hi - lo + 1)
        date = "2026-%02d-%02d" % (1 + R(12, 12), 1 + R(13, 28))
        sk = R(14, 4)
        src = ["letter of " + date, "letter of " + date, "agent memo", "email of " + date][sk]
        facts = {
            "policy": {"policy_number": pol, "insured_name": name},
            "request": {"change_type": ct, "source": src},
            "current": {"limit_usd": LIM[b], "deductible_usd": cur_d},
            "proposed": {"limit_usd": LIM[pi], "deductible_usd": pro_d},
            "premium": {"current_annual_usd": cents / 100, "rate_change_percent": r10 / 10},
        }
        row = {"id": f"d-s{seed}-t1269-{i:02d}", "sample_no": 1269,
               "input": make(seed, i), "facts": facts}
        print(json.dumps(row))


main()
