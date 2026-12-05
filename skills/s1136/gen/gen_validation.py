#!/usr/bin/env python3
import argparse
import hashlib
import json
import sys

SAMPLE_NOS = [1136]

CLIENTS = [
    "Harbor Supply Co", "Quillon Depot", "Marrow and Pine Ltd", "Tessaly Freight",
    "Ondine Grocers", "Bracken Hill Trust", "Vellum Row Books", "Pallas Tool Rental",
    "Nix and Dorr Accounting", "Sable Creek Vet", "Ardent Loom Textiles", "Copperline Bakers",
]

NOUNS = [
    "spring flyer", "web update", "catalog proof", "menu reprint", "field guide",
    "price list", "trade show banner", "newsletter", "packing slip", "signage set",
    "annual report", "class schedule",
]

BASES = [
    "cover_art", "flyer_layout", "logo", "banner_photo", "price_list", "badge",
    "back_panel", "photo_plate", "chart_grid", "header_strip", "insert_page",
    "map_panel", "seal_mark", "table_grid",
]

FORMATS = [
    ("indd", "InDesign"), ("docx", "Word"), ("psd", "Photoshop"), ("tif", "TIFF"),
    ("jpg", "JPEG"), ("png", "PNG"), ("ai", "Illustrator"), ("svg", "SVG"),
]

COLORS = [("rgb", "RGB"), ("cmyk", "CMYK"), ("gray", "Grayscale")]

RES = [72, 96, 150, 240, 300, 400, 600]

OPERATORS = ["m. alvarez", "j. okonkwo", "s. reyes", "t. lindqvist", "p. narayan"]

DATES = ["03/04", "11/22", "07/09", "01/30", "05/17"]

PREFIXES = ["D", "WO", "J", "T"]

CUES = {
    "print": ["for print", "press-ready", "printed output"],
    "web": ["for the Internet", "web posting", "online use"],
}


def dg(seed, n, tag):
    return hashlib.sha256(("%s-%s-%s" % (seed, n, tag)).encode()).digest()


def t1(c):
    L = ["JOB TICKET " + c["docket"], "Client: " + c["client"], "Job: " + c["job"],
         "Output: " + c["dest"], "Files to convert:"]
    for f in c["files"]:
        L.append("  - " + f["name"] + " (" + f["fmt"] + ", " + f["color"] + ", " + str(f["ppi"]) + " ppi)")
    L.append("Operator: " + c["operator"])
    return L


def t2(c):
    L = ["PREPRESS DOCKET " + c["docket"], "client | job | output | source files"]
    L.append(c["client"] + " | " + c["job"] + " | " + c["dest"] + " | " +
             "; ".join(f["name"] + " " + f["fmt"] + " " + f["color"] + " " + str(f["ppi"]) + " ppi" for f in c["files"]))
    L.append("po " + c["po"] + "  date " + c["date"])
    return L


def t3(c):
    L = ["From: " + c["operator"] + " <prepress@northloop.example>",
         "To: production@northloop.example",
         "Subject: " + c["job"] + " - " + c["dest"],
         "",
         c["client"] + " sent the job over; please convert the attachments " + c["dest"] + "."]
    for i, f in enumerate(c["files"], 1):
        L.append("%d. %s %s %s %d ppi" % (i, f["name"], f["fmt"], f["color"], f["ppi"]))
    L.append("Ticket " + c["docket"] + ".")
    return L


def t4(c):
    L = ["WORK ORDER " + c["docket"] + "    " + c["date"],
         "Requested by " + c["client"],
         "Job name " + c["job"],
         "Deliver " + c["dest"],
         "Sources"]
    for f in c["files"]:
        L.append("   " + f["name"] + " / " + f["fmt"] + " / " + f["color"] + " / " + str(f["ppi"]) + " ppi")
    return L


def t5(c):
    L = [c["docket"] + "    " + c["client"], "job    " + c["job"], "output    " + c["dest"]]
    for f in c["files"]:
        L.append(f["name"] + "    " + f["fmt"] + "    " + f["color"] + "    " + str(f["ppi"]) + " ppi")
    return L


def t6(c):
    s = ("Re " + c["docket"] + ": " + c["client"] + " has asked us to convert the files below " +
         c["dest"] + ". The job is booked as " + c["job"] + " under ticket " + c["docket"] +
         ". Files: " + "; ".join(f["name"] + " (" + f["fmt"] + ", " + f["color"] + ", " +
         str(f["ppi"]) + " ppi)" for f in c["files"]) + ". Operator " + c["operator"] + ".")
    return [s]


