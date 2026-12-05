from __future__ import annotations

import math


def _alleles(g):
    return 2 * g["AA"] + g["Aa"], 2 * g["aa"] + g["Aa"]


def answer(facts):
    cA, ca = _alleles(facts["cases"])
    kA, ka = _alleles(facts["controls"])
    or_ = (cA * ka) / (ca * kA)
    se = math.sqrt(1 / cA + 1 / ca + 1 / kA + 1 / ka)
    lo = math.exp(math.log(or_) - 1.96 * se)
    hi = math.exp(math.log(or_) + 1.96 * se)

    g = facts["controls"] if facts["hwe_group"] == "controls" else facts["cases"]
    n = g["AA"] + g["Aa"] + g["aa"]
    p = (2 * g["AA"] + g["Aa"]) / (2 * n)
    q = 1 - p
    exp_aa, exp_het, exp_bb = n * p * p, 2 * n * p * q, n * q * q
    chi2 = 0.0
    for obs, exp in ((g["AA"], exp_aa), (g["Aa"], exp_het), (g["aa"], exp_bb)):
        if exp > 0:
            chi2 += (obs - exp) ** 2 / exp
    within = "yes" if chi2 < 3.841 else "no"

    return {
        "study": facts["study"],
        "allelic_odds_ratio": round(or_, 3),
        "ci_low": round(lo, 3),
        "ci_high": round(hi, 3),
        "hwe_p_value_within_limit": within,
    }
