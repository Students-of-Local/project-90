import argparse
import hashlib
import json
import sys


AREAS = ["accounts_payable", "accounts_receivable", "inventory", "payroll", "fixed_assets"]

AREA_CUES = {
    "accounts_payable": ["accounts payable", "vendor invoice testing"],
    "accounts_receivable": ["accounts receivable", "customer balance confirmation"],
    "inventory": ["inventory", "stock count"],
    "payroll": ["payroll", "wages and salaries"],
    "fixed_assets": ["fixed assets", "equipment additions"],
}

AREA_PREFIX = {
    "accounts_payable": "AP",
    "accounts_receivable": "AR",
    "inventory": "INV",
    "payroll": "PR",
    "fixed_assets": "FA",
}

CONDITIONS = ["none", "no_support", "wrong_period", "amount_mismatch", "no_approval", "duplicate"]

COND_CUES = {
    "none": ["cleared without exception", "no exception noted"],
    "no_support": ["no supporting document", "support not located"],
    "wrong_period": ["recorded in wrong period", "cutoff error"],
    "amount_mismatch": ["amount differs from source", "does not agree to source"],
    "no_approval": ["approval missing", "no approval signature"],
    "duplicate": ["duplicate entry", "duplicate of an earlier item"],
}

CLIENTS = [
    "Harrowgate Fabrication Ltd",
    "Mirefield Logistics GmbH",
    "Tanworth Provisions plc",
    "Coldharbour Textiles SA",
    "Pennington Tool Works",
    "Ashgrove Medical Supply",
    "Ravensworth Cold Storage",
    "Delacroix Fine Foods",
    "Stonebridge Auto Parts",
    "Wexford Marine Services",
    "Lindqvist Paper Mills",
    "Fairhaven Electronics",
]

PERIODS = [
    "year ended 31 December 2025",
    "year ended 30 June 2025",
    "quarter ended 31 March 2025",
    "year ended 31 December 2024",
    "half year ended 30 September 2025",
    "period ended 30 April 2025",
]


class Rng:
    def __init__(self, seed_str):
        self.seed_str = seed_str
        self.counter = 0
        self.buf = b""
        self.pos = 0

    def _refill(self):
        self.buf = hashlib.sha256((self.seed_str + ":" + str(self.counter)).encode()).digest()
        self.counter += 1
        self.pos = 0

    def byte(self):
        if self.pos >= len(self.buf):
            self._refill()
        b = self.buf[self.pos]
        self.pos += 1
        return b

    def randint(self, lo, hi):
        span = hi - lo + 1
        n = 0
        for _ in range(4):
            n = (n << 8) | self.byte()
        return lo + (n % span)

    def choice(self, seq):
        return seq[self.randint(0, len(seq) - 1)]


def make_items(rng, area, n):
    count = rng.randint(4, 12)
    prefix = AREA_PREFIX[area]
    used = set()
    items = []
    for i in range(count):
        while True:
            num = rng.randint(100, 999)
            if num not in used:
                used.add(num)
                break
        ref = prefix + "-" + str(num)
        cond = CONDITIONS[(n + i) % len(CONDITIONS)]
        rec = rng.randint(800, 95000)
        if cond == "amount_mismatch":
            delta = rng.randint(50, 6000) * rng.choice([-1, 1])
            aud = rec + delta
            if aud < 0:
                aud = rec + abs(delta)
        elif cond == "duplicate":
            aud = rec // 2 if rec // 2 > 0 else rec
        else:
            aud = rec
        cue = rng.choice(COND_CUES[cond])
        items.append({"ref": ref, "recorded": rec, "audited": aud, "condition": cond, "_cue": cue})
    return items


def tpl_pipe(c):
    out = []
    out.append(c["client"])
    out.append("Audit testing workpaper - " + c["period"])
    out.append("Area under test: " + c["area_phrase"])
    out.append("Performance materiality: " + c["mat"])
    out.append("")
    out.append("Ref | Per books | Per source | Auditor note")
    for it in c["items"]:
        out.append(it["ref"] + " | " + it["rec"] + " | " + it["aud"] + " | " + it["cond"])
    return "\n".join(out)


def tpl_memo(c):
    out = []
    out.append("To: engagement file")
    out.append("Re: " + c["client"] + " - " + c["period"])
    out.append("Testing scope: " + c["area_phrase"])
    out.append("Materiality set at " + c["mat"] + " dollars.")
    out.append("")
    out.append("Lead schedule (whole dollars):")
    for it in c["items"]:
        out.append("- " + it["ref"] + ": books " + it["rec"] + ", source " + it["aud"] + " - " + it["cond"])
    return "\n".join(out)


