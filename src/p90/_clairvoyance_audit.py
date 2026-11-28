"""Audit correction tables for Clairvoyance Artisan Cards classification (post-5b968f6 audit).

Records:
1. Per-script revision provenance (`script_revised_after_failure` + note) for all 18 frozen baselines.
2. Strict `baseline_match` (`direct` vs `pattern_proxy`) + one-line reason for all 200 baseline-citing outcomes.
3. Re-triage of bounded combinatorial/classic-algorithm rows out of `needs_larger_model`.
4. Re-triage of structured-input deterministic/templating/lookup rows within `small_model_skill_or_tool`
   to `scriptable_candidate_unmeasured = True`.
"""
from __future__ import annotations

PRIOR_AUDIT_COMMIT = "5b968f6"
PRIOR_NO_LLM_COUNT = 200
VAL_SEED_PREFIX = "p90-clairvoyance-val-v1"

# Deterministic seed counter overrides (first counter in 0..2000 giving 35/35 distinct and 0 overlap with dev).
# Scripts not listed use counter 0 (p90-clairvoyance-val-v1:<baseline_id>).
# Note: wcag_html_audit cannot reach 0 overlap within 2000 counters because its frozen generator picks (fg, bg)
# from 3 fixed pairs per index i ((2/3)^35 ~ 7e-7); it stays at counter 0 with 11/35 overlap disclosed plainly.
VAL_SEED_COUNTERS: dict[str, int] = {
    "eligibility_dti_rules": 2,
    "rate_fee_calculator": 11,
    "tax_kpi_segment": 1182,
    "training_attendance_audit": 1,
}

# Exact provenance for all 18 frozen baseline scripts (docs/critiques/clairvoyance/baselines/*.py)
BASELINE_REVISION_PROVENANCE: dict[str, dict[str, object]] = {
    "calendar_slot_matcher": {
        "script_revised_after_failure": False,
        "revision_note": "Passed 35/35 on initial dev run and 35/35 on second-seed validation with no edits.",
    },
    "cpm_eta_pricing": {
        "script_revised_after_failure": False,
        "revision_note": "Passed 35/35 on initial dev run and 35/35 on second-seed validation with no edits.",
    },
    "deadline_obligation_tracker": {
        "script_revised_after_failure": False,
        "revision_note": "Passed 35/35 on initial dev run and 35/35 on second-seed validation with no edits.",
    },
    "eligibility_dti_rules": {
        "script_revised_after_failure": False,
        "revision_note": (
            "Passed 35/35 on initial dev run and 35/35 distinct non-overlapping second-seed instances "
            "(deterministic counter 2) with no script edits."
        ),
    },
    "healthcare_claim_edits": {
        "script_revised_after_failure": False,
        "revision_note": "Passed 35/35 on initial dev run and 35/35 on second-seed validation with no edits.",
    },
    "ledger_three_way_match": {
        "script_revised_after_failure": False,
        "revision_note": "Passed 35/35 on initial dev run and 35/35 on second-seed validation with no edits.",
    },
    "metadata_webvtt_ops": {
        "script_revised_after_failure": False,
        "revision_note": "Passed 35/35 on initial dev run and 35/35 on second-seed validation with no edits.",
    },
    "numeric_anomaly_detect": {
        "script_revised_after_failure": True,
        "revision_note": (
            "Failed 2/35 on initial dev run (z_threshold=2.5) and 1/35 after bumping z_threshold=3.5; "
            "synthetic inlier generator was then calibrated to evenly spaced inliers in [base_mean-2, base_mean+2] "
            "before passing 35/35 on dev seed and 35/35 on second-seed validation."
        ),
    },
    "payroll_overtime_calc": {
        "script_revised_after_failure": False,
        "revision_note": "Passed 35/35 on initial dev run and 35/35 on second-seed validation with no edits.",
    },
    "rate_fee_calculator": {
        "script_revised_after_failure": False,
        "revision_note": (
            "Generator edited once before any solver failure to fix a 34/35 duplicate dev input; "
            "0 solver failures on dev and second-seed validations."
        ),
    },
    "rbac_network_audit": {
        "script_revised_after_failure": False,
        "revision_note": "Passed 35/35 on initial dev run and 35/35 on second-seed validation with no edits.",
    },
    "record_clean_dedup": {
        "script_revised_after_failure": False,
        "revision_note": "Passed 35/35 on initial dev run and 35/35 on second-seed validation with no edits.",
    },
    "schedule_reminder_plan": {
        "script_revised_after_failure": False,
        "revision_note": "Passed 35/35 on initial dev run and 35/35 on second-seed validation with no edits.",
    },
    "tabular_schema_validate": {
        "script_revised_after_failure": False,
        "revision_note": "Passed 35/35 on initial dev run and 35/35 on second-seed validation with no edits.",
    },
    "tax_kpi_segment": {
        "script_revised_after_failure": False,
        "revision_note": "Passed 35/35 on initial dev run and 35/35 on second-seed validation with no edits.",
    },
    "training_attendance_audit": {
        "script_revised_after_failure": False,
        "revision_note": "Passed 35/35 on initial dev run and 35/35 on second-seed validation with no edits.",
    },
    "version_retention_index": {
        "script_revised_after_failure": False,
        "revision_note": "Passed 35/35 on initial dev run and 35/35 on second-seed validation with no edits.",
    },
    "wcag_html_audit": {
        "script_revised_after_failure": False,
        "revision_note": (
            "Generator edited once before any solver failure to make HTML headings/images distinct per instance "
            "(16/35 -> 35/35); 0 solver failures on dev and second-seed validations."
        ),
    },
}

