import argparse
import hashlib
import json
import datetime

SAMPLE_NO = 1014


def H(seed, n, k):
    return int(hashlib.sha256(f"{seed}-{n}-{k}".encode()).hexdigest()[:12], 16)


CA = ["Harbor", "Alder", "Summit", "Northgate", "Cobalt", "Redwood", "Bayline", "Ironwood", "Larkspur", "Quarry", "Meridian", "Tidewater", "Kestrel", "Fairview"]
CB = ["Supply", "Mining", "Freight", "Biotech", "Energy", "Foods", "Optics", "Telecom", "Marine", "Capital"]
CC = ["Co", "Corp", "Inc", "Group", "Holdings"]
COMM = ["Brent crude", "Soybeans", "Copper", "Natural gas", "Cocoa", "Wheat", "Gold", "Cotton", "Live cattle", "Silver"]
LET = "BCDFGHJKLMNPQRSTVWXZ"
FIRMS = ["Calder Street", "Ostrander", "Pine Hollow", "Westbrook", "Lakemont", "Fenwick"]
DESKS = ["equities", "energy", "metals", "agricultural", "index", "rates"]
VENUES = ["NYSE", "CME", "NASDAQ", "ICE", "ARCA", "CBOT"]
TRADERS = ["K. Ruiz", "M. Osei", "T. Lindqvist", "A. Banerjee", "J. Whitlock"]

SIDEWORDS = [("long", "short"), ("buy", "sell"), ("bought", "sold")]


def make_name(g, i, used):
    for t in range(50):
        k = 10 + i * 60 + t * 3
        kind = g(k) % 3
        if kind == 0:
            ln = 3 + g(k + 1) % 3
            s = "".join(LET[(g(k + 2 + j * 7) >> j) % len(LET)] for j in range(ln))
            s = s[:ln]
            # make sure ticker has variation: use hash digits
            s = "".join(LET[int(hashlib.sha256(f"{g(k)}-{j}".encode()).hexdigest()[:4], 16) % len(LET)] for j in range(ln))
        elif kind == 1:
            s = f"{CA[g(k + 1) % len(CA)]} {CB[g(k + 2) % len(CB)]} {CC[g(k + 1) % len(CC)]}"
        else:
            s = COMM[g(k + 1) % len(COMM)]
        if s not in used:
            used.add(s)
            return s
    return f"ZQ{i}X{g(i) % 97}"


def fq(q, c):
    return f"{q:,}" if c else str(q)


def fr(r, c):
    a = abs(r)
    body = f"{a:,.2f}" if c else f"{a:.2f}"
    return ("-" if r < 0 else "") + body


def fdate(d, style):
    return d.strftime("%d %b %Y") if style == 0 else d.strftime("%b %d, %Y")


