from fractions import Fraction
import math


def _r25(x):
    s = -1 if x < 0 else 1
    q = Fraction(math.floor(abs(x) * 4 + Fraction(1, 2)), 4)
    return s * q


def answer(facts):
    sph = Fraction(str(facts["sphere"]))
    cyl = Fraction(str(facts["cylinder"]))
    ax = int(facts["axis"])
    d = Fraction(str(facts["vertex_mm"])) / 1000
    if cyl > 0:
        sph = sph + cyl
        cyl = -cyl
        ax = ax - 90 if ax > 90 else ax + 90
    f1 = sph
    f2 = sph + cyl
    se = sph + cyl / 2
    if max(abs(f1), abs(f2)) >= 4:
        comp = "applied"
        c1 = _r25(f1 / (1 - d * f1))
        c2 = _r25(f2 / (1 - d * f2))
        cs = c1
        cc = c2 - c1
    else:
        comp = "not_needed"
        cs = sph
        cc = cyl
    return {
        "eye": facts["eye"],
        "minus_sphere": float(sph),
        "minus_cylinder": float(cyl),
        "minus_axis": ax,
        "spherical_equivalent": float(se),
        "compensation": comp,
        "contact_sphere": float(cs),
        "contact_cylinder": float(cc),
        "contact_axis": ax,
    }