# Strict direct vs pattern_proxy audit for all 200 outcomes citing one of the 18 baselines.
# Rule: "direct" ONLY when script generator + checker implement the same input->output transformation
# on the same kind of domain object as candidate_task; when in doubt, "pattern_proxy".
BASELINE_MATCH_AUDIT: dict[tuple[int, int], tuple[str, str]] = {
    # --- calendar_slot_matcher (6 direct, 7 pattern_proxy) ---
    (2, 1): ("direct", "Exact match: finds earliest conflict-free UTC meeting slot across multiple busy-interval calendars."),
    (4, 2): ("pattern_proxy", "Script matches raw UTC busy intervals without a visitor record or reception booking confirmation workflow."),
    (5, 1): ("direct", "Exact match: matches provider and client UTC busy-interval calendars to earliest free appointment slot."),
    (5, 3): ("pattern_proxy", "Script finds an initial free slot from static calendars; does not model cancellation/reschedule mutation events."),
    (13, 2): ("direct", "Exact match: finds earliest conflict-free UTC interview slot across candidate and panel busy-interval calendars."),
    (14, 2): ("direct", "Exact match: finds earliest conflict-free UTC interview slot across candidate and interviewer calendars."),
    (145, 1): ("pattern_proxy", "Dining reservations require party-size and table-capacity matching beyond generic person-calendar busy intervals."),
    (150, 2): ("pattern_proxy", "Room inspection scheduling depends on housekeeping room-state completion events rather than meeting calendars."),
    (152, 1): ("pattern_proxy", "Airline passenger rebooking involves seat inventory, fare/connection rules, and itineraries rather than meeting calendars."),
    (153, 2): ("pattern_proxy", "Fleet driver job dispatch involves vehicle capacity, locations, and routing rather than generic calendar free-slot search."),
    (156, 2): ("direct", "Exact match: matches prospective tenant and leasing-agent UTC calendars to earliest conflict-free tour slot."),
    (163, 2): ("pattern_proxy", "Script finds a free meeting slot rather than returning overlapping rail track-occupancy conflict intervals."),
    (185, 1): ("direct", "Exact match: finds earliest conflict-free UTC court hearing slot across courtroom and judge busy-interval calendars."),

    # --- cpm_eta_pricing (2 direct, 9 pattern_proxy) ---
    (85, 3): ("pattern_proxy", "Script models a construction task DAG bundled with material BOM pricing rather than manufacturing station bottlenecks."),
    (90, 1): ("pattern_proxy", "Script bundles a construction task DAG with fixed 3-material BOM pricing rather than standalone civil quantity takeoffs."),
    (91, 2): ("direct", "Exact match: prices a structured construction BOM (steel/concrete/wire) against a unit-price table to cent-exact total."),
    (92, 1): ("pattern_proxy", "Script outputs critical-path nodes and total duration rather than a full topological ordering of all tasks."),
    (92, 2): ("direct", "Exact match: computes construction project duration and critical-path node IDs from a structured task DAG."),
    (153, 3): ("pattern_proxy", "Script computes construction CPM duration and BOM cost rather than fleet delivery leg ETAs."),
    (158, 2): ("pattern_proxy", "Script outputs total DAG duration rather than per-cue start/end timestamps for an event run sheet."),
    (159, 1): ("pattern_proxy", "Script outputs total DAG duration rather than cumulative wedding-day start/end timeline slots."),
    (168, 2): ("pattern_proxy", "Script models construction CPM + BOM cost rather than multi-leg logistics shipment ETAs."),
    (172, 2): ("pattern_proxy", "Script tests a single construction CPM+BOM bundle, not multi-supplier BOM quote comparison and approval."),
    (173, 2): ("pattern_proxy", "Script computes a single BOM total without benchmark-price variance calculation across vendor quotes."),

    # --- deadline_obligation_tracker (7 direct, 9 pattern_proxy) ---
    (8, 3): ("direct", "Exact match: buckets dated action items with completion flags against as_of and window_days into overdue/due_soon/ok."),
    (40, 2): ("direct", "Exact match: script directly models OBL-* contract obligation due dates bucketed into overdue, due_soon, and ok."),
    (62, 2): ("pattern_proxy", "Backup retention audits snapshot timestamps and retention policies rather than future due dates with completed flags."),
    (65, 1): ("pattern_proxy", "Database backup recency/retention audit differs from future due-date obligation bucketing."),
    (78, 2): ("direct", "Exact match: buckets software license expiration due dates against as_of and renewal window into overdue/due_soon/ok."),
    (78, 3): ("pattern_proxy", "Candidate task builds a hardware refresh dispatch schedule from warranty offsets, not overdue/due_soon/ok buckets."),
    (93, 3): ("pattern_proxy", "Two-week construction look-ahead filters master-schedule activity ranges rather than obligation expiry buckets."),
    (100, 1): ("direct", "Exact match: buckets environmental permit expiration dates against as_of and window into overdue/due_soon/ok."),
    (100, 2): ("direct", "Exact match: buckets regulatory filing deadlines with completion status into overdue/due_soon/ok."),
    (112, 1): ("pattern_proxy", "Patient clinical referrals involve referral status and clinical urgency beyond generic OBL-* due-date buckets."),
    (114, 1): ("pattern_proxy", "Clinical-trial protocol visits use bilateral [target-delta, target+delta] windows rather than single due_date buckets."),
    (172, 3): ("direct", "Exact match: buckets vendor contract renewal dates against as_of and alert window into overdue/due_soon/ok."),
    (184, 2): ("direct", "Exact match: buckets license renewal due dates against as_of and renewal window into overdue/due_soon/ok."),
    (188, 3): ("pattern_proxy", "Social-work mandatory case follow-ups involve case-status rules and contact types beyond generic OBL-* buckets."),
    (193, 3): ("pattern_proxy", "Legislative bill tracking involves bill stages, hearings, and amendments beyond generic OBL-* due-date buckets."),
    (200, 3): ("pattern_proxy", "AI governance control reviews involve control-framework status beyond generic OBL-* contract/permit expiry buckets."),

    # --- eligibility_dti_rules (2 direct, 13 pattern_proxy) ---
    (12, 2): ("pattern_proxy", "Script tests residential mortgage DTI/LTV/credit-score cutoffs, not employee benefits plan eligibility rules."),
    (31, 3): ("pattern_proxy", "Script tests mortgage DTI/LTV/credit-score cutoffs, not treasury counterparty, duration, or rating limits."),
    (32, 2): ("pattern_proxy", "General/corporate credit risk scoring uses broader borrower ratios than residential mortgage DTI/LTV/credit cutoffs."),
    (33, 2): ("direct", "Exact match: computes borrower DTI and LTV ratios and evaluates underwriting affordability cutoffs."),
    (34, 2): ("direct", "Exact match: checks mortgage DTI, LTV, and credit score against agency guideline thresholds."),
    (35, 2): ("pattern_proxy", "Script tests mortgage DTI/LTV/credit cutoffs, not insurance policy coverage limits and exclusions."),
    (36, 1): ("pattern_proxy", "Script tests mortgage DTI/LTV/credit cutoffs, not insurance underwriting application risk tables."),
    (97, 3): ("pattern_proxy", "Script tests mortgage DTI/LTV/credit cutoffs, not energy-trading position exposure limits."),
    (103, 3): ("pattern_proxy", "Script tests mortgage DTI/LTV/credit cutoffs, not healthcare payer eligibility and claim-coverage rules."),
    (124, 3): ("pattern_proxy", "Script tests mortgage DTI/LTV/credit cutoffs, not student GPA/attendance early-alert thresholds."),
    (151, 3): ("pattern_proxy", "Script tests mortgage DTI/LTV/credit cutoffs, not corporate travel booking policy rules."),
    (156, 1): ("pattern_proxy", "Rental qualification checks income-to-rent ratio without mortgage LTV or property valuation."),
    (181, 1): ("pattern_proxy", "Script tests mortgage DTI/LTV/credit cutoffs, not statutory household-income and asset benefits eligibility."),
    (184, 1): ("pattern_proxy", "Script tests mortgage DTI/LTV/credit cutoffs, not licensee exam-score and CE-credit qualifications."),
    (189, 1): ("pattern_proxy", "Housing-assistance eligibility checks household income/rent thresholds rather than mortgage LTV/credit cutoffs."),

    # --- healthcare_claim_edits (4 direct, 1 pattern_proxy) ---
    (102, 2): ("direct", "Exact match: validates CMS NPI Luhn check digits and 10-to-11 FDA NDC formatting on healthcare claim identifiers."),
    (103, 1): ("direct", "Exact match: validates CMS NPI Luhn check digits and 11-digit FDA NDC normalization prior to claim submission."),
    (108, 1): ("direct", "Exact match: checks structured patient medication list against a deterministic drug-drug interaction pair table."),
    (109, 3): ("direct", "Exact match: normalizes 10-digit hyphenated FDA NDCs to 11-digit 5-4-2 format and checks CMS NPI digits."),
    (146, 2): ("pattern_proxy", "Script tests healthcare NPI Luhn, NDC normalization, and two-pair Rx interactions, not dish ingredients vs. allergens."),

    # --- ledger_three_way_match (1 direct, 8 pattern_proxy) ---
    (21, 1): ("direct", "Exact match: performs 3-way match of AP invoice, PO, and receiving report (qty, unit price, total) and variance."),
    (21, 3): ("pattern_proxy", "Script bundles Net-N due date inside an AP 3-way PO/receipt match rather than testing standalone payment-batch scheduling."),
    (22, 1): ("pattern_proxy", "Script tests AP 3-way PO/receipt match, not AR customer invoice generation from billing line items."),
    (22, 2): ("pattern_proxy", "Script tests AP 3-way PO/receipt match, not AR customer payment posting against open invoice balances."),
    (22, 3): ("pattern_proxy", "Script tests AP 3-way PO/receipt match, not multi-invoice AR ledger balance reconciliation."),
    (23, 2): ("pattern_proxy", "Script tests AP 3-way PO/receipt match, not general-ledger debit/credit trial-balance reconciliation."),
    (30, 2): ("pattern_proxy", "Script tests AP 3-way PO/receipt match, not multi-line FP&A plan-vs-actual budget variance."),
    (158, 1): ("pattern_proxy", "Script tests AP 3-way PO/receipt match, not event vendor quote vs. budget line-item tracking."),
    (190, 2): ("pattern_proxy", "Script tests AP 3-way PO/receipt match, not nonprofit grant budget vs. actual expenditure tracking."),

    # --- metadata_webvtt_ops (3 direct, 10 pattern_proxy) ---
    (59, 2): ("direct", "Exact match: formats start/end millisecond offsets into strict W3C WebVTT cue timestamp lines."),
    (62, 1): ("direct", "Exact match: computes fleet host patch-compliance percentage from hosts_patched and hosts_total."),
    (67, 2): ("pattern_proxy", "Script computes host patch percentage rather than QA regression suite pass/fail release thresholds."),
    (109, 2): ("pattern_proxy", "Generic SKU reorder check does not model pharmacy NDC, lot/expiry, or controlled-substance inventory rules."),
    (127, 2): ("pattern_proxy", "Script only validates an ISBN-13 check digit; does not clean or deduplicate catalog metadata records."),
    (132, 3): ("pattern_proxy", "Script formats a single cue timestamp string, not a full multi-cue WebVTT caption file with text and variants."),
    (136, 3): ("pattern_proxy", "Script checks ISBN-13 (books), not audio ISRC codes, track durations, or Dublin Core audio metadata."),
    (140, 2): ("pattern_proxy", "Script checks ISBN-13 only; does not validate ISSN check digits or Dublin Core archival holding fields."),
    (142, 1): ("direct", "Exact match: compares structured SKU on_hand counts against reorder_point to produce sorted reorder_skus."),
    (148, 3): ("pattern_proxy", "Kitchen perishable ingredient par-level ordering differs from generic static SKU reorder threshold checks."),
    (150, 3): ("pattern_proxy", "Housekeeping linen/amenity closet replenishment uses generic SKU reorder check as pattern proxy only."),
    (171, 2): ("pattern_proxy", "Supply-chain safety-stock and lead-time planning is broader than a static on_hand < reorder_point check."),
    (198, 2): ("pattern_proxy", "Emergency shelter/supply resource tracking is a different domain object from generic retail SKU reorder points."),

    # --- numeric_anomaly_detect (4 direct, 15 pattern_proxy) ---
    (1, 3): ("direct", "Exact match: flags statistical outliers in a univariate structured numeric table exceeding robust z-score threshold."),
    (24, 3): ("direct", "Exact match: flags numeric expense-amount outliers exceeding robust z-score threshold in a structured table."),
    (28, 2): ("direct", "Exact match: flags numeric journal-entry amount anomalies exceeding modified z-score threshold."),
    (38, 1): ("pattern_proxy", "Script outputs an unweighted set of univariate outlier IDs, not a prioritized multi-signal fraud risk ranking."),
    (70, 3): ("pattern_proxy", "Candidate task requires both numeric anomalies and duplicate-key detection; script checks only univariate outliers."),
    (72, 3): ("direct", "Exact match: triggers deterministic modified z-score anomaly alerts on a structured univariate KPI series."),
    (82, 2): ("pattern_proxy", "Industrial SPC drift detection uses control-chart rules (CUSUM/EWMA/run rules) rather than static batch MAD z-score."),
    (86, 1): ("pattern_proxy", "Multi-channel process-sensor time-series analysis differs from static univariate {id, value} batch outlier flagging."),
    (88, 3): ("pattern_proxy", "Mechanical test-rig tolerance checks compare readings against spec limits, not population median/MAD outliers."),
    (98, 2): ("pattern_proxy", "Power-grid voltage/frequency telemetry involves multi-signal operational bounds rather than static univariate MAD z-score."),
    (115, 2): ("pattern_proxy", "Candidate task checks both outliers and duplicate subject entries across clinical site logs; script checks neither duplicates nor clinical schemas."),
    (118, 1): ("pattern_proxy", "Epidemiological surveillance spike detection uses temporal baseline incidence models rather than static batch MAD z-score."),
    (142, 3): ("pattern_proxy", "Inventory cycle-count discrepancies compare physical vs. book counts rather than population MAD z-score outliers."),
    (160, 3): ("pattern_proxy", "Casino betting/cash-out fraud screening involves player/session context rather than generic univariate batch z-score."),
    (175, 2): ("pattern_proxy", "Soil moisture/nutrient checks compare against agronomic target ranges rather than batch population MAD z-score."),
    (176, 1): ("pattern_proxy", "Herd health/feed-intake monitoring tracks longitudinal per-animal changes rather than static batch MAD z-score."),
    (179, 2): ("pattern_proxy", "Mining shift tonnage monitoring tracks operational production targets rather than generic univariate MAD z-score."),
    (180, 1): ("pattern_proxy", "Geochemical assays are multi-element compositional tables (and imagery is unstructured), not univariate {id, value} lists."),
    (182, 2): ("pattern_proxy", "Tax return anomaly screening operates on multi-field stratified returns rather than a single univariate column."),

    # --- payroll_overtime_calc (2 direct, 2 pattern_proxy) ---
    (11, 1): ("direct", "Exact match: computes weekly regular hours, FLSA 1.5x overtime, cent-exact gross pay, and remaining PTO from timecard JSON."),
    (18, 1): ("pattern_proxy", "Candidate task reconciles raw daily punch/timecard entries; script sums 5 pre-aggregated floats inside a payroll bundle."),
    (18, 2): ("pattern_proxy", "Script bundles a single pto_start - pto_used subtraction inside a weekly payroll/overtime run rather than standalone leave tracking."),
    (18, 3): ("direct", "Exact match: applies FLSA 29 CFR Part 778 weekly 1.5x overtime over 40 hours to compute cent-exact gross pay."),

    # --- rate_fee_calculator (3 direct, 3 pattern_proxy) ---
    (25, 1): ("direct", "Exact match: generates cent-exact customer bill totals from base_fee, usage units, and progressive tiered rate table."),
    (25, 2): ("direct", "Exact match: applies progressive tiered rate tables to structured metered usage units."),
    (35, 3): ("pattern_proxy", "Insurance claim payout (claimed minus deductible capped at policy limit) is a different formula and domain object."),
    (141, 2): ("pattern_proxy", "POS checkout (multi-item subtotal, tax, discount, change due) is a different schema and operation from tiered rate billing."),
    (167, 2): ("pattern_proxy", "Customs ad-valorem duty depends on HTSUS tariff classification and valuation rules rather than metered usage tiers."),
    (183, 3): ("direct", "Exact match: computes statutory permit fees from base_fee, valuation/units, and progressive tiered fee schedule."),

    # --- rbac_network_audit (5 direct, 3 pattern_proxy) ---
    (19, 2): ("direct", "Exact match: validates a structured employee access request against allowed roles, SoD conflicts, and IPv4 CIDR allowlist."),
    (61, 1): ("direct", "Exact match: validates an IT access ticket JSON against allowed roles, SoD conflicts, and CIDR allowlist."),
    (64, 1): ("pattern_proxy", "Network device/firewall configuration auditing is broader than single-user RBAC plus single-IPv4 CIDR containment."),
    (75, 1): ("pattern_proxy", "Multi-source security alert correlation and anomaly scoring is not implemented by single-record RBAC + CIDR checks."),
    (77, 1): ("direct", "Exact match: validates account provisioning requests against allowed role catalog, SoD rules, and CIDR allowlist."),
    (77, 2): ("direct", "Exact match: audits structured user-role assignments for segregation-of-duties (SoD) conflicts."),
    (77, 3): ("direct", "Exact match: enforces deterministic RBAC, SoD, and IP-allowlist policy rules across structured identity records."),
    (195, 2): ("pattern_proxy", "Compliance evidence testing spans diverse control families beyond single-record RBAC + IPv4 CIDR rules."),

    # --- record_clean_dedup (2 direct, 5 pattern_proxy) ---
    (1, 2): ("direct", "Exact match: normalizes whitespace, casing, numeric precision, and deduplicates generic {key, email, amount} records."),
    (24, 2): ("direct", "Exact match: detects exact duplicate expense records by canonical {key, email, amount} fields and reports duplicate count."),
    (78, 1): ("pattern_proxy", "IT hardware asset records use serial numbers, MAC addresses, and asset tags rather than {key, email, amount}."),
    (117, 2): ("pattern_proxy", "LIMS sample chain-of-custody logs track sample barcodes and custody transfers rather than {key, email, amount}."),
    (126, 3): ("pattern_proxy", "Student academic records have enrollment/grade schemas rather than {key, email, amount}."),
    (176, 3): ("pattern_proxy", "Livestock ear-tag/lot traceability logs have movement and regulatory schemas rather than {key, email, amount}."),
    (186, 1): ("pattern_proxy", "Police incident entity-linkage graphs differ from flat {key, email, amount} exact-key deduplication."),

    # --- schedule_reminder_plan (8 direct, 11 pattern_proxy) ---
    (5, 2): ("direct", "Exact match: generates sorted appointment reminder dispatch dates to a recipient from due_date and offsets_days."),
    (14, 3): ("pattern_proxy", "Candidate status updates trigger on recruiting stage transitions rather than fixed pre-due-date reminder offsets."),
    (17, 3): ("direct", "Exact match: generates upcoming training-deadline reminder dispatches from due_date, as_of, and offsets_days."),
    (26, 1): ("pattern_proxy", "Collections reminders run post-due-date escalation cadences (+days), whereas script only computes pre-due-date (-days)."),
    (40, 3): ("direct", "Exact match: generates contract renewal-notice trigger dates from expiration due_date and notice-window offsets."),
    (44, 2): ("direct", "Exact match: schedules onboarding milestone reminder nudges from due_date and offsets_days."),
    (46, 3): ("pattern_proxy", "Sales follow-up cadences step forward from last-contact date (+offsets) rather than backward before a due_date."),
    (51, 1): ("pattern_proxy", "Social-media post publishing uses multi-channel timestamp calendars rather than recipient email pre-due-date reminders."),
    (55, 2): ("pattern_proxy", "Lifecycle email journeys step forward from signup triggers with branching rather than pre-due-date reminders."),
    (84, 3): ("pattern_proxy", "Preventive maintenance schedules recurring equipment work-order intervals rather than single-due-date email reminders."),
    (101, 2): ("direct", "Exact match: generates medical visit appointment reminder dispatches from visit due_date and offsets_days."),
    (120, 1): ("direct", "Exact match: generates therapy appointment reminder dispatches from session due_date and offsets_days."),
    (125, 2): ("pattern_proxy", "Admissions decision notifications trigger on decision-state events rather than pre-due-date reminder offsets."),
    (152, 2): ("pattern_proxy", "Flight-status notifications operate on minute-level UTC timestamps and live delays rather than date-level due_date offsets."),
    (154, 3): ("pattern_proxy", "Real-estate lead follow-ups step forward from inquiry date (+offsets) rather than backward before a due_date."),
    (155, 1): ("direct", "Exact match: schedules monthly rent reminder dispatches from rent due_date and offsets_days."),
    (162, 3): ("pattern_proxy", "Delivery customer notices trigger on real-time ETA timestamps and stop events rather than date-level due_date offsets."),
    (168, 3): ("pattern_proxy", "Logistics shipment updates trigger on transit milestones and live ETAs rather than static pre-due-date reminders."),
    (184, 3): ("direct", "Exact match: generates license expiration notice dispatch dates from expiry due_date and statutory offsets_days."),

    # --- tabular_schema_validate (2 direct, 23 pattern_proxy) ---
    (1, 1): ("direct", "Exact match: validates generic form-submission JSON records against required-field, email, non-negative amount, and enum rules."),
    (6, 2): ("pattern_proxy", "Controlled document metadata requires doc-control fields (doc ID, revision, approval state) not in {id, email, amount, status}."),
    (13, 1): ("pattern_proxy", "Candidate onboarding packets check required HR document lists and identifiers beyond {id, email, amount, status}."),
    (28, 1): ("pattern_proxy", "Audit population tests run across multi-record accounting tables with financial rules beyond single-record {id, email, amount, status}."),
    (33, 1): ("pattern_proxy", "Loan application packages require borrower/income/asset/collateral checklists not modeled by {id, email, amount, status}."),
    (36, 2): ("pattern_proxy", "Insurance underwriting submissions require policy/exposure/loss-history fields not in {id, email, amount, status}."),
    (49, 3): ("pattern_proxy", "Schema.org Product validation checks SKU, price, image alt, and category rather than {id, email, amount, status}."),
    (70, 2): ("direct", "Exact match: validates generic incoming structured dataset records against required-field, type, range, and enum rules."),
    (87, 3): ("pattern_proxy", "CAD title-block/layer standards checks validate drawing metadata not modeled by {id, email, amount, status}."),
    (94, 2): ("pattern_proxy", "Building-inspection checklists validate code-item pass/fail structures rather than {id, email, amount, status}."),
    (103, 2): ("pattern_proxy", "Healthcare claim records require ICD-10/CPT/NPI/payer fields rather than generic {id, email, amount, status}."),
    (105, 3): ("pattern_proxy", "Clinical note sign-off checks encounter/attestation/SOAP sections rather than {id, email, amount, status}."),
    (114, 2): ("pattern_proxy", "Clinical-trial eCRF checks validate clinical range edits and visit logic rather than {id, email, amount, status}."),
    (115, 1): ("pattern_proxy", "Site eCRF review requires multi-form clinical consistency rules rather than single-record {id, email, amount, status}."),
    (125, 1): ("pattern_proxy", "Admissions document checks verify transcripts, test scores, and packets rather than {id, email, amount, status}."),
    (129, 2): ("pattern_proxy", "Grant RFP compliance checks page limits, budget caps, and mandatory attachments rather than {id, email, amount, status}."),
    (135, 3): ("pattern_proxy", "Photo-gallery manifests validate filenames, pixel resolutions, and delivery URLs rather than {id, email, amount, status}."),
    (149, 1): ("pattern_proxy", "Hotel pre-arrival check-in validates stay dates, room type, and guest ID fields rather than {id, email, amount, status}."),
    (166, 2): ("pattern_proxy", "Shipping document checks validate commercial invoice, packing list, country, and weight rather than {id, email, amount, status}."),
    (172, 1): ("pattern_proxy", "Purchase requisitions require cost-center, vendor, and line-item fields beyond generic {id, email, amount, status}."),
    (177, 3): ("pattern_proxy", "Fisheries catch-log validation checks species codes, haul weights, and coordinates rather than {id, email, amount, status}."),
    (183, 2): ("pattern_proxy", "Permit applications require parcel, work-type, and valuation schemas beyond generic {id, email, amount, status}."),
    (185, 2): ("pattern_proxy", "Electronic court filings validate docket numbers, party roles, and statutory fees rather than {id, email, amount, status}."),
    (189, 2): ("pattern_proxy", "Housing-application verification checks income/residency verification documents rather than {id, email, amount, status}."),
    (200, 1): ("pattern_proxy", "NIST AI RMF model-inventory records require model ID, version, license, and owner fields rather than {id, email, amount, status}."),

    # --- tax_kpi_segment (3 direct, 9 pattern_proxy) ---
    (11, 3): ("pattern_proxy", "Payroll tax withholding/filing reconciliation differs from individual income tax bracket + W-2 sum checking."),
    (27, 2): ("direct", "Exact match: computes progressive statutory tax_owed from structured W-2 amounts, standard deduction, and brackets."),
    (51, 3): ("pattern_proxy", "Script does not aggregate campaign impressions, clicks, or CTR by channel."),
    (55, 1): ("direct", "Exact match: filters structured {id, region, spend} contact records by region and min_spend into sorted segment_ids."),
    (143, 1): ("pattern_proxy", "Script does not aggregate store sales and staffing hours by shift or region."),
    (154, 2): ("pattern_proxy", "Script filters {region, spend} contacts, not MLS comparable-sales tables by neighborhood, sq-ft, and recency."),
    (157, 1): ("pattern_proxy", "Script filters {region, spend} contacts, not comparable property sales by price/size ranges."),
    (160, 2): ("pattern_proxy", "Multi-tier player loyalty classification differs from binary single-region/min-spend contact filtering."),
    (182, 1): ("direct", "Exact match: cross-checks reported_income against summed w2_amounts (w2_mismatch) and computes progressive tax_owed."),
    (190, 1): ("pattern_proxy", "Script does not aggregate nonprofit program participant outcomes into grant metrics."),
    (191, 1): ("pattern_proxy", "Donor gift segmentation is a distinct domain object from commercial contact spend bundled inside a tax script."),
    (199, 1): ("pattern_proxy", "Community outreach engagement segmentation differs from commercial {region, spend} contact filtering."),

    # --- training_attendance_audit (2 direct, 7 pattern_proxy) ---
    (17, 1): ("direct", "Exact match: compares learner completed_courses against required_courses to compute missing_courses."),
    (17, 2): ("direct", "Exact match: computes learner completion_pct and compliant boolean against required-course min_pct threshold."),
    (44, 1): ("pattern_proxy", "Script audits employee compliance courses (EMP-*, COMP-104), not customer onboarding setup checklists."),
    (112, 2): ("pattern_proxy", "Clinical preventive-care gaps depend on patient age/sex/guideline intervals rather than employee course sets."),
    (122, 3): ("pattern_proxy", "Student attendance tracks dated class-session rosters rather than required-course completion for one employee."),
    (124, 1): ("pattern_proxy", "Academic degree progress involves credit hours, electives, and major rules beyond flat corporate course completion."),
    (126, 1): ("pattern_proxy", "Course enrollment checks prerequisite trees/co-requisites rather than flat corporate compliance course percentages."),
    (126, 2): ("pattern_proxy", "Script does not assemble term grade records or GPA into an academic transcript."),
    (199, 3): ("pattern_proxy", "Community event RSVP/turnout aggregation differs from individual employee required-course completion."),

    # --- version_retention_index (2 direct, 3 pattern_proxy) ---
    (6, 1): ("direct", "Exact match: sorts controlled document versions by SemVer 2.0.0 precedence and flags expired retention records."),
    (7, 1): ("direct", "Exact match: indexes structured records by SemVer version and computes retention expiration flags against as_of."),
    (7, 3): ("pattern_proxy", "Candidate task checks both retention expiration and missing compliance metadata; script checks retention expiry only."),
    (87, 2): ("pattern_proxy", "CAD drawing revisions use engineering revision letters and superseded-state rules rather than SemVer retention years."),
    (113, 3): ("pattern_proxy", "EHR data quality audits check missing fields and duplicates in addition to retention, which this script omits."),

    # --- wcag_html_audit (3 direct, 1 pattern_proxy) ---
    (54, 1): ("pattern_proxy", "Technical SEO page audits require title, meta, canonical, and crawl checks beyond static WCAG alt/heading/contrast."),
    (123, 3): ("direct", "Exact match: audits course HTML pages for WCAG 2.2 static accessibility checks (img alt, heading order, AA contrast)."),
    (139, 3): ("direct", "Exact match: runs deterministic W3C WCAG 2.2 static HTML checks (img alt, heading order, AA 4.5:1 sRGB contrast)."),
    (197, 1): ("direct", "Exact match: runs deterministic W3C WCAG 2.2 static HTML accessibility checks (alt, heading skips, AA contrast)."),
}