def build(seed, n):
    g = lambda k: H(seed, n, k)
    count = 1 + g(1) % 5
    if count == 1 and g(3) % 3:
        count = 2
    used = set()
    style = g(4) % 3
    comma = g(5) % 2 == 0
    pos = []
    for i in range(count):
        k = 1000 + i * 40
        inst = make_name(g, i, used)
        side = "long" if g(k) % 2 == 0 else "short"
        if count >= 2 and i == 0:
            side = "long" if n % 2 == 0 else "short"
        if count >= 2 and i == 1:
            side = "short" if n % 2 == 0 else "long"
        qty = (1 + g(k + 1) % 60) * [5, 10, 25, 100, 250][g(k + 2) % 5]
        cents = 1 + g(k + 3) % 1500000
        res = cents / 100.0
        if g(k + 4) % 5 < 2:
            res = -res
        res = round(res, 2)
        px = f"{(500 + g(k + 5) % 20000) / 100:.2f}"
        ticket = f"T{100000 + g(k + 6) % 900000}"
        fee = f"{(g(k + 7) % 9000) / 100:.2f}"
        pos.append(dict(inst=inst, side=side, qty=qty, res=res, px=px, ticket=ticket, fee=fee,
                        w=SIDEWORDS[style][0 if side == "long" else 1]))
    date = datetime.date(2023, 1, 2) + datetime.timedelta(days=g(6) % 600)
    ds = fdate(date, g(7) % 2)
    acct = "AC" + str(1000 + g(8) % 9000)
    firm = FIRMS[g(9) % len(FIRMS)]
    desk = DESKS[g(10) % len(DESKS)]
    net = round(sum(p["res"] for p in pos), 2)
    layout = (n + seed) % 4
    lines = []
    if layout == 0:
        hd = {
            "inst": ["Instrument", "Security", "Symbol", "Name"][g(20) % 4],
            "side": ["Side", "Action", "Direction"][g(21) % 3],
            "qty": ["Qty", "Quantity at close", "Units held", "Position size"][g(22) % 4],
            "res": ["Realized P&L", "Realized result (USD)", "Realized gain/loss", "Closed-out P/L"][g(23) % 4],
        }
        cols = [("Ticket", "ticket"), (hd["inst"], "inst"), (hd["side"], "w"), (hd["qty"], "qty"),
                ("Last px", "px"), (hd["res"], "res"), ("Fees", "fee")]
        order = sorted(range(len(cols)), key=lambda j: g(100 + j))
        lines.append(f"{firm} trading blotter extract, {desk} desk, account {acct}, as of {ds}")
        lines.append("| " + " | ".join(cols[j][0] for j in order) + " |")
        lines.append("|" + "---|" * len(cols))
        for p in pos:
            cells = []
            for j in order:
                key = cols[j][1]
                if key == "qty":
                    cells.append(fq(p["qty"], comma))
                elif key == "res":
                    cells.append(fr(p["res"], comma))
                else:
                    cells.append(str(p[key]))
            lines.append("| " + " | ".join(cells) + " |")
        if g(24) % 2:
            lines.append(f"Lines listed: {count}. Net realized across lines: {fr(net, comma)}")
        else:
            lines.append(f"Prepared by operations; fees are shown separately and are not netted.")
    elif layout == 1:
        start_inst = g(30) % 2 == 0
        sents = []
        for i, p in enumerate(pos):
            q = fq(p["qty"], comma)
            r = fr(p["res"], comma)
            if i == 0 and start_inst:
                t = [0, 2][g(31) % 2]
            else:
                t = (g(32 + i)) % 4
            if t == 0:
                s = f"{p['inst']} (side {p['w']}; {q} held at close; last mark {p['px']}) closed with realized P&L of {r} dollars."
            elif t == 1:
                s = f"For {p['inst']} the book shows {q} units at close, side {p['w']}, and a realized profit or loss of {r} on a last mark of {p['px']}."
            elif t == 2:
                s = f"{p['inst']}: {p['w']}, {q} at close, realized {r} (mark {p['px']})."
            else:
                s = f"On {p['inst']} we ended the session {p['w']} with {q} held, and the realized result booked was {r} dollars."
            sents.append(s)
        pre = "" if start_inst else f"End-of-day note for account {acct} ({desk}), {ds}: "
        lines.append(pre + " ".join(sents))
        lines.append(f"Ops ref {firm} {g(33) % 9000 + 1000}; marks taken from the closing auction.")
    elif layout == 2:
        conf = [f"=== TRADE CONFIRMATIONS, {ds} ==="]
        for p in pos:
            v = VENUES[g(40 + len(p['inst'])) % len(VENUES)]
            conf.append(f"Confirm {p['ticket']}: {p['inst']}; action {p['w']}; {fq(p['qty'], comma)} held after fill; fill price {p['px']}; venue {v}.")
        stm = [f"=== P&L STATEMENT, account {acct}, {firm} ==="]
        for p in pos:
            if g(41) % 2:
                stm.append(f"{p['inst']}   realized {fr(p['res'], comma)}   fees {p['fee']}")
            else:
                stm.append(f"{p['inst']} - closed-out profit or loss {fr(p['res'], comma)} USD, fees {p['fee']}")
        stm.append(f"Statement page 1 of 1.")
        if g(42) % 2:
            lines = stm + [""] + conf
        else:
            lines = conf + [""] + stm
    else:
        lines.append(f"09:{10 + g(50) % 40} desk lead: morning, sheet for account {acct} on {ds} is below, margin looks fine.")
        for i, p in enumerate(pos):
            tm = f"{10 + (i * 2 + g(51) % 3) % 6}:{10 + g(52 + i) % 49}"
            tr = TRADERS[g(60 + i) % len(TRADERS)]
            q = fq(p["qty"], comma)
            r = fr(p["res"], comma)
            if g(70 + i) % 2:
                lines.append(f"{tm} {tr}: {p['inst']} {p['w']} {q} held at close, {p['px']} last, realized {r}")
            else:
                lines.append(f"{tm} {tr}: took {r} realized off {p['inst']}, we are {p['w']} with {q} still on at {p['px']}")
        lines.append(f"16:{10 + g(53) % 49} desk lead: thanks all, single-name cap stays at 250000 until further notice.")
    text = "\n".join(lines)
    facts = {"positions": [{"instrument": p["inst"], "side": p["side"], "quantity": p["qty"], "realized_result": p["res"]} for p in pos]}
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    seen = set()
    for n in range(a.per_task):
        salt = 0
        while True:
            text, facts = build(a.seed * 1000 + salt, n) if salt else build(a.seed, n)
            key = " ".join(text.lower().split())
            if key not in seen:
                seen.add(key)
                break
            salt += 1
        row = {"id": f"d-s{a.seed}-t{SAMPLE_NO}-{n:02d}", "sample_no": SAMPLE_NO, "input": text, "facts": facts}
        print(json.dumps(row))


if __name__ == "__main__":
    main()
