import argparse
import hashlib
import json

FIRST = ["Dana", "Marcus", "Priya", "Tomas", "Elena", "Kwame", "Lucia", "Owen", "Mira", "Dmitri", "Hana", "Caleb",
         "Sofia", "Rahul", "Imani", "Felix", "Nora", "Jasper", "Leila", "Andre", "Yuki", "Gideon", "Tessa", "Omar"]
LAST = ["Whitfield", "Oyelaran", "Castellano", "Brandt", "Nakagawa", "Okafor", "Lindqvist", "Moreau", "Patel",
        "Abernathy", "Duarte", "Kowalski", "Rinaldi", "Haddad", "Thornton", "Vasquez", "Ellery", "Mbeki", "Sorensen",
        "Quint", "Fairbanks", "Ito", "Bellamy", "Navarro"]
VENUES = ["Golden Mesa", "Blue Heron", "Silver Pine", "Red Cedar", "Harbor Lights", "Copper Ridge", "Starlight Bay",
          "Juniper Hall"]
BANKS = ["Harbor Trust", "Lakeview Savings", "Pinecrest Bank", "Northgate Credit Union", "Summit Federal",
         "Riverbend Bank"]
INI = ["JM", "AL", "RK", "TS", "PD", "NB"]
SINGLES = [1000, 1500, 2000, 2500, 3000, 4000, 5000, 7500, 10000, 15000, 25000]
RATES = [2.5, 3.0, 3.5, 4.0, 4.5, 5.0, 5.5, 6.0]


def H(seed, i, k, m):
    d = hashlib.sha256(f"{seed}-{i}-{k}".encode()).digest()
    return int.from_bytes(d[:8], "big") % m