def t7(c):
    L = ["[ ] PREPRESS CHECKLIST " + c["docket"], "Client " + c["client"], "Job " + c["job"],
         "Output " + c["dest"]]
    for f in c["files"]:
        L.append("[ ] " + f["name"] + " - " + f["fmt"] + ", " + f["color"] + ", " + str(f["ppi"]) + " ppi")
    return L


def t8(c):
    L = ["QUEUE " + c["date"] + "  operator " + c["operator"]]
    L.append(c["docket"] + "  " + c["job"] + "  " + c["dest"] + "  client " + c["client"])
    for f in c["files"]:
        L.append("    " + f["name"] + "  " + f["fmt"] + "  " + f["color"] + "  " + str(f["ppi"]) + " ppi")
    return L


def t9(c):
    L = ["docket=" + c["docket"], "client=" + c["client"], "job=" + c["job"], "output=" + c["dest"]]
    for f in c["files"]:
        L.append("file=" + f["name"] + " fmt=" + f["fmt"] + " color=" + f["color"] + " res=" + str(f["ppi"]) + " ppi")
    return L


def t10(c):
    L = ["JOB " + c["job"] + " (" + c["docket"] + ")", "Client: " + c["client"],
         "Output: " + c["dest"], "ppi | file | format | color"]
    for f in c["files"]:
        L.append(str(f["ppi"]) + " ppi | " + f["name"] + " | " + f["fmt"] + " | " + f["color"])
    return L


TEMPLATES = [t1, t2, t3, t4, t5, t6, t7, t8, t9, t10]


def shuffled_templates(seed, n):
    order = list(range(len(TEMPLATES)))
    d = dg(seed, n, "shuffle")
    k = 0
    for i in range(len(order) - 1, 0, -1):
        j = d[k % len(d)] % (i + 1)
        k += 1
        order[i], order[j] = order[j], order[i]
    return order


def make_row(seed, n, i, tpl):
    h = lambda tag: dg(seed, n, tag)
    client = CLIENTS[h("cl")[0] % len(CLIENTS)]
    noun = NOUNS[h("no")[1] % len(NOUNS)]
    job = client + " " + noun
    dest = "print" if h("de")[2] % 2 == 0 else "web"
    destcue = CUES[dest][h("dc")[3] % len(CUES[dest])]
    nfiles = 2 + h("nf")[4] % 3
    files = []
    used = set()
    for k in range(nfiles):
        b = BASES[h("b%d" % k)[5] % len(BASES)]
        while b in used:
            b = BASES[(BASES.index(b) + 1) % len(BASES)]
        used.add(b)
        fmt, fmtcue = FORMATS[h("f%d" % k)[6] % len(FORMATS)]
        col, colcue = COLORS[h("c%d" % k)[7] % len(COLORS)]
        ppi = RES[h("r%d" % k)[8] % len(RES)]
        files.append({"name": b, "fmt": fmtcue, "color": colcue, "ppi": ppi,
                      "fmtk": fmt, "colk": col})
    docket = PREFIXES[h("dp")[9] % len(PREFIXES)] + "-" + str(3000 + i * 13 + h("dn")[10] % 13)
    c = {"docket": docket, "client": client, "job": job, "dest": destcue,
         "files": files, "operator": OPERATORS[h("op")[11] % len(OPERATORS)],
         "date": DATES[h("dt")[12] % len(DATES)],
         "po": "PO-" + str(4000 + h("po")[13] % 5000)}
    text = "\n".join(TEMPLATES[tpl](c))
    facts = {
        "job_name": job,
        "destination": dest,
        "files": [{"file_name": f["name"], "source_format": f["fmtk"],
                   "color_mode": f["colk"], "resolution_ppi": f["ppi"]} for f in files],
    }
    rid = "v-" + h("id%d" % i)[14:].hex()[:10]
    return {"id": rid, "sample_no": n, "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    out = sys.stdout
    for n in SAMPLE_NOS:
        order = shuffled_templates(a.seed, n)
        rows = []
        for i in range(a.per_task):
            rows.append(make_row(a.seed, n, i, order[i % len(order)]))
        dests = [r["facts"]["destination"] for r in rows]
        if len(set(dests)) < 2:
            other = "web" if dests[0] == "print" else "print"
            rows[0] = make_row(a.seed, n, 0, order[0])
            rows[0]["facts"]["destination"] = other
            cue = CUES[other][0]
            rows[0]["input"] = rows[0]["input"] + "\noutput " + cue
        for r in rows:
            out.write(json.dumps(r) + "\n")


if __name__ == "__main__":
    main()
