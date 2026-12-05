import argparse
import hashlib
import json

FIRST = ["Marta", "Joaquin", "Priya", "Tobias", "Liora", "Dmitri", "Anselm", "Keiko", "Rosalind", "Emeka",
         "Sunita", "Gideon", "Noor", "Casimir", "Odalys", "Bartholomew", "Yuki", "Fiona", "Lazaro", "Imogen",
         "Henrik", "Zainab", "Cormac", "Thalia", "Ravi", "Elspeth", "Mateo", "Wanjiru", "Piotr", "Delphine"]
LAST = ["Okafor", "Lindqvist", "Ramanathan", "Brightwater", "Castellano", "Nakagawa", "Pemberton-Hale", "Ibarra",
        "Kowalczyk", "Abernathy", "Tessier", "Mwangi", "Fairbairn", "Soledad", "Voronov", "Haldane", "Quispe",
        "Ashcroft", "Delacroix-Ng", "Yilmaz", "Trevino", "Oyelaran", "Bergstrom", "Marchetti", "Kapoor", "Whitlock"]
CLINIC = ["Riverbend Eye Associates", "Northgate Vision Clinic", "Cedar Hollow Optometry", "Lakeshore Eye Care",
          "Maple Ridge Ophthalmic Center", "Summit Family Vision", "Harborview Eye Institute", "Stonebridge Optical Clinic"]
SPVD = [10, 11, 12, 12, 13, 13.5, 14, 15, 16]
VA = ["20/20", "20/25", "20/30", "20/40", "20/50", "20/70", "20/100"]
LENS_SPEC = ["single-vision spectacle lenses", "progressive spectacle lenses", "single-vision glasses"]
LENS_CL = ["soft toric contact lenses", "soft contact lenses", "gas permeable contact lenses"]


class R:
    def __init__(self, seed, n):
        self.seed = seed
        self.n = n
        self.k = 0

    def u(self, m):
        d = hashlib.sha256(f"{self.seed}-{self.n}-{self.k}".encode()).digest()
        self.k += 1
        return int.from_bytes(d[:8], "big") % m

    def pick(self, lst):
        return lst[self.u(len(lst))]


def sgn(x):
    if x == 0:
        return "0.00"
    return f"{x:+.2f}"


def num(x):
    if float(x) == int(x):
        return str(int(x))
    return str(x)


def lay_a(r, f):
    name = f["name"]
    h_sph = r.pick(["SPH", "Sphere", "Sph"])
    h_cyl = r.pick(["CYL", "Cylinder", "Cyl"])
    h_ax = r.pick(["AX", "Axis"])
    h_vd = r.pick(["BVD mm", "VD at refraction (mm)", "Vertex mm"])
    cells = [(r.pick(["Eye", "Side"]), f["eye_t"]), (h_sph, f["sph"]), (h_cyl, f["cyl"]), (h_ax, f["ax"]),
             ("Add", f["add"] or "none"), ("VA", f["va"]), (h_vd, f["mv"])]
    if r.u(2):
        cells = [cells[0], cells[5], cells[4], cells[1], cells[2], cells[3], cells[6]]
    if r.u(2) == 0:
        lines = [f"{name} - refraction worksheet, chart {f['chart']}, seen {f['date']}", f["clinic"]]
    else:
        lines = [f"{f['clinic']} - refraction worksheet", f"Chart {f['chart']}   Date {f['date']}",
                 f"Patient: {name}"]
    lines.append(" | ".join(c[0] for c in cells))
    lines.append(" | ".join(c[1] for c in cells))
    lines.append(f"PD {f['pd']}")
    if f["tcm"]:
        lines.append("Refraction done over a trial contact lens.")
    tvl = r.pick(["Target vertex distance", "Vertex distance when worn", "Dispensing VD", "Fitting vertex"])
    lines.append(f"{tvl}: {f['tv']} mm" + (" (contact lens)" if f["ct"] else ""))
    lines.append(f"Lens: {f['lens']}.")
    lines.append(r.pick(["Patient prefers lightweight lenses.", "Recheck in one year.", "Photochromic option declined."]))
    return "\n".join(lines)


def lay_b(r, f):
    name = f["name"]
    if f["tcm"]:
        mvp = f"over a trial contact lens (vertex distance {f['mv']} mm)"
    else:
        mvp = f"at a vertex distance of {f['mv']} mm"
    if f["ct"]:
        wear = f"fitted as contact lenses (vertex distance {f['tv']} mm)"
    else:
        wear = f"made to be worn {f['tv']} mm from the eye"
    addtxt = f"; add {f['add']} for near" if f["add"] else ""
    t = r.u(3)
    if t == 0:
        return (f"{name} was seen at {f['clinic']} on {f['date']} (chart {f['chart']}) for a refraction. "
                f"Refracted {mvp}, the {f['eye_t']} measured {f['sph']} sphere with {f['cyl']} cylinder at axis {f['ax']}"
                f"{addtxt}. Distance acuity was {f['va']}. The lenses are to be {wear}.")
    if t == 1:
        return (f"Chart {f['chart']}, visit {f['date']}, {f['clinic']}. Dictation: refraction for {name}, {f['eye_t']}: "
                f"sphere {f['sph']}, cylinder {f['cyl']}, axis {f['ax']}{addtxt}. Phoropter reading taken {mvp}. "
                f"PD {f['pd']}. The patient wants {f['lens']}, {wear}.")
    return (f"Referral note from {f['clinic']} ({f['date']}): please recalculate the lens power for {name}. "
            f"For the {f['eye_t']} the refraction reads {f['sph']} / {f['cyl']} x {f['ax']} (sphere / cylinder x axis), "
            f"measured {mvp}{addtxt}. Acuity {f['va']}, chart {f['chart']}. Order: {f['lens']}, {wear}.")