def tpl_export(c):
    out = []
    out.append("client\t" + c["client"])
    out.append("period\t" + c["period"])
    out.append("area\t" + c["area_phrase"])
    out.append("materiality\t" + c["mat"])
    out.append("ref\trecorded\taudited\tnote")
    for it in c["items"]:
        out.append(it["ref"] + "\t" + it["rec"] + "\t" + it["aud"] + "\t" + it["cond"])
    return "\n".join(out)


def tpl_numbered(c):
    out = []
    out.append(c["client"] + " audit - " + c["period"])
    out.append("Population: " + c["area_phrase"] + ". Threshold: " + c["mat"] + ".")
    for idx, it in enumerate(c["items"], 1):
        out.append(str(idx) + ". " + it["ref"] + " - recorded " + it["rec"] + ", audited " + it["aud"] + "; " + it["cond"] + ".")
    return "\n".join(out)


def tpl_labeled(c):
    out = []
    out.append("CLIENT: " + c["client"])
    out.append("PERIOD: " + c["period"])
    out.append("SCOPE: " + c["area_phrase"])
    out.append("MATERIALITY: " + c["mat"])
    out.append("")
    out.append("ref        recorded   audited    note")
    for it in c["items"]:
        out.append(it["ref"] + "   " + it["rec"] + "   " + it["aud"] + "   " + it["cond"])
    return "\n".join(out)


def tpl_worksheet(c):
    out = []
    out.append("Reperformance worksheet")
    out.append("Client: " + c["client"])
    out.append("Period: " + c["period"])
    out.append("Test: " + c["area_phrase"])
    out.append("Performance materiality " + c["mat"] + " (whole dollars)")
    out.append("----")
    for it in c["items"]:
        out.append(it["ref"] + "  books=" + it["rec"] + "  source=" + it["aud"] + "  [" + it["cond"] + "]")
    out.append("Prepared by: staff auditor; pending review.")
    return "\n".join(out)


TEMPLATES = [tpl_pipe, tpl_memo, tpl_export, tpl_numbered, tpl_labeled, tpl_worksheet]


def _offset(seed, tag, mod):
    return int(hashlib.sha256((seed + "-" + tag).encode()).hexdigest(), 16) % mod


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", required=True)
    ap.add_argument("--per-task", type=int, default=10)
    args = ap.parse_args()
    seed = args.seed
    n_rows = args.per_task
    sample_no = 221

    toff = _offset(seed, "toff", len(TEMPLATES))
    coff = _offset(seed, "coff", len(CLIENTS))
    aoff = _offset(seed, "aoff", len(AREAS))
    poff = _offset(seed, "poff", len(PERIODS))

    seen = set()
    rows = []
    for n in range(n_rows):
        salt = 0
        while True:
            rng = Rng(seed + "-" + str(sample_no) + "-" + str(n) + "-" + str(salt))
            area = AREAS[(n + aoff) % len(AREAS)]
            client = CLIENTS[(n + coff) % len(CLIENTS)]
            period = PERIODS[(n + poff) % len(PERIODS)]
            area_phrase = rng.choice(AREA_CUES[area])
            mat = rng.randint(5000, 60000)
            items = make_items(rng, area, n)
            ctx = {
                "client": client,
                "period": period,
                "area_phrase": area_phrase,
                "mat": format(mat, ","),
                "items": [
                    {
                        "ref": it["ref"],
                        "rec": format(it["recorded"], ","),
                        "aud": format(it["audited"], ","),
                        "cond": it["_cue"],
                    }
                    for it in items
                ],
            }
            template = TEMPLATES[(n + toff) % len(TEMPLATES)]
            inp = template(ctx)
            key = " ".join(inp.lower().split())
            if key in seen:
                salt += 1
                continue
            seen.add(key)
            facts = {
                "client": client,
                "period": period,
                "area": area,
                "materiality": mat,
                "items": [
                    {
                        "ref": it["ref"],
                        "recorded": it["recorded"],
                        "audited": it["audited"],
                        "condition": it["condition"],
                    }
                    for it in items
                ],
            }
            rows.append(
                {
                    "id": "v-" + str(sample_no) + "-" + format(n, "02d"),
                    "sample_no": sample_no,
                    "input": inp,
                    "facts": facts,
                }
            )
            break

    out = sys.stdout
    for r in rows:
        out.write(json.dumps(r) + "\n")


if __name__ == "__main__":
    main()