def gen_row(seed, i):
    def h(k, m):
        return H(seed, i, k, m)

    def pick(k, lst):
        return lst[h(k, len(lst))]

    def money(k, n):
        c = h(k + "c", 2)
        d = h(k + "d", 3)
        s = f"{n:,}" if (c and n >= 1000) else str(n)
        if d == 0:
            return "$" + s
        if d == 1:
            return s
        return s + " USD"

    sc = (i + 3 * seed) % 10
    ttype = "check_cash" if h("tt", 2) == 0 else "card_advance"
    single = pick("single", SINGLES)
    frac = h("f", 55)
    req_ok = 50 * max(2, single * (30 + frac) // 100 // 50)
    extra = 50 * (1 + h("x", 40))
    idv, cb = "yes", "no"
    if sc in (0, 1, 5, 6):
        req = req_ok
        daily = req_ok + extra
    elif sc in (2, 3):
        req = single + 50 * (1 + h("o", 20))
        daily = req + extra
    elif sc == 4:
        req = req_ok
        daily = max(0, req_ok - 50 * (1 + h("y", 8)))
    elif sc == 7:
        req = single
        daily = single + extra
    elif sc == 8:
        req = req_ok
        daily = req_ok
    else:
        req = single + 50 * (1 + h("o", 20))
        daily = max(0, req - 50 * (1 + h("y", 30)))
    if sc == 5:
        idv = "no"
    if sc == 6:
        cb = "yes"
    rate = 0.0 if ttype == "check_cash" else pick("rate", RATES)

    p = pick("fn", FIRST) + " " + pick("ln", LAST)
    mem = str(10000 + h("mem", 90000))
    ticket = f"T{seed}{i:02d}{100 + h('tk', 900)}"
    win = str(1 + h("win", 12))
    time = f"{9 + h('hh', 14):02d}:{h('mm', 60):02d}"
    date = f"2025-{1 + h('mo', 12):02d}-{1 + h('dd', 28):02d}"
    date2 = f"2025-{1 + h('mo2', 12):02d}-{1 + h('dd2', 28):02d}"
    venue = pick("venue", VENUES)
    ini = pick("ini", INI)
    shift = str(1 + h("sh", 3))
    drawer = str(1 + h("dr", 9))
    hold = str(12 * (1 + h("hold", 4)))
    tier = pick("tier", ["Gold", "Silver", "Bronze", "Platinum"])

    if ttype == "check_cash":
        tcue = pick("tc", ["check cashing", "cash check"])
        kind = pick("kind", ["payroll check", "personal check", "business check", "cashier's check"])
        instr = f"{kind} no. {10000 + h('ck', 89999)} drawn on {pick('bank', BANKS)}"
        fl = pick("fl", ["fee rate", "service fee", "fee"])
    else:
        tcue = pick("tc", ["card advance", "credit advance"])
        brand = pick("brand", ["Visa", "Mastercard", "Discover"])
        instr = f"{brand} card ending {1000 + h('l4', 9000)}"
        fl = pick("fl", ["advance fee", "fee rate", "cash-advance fee", "fee"])
    idcue = pick("ic", ["ID verified", "id ok"]) if idv == "yes" else pick("ic", ["ID not verified", "no id"])
    cbcue = pick("cc", ["chargeback on file", "chargeback flag"]) if cb == "yes" else "no chargeback"

    req_s = money("req", req)
    single_s = money("single_s", single)
    daily_s = money("daily_s", daily)
    fs = f"{rate:g}" if h("fg", 2) else f"{rate:.1f}"
    fee_s = fs + ("%" if h("fp", 2) else " percent")

    typel = pick("typel", ["Request type", "Service", "Txn type", "Product"])
    reql = pick("reql", ["Face amt", "Face amount", "Requested", "Amount requested", "Req. amt"])
    slt = pick("slt", ["Single transaction maximum", "Per-ticket limit", "Single cap",
                       "Single-transaction ceiling", "Max per transaction"])
    dlt = pick("dlt", ["Daily remaining", "Remaining today", "Rem. daily limit", "Daily limit left"])
    idl = pick("idl", ["Verification", "Window note", "Cashier note", "Cage supervisor note"])
    rkl = pick("rkl", ["Risk flag", "Risk screen", "Account flags"])
    sph = [f"a single-transaction limit of {single_s}", f"a per-ticket cap of {single_s}",
           f"a maximum of {single_s} per transaction", f"a single ticket ceiling of {single_s}"][h("sph", 4)]
    dph = [f"{daily_s} remaining on the daily limit", f"{daily_s} left under today's daily ceiling",
           f"daily remaining of {daily_s}", f"a remaining daily allowance of {daily_s}"][h("dph", 4)]

    lay = (i + seed) % 3
    nf = h("nf", 2) == 0

    def table(cols, key):
        idx = sorted(range(len(cols)), key=lambda j: h(key + str(j), 1000003))
        cc = [cols[j] for j in idx]
        return "| " + " | ".join(c[0] for c in cc) + " |\n| " + " | ".join(c[1] for c in cc) + " |"

    if lay == 0:
        secs = {
            "REQUESTS TAB": table([("Ticket", ticket), ("Time", time), ("Window", win),
                                   ("Patron", f"{p} #{mem}"), (typel, tcue), ("Instrument", instr),
                                   (reql, req_s)], "ta"),
            "REGISTER TAB": table([("Member no.", mem), (dlt, daily_s), (idl, idcue), (rkl, cbcue),
                                   ("Last visit", date2)], "tb"),
            "POLICY TAB": table([(slt, single_s), (fl.capitalize(), fee_s), ("Hold", f"{hold} hrs"),
                                 ("Effective", date)], "tc"),
        }
        order = sorted(secs.keys(), key=lambda s: h("so" + s, 1000003))
        parts = [f"{venue} Casino cage workbook excerpt | {date} | shift {shift}"]
        for s in order:
            parts.append(s + "\n" + secs[s])
        parts.append(f"Drawer {drawer} opening count tallied by {ini}; tabs reviewed at shift change.")
        text = "\n".join(parts)
    elif lay == 1:
        t = h("bt", 3)
        pre = "" if (nf or t == 1) else f"{venue} Casino cage, shift {shift}, {date}: "
        if t == 0:
            text = (f"{pre}{p} (member no. {mem}) came to window {win} at {time} on {date}. Ticket {ticket} is logged as "
                    f"{tcue}, face amount {req_s}, against {instr}. The cage policy sets {sph}, and the {fl} is "
                    f"{fee_s}. The cage register shows {dph} for the patron. {idl}: {idcue}. {rkl}: {cbcue}. "
                    f"Cashier {ini} has drawer {drawer}.")
        elif t == 1:
            text = (f"Cage note, {venue} Casino, shift {shift}, {date}. At {time} window {win} logged ticket {ticket} "
                    f"for {p} (member no. {mem}), request type {tcue}, face amount {req_s} against {instr}. "
                    f"Under policy there is {sph}, and the {fl} is {fee_s}. Register line: {dph}. {idl}: {idcue}; "
                    f"{rkl}: {cbcue}. Initials {ini}.")
        else:
            text = (f"{pre}{p}, member no. {mem}. Window {win}, {time}, ticket {ticket}. Request: {tcue}, {req_s} against "
                    f"{instr}. Policy: {sph}; {fl} {fee_s}. Register: {dph}. {idl}: {idcue}. {rkl}: {cbcue}. "
                    f"Cashier {ini}.")
    else:
        if nf:
            d1 = (f"{p} - REQUEST SLIP {ticket}\nmember no. {mem} | window {win} | {time} | {date}")
        else:
            d1 = (f"=== REQUEST SLIP {ticket} ===\nPatron: {p} | member no. {mem} | window {win} | {time}")
        d1 += f"\n{typel}: {tcue}\n{reql}: {req_s} | Instrument: {instr}"
        d2 = (f"=== CAGE POLICY SHEET - {venue} Casino ===\nPolicy: {sph}; {fl} {fee_s}; effective {date}; "
              f"{hold}-hour hold on uncleared items; posted by {ini}.")
        d3 = (f"=== PATRON REGISTER ===\nMember no. {mem} | tier {tier} | last visit {date2} | {dph}")
        d4 = f"=== CASHIER NOTES ===\n{ini}, drawer {drawer}: {idl}: {idcue}. {rkl}: {cbcue}."
        text = "\n\n".join([d1, d2, d3, d4])

    facts = {
        "patron": p,
        "transaction_type": ttype,
        "requested_usd": req,
        "fee_rate_pct": float(rate),
        "single_limit_usd": single,
        "daily_remaining_usd": daily,
        "id_verified": idv,
        "chargeback_flag": cb,
    }
    return {"id": f"d-s{seed}-t1147-{i:02d}", "sample_no": 1147, "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    for i in range(a.per_task):
        print(json.dumps(gen_row(a.seed, i)))


if __name__ == "__main__":
    main()