def lay_c(r, f):
    name = f["name"]
    l_sph = r.pick(["sphere", "SPH", "sph"])
    l_cyl = r.pick(["cylinder", "CYL", "cyl"])
    l_ax = r.pick(["axis", "AX"])
    l_mv = r.pick(["phoropter vertex", "BVD", "measured vertex distance"])
    l_tv = r.pick(["Target vertex", "Vertex distance for new lens", "VD when worn"])
    if r.u(2) == 0:
        d1 = (f"{name}, chart {f['chart']}, seen {f['date']} at {f['clinic']}: "
              f"blurry distance vision, no earlier contact lens history.")
    else:
        d1 = (f"INTAKE NOTE ({f['clinic']})\nChart {f['chart']}, seen {f['date']}. {name} reports blurry distance "
              f"vision, no earlier contact lens history.")
    parts = [f"Eye: {f['eye_t']}", f"{l_sph}: {f['sph']}", f"{l_cyl}: {f['cyl']}", f"{l_ax}: {f['ax']}"]
    if f["add"]:
        parts.append(f"add: {f['add']}")
    parts.append(f"VA {f['va']}")
    d2 = "REFRACTION\n" + "  ".join(parts) + f"\n{l_mv}: {f['mv']} mm   PD {f['pd']}"
    if f["tcm"]:
        d2 += "\nMeasured over a trial contact lens."
    d3 = f"DISPENSING ORDER\nProduct: {f['lens']}. {l_tv}: {f['tv']} mm" + (" (contact lens)" if f["ct"] else "") + "."
    return d1 + "\n\n---\n\n" + d2 + "\n\n---\n\n" + d3


def make(seed, n):
    r = R(seed, n)
    first = r.pick(FIRST)
    last = r.pick(LAST)
    if r.u(5) == 0:
        name = f"{first} {r.pick('ABCDEFGHJKLMNPRSTW')} {last}"
    else:
        name = f"{first} {last}"
    eye = "OD" if r.u(2) == 0 else "OS"
    if r.u(2) == 0:
        eye_t = eye
    else:
        eye_t = "right eye" if eye == "OD" else "left eye"
    sph = (r.u(81) - 48) / 4.0
    c = r.u(6)
    if c == 0:
        cyl = 0.0
    elif c == 1:
        cyl = (r.u(12) + 1) / 4.0
    else:
        cyl = -(r.u(16) + 1) / 4.0
    axis = r.u(180) + 1
    sc = (n + 3 * seed) % 6
    mv = float(r.pick(SPVD))
    if sc in (0, 2):
        tv = float(r.pick([v for v in SPVD if v != mv]))
    elif sc in (1, 5):
        tv = 0.0
    elif sc == 3:
        mv = 0.0
        tv = float(r.pick([12, 13, 14]))
    else:
        tv = mv
    add = None
    if r.u(2) == 0:
        add = f"+{(r.u(9) + 4) / 4.0:.2f}"
    ct = tv == 0
    f = {
        "name": name, "eye_t": eye_t, "sph": sgn(sph), "cyl": sgn(cyl), "ax": str(axis),
        "mv": num(mv), "tv": num(tv), "add": add, "va": r.pick(VA), "pd": str(58 + r.u(11)),
        "chart": str(10000 + r.u(89999)), "date": f"2024-{r.u(12) + 1:02d}-{r.u(28) + 1:02d}",
        "clinic": r.pick(CLINIC), "ct": ct, "tcm": mv == 0,
        "lens": r.pick(LENS_CL) if ct else r.pick(LENS_SPEC),
    }
    layout = (n + seed) % 3
    if layout == 0:
        text = lay_a(r, f)
    elif layout == 1:
        text = lay_b(r, f)
    else:
        text = lay_c(r, f)
    facts = {
        "patient_name": name,
        "eye": eye,
        "measured_sphere": float(sph),
        "measured_cylinder": float(cyl),
        "measured_axis": int(axis),
        "measured_vertex_mm": float(mv),
        "target_vertex_mm": float(tv),
    }
    return {"id": f"d-s{seed}-t823-{n:02d}", "sample_no": 823, "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    for n in range(a.per_task):
        print(json.dumps(make(a.seed, n)))


if __name__ == "__main__":
    main()
