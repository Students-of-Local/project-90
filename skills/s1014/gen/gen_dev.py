import argparse
import hashlib
import json
import datetime


class R:
    def __init__(self, seed, key):
        self.seed = seed
        self.key = key
        self.c = 0

    def int(self, k):
        self.c += 1
        d = hashlib.sha256(f"{self.seed}-{self.key}-{self.c}".encode()).digest()
        return int.from_bytes(d[:8], 'big') % k

    def pick(self, seq):
        return seq[self.int(len(seq))]

    def chance(self, pct):
        return self.int(100) < pct


def shuf(r, lst):
    a = list(lst)
    for j in range(len(a) - 1, 0, -1):
        k = r.int(j + 1)
        a[j], a[k] = a[k], a[j]
    return a


CONS = "BCDFGHJKLMNPQRSTVWXZ"
BAN = {"PNL", "MTM", "RPL", "LTD", "TBD", "CFD", "PLC", "DST", "EST", "CST", "PST", "NTM",
       "LTM", "TTM", "DVP", "FRN", "GBP", "CHF", "SGD", "HKD", "NZD", "BRL", "CZK", "MTD",
       "WTD", "QTD", "CAD", "NYC", "FYI", "TWR", "PRN", "SPD"}
A = ["Harbor", "Alder", "Cobalt", "Meridian", "Juniper", "Northgate", "Larkspur", "Quill",
     "Tamarack", "Windmere", "Sable", "Ironwood", "Pinecrest", "Redfern", "Elmstead",
     "Brightwater", "Kestrel", "Orchard", "Vantage", "Foxglove", "Granite", "Halcyon"]
B = ["Supply", "Energy", "Biotech", "Logistics", "Foods", "Systems", "Mining", "Realty",
     "Semiconductor", "Textiles", "Holdings", "Utilities", "Marine", "Robotics"]
SUF = ["Co", "Inc", "Corp", "Ltd", "plc", "Group"]
FUT = "FGHJKMNQUVXZ"
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
PAIRS = [("Realized P&L", "Unrealized P&L"), ("Realised P&L", "Unrealised P&L"),
         ("Closed P&L", "Open P&L"), ("Realized", "Unrealized"),
         ("Real. P&L", "Unreal. P&L"), ("Booked P&L", "MTM P&L"),
         ("Realized PnL", "Unrealized PnL")]
CUE = [{'long': 'long', 'short': 'short'}, {'long': 'buy', 'short': 'sell'},
       {'long': 'bought', 'short': 'sold'}]
FIRMS = ["Brandt Lowe Brokerage", "Calloway Pryce & Co", "Tern Hollis Markets",
         "Wexford Dane Partners", "Ostrander Finch Brokers", "Lindqvist Rowe Trading"]
DESKS = ["cash equities", "commodities", "index trading", "fixed income", "derivatives",
         "institutional"]
ASKS = ["Please report all open positions and the trading result for each line.",
        "Report every position and its realized and unrealized P&L.",
        "Need the full position and P&L report for the morning meeting.",
        "Send back all positions with their trading results.",
        "Can you report all positions and results from this?"]


def make_inst(r, names):
    for _ in range(60):
        t = r.int(6)
        if t <= 1:
            s = f"{r.pick(A)} {r.pick(B)} {r.pick(SUF)}"
        elif t == 2:
            s = f"{r.pick(A)} {r.pick(B)}"
        elif t == 3:
            s = "".join(CONS[r.int(len(CONS))] for _ in range(3 + r.int(3)))
        elif t == 4:
            tk = "".join(CONS[r.int(len(CONS))] for _ in range(3 + r.int(2)))
            s = f"{tk} {r.pick(['Index Fund', 'ETF', 'Fund'])}"
        else:
            s = (CONS[r.int(len(CONS))] + CONS[r.int(len(CONS))] + FUT[r.int(len(FUT))]
                 + str(r.int(10)))
        first = s.split()[0]
        if first.upper() in BAN:
            continue
        ok = True
        for n in names:
            a, b = n.lower(), s.lower()
            if a in b or b in a:
                ok = False
                break
        if ok:
            return s
    return f"{r.pick(A)} {r.pick(B)} {r.pick(SUF)} {len(names)}x"


