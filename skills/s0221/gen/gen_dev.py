import argparse
import hashlib
import json

DEFICIENCY_CUES = {
    "design_deficiency": ["design deficiency", "flaw in control design", "inadequately designed"],
    "operating_ineffectiveness": ["operating ineffectiveness", "failure in control operation", "operating defect"],
    "documentation_gap": ["documentation gap", "missing evidence", "lack of documentation"],
    "segregation_of_duties": ["segregation of duties", "incompatible duties", "sod conflict"],
}

REMEDIATION_CUES = {
    "immediate_30_days": ["immediate 30 days", "within 30 days", "30-day corrective window"],
    "standard_60_days": ["standard 60 days", "within 60 days", "60-day corrective window"],
    "extended_90_days": ["extended 90 days", "within 90 days", "90-day corrective window"],
}

ENGAGEMENTS = [
    "Procure-to-Pay Internal Controls",
    "Fixed Assets Capitalization",
    "Order-to-Cash Cycle",
    "Inventory Valuation and Reserves",
    "Payroll and Benefits Processing",
    "Treasury Cash Management",
    "Financial Close and Consolidation",
    "Information Security Access Rights",
    "Travel and Entertainment Expense",
    "Revenue Recognition Standard 606",
    "Vendor Master File Administration",
    "Tax Provision Calculation"
]

DEFICIENCIES = [
    "design_deficiency",
    "operating_ineffectiveness",
    "documentation_gap",
    "segregation_of_duties",
]

REMEDIATIONS = [
    "immediate_30_days",
    "standard_60_days",
    "extended_90_days",
]

TEMPLATES = [
    "Audit Observation Summary:\nEngagement: {engagement}\nTracking Code: {audit_id}\nFinalized Date: {finding_date}\nRecorded balance: ${recorded:,.2f}. Verified audited amount: ${audited:,.2f}.\nInternal control observation classified as: {deficiency_cue}.\nRemediation deadline: {remediation_cue}.",
    "MEMORANDUM\nTo: Audit Committee\nFrom: Internal Audit Lead\nSubject: Finding for {audit_id} - {engagement}\nDate: {finding_date}\n\nDuring substantive testing, the recorded amount was {recorded:.2f} dollars, whereas the audited amount came to {audited:.2f} dollars. We noted a critical {deficiency_cue}. Management agreed to resolve this {remediation_cue}.",
    "Audit Findings Sheet [{audit_id}]\nProcess: {engagement}\nDate: {finding_date}\nTesting revealed a book recorded balance of ${recorded:,.2f} versus verified audited balance of ${audited:,.2f}. Control deficiency evaluation: identified {deficiency_cue}. Required action must be implemented {remediation_cue}.",
    "INTERNAL AUDIT REPORT EXCERPT\nFile: {audit_id}\nArea Tested: {engagement}\nDate of Finding: {finding_date}\n\nObservation: The ledger reflected a recorded amount of ${recorded:,.2f}, while testing determined the audited amount to be ${audited:,.2f}. The primary root cause was categorized as {deficiency_cue}. Corrective timeline: {remediation_cue}.",
    "INCIDENT LOG ENTRY\nID: {audit_id}\nEngagement Name: {engagement}\nFinalized: {finding_date}\nControl condition: {deficiency_cue}.\nTesting figures indicate recorded amount: {recorded:.2f} and audited amount: {audited:.2f}. Management corrective response required: {remediation_cue}.",
    "AUDIT WORKPAPER REFERENCE: {audit_id}\nUnit: {engagement}\nSign-off Date: {finding_date}\nControl issue: {deficiency_cue}.\nSubstantive sample balance: recorded amount of ${recorded:,.2f} against confirmed audited amount of ${audited:,.2f}. Recommended remediation schedule: {remediation_cue}."
]


def get_hash_int(seed, n, salt=""):
    h = hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest()
    return int(h, 16)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--per-task", type=int, default=10)
    args = parser.parse_args()

    sample_no = 221
    seed = args.seed
    n_cases = args.per_task

    for i in range(n_cases):
        case_id = f"d-s{seed}-t221-{i:02d}"
        h_val = get_hash_int(seed, i)

        engagement = ENGAGEMENTS[(h_val + i) % len(ENGAGEMENTS)]
        def_type = DEFICIENCIES[(h_val // 10) % len(DEFICIENCIES)]
        rem_type = REMEDIATIONS[(h_val // 100) % len(REMEDIATIONS)]
        template_idx = (h_val // 1000) % len(TEMPLATES)

        cue_idx_def = (h_val // 10000) % len(DEFICIENCY_CUES[def_type])
        cue_idx_rem = (h_val // 100000) % len(REMEDIATION_CUES[rem_type])
        def_cue = DEFICIENCY_CUES[def_type][cue_idx_def]
        rem_cue = REMEDIATION_CUES[rem_type][cue_idx_rem]

        audit_num = 100 + (h_val % 900)
        audit_id = f"AUD-2026-{audit_num}"

        month = 1 + ((h_val // 7) % 12)
        day = 1 + ((h_val // 13) % 28)
        finding_date = f"2026-{month:02d}-{day:02d}"

        # recorded and audited amounts
        # cover low variance (<10k), medium (10k-50k), high (>50k)
        variance_tier = i % 3
        base_amount = 50000.0 + float((h_val % 200000))
        if variance_tier == 0:
            # low
            delta = float((h_val % 8000) + 100) * (1 if (h_val % 2 == 0) else -1)
        elif variance_tier == 1:
            # medium
            delta = float((h_val % 35000) + 12000) * (1 if (h_val % 2 == 0) else -1)
        else:
            # high
            delta = float((h_val % 80000) + 55000) * (1 if (h_val % 2 == 0) else -1)

        recorded = round(base_amount, 2)
        audited = round(base_amount - delta, 2)
        if audited < 0:
            audited = round(base_amount + abs(delta), 2)

        input_text = TEMPLATES[template_idx].format(
            audit_id=audit_id,
            engagement=engagement,
            finding_date=finding_date,
            recorded=recorded,
            audited=audited,
            deficiency_cue=def_cue,
            remediation_cue=rem_cue,
        )

        facts = {
            "audit_id": audit_id,
            "engagement_name": engagement,
            "finding_date": finding_date,
            "recorded_amount": recorded,
            "audited_amount": audited,
            "control_deficiency_type": def_type,
            "remediation_window": rem_type,
        }

        row = {
            "id": case_id,
            "sample_no": sample_no,
            "input": input_text,
            "facts": facts,
        }
        print(json.dumps(row))


if __name__ == "__main__":
    main()
