"""Answer key for family s0593: recommend acceptance or rejection of claims or settlements."""
from __future__ import annotations


def _met(req):
    if req["kind"] == "minimum_count":
        return req["record"] >= req["limit"]
    return req["record"] <= req["limit"]


def _effect(prec):
    if prec["comparison"] != "same_facts":
        return "not_controlling"
    if prec["holding"] == "allowed":
        return "supports_acceptance"
    return "supports_rejection"


def answer(facts):
    amount = int(facts["amount_at_issue"])
    cap = int(facts["award_cap"])
    pct = facts["floor_percent"]
    floor = int(round(cap * pct / 100.0))
    findings = [
        {"citation": r["citation"], "result": "met" if _met(r) else "not_met"}
        for r in facts["requirements"]
    ]
    effects = [
        {"citation": p["citation"], "effect": _effect(p)} for p in facts["precedents"]
    ]
    all_met = all(f["result"] == "met" for f in findings)
    rejecting = any(e["effect"] == "supports_rejection" for e in effects)
    within = amount <= cap
    floor_ok = amount >= floor
    consent = facts["consent_on_file"]
    matter = facts["matter_type"]
    if matter == "benefit_claim":
        if not all_met or rejecting:
            rec, amt = "reject", 0
        elif not within:
            rec, amt = "accept_reduced_to_cap", cap
        else:
            rec, amt = "accept", amount
    else:
        if all_met and not rejecting and consent == "yes" and within and floor_ok:
            rec, amt = "approve_settlement", amount
        else:
            rec, amt = "disapprove_settlement", 0
    return {
        "claim_number": facts["claim_number"],
        "matter_type": matter,
        "requirement_findings": findings,
        "precedent_effects": effects,
        "consent_on_file": consent,
        "within_cap": "yes" if within else "no",
        "meets_floor": "yes" if floor_ok else "no",
        "floor_amount": floor,
        "recommendation": rec,
        "recommended_amount": amt,
    }