def make_pos(r, inst, side):
    mag = r.pick([(1, 99), (100, 999), (100, 999), (1000, 9999), (10000, 60000)])
    q = mag[0] + r.int(mag[1] - mag[0] + 1)
    if q >= 100 and r.chance(60):
        q = q // 5 * 5
    avg = 500 + r.int(39500)
    bp = r.int(2001) - 1000
    if r.chance(12):
        bp = 0
    last = max(100, avg + (avg * bp) // 10000)
    sign = 1 if side == 'long' else -1
    unreal = (last - avg) * q * sign
    rr = r.pick([20000, 500000, 5000000])
    real = 0 if r.chance(15) else r.int(2 * rr + 1) - rr
    return {'inst': inst, 'side': side, 'qty': q, 'avg': avg, 'last': last,
            'real': real, 'unreal': unreal}


def date_str(r):
    d = datetime.date(2024, 1, 2) + datetime.timedelta(days=r.int(700))
    if r.chance(50):
        return d.isoformat()
    return f"{d.day} {MONTHS[d.month - 1]} {d.year}"


def table(rows, kind):
    if kind == 'pipe':
        out = [" | ".join(rows[0]), "---|---"]
        out += [" | ".join(x) for x in rows[1:]]
        return out
    w = [max(len(x[j]) for x in rows) for j in range(len(rows[0]))]
    return ["  ".join(c.ljust(w[j]) for j, c in enumerate(x)).rstrip() for x in rows]


def build(seed, i, attempt):
    r = R(seed, f"{i}-{attempt}")
    layout = (i + seed) % 4
    cs = r.int(3)
    npos = r.pick([1, 2, 2, 3, 3, 3, 4, 4, 5, 6])
    comma = r.chance(50)
    style = r.int(2)
    sides = [r.pick(['long', 'short']) for _ in range(npos)]
    if npos >= 2 and len(set(sides)) == 1 and r.chance(75):
        sides[-1] = 'short' if sides[-1] == 'long' else 'long'
    names = []
    ps = []
    for k in range(npos):
        nm = make_inst(r, names)
        names.append(nm)
        ps.append(make_pos(r, nm, sides[k]))

    def money(c):
        a = abs(c)
        whole, frac = divmod(a, 100)
        ws = f"{whole:,}" if comma else str(whole)
        if style == 0 or frac % 100 != 0 and frac % 10 != 0:
            s = f"{ws}.{frac:02d}"
        elif frac == 0:
            s = ws
        else:
            s = f"{ws}.{frac // 10}"
        return ("-" if c < 0 and a > 0 else "") + s

    def price(c):
        whole, frac = divmod(c, 100)
        ws = f"{whole:,}" if comma else str(whole)
        return f"{ws}.{frac:02d}"

    def qf(q):
        return f"{q:,}" if comma and q >= 1000 else str(q)

    def sw(p):
        return CUE[cs][p['side']]

    rl, ul = r.pick(PAIRS)
    date = date_str(r)
    acct = f"ACC-{10000 + r.int(89999)}"
    desk = r.pick(DESKS)
    firm = r.pick(FIRMS)
    cur = r.pick(["USD", "USD", "EUR", "CAD"])
    ask = r.pick(ASKS)
    nt = 3 + r.int(60)
    noise_pool = [
        "Marks are taken at the 16:00 close.",
        "Commissions and fees are excluded from all P&L figures.",
        f"All amounts in {cur}.",
        f"Settlement cycle T+{1 + r.int(2)}.",
        f"Trades done today: {nt}.",
        "Prepared by the middle office for the morning meeting.",
    ]
    noise = shuf(r, noise_pool)
    ask_top = r.chance(40)
    out = []

    if layout == 0:
        opt = [x for x in ['avg', 'last'] if r.chance(70)]
        cols = shuf(r, ['inst', 'side', 'qty', 'real', 'unreal'] + opt)
        if r.chance(60):
            cols.remove('inst')
            cols.insert(0, 'inst')
        labels = {
            'inst': r.pick(["Instrument", "Security", "Symbol", "Description"]),
            'side': r.pick(["Side", "Direction"]),
            'qty': r.pick(["Qty", "Quantity", "Units", "Net Qty", "Open Qty"]),
            'avg': r.pick(["Avg Cost", "Average Price", "Avg Px"]),
            'last': r.pick(["Last", "Mark", "Close Px", "Last Price"]),
            'real': rl, 'unreal': ul}

        def cell(k, p):
            return {'inst': p['inst'], 'side': sw(p), 'qty': qf(p['qty']),
                    'avg': price(p['avg']), 'last': price(p['last']),
                    'real': money(p['real']), 'unreal': money(p['unreal'])}[k]
        rows = [[labels[k] for k in cols]] + [[cell(k, p) for k in cols] for p in ps]
        if r.chance(50):
            out.append(f"{firm} | {desk} desk | Account {acct} | As of {date}")
        else:
            out.append(f"{desk.capitalize()} desk position report, account {acct}, {date}")
        if ask_top:
            out.append(ask)
        out.append(noise[0])
        out.append("")
        out += table(rows, r.pick(['pipe', 'aligned']))
        out.append("")
        if r.chance(40):
            out.append(f"Positions listed: {npos}")
        out.append(noise[1])
        if not ask_top:
            out.append(ask)
        return "\n".join(out), ps

    if layout == 1:
        unit = r.pick(['shares', 'units', 'contracts', 'lots'])
        name_first = r.chance(50)

        def sp(p):
            w, q = sw(p), qf(p['qty'])
            if cs == 0:
                return r.pick([f"{w} {q} {unit}", f"a {w} position of {q} {unit}"])
            if cs == 1:
                return f"side {w}, {q} {unit}"
            return f"{w} {q} {unit} in total"

        def sentence(p, start):
            s = sp(p)
            av, la = price(p['avg']), price(p['last'])
            re_, un = money(p['real']), money(p['unreal'])
            tail = r.pick([" at the close", " per the 16:00 marks", " on the books",
                           " as of the cut-off"])
            nm = p['inst']
            starts = [
                f"{nm}: {s}; avg cost {av}, last {la}; {rl} {re_}; {ul} {un}{tail}.",
                f"{nm} - {s} at an average cost of {av}, marked at {la}. {rl}: {re_}. {ul}: {un}{tail}.",
                f"{nm}, {s}, last {la} versus average {av}; {rl} of {re_} and {ul} of {un}{tail}."]
            mids = [
                f"On {nm} the desk shows {s}, average cost {av}, last {la}. {rl} {re_}, {ul} {un}{tail}.",
                f"The {nm} line: {s} (avg {av}, close {la}), {rl} {re_}, {ul} {un}{tail}."]
            if start:
                return r.pick(starts)
            return r.pick(starts + mids)
        sents = [sentence(p, name_first and k == 0) for k, p in enumerate(ps)]
        if name_first:
            out.append(" ".join(sents))
        else:
            out.append(f"Evening recap from the {desk} desk ({date}, account {acct}).")
            if ask_top:
                out.append(ask)
            out.append(" ".join(sents))
        out.append(noise[0])
        if (not ask_top) or name_first:
            out.append(ask)
        return "\n".join(out), ps

    if layout == 2:
        opt = [x for x in ['avg', 'last'] if r.chance(70)]
        cols = ['inst', 'side', 'qty'] + opt
        cols = ['inst'] + shuf(r, cols[1:])
        labels = {'inst': r.pick(["Instrument", "Security", "Symbol"]),
                  'side': r.pick(["Side", "Direction"]),
                  'qty': r.pick(["Qty", "Quantity", "Units"]),
                  'avg': r.pick(["Avg Cost", "Average Price"]),
                  'last': r.pick(["Last", "Mark", "Close Px"])}

        def cell(k, p):
            return {'inst': p['inst'], 'side': sw(p), 'qty': qf(p['qty']),
                    'avg': price(p['avg']), 'last': price(p['last'])}[k]
        rows = [[labels[k] for k in cols]] + [[cell(k, p) for k in cols] for p in ps]
        d1 = [f"Position statement, account {acct}, {date}"] + table(rows, 'pipe')
        order = shuf(r, ps)
        if r.chance(50):
            prow = [["Instrument", rl, ul]] + [[p['inst'], money(p['real']), money(p['unreal'])]
                                               for p in order]
            d2 = [f"Profit and loss report ({cur})"] + table(prow, 'pipe')
        else:
            d2 = [f"P&L report ({cur})"] + [
                f"{p['inst']}: {rl} {money(p['real'])}; {ul} {money(p['unreal'])}"
                for p in order]
        d3 = ["Note from the desk head", ask, noise[0], noise[1]]
        docs = shuf(r, [d1, d2, d3])
        for n, d in enumerate(docs, 1):
            out.append(f"=== Document {n} of 3 ===")
            out += d
            out.append("")
        return "\n".join(out).rstrip(), ps

    qk = r.pick(['qty', 'quantity', 'units'])
    sk = r.pick(['side', 'dir'])
    ik = r.pick(['inst', 'symbol', 'name'])
    ak, lk = r.pick([('avgpx', 'lastpx'), ('avg_cost', 'mark')])
    rk, uk = r.pick([('realized_pnl', 'unrealized_pnl'), ('rpl', 'upl'),
                     ('real', 'unreal'), ('realized', 'unrealized')])
    out.append(f"# EOD position feed, {desk} desk, {date}")
    if ask_top:
        out.append(f"# {ask}")
    out.append(f"# {noise[0]}")
    for p in ps:
        f = {'i': f'{ik}="{p["inst"]}"', 's': f"{sk}={sw(p)}", 'q': f"{qk}={qf(p['qty'])}",
             'a': f"{ak}={price(p['avg'])}", 'l': f"{lk}={price(p['last'])}",
             'r': f"{rk}={money(p['real'])}", 'u': f"{uk}={money(p['unreal'])}"}
        keys = shuf(r, ['s', 'q', 'a', 'l', 'r', 'u'])
        first = ['i'] if r.chance(75) else []
        rest = keys if first else shuf(r, keys + ['i'])
        out.append(f"{date} POS acct={acct} " + " ".join(f[k] for k in first + rest))
    if not ask_top:
        out.append(f"# {ask}")
    return "\n".join(out), ps


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    seen = set()
    for i in range(a.per_task):
        attempt = 0
        while True:
            text, ps = build(a.seed, i, attempt)
            norm = " ".join(text.lower().split())
            if norm not in seen:
                seen.add(norm)
                break
            attempt += 1
        facts = {"positions": [
            {"instrument": p['inst'], "side": p['side'], "quantity": int(p['qty']),
             "realized_pnl": round(p['real'] / 100.0, 2),
             "unrealized_pnl": round(p['unreal'] / 100.0, 2)} for p in ps]}
        row = {"id": f"d-s{a.seed}-t1014-{i:02d}", "sample_no": 1014,
               "input": text, "facts": facts}
        print(json.dumps(row))


if __name__ == "__main__":
    main()