# Audit Pass B: outcomes moved out of needs_larger_model -> small_model_skill_or_tool (scriptable_candidate_unmeasured=True)
# because structured input + bounded combinatorial/optimization/classic-algorithm solver applies.
RETRIAGED_FROM_NEEDS_LARGER_MODEL: dict[tuple[int, int], str] = {
    (20, 3): "Structured shift/headcount/rest constraints are solvable by a classic bounded ILP/CP-SAT or backtracking scheduler.",
    (85, 1): "Structured station cycle times and routing probabilities are solvable by a classic seeded discrete-event simulation engine.",
    (89, 1): "PCB netlist design-rule and electrical-rule checks (DRC/ERC) are classic deterministic graph/geometry EDA checks.",
    (90, 2): "Building-code load-combination verification is deterministic arithmetic and threshold checking over structured load inputs.",
    (96, 1): "Allocating workers across warehouse zones under headcount/zone caps is a classic bounded LP/ILP or greedy allocation solver.",
    (150, 1): "Assigning dirty rooms under room-credit caps and floor constraints is a classic bounded bin-packing/assignment solver.",
    (153, 1): "Bounded multi-stop vehicle routing with capacities and time windows (VRPTW) is solvable by classic routing/branch-and-bound solvers.",
    (163, 1): "Conflict-free multi-train routing across single-track sidings is a classic bounded interval-scheduling / MIP dispatching solver.",
    (168, 1): "Selecting optimal carrier and multi-leg route under cost/time/capacity bounds is a classic shortest-path / min-cost flow solver.",
    (169, 3): "Shortest aisle-picking order over a bounded bin-coordinate list is a classic bounded TSP / DP / warehouse routing solver.",
}

