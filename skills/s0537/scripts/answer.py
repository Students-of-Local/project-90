from __future__ import annotations

import math


def _chi2_1df(x: float) -> float:
    return math.erfc(math.sqrt(max(x, 0.0) / 2.0))


def answer(facts: dict) -> dict:
    ca = 2 * facts["case_hom_alt"] + facts["case_het"]
    cn = 2 * (facts["case_hom_ref"] + facts["case_het"] + facts["case_hom_alt"])
    ta = 2 * facts["control_hom_alt"] + facts["control_het"]
    tn = 2 * (facts["control_hom_ref"] + facts["control_het"] + facts["control_hom_alt"])
    maf_case = ca / cn
    maf_ctrl = ta / tn
    a = ca
    b = cn - ca
    c = ta
    d = tn - ta
    or_ = (a * d) / (b * c)
    se = math.sqrt(1 / a + 1 / b + 1 / c + 1 / d)
    lo = math.exp(math.log(or_) - 1.96 * se)
    hi = math.exp(math.log(or_) + 1.96 * se)
    n = a + b + c + d
    chi = n * (a * d - b * c) ** 2 / ((a + b) * (c + d) * (a + c) * (b + d))
    p = _chi2_1df(chi)
    return {
        "variant_id": facts["variant_id"],
        "minor_allele_freq_cases": round(maf_case, 4),
        "minor_allele_freq_controls": round(maf_ctrl, 4),
        "odds_ratio": round(or_, 4),
        "ci_lower": round(lo, 4),
        "ci_upper": round(hi, 4),
        "chi_square": round(chi, 4),
        "significant_at_0_05": "yes" if p < 0.05 else "no",
    }
