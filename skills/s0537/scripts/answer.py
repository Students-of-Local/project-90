from __future__ import annotations


def answer(facts: dict) -> dict:
    aa = facts["aa_count"]
    ab = facts["ab_count"]
    bb = facts["bb_count"]
    n = aa + ab + bb
    p = (2 * aa + ab) / (2 * n)
    q = 1 - p
    exp = [n * p * p, 2 * n * p * q, n * q * q]
    obs = [aa, ab, bb]
    chi = 0.0
    for o, e in zip(obs, exp):
        if e > 0:
            chi += (o - e) ** 2 / e
    return {
        "locus": facts["locus"],
        "allele_a_frequency": p,
        "allele_b_frequency": q,
        "chi_square": chi,
        "degrees_of_freedom": 1,
        "equilibrium_rejected": "yes" if chi > 3.841 else "no",
    }
