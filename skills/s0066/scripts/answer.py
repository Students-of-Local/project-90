"""Answer key for s0066: compliance review of fund offering/marketing documents."""
from __future__ import annotations

TABLE = {
    "net_performance_with_periods": ("performance_presentation", "approve"),
    "gross_performance_only": ("performance_presentation", "revise"),
    "single_period_performance": ("performance_presentation", "revise"),
    "hypothetical_projection": ("performance_presentation", "revise"),
    "guarantee_language": ("prohibited_claims", "remove"),
    "sourced_claim": ("substantiation", "approve"),
    "unsourced_claim": ("substantiation", "revise"),
    "testimonial_disclosed": ("testimonials", "approve"),
    "testimonial_undisclosed": ("testimonials", "revise"),
    "risk_balanced": ("risk_disclosure", "approve"),
    "risk_downplayed": ("risk_disclosure", "revise"),
    "fees_complete": ("fees_disclosure", "approve"),
    "fees_incomplete": ("fees_disclosure", "revise"),
    "legend_present": ("investor_eligibility", "approve"),
    "legend_missing": ("investor_eligibility", "revise"),
    "section_present": ("required_sections", "approve"),
    "section_absent": ("required_sections", "add_section"),
}


def answer(facts):
    doc_type = facts["document_type"]
    audience = facts["audience"]
    findings = []
    for item in facts["items"]:
        feature = item["feature"]
        area, decision = TABLE[feature]
        if feature == "hypothetical_projection":
            decision = "remove" if audience == "retail" else "revise"
        if feature == "risk_downplayed":
            decision = "remove" if doc_type == "offering_document" else "revise"
        findings.append({"ref": item["ref"], "rule_area": area, "decision": decision})
    issues = sum(1 for f in findings if f["decision"] != "approve")
    removals = sum(1 for f in findings if f["decision"] == "remove")
    if removals > 0:
        overall = "do_not_release"
    elif issues > 0:
        overall = "release_after_changes"
    else:
        overall = "approve_for_release"
    return {
        "document_title": facts["document_title"],
        "document_type": doc_type,
        "audience": audience,
        "findings": findings,
        "issue_count": issues,
        "removal_count": removals,
        "overall": overall,
    }