# Audit Pass B: outcomes originally in small_model_skill_or_tool with scriptable_candidate_unmeasured=False
# that have structured input and a deterministic filter/lookup/arithmetic/templating/sorting solution.
RETRIAGED_SMALL_TO_UNMEASURED_SCRIPTABLE: dict[tuple[int, int], str] = {
    (2, 2): "Structured meeting notes JSON (attendees, decisions, due dates) can be rendered into a follow-up email via deterministic templating.",
    (10, 3): "Structured facility ticket records can be grouped and counted by category into a digest JSON by a plain script.",
    (16, 2): "Normalizing structured candidate resume JSONs into a fixed-column comparison JSON table is deterministic schema projection.",
    (23, 3): "Assembling a close-review exception summary JSON from flagged structured ledger variances is deterministic aggregation/templating.",
    (30, 3): "Generating threshold-grounded variance commentary bullets strictly from a structured plan-vs-actual table is deterministic templating.",
    (37, 3): "Rendering actuarial projection documentation tables from structured model output JSON is deterministic templating.",
    (38, 2): "Linking records sharing exact emails, phones, or addresses across a structured case packet is deterministic connected-components graph search.",
    (39, 3): "Populating a routine court-filing template from structured case-fact JSON is deterministic template substitution.",
    (41, 2): "Selecting and formatting a matching troubleshooting fix from a KB JSON for an already-classified issue ID is deterministic lookup + templating.",
    (42, 3): "Formatting a step-by-step fix reply strictly from a retrieved structured KB article JSON is deterministic templating.",
    (43, 1): "Summarizing a structured account usage/ticket JSON snapshot with exact metrics is deterministic aggregation + templating.",
    (43, 3): "Compiling a structured renewal brief JSON from structured contract terms, usage metrics, and open tickets is deterministic assembly.",
    (47, 3): "Populating a structured renewal order form JSON from contract terms and an approved uplift rate is deterministic arithmetic + templating.",
    (72, 2): "Generating structured metric summary bullets strictly from a bounded BI table JSON is deterministic threshold templating.",
    (79, 1): "Grouping a Conventional-Commit-formatted git log into structured release notes is deterministic regex parsing and Markdown rendering.",
    (80, 3): "Generating a stakeholder status update JSON strictly from a structured sprint-completion table is deterministic aggregation/templating.",
    (84, 2): "Retrieving matching diagnostic checklist steps from a structured equipment manual JSON given fault codes is deterministic lookup.",
    (104, 3): "Generating a neutral clinician clarification query from structured flagged documentation gap codes is deterministic templating.",
    (121, 3): "Formatting a structured lesson outline JSON into fixed-constraint handout/checklist items is deterministic templating.",
    (122, 2): "Generating parameterized math/syntax practice exercises with deterministic answer keys is a classic procedural generator.",
    (130, 1): "Flagging banned phrases, passive-regex patterns, capitalization, and punctuation rules is deterministic rule/regex checking.",
    (155, 3): "Rendering a templated tenant maintenance-status update JSON strictly from structured work-order status fields is deterministic templating.",
    (156, 3): "Populating a residential lease template from structured tenant, unit, rent, and term fields is deterministic template substitution.",
    (159, 2): "Comparing structured vendor quote tables on exact price and included deliverables is deterministic normalization and diffing.",
    (187, 3): "Mapping structured caller symptom/hazard tags to a closed dispatch protocol card ID is deterministic decision-table lookup.",
    (188, 2): "Matching structured client needs/eligibility tags against a structured community-services directory JSON is deterministic filtering.",
    (190, 3): "Populating a structured funder progress-report JSON from bounded structured metric and budget tables is deterministic templating.",
    (192, 1): "Searching a bounded corpus of legislative texts for explicit statutory keywords and extracting citations is deterministic keyword search.",
    (193, 2): "Selecting and populating an approved response template for an already-classified constituent issue is deterministic lookup + templating.",
    (195, 3): "Compiling a compliance-assessment summary JSON strictly from structured control test-result JSON is deterministic rollup/templating.",
    (196, 1): "Searching a bounded email/log archive for specified exact entities, dates, and keywords is deterministic filtering/indexing.",
    (196, 2): "Ordering bounded timestamped investigation records into a strictly chronological timeline JSON is deterministic timestamp sorting.",
    (198, 3): "Compiling an ICS situation-report JSON strictly from bounded structured incident log records is deterministic aggregation/templating.",
}
