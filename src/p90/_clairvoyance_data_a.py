"""Hand-curated, model-drafted (unreviewed) task candidate classifications for Clairvoyance cards 1-100 (300 outcomes)."""
from __future__ import annotations

# Tuple schema:
# (card_num, outcome_idx, candidate_task, checkable, checker_sketch,
#  std_key, std_basis, not_checkable_reason, triage, baseline_id, p90_family_id, notes)
OUTCOME_SPECS_A: list[tuple] = [
    # Card 1: Data entry clerk (Administration & HR)
    (1, 1, "Validate structured form-submission JSON records against required-field, email, range, and enum schema rules -> JSON validation report.", True, "Verify validity flag and exact sorted list of missing/invalid field codes.", "JSON Schema 2020-12", "published_standard", None, "no_llm_needed", "tabular_schema_validate", "json-schema-validate-report", "Deterministic schema validation; overlaps P90 json-schema-validate-report."),
    (1, 2, "Normalize whitespace, casing, numeric precision, and deduplicate structured CSV/JSON records by primary key -> cleaned records and duplicate count.", True, "Verify canonical key/email/amount formatting and exact duplicate count.", "RFC 4180 (CSV)", "published_standard", None, "no_llm_needed", "record_clean_dedup", "csv-rfc4180-serialize", "Purely deterministic record cleanup and key deduplication."),
    (1, 3, "Flag statistical outliers in a structured numeric table exceeding a configured robust z-score threshold -> sorted list of anomaly record IDs.", True, "Verify exact set of record IDs exceeding threshold under modified z-score rule.", None, "constraint_based", None, "no_llm_needed", "numeric_anomaly_detect", None, "Deterministic numerical outlier check."),

    # Card 2: Administrative assistant (Administration & HR)
    (2, 1, "Find the earliest conflict-free UTC meeting slot across multiple RFC 5545 busy-interval calendars -> start/end timestamp JSON.", True, "Verify slot duration, working-window bounds, and zero overlap with all busy intervals.", "RFC 5545 (iCalendar)", "published_standard", None, "no_llm_needed", "calendar_slot_matcher", "ics-rrule-expand", "Interval intersection is purely deterministic."),
    (2, 2, "Draft a concise follow-up email from structured meeting notes (attendees, decisions, due dates) -> email JSON referencing every provided action item.", True, "Verify schema, recipient match, all provided action items/dates cited, and no invented commitments.", "RFC 5322 (Internet Message Format)", "published_standard", None, "small_model_skill_or_tool", None, None, "Constrained drafting from bounded notes; hypothesis for <=3B skill."),
    (2, 3, "Assemble a structured travel and meeting packet checklist JSON from itinerary emails and agenda text -> checklist JSON with flight/hotel/time fields.", True, "Verify JSON schema, ISO timestamps, and groundedness of extracted confirmation codes against input.", "RFC 3339 (Timestamps)", "published_standard", None, "small_model_skill_or_tool", None, "iso8601-date-normalize", "Messy email extraction into bounded itinerary JSON."),

    # Card 3: Executive assistant (Administration & HR)
    (3, 1, "Condense a bounded multi-email thread and agenda into a structured executive brief JSON (purpose, key points, open questions, citations) -> JSON brief.", True, "Verify JSON schema, length caps, and that every cited fact maps to an input message ID.", None, "constraint_based", None, "small_model_skill_or_tool", None, None, "Bounded summarization with grounded citation checks."),
    (3, 2, "Decide which conflicting executive meeting requests to decline or reschedule based on unspoken organizational priorities.", False, None, None, None, "judgment_or_relationship", "not_checkable", None, None, "Requires interpersonal judgment and uncodified executive priorities."),
    (3, 3, "Summarize a bounded meeting transcript into structured JSON (attendees, decisions, owners, due dates) -> minutes JSON.", True, "Verify schema, valid owner names from transcript, ISO dates, and no unsupported decisions.", "RFC 3339 (Timestamps)", "published_standard", None, "small_model_skill_or_tool", None, None, "Bounded structured extraction from transcript."),

    # Card 4: Receptionist (Administration & HR)
    (4, 1, "Answer visitor FAQs from a bounded company handbook JSON -> concise reply JSON citing handbook section IDs or returning needs_more_data.", True, "Verify cited handbook section exists, answer matches policy rule, and no fabricated hours/locations.", None, "reference_based", None, "small_model_skill_or_tool", None, None, "Closed-book FAQ lookup with citation check."),
    (4, 2, "Book a visitor check-in slot against a structured reception schedule and visitor record -> confirmed UTC slot JSON.", True, "Verify slot lies inside open hours and does not collide with booked visits.", "RFC 5545 (iCalendar)", "published_standard", None, "no_llm_needed", "calendar_slot_matcher", "ics-rrule-expand", "Deterministic slot booking."),
    (4, 3, "Route an incoming visitor/caller inquiry text to one department queue from a closed routing directory -> queue ID + confidence JSON.", True, "Verify output queue is in directory allowlist and matches labeled department.", None, "reference_based", None, "small_model_skill_or_tool", None, None, "Closed-set text classification."),

    # Card 5: Appointment scheduler (Administration & HR)
    (5, 1, "Match provider and client availability intervals in UTC -> earliest conflict-free appointment slot JSON.", True, "Verify duration, window bounds, and zero overlap with busy intervals.", "RFC 5545 (iCalendar)", "published_standard", None, "no_llm_needed", "calendar_slot_matcher", "ics-rrule-expand", "Pure interval arithmetic."),
    (5, 2, "Generate appointment reminder dispatch dates from appointment due date and offset-day rules -> sorted dispatch schedule JSON.", True, "Verify exact reminder dates >= as_of and matching recipient email.", "ISO 8601 (W3C Date and Time Formats)", "published_standard", None, "no_llm_needed", "schedule_reminder_plan", None, "Deterministic date arithmetic."),
    (5, 3, "Recompute the next available conflict-free slot after a cancellation or reschedule request -> updated UTC slot JSON.", True, "Verify rescheduled slot avoids all busy intervals and satisfies duration.", "RFC 5545 (iCalendar)", "published_standard", None, "no_llm_needed", "calendar_slot_matcher", "tz-to-rfc3339-utc", "Deterministic slot recomputation."),

    # Card 6: Document control specialist (Administration & HR)
    (6, 1, "Sort controlled document versions by SemVer 2.0.0 precedence and flag expired retention records -> sorted versions and expired IDs JSON.", True, "Verify exact SemVer order and exact expiry set against retention rules.", "SemVer 2.0.0", "published_standard", None, "no_llm_needed", "version_retention_index", "semver-precedence-sort", "Deterministic version sort and retention rule check."),
    (6, 2, "Check a controlled document metadata submission for required fields, valid status enum, and non-negative values -> completeness report JSON.", True, "Verify exact validity flag and sorted missing/invalid field list.", "JSON Schema 2020-12", "published_standard", None, "no_llm_needed", "tabular_schema_validate", "json-schema-validate-report", "Deterministic completeness check."),
    (6, 3, "Route a document change-request text to the required approval workflow queue from a closed SOP matrix -> approver queue JSON.", True, "Verify approver queue is in SOP allowlist and matches document class.", None, "reference_based", None, "small_model_skill_or_tool", None, None, "Bounded policy classification."),

    # Card 7: Records clerk (Administration & HR)
    (7, 1, "Index structured records by version and compute retention expiration flags against a retention schedule -> index and expired IDs JSON.", True, "Verify exact sorted index and expired record IDs.", "SemVer 2.0.0", "published_standard", None, "no_llm_needed", "version_retention_index", "semver-precedence-sort", "Deterministic retention arithmetic."),
    (7, 2, "Map a free-text records request to matching file IDs and target department from a bounded index table -> retrieval JSON.", True, "Verify returned file IDs exist in index and match query terms.", None, "reference_based", None, "small_model_skill_or_tool", None, None, "Bounded natural-language retrieval/routing."),
    (7, 3, "Flag records past retention expiration or missing required compliance metadata -> compliance gap IDs JSON.", True, "Verify exact set of expired/non-compliant record IDs.", "ISO 8601 (W3C Date and Time Formats)", "published_standard", None, "no_llm_needed", "version_retention_index", None, "Deterministic retention compliance audit."),

    # Card 8: Meeting coordinator (Administration & HR)
    (8, 1, "Build a time-boxed meeting agenda JSON from submitted topic notes and total meeting duration -> agenda JSON whose item minutes sum to duration.", True, "Verify JSON schema, all submitted topics included, and sum(durations) <= total_minutes.", None, "constraint_based", None, "small_model_skill_or_tool", None, None, "Constrained agenda formatting + arithmetic check."),
    (8, 2, "Extract decisions, attendees, and action items from a bounded meeting transcript -> structured minutes JSON.", True, "Verify schema, valid speaker names, and grounded quotes for each decision.", None, "constraint_based", None, "small_model_skill_or_tool", None, None, "Messy transcript extraction."),
    (8, 3, "Track structured meeting action items against due dates to classify overdue, due-soon, and on-track items -> status bucket JSON.", True, "Verify exact overdue, due_soon, and ok ID lists against as_of date.", "ISO 8601 (W3C Date and Time Formats)", "published_standard", None, "no_llm_needed", "deadline_obligation_tracker", None, "Deterministic deadline bucketing."),

    # Card 9: Travel coordinator (Administration & HR)
    (9, 1, "Filter a structured flight/hotel options list against corporate travel policy caps (price, cabin, advance booking) -> compliant options JSON.", True, "Verify every returned option satisfies policy rules and no compliant option is omitted.", None, "constraint_based", None, "small_model_skill_or_tool", None, None, "Unmeasured scriptable/tool candidate when options are structured, or skill when parsing messy quotes.", ),
    (9, 2, "Extract messy airline/hotel confirmation emails into a chronological RFC 3339 travel itinerary JSON -> itinerary JSON.", True, "Verify valid RFC 3339 timestamps, chronological ordering, and exact confirmation numbers from input.", "RFC 3339 (Timestamps)", "published_standard", None, "small_model_skill_or_tool", None, "tz-to-rfc3339-utc", "Messy confirmation text extraction."),
    (9, 3, "Parse a traveler's free-text change request into a structured itinerary delta JSON (segment, new date/time, constraint) -> change JSON.", True, "Verify schema, valid segment ID from itinerary, and ISO date normalization.", "ISO 8601 (W3C Date and Time Formats)", "published_standard", None, "small_model_skill_or_tool", None, "iso8601-date-normalize", "Natural-language change parsing."),

    # Card 10: Office manager (Administration & HR)
    (10, 1, "Forecast future office supply consumption across upcoming quarters under changing office attendance.", False, None, None, None, "no_ground_truth", "not_checkable", None, None, "Future demand forecast has no objective ground truth at generation time."),
    (10, 2, "Categorize and prioritize incoming facility maintenance tickets (text) into a closed SLA priority/category enum -> ticket JSON.", True, "Verify category and priority in closed enum and required location field extracted.", None, "reference_based", None, "small_model_skill_or_tool", None, None, "Bounded ticket triage."),
    (10, 3, "Summarize a bounded week of structured facility tickets into an ops issue digest JSON with counts by category -> digest JSON.", True, "Verify category counts match input records exactly and cited ticket IDs exist.", None, "constraint_based", None, "small_model_skill_or_tool", None, None, "Constrained ops rollup + summary."),

    # Card 11: Payroll clerk (Finance & Legal)
    (11, 1, "Calculate weekly regular hours, FLSA 1.5x overtime hours, gross pay, and PTO remaining from structured timecard JSON -> payroll JSON.", True, "Verify cent-exact gross pay, regular/overtime hours, and PTO balance under 29 CFR Part 778.", "DOL FLSA Overtime (29 CFR Part 778)", "published_standard", None, "no_llm_needed", "payroll_overtime_calc", None, "Deterministic statutory payroll arithmetic."),
    (11, 2, "Design multi-year organizational compensation bands and merit philosophy balancing market competitiveness and internal equity.", False, None, None, None, "judgment_or_relationship", "not_checkable", None, None, "Strategic HR/compensation judgment without objective ground truth."),
    (11, 3, "Cross-check structured payroll tax totals and W-2 wage sums against statutory withholding/filing rules -> discrepancy report JSON.", True, "Verify exact tax arithmetic and mismatch boolean.", None, "reference_based", None, "no_llm_needed", "tax_kpi_segment", None, "Deterministic tax/W-2 reconciliation."),

    # Card 12: Benefits administrator (Administration & HR)
    (12, 1, "Answer employee benefits enrollment questions strictly from a bounded plan summary JSON -> structured guidance JSON with plan citations.", True, "Verify cited plan rule IDs exist and waiting-period/deductible figures match input.", None, "reference_based", None, "small_model_skill_or_tool", None, None, "Bounded FAQ/policy guidance."),
    (12, 2, "Evaluate structured employee attributes against deterministic plan eligibility thresholds -> eligible boolean and failed rules JSON.", True, "Verify exact eligibility boolean and sorted failing rule codes.", None, "constraint_based", None, "no_llm_needed", "eligibility_dti_rules", None, "Deterministic threshold eligibility evaluation."),
    (12, 3, "Decide how to handle sensitive life-event, disability, or FMLA exception requests requiring human discretion.", False, None, None, None, "judgment_or_relationship", "not_checkable", None, None, "Sensitive HR exception handling requires human judgment."),

    # Card 13: HR coordinator (Administration & HR)
    (13, 1, "Check candidate onboarding document packets for required metadata fields and valid identifiers -> completeness report JSON.", True, "Verify exact missing/invalid field codes.", "JSON Schema 2020-12", "published_standard", None, "no_llm_needed", "tabular_schema_validate", "json-schema-validate-report", "Deterministic document completeness screening."),
    (13, 2, "Find the earliest conflict-free UTC interview slot across candidate and panel calendars -> slot JSON.", True, "Verify slot duration and zero overlap with all panel busy intervals.", "RFC 5545 (iCalendar)", "published_standard", None, "no_llm_needed", "calendar_slot_matcher", "ics-rrule-expand", "Deterministic calendar slot matching."),
    (13, 3, "Answer employee HR policy FAQs from a bounded handbook excerpt -> answer JSON with section citation.", True, "Verify cited handbook section exists and key policy values match.", None, "reference_based", None, "small_model_skill_or_tool", None, None, "Closed-book policy QA."),

    # Card 14: Recruiting coordinator (Administration & HR)
    (14, 1, "Extract applicant contact, role ID, and availability fields from messy application text into strict applicant JSON -> JSON record.", True, "Verify JSON schema, valid email syntax, and grounded fields from application text.", "RFC 8259 (JSON)", "published_standard", None, "small_model_skill_or_tool", None, "email-addr-extract", "Messy text extraction into structured ATS record."),
    (14, 2, "Schedule a conflict-free interview slot across candidate and interviewer UTC calendars -> slot JSON.", True, "Verify zero interval overlap and valid window bounds.", "RFC 5545 (iCalendar)", "published_standard", None, "no_llm_needed", "calendar_slot_matcher", "ics-rrule-expand", "Deterministic calendar matching."),
    (14, 3, "Generate deterministic candidate status-update dispatch dates from stage deadlines and offset rules -> dispatch schedule JSON.", True, "Verify exact dispatch dates and recipient addresses.", "ISO 8601 (W3C Date and Time Formats)", "published_standard", None, "no_llm_needed", "schedule_reminder_plan", None, "Deterministic reminder dispatch plan."),

    # Card 15: Talent sourcer (Administration & HR)
    (15, 1, "Search live external professional networks and proprietary talent databases for passive candidates.", False, None, None, None, "requires_private_data", "not_checkable", None, None, "Depends on live proprietary external networks/databases."),
    (15, 2, "Draft personalized persuasive cold outreach to passive senior candidates reflecting authentic team culture.", False, None, None, None, "subjective_quality", "not_checkable", None, None, "Persuasive tone and interpersonal appeal are subjective."),
    (15, 3, "Score a bounded candidate profile text against an explicit weighted rubric JSON (required skills, years) -> rubric checklist JSON.", True, "Verify score arithmetic equals sum of matched criteria and every matched criterion cites a profile span.", None, "constraint_based", None, "small_model_skill_or_tool", None, None, "Constrained rubric scoring with evidence spans."),

    # Card 16: Resume screener (Administration & HR)
    (16, 1, "Extract education, years of experience, and listed skills from a raw resume text against explicit must-have criteria -> structured screening JSON.", True, "Verify JSON schema, exact skill citations in resume text, and boolean pass on objective criteria.", "RFC 8259 (JSON)", "published_standard", None, "small_model_skill_or_tool", None, None, "Bounded resume extraction against explicit criteria."),
    (16, 2, "Normalize multiple structured candidate resumes into a fixed-column comparison JSON table -> comparison JSON.", True, "Verify identical schema across all candidates and exact groundedness of values.", "RFC 8259 (JSON)", "published_standard", None, "small_model_skill_or_tool", None, None, "Structured normalization/comparison."),
    (16, 3, "Audit hiring criteria and screening decisions for subtle disparate-impact or socio-legal bias risks.", False, None, None, None, "judgment_or_relationship", "not_checkable", None, None, "Fairness/bias assessment requires legal and organizational judgment."),

    # Card 17: Learning administrator (Administration & HR)
    (17, 1, "Assign required compliance courses to learners from a structured role-to-course matrix and compute missing courses -> assignment JSON.", True, "Verify exact missing required courses for each learner.", None, "constraint_based", None, "no_llm_needed", "training_attendance_audit", None, "Deterministic set-difference course assignment."),
    (17, 2, "Compute learner training completion percentage and compliance boolean against required-course threshold -> completion report JSON.", True, "Verify exact completion_pct, missing_courses, and compliant boolean.", None, "constraint_based", None, "no_llm_needed", "training_attendance_audit", None, "Deterministic completion rollup."),
    (17, 3, "Generate upcoming training-deadline reminder dispatches from due dates and offset rules -> dispatch schedule JSON.", True, "Verify exact send dates >= as_of and recipient emails.", "ISO 8601 (W3C Date and Time Formats)", "published_standard", None, "no_llm_needed", "schedule_reminder_plan", None, "Deterministic reminder schedule."),

    # Card 18: Timekeeping specialist (Administration & HR)
    (18, 1, "Reconcile daily timecard entries into total regular and overtime hours -> reconciled timecard JSON.", True, "Verify exact sum of daily hours and regular/overtime split.", "DOL FLSA Overtime (29 CFR Part 778)", "published_standard", None, "no_llm_needed", "payroll_overtime_calc", None, "Deterministic arithmetic reconciliation."),
    (18, 2, "Compute updated employee leave/PTO balance from starting balance and used hours -> leave balance JSON.", True, "Verify exact remaining PTO hours.", None, "constraint_based", None, "no_llm_needed", "payroll_overtime_calc", None, "Deterministic leave-balance subtraction."),
    (18, 3, "Apply FLSA 29 CFR Part 778 weekly overtime (1.5x over 40 hours) to compute cent-exact gross pay -> pay JSON.", True, "Verify exact regular_hours, overtime_hours, and gross_pay to the cent.", "DOL FLSA Overtime (29 CFR Part 778)", "published_standard", None, "no_llm_needed", "payroll_overtime_calc", None, "Deterministic statutory overtime calculation."),

    # Card 19: Employee-helpdesk agent (Administration & HR)
    (19, 1, "Answer internal employee policy questions from a bounded HR/IT policy document -> answer JSON citing section IDs.", True, "Verify cited policy sections exist and numeric limits match source text.", None, "reference_based", None, "small_model_skill_or_tool", None, None, "Closed-book policy QA."),
    (19, 2, "Validate a structured access request against RBAC allowed roles, SoD conflicts, and CIDR allowlist -> approval/denial JSON.", True, "Verify exact SoD violation, IP allowlist, and compliant flags.", "RFC 4632 (CIDR)", "published_standard", None, "no_llm_needed", "rbac_network_audit", "cidr-subnet-calc", "Deterministic RBAC policy check."),
    (19, 3, "Handle sensitive interpersonal, harassment, or confidential employee escalations with appropriate care.", False, None, None, None, "judgment_or_relationship", "not_checkable", None, None, "Requires human HR judgment and empathy."),

    # Card 20: Workforce analyst (Administration & HR)
    (20, 1, "Model future multi-quarter staffing needs under uncertain business demand and productivity assumptions.", False, None, None, None, "no_ground_truth", "not_checkable", None, None, "Open-ended future staffing model has no deterministic ground truth."),
    (20, 2, "Forecast future employee attrition rates across departments.", False, None, None, None, "no_ground_truth", "not_checkable", None, None, "Future attrition forecast has no ground truth at generation time."),
    (20, 3, "Generate shift-coverage schedule scenarios satisfying explicit labor, headcount, and rest constraints -> schedule JSON.", True, "Verify every shift meets minimum headcount and no employee violates max-hours/rest rules.", "DOL FLSA Overtime (29 CFR Part 778)", "published_standard", None, "needs_larger_model", None, None, "Multi-constraint combinatorial planning; hypothesis beyond <=3B."),

    # Card 21: Accounts-payable clerk (Finance & Legal)
    (21, 1, "Perform 3-way match of structured invoice, purchase order, and receiving report (qty, unit price, total) -> match and variance JSON.", True, "Verify exact matched boolean and cent-level variance.", "OASIS UBL 2.1", "published_standard", None, "no_llm_needed", "ledger_three_way_match", None, "Deterministic 3-way matching arithmetic."),
    (21, 2, "Classify free-text vendor invoice line descriptions into a closed chart-of-accounts GL code list -> coded expense JSON.", True, "Verify GL code is in chart-of-accounts allowlist and matches labeled category.", None, "reference_based", None, "small_model_skill_or_tool", None, None, "Closed-set text classification; overlaps P90 invoice-extract domain."),
    (21, 3, "Compute invoice payment due dates from invoice_date and Net-N terms -> payment schedule JSON.", True, "Verify exact ISO due date arithmetic.", "OASIS UBL 2.1", "published_standard", None, "no_llm_needed", "ledger_three_way_match", None, "Deterministic Net-N date arithmetic."),

    # Card 22: Accounts-receivable clerk (Finance & Legal)
    (22, 1, "Generate structured UBL-style customer invoice totals and Net-N due dates from billing line items -> invoice JSON.", True, "Verify cent-exact subtotal/total and due date.", "OASIS UBL 2.1", "published_standard", None, "no_llm_needed", "ledger_three_way_match", None, "Deterministic invoice arithmetic."),
    (22, 2, "Post structured customer payments against open invoice balances and compute remaining variance -> posting JSON.", True, "Verify cent-exact balance reconciliation.", "OASIS UBL 2.1", "published_standard", None, "no_llm_needed", "ledger_three_way_match", None, "Deterministic payment posting arithmetic."),
    (22, 3, "Reconcile AR invoice ledger totals against posted payments and flag non-zero variances -> reconciliation JSON.", True, "Verify exact matched boolean and variance.", "OASIS UBL 2.1", "published_standard", None, "no_llm_needed", "ledger_three_way_match", None, "Deterministic ledger reconciliation."),

    # Card 23: Bookkeeper (Finance & Legal)
    (23, 1, "Categorize messy bank-feed transaction strings into a closed chart-of-accounts category set -> categorized transaction JSON.", True, "Verify category is in allowlist and matches labeled account.", None, "reference_based", None, "small_model_skill_or_tool", None, None, "Bounded text classification."),
    (23, 2, "Reconcile structured ledger debit/credit totals and compute exact variance -> reconciliation JSON.", True, "Verify cent-exact variance and matched boolean.", None, "constraint_based", None, "no_llm_needed", "ledger_three_way_match", None, "Deterministic double-entry arithmetic."),
    (23, 3, "Assemble a structured close-review exception summary JSON from flagged ledger variances -> review packet JSON.", True, "Verify all flagged variance IDs and exact totals from input appear in packet.", None, "constraint_based", None, "small_model_skill_or_tool", None, None, "Constrained summarization of structured exceptions."),

    # Card 24: Expense auditor (Finance & Legal)
    (24, 1, "Extract messy receipt text into strict JSON (vendor, date, items, tax, discount, total) and verify cent-level arithmetic + policy cap -> audit JSON.", True, "Verify JSON schema, cent-level sum(items)+tax-discount==total, and policy cap check.", "RFC 8259 (JSON)", "published_standard", None, "small_model_skill_or_tool", None, None, "Directly matches P90 invoice-extract / receipt-extract pattern."),
    (24, 2, "Detect exact duplicate expense records by canonical key/amount/email in a structured expense export -> duplicate count and unique records JSON.", True, "Verify exact duplicate count and canonicalized unique list.", "RFC 4180 (CSV)", "published_standard", None, "no_llm_needed", "record_clean_dedup", "csv-rfc4180-serialize", "Deterministic duplicate detection."),
    (24, 3, "Flag numeric expense outliers exceeding robust z-score threshold in a structured expense table -> sorted anomaly IDs JSON.", True, "Verify exact set of outlier record IDs.", None, "constraint_based", None, "no_llm_needed", "numeric_anomaly_detect", None, "Deterministic outlier detection."),

    # Card 25: Billing specialist (Finance & Legal)
    (25, 1, "Generate cent-exact customer bills from structured usage units, base fee, and tiered rate schedule -> bill total JSON.", True, "Verify cent-exact bill total against tiered schedule.", "OASIS UBL 2.1", "published_standard", None, "no_llm_needed", "rate_fee_calculator", None, "Deterministic tiered billing."),
    (25, 2, "Apply progressive tiered rate tables to structured metered usage records -> exact charge JSON.", True, "Verify exact tier breakdown and total.", None, "constraint_based", None, "no_llm_needed", "rate_fee_calculator", None, "Deterministic rate-table calculation."),
    (25, 3, "Parse a free-text customer billing-dispute email alongside invoice JSON into a structured adjustment-reason ticket -> triage JSON.", True, "Verify cited invoice/line IDs exist and dispute category is in closed enum.", None, "reference_based", None, "small_model_skill_or_tool", None, None, "Messy dispute text extraction and classification."),

    # Card 26: Collections agent (Finance & Legal)
    (26, 1, "Schedule overdue payment reminder dispatches from invoice due dates and cadence rules -> dispatch schedule JSON.", True, "Verify exact dispatch dates and recipient emails.", "ISO 8601 (W3C Date and Time Formats)", "published_standard", None, "no_llm_needed", "schedule_reminder_plan", None, "Deterministic reminder scheduling."),
    (26, 2, "Compute a structured installment payment plan JSON (dates, equal payments summing to exact balance) from overdue balance and term -> plan JSON.", True, "Verify exact sum of installments equals balance to the cent and dates follow cadence.", None, "constraint_based", None, "small_model_skill_or_tool", None, None, "Constrained arithmetic/plan generation; unmeasured scriptable candidate.", ),
    (26, 3, "Negotiate and resolve contested debtor disputes involving hardship, legal threats, or broken promises.", False, None, None, None, "judgment_or_relationship", "not_checkable", None, None, "Interpersonal dispute resolution and regulatory judgment."),

    # Card 27: Tax preparer (Finance & Legal)
    (27, 1, "Classify messy client tax document text (W-2, 1099-INT, 1099-NEC, receipt) and extract key dollar boxes -> organized JSON.", True, "Verify document type enum, valid ISO tax year, and extracted numeric amounts grounded in text.", "RFC 8259 (JSON)", "published_standard", None, "small_model_skill_or_tool", None, "currency-minor-units", "Bounded extraction and classification of tax documents."),
    (27, 2, "Compute progressive statutory tax owed from structured W-2 totals, standard deduction, and tax brackets -> tax JSON.", True, "Verify cent-exact tax_owed and W-2 reconciliation flag.", None, "reference_based", None, "no_llm_needed", "tax_kpi_segment", None, "Deterministic progressive tax-bracket arithmetic."),
    (27, 3, "Draft a multi-schedule tax return applying cross-form deductions, credits, and phase-out interactions from complex client facts -> structured return JSON.", True, "Verify form-line cross-footing arithmetic and statutory rule compliance against reference return.", None, "reference_based", None, "needs_larger_model", None, None, "Multi-schedule statutory tax reasoning beyond <=3B."),

    # Card 28: Audit associate (Finance & Legal)
    (28, 1, "Run deterministic completeness and schema validity tests across a structured audit population export -> exception report JSON.", True, "Verify exact exception count and failing record IDs.", "JSON Schema 2020-12", "published_standard", None, "no_llm_needed", "tabular_schema_validate", "json-schema-validate-report", "Deterministic population testing."),
    (28, 2, "Flag numeric anomalies exceeding modified z-score threshold across a structured journal-entry population -> anomaly IDs JSON.", True, "Verify exact sorted list of anomalous entry IDs.", None, "constraint_based", None, "no_llm_needed", "numeric_anomaly_detect", None, "Deterministic anomaly detection."),
    (28, 3, "Cross-reference a bounded audit request list against document snippets to assemble an indexed evidence manifest JSON -> manifest JSON.", True, "Verify every request ID maps to valid input document IDs and quoted evidence spans.", None, "constraint_based", None, "small_model_skill_or_tool", None, None, "Bounded evidence indexing with citation check."),

    # Card 29: Financial analyst (Finance & Legal)
    (29, 1, "Build an integrated three-statement financial model from historical filings and management assumptions -> structured model JSON.", True, "Verify accounting identities (Assets == Liabilities + Equity, cash-flow tie-out) and formula consistency.", None, "constraint_based", None, "needs_larger_model", None, None, "Complex multi-statement financial modeling beyond <=3B."),
    (29, 2, "Forecast future revenue, macroeconomic scenarios, and valuation multiples.", False, None, None, None, "no_ground_truth", "not_checkable", None, None, "Future macroeconomic/financial forecasts lack deterministic ground truth."),
    (29, 3, "Write a persuasive executive investment briefing synthesizing strategic narrative and market judgment.", False, None, None, None, "subjective_quality", "not_checkable", None, None, "Executive framing and persuasive narrative quality are subjective."),

    # Card 30: FP&A analyst (Finance & Legal)
    (30, 1, "Build rolling multi-quarter financial forecasts under uncertain operational drivers.", False, None, None, None, "no_ground_truth", "not_checkable", None, None, "Forward forecasts have no objective ground truth."),
    (30, 2, "Reconcile structured plan vs. actual budget line items and compute exact dollar variances -> variance JSON.", True, "Verify cent-exact variances and matched status.", None, "constraint_based", None, "no_llm_needed", "ledger_three_way_match", None, "Deterministic plan-vs-actual variance arithmetic."),
    (30, 3, "Draft structured variance commentary bullets grounded strictly in a bounded plan-vs-actual table -> commentary JSON.", True, "Verify every cited department and dollar variance matches the input table exactly.", None, "constraint_based", None, "small_model_skill_or_tool", None, None, "Constrained numeric-grounded commentary."),

    # Card 31: Treasury analyst (Finance & Legal)
    (31, 1, "Monitor live multi-bank cash balances and intraday treasury settlement feeds.", False, None, None, None, "requires_private_data", "not_checkable", None, None, "Depends on live proprietary bank feeds."),
    (31, 2, "Predict future corporate liquidity shortfalls under market stress.", False, None, None, None, "no_ground_truth", "not_checkable", None, None, "Forward liquidity prediction has no ground truth at generation time."),
    (31, 3, "Check structured treasury positions against investment policy limits (counterparty cap, duration, rating) -> policy exception JSON.", True, "Verify exact eligible/compliant boolean and sorted failing rule codes.", None, "constraint_based", None, "no_llm_needed", "eligibility_dti_rules", None, "Deterministic threshold policy-exception check."),

    # Card 32: Credit analyst (Finance & Legal)
    (32, 1, "Extract revenue, EBITDA, total debt, and cash from a bounded financial statement text excerpt -> structured financials JSON.", True, "Verify JSON schema, numeric parsing, and exact grounding of values in statement text.", "RFC 8259 (JSON)", "published_standard", None, "small_model_skill_or_tool", None, "currency-minor-units", "Messy financial-table text extraction."),
    (32, 2, "Compute deterministic credit ratios (DTI, LTV) and flag threshold breaches from structured borrower financials -> risk score JSON.", True, "Verify exact DTI/LTV ratios and failing rule codes.", None, "constraint_based", None, "no_llm_needed", "eligibility_dti_rules", None, "Deterministic ratio and threshold scoring."),
    (32, 3, "Draft a credit-committee recommendation memo weighing management quality, industry outlook, and collateral risk.", False, None, None, None, "judgment_or_relationship", "not_checkable", None, None, "Credit recommendation involves subjective risk judgment."),

    # Card 33: Loan processor (Finance & Legal)
    (33, 1, "Check a loan application package metadata record for required fields and valid identifiers -> verification report JSON.", True, "Verify exact validity boolean and sorted missing/invalid fields.", "JSON Schema 2020-12", "published_standard", None, "no_llm_needed", "tabular_schema_validate", "json-schema-validate-report", "Deterministic document-checklist verification."),
    (33, 2, "Calculate borrower DTI and LTV ratios and check underwriting affordability cutoffs -> affordability JSON.", True, "Verify exact DTI, LTV, eligible boolean, and failed rules.", None, "constraint_based", None, "no_llm_needed", "eligibility_dti_rules", None, "Deterministic affordability arithmetic."),
    (33, 3, "Route an incomplete loan file description to the responsible remediation queue from a closed routing table -> route JSON.", True, "Verify target queue is in allowlist and missing-item codes match input.", None, "reference_based", None, "small_model_skill_or_tool", None, None, "Bounded classification/routing."),

    # Card 34: Mortgage underwriter (Finance & Legal)
    (34, 1, "Summarize a bounded borrower packet (income, assets, credit notes) into a structured underwriting risk summary JSON -> summary JSON.", True, "Verify schema and exact grounding of all quoted income/credit numbers to packet fields.", None, "constraint_based", None, "small_model_skill_or_tool", None, None, "Grounded structured summary."),
    (34, 2, "Check structured mortgage metrics (DTI, LTV, credit score) against agency guideline thresholds -> guideline check JSON.", True, "Verify exact DTI/LTV arithmetic and sorted failed guideline codes.", None, "constraint_based", None, "no_llm_needed", "eligibility_dti_rules", None, "Deterministic guideline check."),
    (34, 3, "Decide borderline mortgage underwriting exceptions involving compensating factors and borrower explanations.", False, None, None, None, "judgment_or_relationship", "not_checkable", None, None, "Exception underwriting requires regulated human judgment."),

    # Card 35: Insurance claims processor (Finance & Legal)
    (35, 1, "Extract policy number, loss date, claimant, and claimed amount from messy FNOL claim text -> structured claim JSON.", True, "Verify JSON schema, ISO date, numeric amount, and grounded fields from claim text.", "RFC 8259 (JSON)", "published_standard", None, "small_model_skill_or_tool", None, "iso8601-date-normalize", "Messy text extraction."),
    (35, 2, "Evaluate structured claim attributes against deterministic policy coverage thresholds and exclusions -> coverage decision JSON.", True, "Verify exact eligible boolean and failed rule codes.", None, "constraint_based", None, "no_llm_needed", "eligibility_dti_rules", None, "Deterministic coverage threshold check."),
    (35, 3, "Compute deterministic payout amount (claimed amount minus deductible, capped at policy limit) for simple claims -> payout JSON.", True, "Verify cent-exact payout calculation.", None, "constraint_based", None, "no_llm_needed", "rate_fee_calculator", None, "Deterministic simple-claim payout arithmetic."),

    # Card 36: Insurance underwriter (Finance & Legal)
    (36, 1, "Evaluate structured policy-application risk attributes against standard underwriting threshold tables -> standard risk JSON.", True, "Verify exact ratios, eligible boolean, and failing rule codes.", None, "constraint_based", None, "no_llm_needed", "eligibility_dti_rules", None, "Deterministic standard-risk scoring."),
    (36, 2, "Identify missing required underwriting fields in a structured submission record -> missing-field list JSON.", True, "Verify exact sorted list of missing fields.", "JSON Schema 2020-12", "published_standard", None, "no_llm_needed", "tabular_schema_validate", "json-schema-validate-report", "Deterministic completeness check."),
    (36, 3, "Flag unusual or novel commercial risk exposures from free-text loss-control narratives requiring specialist underwriting judgment.", False, None, None, None, "judgment_or_relationship", "not_checkable", None, None, "Novel risk-exposure judgment lacks a closed deterministic rubric."),

    # Card 37: Actuarial analyst (Finance & Legal)
    (37, 1, "Write and run actuarial pricing/reserving model code from a formal specification and loss-triangle dataset -> code + output table.", True, "Verify script executes cleanly and reproduces known reserving-triangle benchmarks.", None, "constraint_based", None, "needs_larger_model", None, None, "Technical actuarial code/model generation beyond <=3B."),
    (37, 2, "Stress-test actuarial assumptions across uncertain long-horizon mortality, morbidity, or catastrophe scenarios.", False, None, None, None, "no_ground_truth", "not_checkable", None, None, "Long-horizon stress assumptions have no deterministic ground truth."),
    (37, 3, "Generate structured actuarial projection documentation tables from model output JSON -> markdown/JSON report citing exact input metrics.", True, "Verify every reported number matches input model JSON to tolerance.", None, "constraint_based", None, "small_model_skill_or_tool", None, None, "Constrained technical documentation grounded in output JSON."),

    # Card 38: Fraud investigator (Finance & Legal)
    (38, 1, "Rank structured alert records by deterministic anomaly score and flag outliers exceeding threshold -> prioritized anomaly IDs JSON.", True, "Verify exact set of flagged alert IDs.", None, "constraint_based", None, "no_llm_needed", "numeric_anomaly_detect", None, "Deterministic anomaly prioritization."),
    (38, 2, "Link related entities across a bounded multi-record fraud case packet (shared emails, phones, addresses) -> entity-link JSON.", True, "Verify every proposed link cites exact matching field values across input records.", None, "constraint_based", None, "small_model_skill_or_tool", None, None, "Bounded entity-linking with grounded evidence checks."),
    (38, 3, "Draft a chronological case timeline JSON from a bounded set of timestamped transaction/event notes -> ordered chronology JSON.", True, "Verify strict chronological RFC 3339 order and source-event ID citation on every line.", "RFC 3339 (Timestamps)", "published_standard", None, "small_model_skill_or_tool", None, None, "Bounded chronology extraction."),

    # Card 39: Paralegal (Finance & Legal)
    (39, 1, "Filter a bounded discovery document set against explicit responsiveness criteria and privilege keywords -> tagged document JSON.", True, "Verify tags match labeled ground truth and every hit cites exact matching text spans.", None, "reference_based", None, "needs_larger_model", None, None, "Long-context legal responsiveness requires domain knowledge beyond <=3B."),
    (39, 2, "Summarize legal holdings and procedural posture from provided judicial opinion texts -> structured case brief JSON with citations.", True, "Verify every cited holding/statute matches exact spans in provided opinion text.", None, "constraint_based", None, "needs_larger_model", None, None, "Long-context legal synthesis beyond <=3B."),
    (39, 3, "Populate a structured routine court-filing template (caption, party names, dates, docket number) from a case-fact JSON -> filled filing.", True, "Verify all required caption/docket/party fields match input exactly and no placeholder remains.", None, "constraint_based", None, "small_model_skill_or_tool", None, None, "Constrained template population from structured facts."),

    # Card 40: Contract administrator (Finance & Legal)
    (40, 1, "Extract governing law, renewal notice window, termination clause, and payment terms from a bounded contract text -> clause JSON.", True, "Verify schema and exact verbatim quote spans from contract text.", "RFC 8259 (JSON)", "published_standard", None, "small_model_skill_or_tool", None, None, "Bounded clause extraction with quote grounding."),
    (40, 2, "Track structured contract obligation due dates against current date -> overdue, due_soon, and ok obligation buckets JSON.", True, "Verify exact bucket assignments against as_of date and window_days.", "ISO 8601 (W3C Date and Time Formats)", "published_standard", None, "no_llm_needed", "deadline_obligation_tracker", None, "Deterministic deadline tracking."),
    (40, 3, "Generate contract renewal-notice trigger dates from expiration dates and notice-window offsets -> dispatch schedule JSON.", True, "Verify exact trigger dates and recipient emails.", "ISO 8601 (W3C Date and Time Formats)", "published_standard", None, "no_llm_needed", "schedule_reminder_plan", None, "Deterministic renewal trigger calculation."),

    # Card 41: Contact-center representative (Customer & Marketing)
    (41, 1, "Classify a customer support message into a closed intent taxonomy (billing, password, cancel, refund, shipping) -> intent JSON.", True, "Verify output intent is in closed enum and matches labeled intent.", None, "reference_based", None, "small_model_skill_or_tool", None, None, "Classic bounded intent classification."),
    (41, 2, "Select and format the matching step-by-step troubleshooting fix from a bounded KB JSON for a classified customer issue -> response JSON.", True, "Verify cited KB article ID exists and all required steps are included accurately.", None, "reference_based", None, "small_model_skill_or_tool", None, None, "Closed-book KB-grounded response."),
    (41, 3, "De-escalate angry or distressed customers in complex, high-stakes service failures requiring empathy and discretionary credits.", False, None, None, None, "judgment_or_relationship", "not_checkable", None, None, "Emotional de-escalation and discretionary exception handling."),

    # Card 42: Technical-support agent (Customer & Marketing)
    (42, 1, "Map an error log snippet and symptom description to a closed catalog of known error signatures -> diagnosis JSON.", True, "Verify matched signature ID is in catalog and cited log tokens appear in input.", None, "reference_based", None, "small_model_skill_or_tool", None, None, "Bounded log-to-known-issue classification."),
    (42, 2, "Retrieve the top relevant KB article IDs from a bounded local index for a user support query -> ranked article IDs JSON.", True, "Verify all returned IDs exist in index and include gold article.", None, "reference_based", None, "small_model_skill_or_tool", None, None, "Bounded KB retrieval."),
    (42, 3, "Draft a concise step-by-step fix reply strictly from the retrieved KB article JSON -> reply JSON.", True, "Verify every command/setting matches the retrieved KB article verbatim.", None, "constraint_based", None, "small_model_skill_or_tool", None, None, "Constrained KB-grounded drafting."),

    # Card 43: Customer-success manager (Customer & Marketing)
    (43, 1, "Summarize a bounded account usage/ticket JSON snapshot into an account-health brief JSON with exact metrics -> brief JSON.", True, "Verify every reported metric and ticket count matches input JSON exactly.", None, "constraint_based", None, "small_model_skill_or_tool", None, None, "Grounded structured summary."),
    (43, 2, "Recommend relationship-driven next-best strategic actions to grow executive sponsorship in a customer account.", False, None, None, None, "judgment_or_relationship", "not_checkable", None, None, "Relationship strategy has no deterministic ground truth."),
    (43, 3, "Compile a structured renewal brief JSON from contract terms, usage metrics, and open tickets -> renewal brief JSON.", True, "Verify exact renewal date, ARR, and open-ticket count match input JSON.", None, "constraint_based", None, "small_model_skill_or_tool", None, None, "Constrained structured brief."),

    # Card 44: Customer-onboarding specialist (Customer & Marketing)
    (44, 1, "Compute missing customer onboarding checklist steps against required milestone rules -> completion percentage and missing items JSON.", True, "Verify exact completion_pct, missing steps, and compliant flag.", None, "constraint_based", None, "no_llm_needed", "training_attendance_audit", None, "Deterministic checklist completion tracking."),
    (44, 2, "Schedule onboarding status-nudge dispatch dates from milestone due dates and offset rules -> dispatch schedule JSON.", True, "Verify exact send dates and recipient emails.", "ISO 8601 (W3C Date and Time Formats)", "published_standard", None, "no_llm_needed", "schedule_reminder_plan", None, "Deterministic nudge schedule."),
    (44, 3, "Design a customized executive change-management and organizational adoption strategy for a new customer.", False, None, None, None, "judgment_or_relationship", "not_checkable", None, None, "Tailored change-management plans are subjective/judgmental."),

    # Card 45: Sales development representative (Customer & Marketing)
    (45, 1, "Research live private company org charts, budgets, and buying intent across the open web.", False, None, None, None, "requires_private_data", "not_checkable", None, None, "Requires live external/private sales intelligence data."),
    (45, 2, "Write persuasive personalized cold sales outreach emails optimizing for prospect reply rates.", False, None, None, None, "subjective_quality", "not_checkable", None, None, "Persuasive sales copy quality is subjective."),
    (45, 3, "Classify inbound prospect email replies into a closed CRM disposition enum (interested, OOO, unsubscribe, wrong_person, not_interested) -> CRM JSON.", True, "Verify disposition is in closed enum and matches labeled intent.", None, "reference_based", None, "small_model_skill_or_tool", None, None, "Bounded reply classification."),

    # Card 46: Inside-sales representative (Customer & Marketing)
    (46, 1, "Compile a structured pre-call brief JSON from bounded CRM notes, deal stage, and prior emails -> call brief JSON.", True, "Verify deal amount, stage, contact names, and cited notes match input CRM JSON.", None, "constraint_based", None, "small_model_skill_or_tool", None, None, "Grounded CRM brief."),
    (46, 2, "Draft a persuasive custom commercial proposal tailored to a buyer's political and competitive context.", False, None, None, None, "subjective_quality", "not_checkable", None, None, "Persuasive commercial proposals depend on subjective judgment."),
    (46, 3, "Schedule follow-up touchpoint dates from last-contact date and cadence offset rules -> sequence schedule JSON.", True, "Verify exact follow-up dates >= as_of and recipient email.", "ISO 8601 (W3C Date and Time Formats)", "published_standard", None, "no_llm_needed", "schedule_reminder_plan", None, "Deterministic follow-up cadence calculation."),

    # Card 47: Account manager (Customer & Marketing)
    (47, 1, "Spot subtle future upsell/expansion buying signals across executive relationships.", False, None, None, None, "no_ground_truth", "not_checkable", None, None, "Predictive expansion signals lack deterministic ground truth."),
    (47, 2, "Summarize a bounded CRM interaction log into a chronological account history JSON -> history JSON.", True, "Verify chronological order and source-entry ID citation on every event.", "RFC 3339 (Timestamps)", "published_standard", None, "small_model_skill_or_tool", None, None, "Bounded chronological summary."),
    (47, 3, "Populate a structured renewal order form JSON from existing contract terms and approved uplift rate -> renewal JSON.", True, "Verify cent-exact uplifted total and contract metadata match input.", None, "constraint_based", None, "small_model_skill_or_tool", None, None, "Constrained renewal drafting + arithmetic check."),

    # Card 48: Retail sales associate (Customer & Marketing)
    (48, 1, "Recommend products in-person based on a shopper's taste, fit, and personal preferences.", False, None, None, None, "subjective_quality", "not_checkable", None, None, "Personal shopping taste recommendations are subjective."),
    (48, 2, "Query live proprietary store POS inventory counts across retail branches.", False, None, None, None, "requires_private_data", "not_checkable", None, None, "Depends on live proprietary POS inventory state."),
    (48, 3, "Physically scan items, bag merchandise, and assist shoppers at a retail checkout counter.", False, None, None, None, "physical_action", "not_checkable", None, None, "Physical in-store assistance."),

    # Card 49: E-commerce merchandiser (Customer & Marketing)
    (49, 1, "Generate persuasive brand-voice marketing product descriptions to maximize conversion.", False, None, None, None, "subjective_quality", "not_checkable", None, None, "Marketing copy appeal is subjective."),
    (49, 2, "Tag product title/spec text into a closed Schema.org Product category and attribute taxonomy -> tagged JSON.", True, "Verify Schema.org fields and attribute values come from closed taxonomy and match spec text.", "Schema.org Product", "published_standard", None, "small_model_skill_or_tool", None, None, "Closed-taxonomy catalog tagging."),
    (49, 3, "Flag catalog product records missing required Schema.org attributes (SKU, price, image alt, category) -> gap report JSON.", True, "Verify exact validity flag and sorted missing-field codes.", "Schema.org Product", "published_standard", None, "no_llm_needed", "tabular_schema_validate", "json-schema-validate-report", "Deterministic catalog completeness audit."),

    # Card 50: Market-research analyst (Customer & Marketing)
    (50, 1, "Classify open-ended survey responses into a closed thematic codebook and report exact counts -> synthesis JSON.", True, "Verify every response ID is assigned a valid codebook tag and counts sum to N.", None, "reference_based", None, "small_model_skill_or_tool", None, None, "Closed-codebook survey coding."),
    (50, 2, "Extract participant quotes matching predefined research-question tags from a bounded interview transcript -> tagged quotes JSON.", True, "Verify every extracted quote is a verbatim substring of the transcript.", None, "constraint_based", None, "small_model_skill_or_tool", None, None, "Grounded quote extraction."),
    (50, 3, "Interpret qualitative market research into strategic brand and positioning recommendations.", False, None, None, None, "subjective_quality", "not_checkable", None, None, "Strategic research interpretation is subjective."),

    # Card 51: Social-media coordinator (Customer & Marketing)
    (51, 1, "Schedule social post dispatch timestamps from campaign dates and offset rules -> dispatch schedule JSON.", True, "Verify exact ISO dates and target channel/recipient fields.", "ISO 8601 (W3C Date and Time Formats)", "published_standard", None, "no_llm_needed", "schedule_reminder_plan", None, "Deterministic posting calendar."),
    (51, 2, "Write creative social-media post variants optimized for audience engagement and brand humor.", False, None, None, None, "subjective_quality", "not_checkable", None, None, "Creative social copy quality is subjective."),
    (51, 3, "Aggregate structured campaign impressions, clicks, and CTR by channel into a performance report JSON -> report JSON.", True, "Verify exact segment filters and metric arithmetic.", None, "constraint_based", None, "no_llm_needed", "tax_kpi_segment", None, "Deterministic campaign metric rollup."),

    # Card 52: Content writer (Customer & Marketing)
    (52, 1, "Draft a creative editorial outline balancing reader engagement, narrative arc, and thought leadership.", False, None, None, None, "subjective_quality", "not_checkable", None, None, "Editorial outline quality is subjective."),
    (52, 2, "Produce original long-form first-draft articles with compelling prose and voice.", False, None, None, None, "subjective_quality", "not_checkable", None, None, "Creative long-form prose quality is subjective."),
    (52, 3, "Reformat a bounded source article into a structured summary card JSON meeting strict character caps and grounded fact checks -> card JSON.", True, "Verify character limits, schema keys, and verbatim fact grounding in source text.", None, "constraint_based", None, "small_model_skill_or_tool", None, None, "Constrained structural repurposing."),

    # Card 53: Copywriter (Customer & Marketing)
    (53, 1, "Produce creative advertising campaign headline and body variants.", False, None, None, None, "subjective_quality", "not_checkable", None, None, "Advertising creativity is subjective."),
    (53, 2, "Design and interpret live market A/B messaging tests across customer cohorts.", False, None, None, None, "requires_private_data", "not_checkable", None, None, "Depends on live audience response data."),
    (53, 3, "Refine copy for nuanced brand voice, emotional resonance, and cultural tone.", False, None, None, None, "subjective_quality", "not_checkable", None, None, "Brand voice refinement is subjective."),

    # Card 54: SEO specialist (Customer & Marketing)
    (54, 1, "Audit an HTML page for deterministic technical SEO/accessibility elements (title, heading hierarchy, img alt, contrast) -> audit JSON.", True, "Verify exact sorted list of HTML structural/accessibility defects.", "W3C WCAG 2.2", "published_standard", None, "no_llm_needed", "wcag_html_audit", None, "Deterministic static HTML audit."),
    (54, 2, "Cluster a bounded keyword list into predefined intent/topic buckets -> keyword-cluster JSON.", True, "Verify every input keyword appears exactly once in a valid bucket.", None, "reference_based", None, "small_model_skill_or_tool", None, None, "Bounded text clustering/classification."),
    (54, 3, "Draft a strategic editorial SEO optimization brief to outrank competitors in live search algorithms.", False, None, None, None, "no_ground_truth", "not_checkable", None, None, "Live search ranking outcomes lack deterministic ground truth."),

    # Card 55: Email-marketing specialist (Customer & Marketing)
    (55, 1, "Filter structured contact records by deterministic region and minimum-spend segmentation rules -> sorted segment IDs JSON.", True, "Verify exact sorted list of matching contact IDs.", None, "constraint_based", None, "no_llm_needed", "tax_kpi_segment", None, "Deterministic audience segmentation."),
    (55, 2, "Build a deterministic time-offset lifecycle email dispatch schedule from signup/due date rules -> journey JSON.", True, "Verify exact dispatch dates and recipient addresses.", "ISO 8601 (W3C Date and Time Formats)", "published_standard", None, "no_llm_needed", "schedule_reminder_plan", None, "Deterministic drip schedule."),
    (55, 3, "Monitor live ISP inbox placement, sender reputation, and bounce telemetry across mail providers.", False, None, None, None, "requires_private_data", "not_checkable", None, None, "Requires live proprietary ISP deliverability telemetry."),

    # Card 56: Media buyer (Customer & Marketing)
    (56, 1, "Optimize real-time ad auction bids and cross-channel budgets against live ROAS.", False, None, None, None, "requires_private_data", "not_checkable", None, None, "Requires live auction/spend feedback loops."),
    (56, 2, "Monitor live programmatic ad placements across third-party publisher inventory.", False, None, None, None, "requires_private_data", "not_checkable", None, None, "Depends on live ad-exchange telemetry."),
    (56, 3, "Classify a bounded publisher page excerpt against a closed brand-safety exclusion category list -> safety JSON.", True, "Verify category in closed enum and cited offending span when flagged.", None, "reference_based", None, "small_model_skill_or_tool", None, None, "Closed-set content-safety classification."),

    # Card 57: PR coordinator (Customer & Marketing)
    (57, 1, "Monitor live news wires and social channels for breaking media mentions.", False, None, None, None, "requires_private_data", "not_checkable", None, None, "Depends on live external media feeds."),
    (57, 2, "Draft public-facing press releases balancing reputational nuance, media framing, and executive tone.", False, None, None, None, "subjective_quality", "not_checkable", None, None, "PR tone and media framing are subjective."),
    (57, 3, "Summarize a bounded clip packet of articles into a structured stakeholder brief JSON with source URLs and sentiment tags -> brief JSON.", True, "Verify every cited article ID/URL exists in packet and sentiment is in closed enum.", None, "constraint_based", None, "small_model_skill_or_tool", None, None, "Bounded grounded clip summary."),

    # Card 58: Translator (Customer & Marketing)
    (58, 1, "Translate bounded technical/UI strings paired with a mandatory bilingual glossary JSON -> target-language JSON preserving placeholders and glossary terms.", True, "Verify exact placeholder preservation, valid BCP 47 tag, and mandatory glossary term usage.", "RFC 5646 (BCP 47 Language Tags)", "published_standard", None, "small_model_skill_or_tool", None, "bcp47-tag-canonicalize", "Constrained glossary-checked translation; broader fluency requires larger models."),
    (58, 2, "Refine literary or marketing translations for stylistic nuance, idiom, and emotional cadence.", False, None, None, None, "subjective_quality", "not_checkable", None, None, "Stylistic nuance is inherently subjective."),
    (58, 3, "Culturally transcreate brand messaging for local idioms and social sensibilities.", False, None, None, None, "subjective_quality", "not_checkable", None, None, "Cultural adaptation/transcreation is subjective."),

    # Card 59: Transcriptionist (Customer & Marketing)
    (59, 1, "Transcribe raw speech audio waveforms into text (audio modality outside text-only <=3B LLM scope).", False, None, None, None, "physical_action", "not_checkable", None, None, "Speech-to-text requires an ASR audio pipeline rather than text-only LLM verification; non-text modality."),
    (59, 2, "Format start/end millisecond offsets into strict W3C WebVTT cue timestamp lines -> WebVTT cue string.", True, "Verify exact HH:MM:SS.mmm --> HH:MM:SS.mmm WebVTT syntax.", "W3C WebVTT", "published_standard", None, "no_llm_needed", "metadata_webvtt_ops", "rfc3339-validate-repair", "Deterministic timestamp formatting."),
    (59, 3, "Check a transcript excerpt against a provided domain-terminology glossary JSON to flag likely misspelled technical terms -> correction JSON.", True, "Verify every flagged term appears in transcript and suggested canonical term is in glossary.", None, "reference_based", None, "small_model_skill_or_tool", None, None, "Bounded glossary verification."),

    # Card 60: Market-intelligence analyst (Customer & Marketing)
    (60, 1, "Track live external competitor launches, hiring, and private channel announcements.", False, None, None, None, "requires_private_data", "not_checkable", None, None, "Requires live external intelligence feeds."),
    (60, 2, "Monitor live external competitor pricing pages and promotional changes.", False, None, None, None, "requires_private_data", "not_checkable", None, None, "Requires live external web monitoring."),
    (60, 3, "Diff two provided structured product-pricing JSON snapshots and report exact added/removed/changed SKUs -> RFC 6902 diff summary.", True, "Verify exact changed SKU set and numeric price deltas.", "RFC 6902 (JSON Patch)", "published_standard", None, "small_model_skill_or_tool", None, "json-patch-diff", "Unmeasured scriptable candidate here; P90 json-patch-diff already proved code_solvable=True (117+8/125 pub, 52+3/55 sealed)."),

    # Card 61: Help-desk technician (Software & IT)
    (61, 1, "Validate an IT access ticket JSON against allowed roles, SoD conflicts, and CIDR rules -> approval/denial JSON.", True, "Verify exact SoD, CIDR, and compliant booleans.", "RFC 4632 (CIDR)", "published_standard", None, "no_llm_needed", "rbac_network_audit", "cidr-subnet-calc", "Deterministic access-policy validation."),
    (61, 2, "Match an incident description to a closed catalog of known-issue runbook IDs and extract required parameters -> runbook call JSON.", True, "Verify runbook ID in catalog and all required parameter keys populated from input.", None, "reference_based", None, "small_model_skill_or_tool", None, None, "Bounded runbook classification + parameter extraction."),
    (61, 3, "Triage novel, ambiguous multi-system production outages requiring judgment on escalation priority.", False, None, None, None, "judgment_or_relationship", "not_checkable", None, None, "Unstructured novel escalation requires engineering judgment."),

    # Card 62: Systems administrator (Software & IT)
    (62, 1, "Compute fleet patch-compliance percentage from structured host patch-status records -> compliance JSON.", True, "Verify exact patch_pct to two decimals.", None, "constraint_based", None, "no_llm_needed", "metadata_webvtt_ops", None, "Deterministic patch-compliance rollup."),
    (62, 2, "Check structured backup snapshot timestamps against retention-window expiry rules -> overdue/expired backup IDs JSON.", True, "Verify exact overdue/due_soon/ok backup IDs.", "ISO 8601 (W3C Date and Time Formats)", "published_standard", None, "no_llm_needed", "deadline_obligation_tracker", None, "Deterministic backup-retention check."),
    (62, 3, "Diagnose and remediate unfamiliar production host failures across live OS, storage, and kernel subsystems.", False, None, None, None, "requires_private_data", "not_checkable", None, None, "Requires live host telemetry and interactive remediation judgment."),

    # Card 63: Cloud operations engineer (Software & IT)
    (63, 1, "Author Infrastructure-as-Code (Terraform/CloudFormation) modules from an architecture spec -> valid IaC passing static lint/plan checks.", True, "Verify IaC parses cleanly and satisfies static policy/security checks.", None, "constraint_based", None, "needs_larger_model", None, None, "Multi-resource IaC generation beyond <=3B."),
    (63, 2, "Autoscale live cloud clusters in response to real-time production traffic and cost constraints.", False, None, None, None, "requires_private_data", "not_checkable", None, None, "Live production autoscaling telemetry/control loop."),
    (63, 3, "Serve as incident commander coordinating engineers, executives, and customer comms during a live outage.", False, None, None, None, "judgment_or_relationship", "not_checkable", None, None, "Live incident leadership and stakeholder judgment."),

    # Card 64: Network administrator (Software & IT)
    (64, 1, "Validate IP addresses against RFC 4632 CIDR allowlists and RBAC rules -> network compliance JSON.", True, "Verify exact ip_allowed and compliant flags.", "RFC 4632 (CIDR)", "published_standard", None, "no_llm_needed", "rbac_network_audit", "cidr-subnet-calc", "Deterministic CIDR/config check; overlaps P90 cidr-subnet-calc."),
    (64, 2, "Monitor live network telemetry, packet loss, and BGP routing tables across production gear.", False, None, None, None, "requires_private_data", "not_checkable", None, None, "Requires live proprietary network telemetry."),
    (64, 3, "Generate a standard router/firewall config change JSON from a bounded change-ticket spec -> validated change JSON.", True, "Verify schema, valid CIDR/IPv6 syntax, and no forbidden wildcard rules.", "RFC 5952 (IPv6 Canonical Text)", "published_standard", None, "small_model_skill_or_tool", None, "ipv6-canonical-text", "Bounded config template generation."),

    # Card 65: Database administrator (Software & IT)
    (65, 1, "Audit structured database backup logs against required retention and recency windows -> backup status JSON.", True, "Verify exact overdue/due_soon/ok backup job IDs.", "ISO 8601 (W3C Date and Time Formats)", "published_standard", None, "no_llm_needed", "deadline_obligation_tracker", None, "Deterministic backup schedule audit."),
    (65, 2, "Tune live production database query plans, indexes, and memory buffers under real workloads.", False, None, None, None, "requires_private_data", "not_checkable", None, None, "Depends on live production database workload and hardware state."),
    (65, 3, "Plan zero-downtime schema migrations and maintenance windows across interdependent production services.", False, None, None, None, "judgment_or_relationship", "not_checkable", None, None, "Production risk trade-offs require engineering judgment."),

    # Card 66: Software developer (Software & IT)
    (66, 1, "Implement a specified feature function and unit tests in a codebase -> code passing compiler and hidden unit test suite.", True, "Verify build succeeds and all unit/property tests pass.", None, "constraint_based", None, "needs_larger_model", None, None, "Open-ended multi-file code/test synthesis beyond <=3B."),
    (66, 2, "Refactor an existing function/module while preserving behavior and updating docstrings -> code passing existing test suite and linter.", True, "Verify all existing tests pass and static linter reports zero new warnings.", None, "constraint_based", None, "needs_larger_model", None, None, "Behavior-preserving code refactoring beyond <=3B."),
    (66, 3, "Diagnose and patch a failing bug from a stack trace and repository slice -> patch passing reproduction and regression tests.", True, "Verify failing test now passes with zero regressions.", None, "constraint_based", None, "needs_larger_model", None, None, "Multi-step code debugging beyond <=3B."),

    # Card 67: QA tester (Software & IT)
    (67, 1, "Generate structured boundary and equivalence-partition test cases JSON from a bounded API/feature spec -> test-case JSON.", True, "Verify JSON schema, valid input types, and coverage of every stated spec constraint.", "JSON Schema 2020-12", "published_standard", None, "small_model_skill_or_tool", None, None, "Bounded spec-to-test-case drafting."),
    (67, 2, "Execute/verify structured regression pass/fail counts against a release threshold -> pass-rate and compliance JSON.", True, "Verify exact pass percentage and threshold flag.", None, "constraint_based", None, "no_llm_needed", "metadata_webvtt_ops", None, "Deterministic regression-suite rollup."),
    (67, 3, "Cluster failing test stack-trace snippets into a closed set of failure-category labels -> clustered failure JSON.", True, "Verify every test ID is assigned a valid cluster label matching normalized exception signature.", None, "reference_based", None, "small_model_skill_or_tool", None, None, "Bounded failure-log classification."),

    # Card 68: Test automation engineer (Software & IT)
    (68, 1, "Build end-to-end automated browser/API test suites from user-journey specs -> executable test code passing against staging.", True, "Verify test suite executes with zero syntax errors and detects injected regressions.", None, "constraint_based", None, "needs_larger_model", None, None, "Multi-file test-automation engineering beyond <=3B."),
    (68, 2, "Update brittle selectors and assertions in broken UI test scripts after a DOM diff -> repaired test script passing suite.", True, "Verify repaired test passes on updated DOM fixture.", None, "constraint_based", None, "needs_larger_model", None, None, "Code maintenance across DOM diffs beyond <=3B."),
    (68, 3, "Diagnose root cause of flaky CI test failures across logs, timing, and environment diffs -> root-cause classification + patch.", True, "Verify fix eliminates failure on deterministic repro fixture.", None, "constraint_based", None, "needs_larger_model", None, None, "Multi-step flaky-test diagnosis beyond <=3B."),

    # Card 69: DevOps engineer (Software & IT)
    (69, 1, "Author CI/CD workflow YAML pipelines from build/test/deploy requirements -> valid workflow YAML passing schema lint.", True, "Verify YAML parses cleanly against CI schema and includes all required jobs.", "JSON Schema 2020-12", "published_standard", None, "needs_larger_model", None, None, "Multi-stage pipeline generation beyond <=3B."),
    (69, 2, "Coordinate live production rollouts, canary health checks, and go/no-go deployment decisions.", False, None, None, None, "judgment_or_relationship", "not_checkable", None, None, "Live deployment judgment under production telemetry."),
    (69, 3, "Design safe database and service rollback procedures for stateful production releases.", True, "Verify rollback script restores exact pre-migration schema/state on test fixture.", None, "constraint_based", None, "needs_larger_model", None, None, "Complex stateful rollback engineering beyond <=3B."),

    # Card 70: Data engineer (Software & IT)
    (70, 1, "Write ETL/SQL transformation pipeline code from source/target schemas and business rules -> executable pipeline passing data tests.", True, "Verify pipeline produces exact expected target rows on fixture datasets.", None, "constraint_based", None, "needs_larger_model", None, None, "Multi-step ETL code generation beyond <=3B."),
    (70, 2, "Validate incoming structured dataset records against required-field, type, range, and enum JSON Schema rules -> validation report JSON.", True, "Verify exact valid boolean and sorted error codes.", "JSON Schema 2020-12", "published_standard", None, "no_llm_needed", "tabular_schema_validate", "json-schema-validate-report", "Deterministic schema validation."),
    (70, 3, "Detect numeric distribution anomalies and duplicate keys in a structured data batch -> anomaly and duplicate report JSON.", True, "Verify exact flagged outlier IDs.", None, "constraint_based", None, "no_llm_needed", "numeric_anomaly_detect", None, "Deterministic data-quality outlier check."),

    # Card 71: Data analyst (Software & IT)
    (71, 1, "Translate a natural-language analytical question over a provided SQLite schema into a read-only SQL query -> SQL returning exact result set.", True, "Verify SQL executes read-only on fixture DB and returns exact expected rows.", None, "constraint_based", None, "needs_larger_model", None, None, "Complex multi-join NL-to-SQL beyond <=3B reliability bar (simple single-table may fit <=3B)."),
    (71, 2, "Design an intuitive, visually effective executive BI dashboard layout.", False, None, None, None, "subjective_quality", "not_checkable", None, None, "Visual dashboard design quality is subjective."),
    (71, 3, "Explain root business causes behind unexpected metric movements across unrecorded external events.", False, None, None, None, "no_ground_truth", "not_checkable", None, None, "Causal business attribution outside the dataset has no ground truth."),

    # Card 72: Business-intelligence analyst (Software & IT)
    (72, 1, "Negotiate canonical organization-wide KPI definitions across competing business units.", False, None, None, None, "judgment_or_relationship", "not_checkable", None, None, "Cross-functional metric governance is organizational judgment."),
    (72, 2, "Draft structured metric summary bullets strictly grounded in a bounded BI table JSON -> narrative JSON.", True, "Verify every reported KPI value and percentage delta matches input JSON.", None, "constraint_based", None, "small_model_skill_or_tool", None, None, "Constrained metric-grounded summary."),
    (72, 3, "Trigger deterministic anomaly alerts on structured KPI time-series values exceeding z-score threshold -> alert IDs JSON.", True, "Verify exact sorted list of anomalous metric IDs.", None, "constraint_based", None, "no_llm_needed", "numeric_anomaly_detect", None, "Deterministic anomaly alerting."),

    # Card 73: Data scientist (Software & IT)
    (73, 1, "Hypothesize and engineer domain-informed predictive features on open-ended tabular ML problems.", False, None, None, None, "no_ground_truth", "not_checkable", None, None, "Exploratory feature discovery has no single deterministic answer."),
    (73, 2, "Design, train, and select statistical/ML models optimizing out-of-sample generalization.", False, None, None, None, "no_ground_truth", "not_checkable", None, None, "Open-ended modeling choices have no single deterministic acceptance check."),
    (73, 3, "Analyze an A/B experiment summary table (counts, conversions) to compute exact test statistics and p-values -> experiment report JSON.", True, "Verify exact conversion rates, z-stat/p-value within floating tolerance, and decision flag.", None, "constraint_based", None, "small_model_skill_or_tool", None, None, "Unmeasured scriptable/tool candidate (classical hypothesis test)."),

    # Card 74: Machine-learning engineer (Software & IT)
    (74, 1, "Compute exact benchmark evaluation metrics (accuracy, precision, recall, F1, failures) from prediction JSONL -> eval summary JSON.", True, "Verify exact metric values to four decimals against reference.", None, "constraint_based", None, "small_model_skill_or_tool", None, None, "Unmeasured scriptable candidate (standard metric calculation)."),
    (74, 2, "Build and deploy production ML serving/training orchestration workflows across GPU clusters.", True, "Verify workflow manifests pass schema validation and dry-run checks.", None, "constraint_based", None, "needs_larger_model", None, None, "Complex ML systems engineering beyond <=3B."),
    (74, 3, "Monitor live production model drift, latency SLOs, and silent data degradation.", False, None, None, None, "requires_private_data", "not_checkable", None, None, "Depends on live production inference telemetry."),

    # Card 75: Cybersecurity analyst (Software & IT)
    (75, 1, "Correlate structured security alert numeric/IP records against CIDR allowlists and anomaly rules -> correlated alert JSON.", True, "Verify exact non-compliant/anomalous alert IDs.", "OASIS STIX 2.1", "published_standard", None, "no_llm_needed", "rbac_network_audit", "cidr-subnet-calc", "Deterministic rule/CIDR correlation."),
    (75, 2, "Extract IOCs (IPs, domains, hashes, CVEs) from unstructured threat reports into strict OASIS STIX 2.1 indicator JSON -> STIX JSON.", True, "Verify STIX 2.1 schema, valid IP/hash syntax, and verbatim grounding in source report.", "OASIS STIX 2.1", "published_standard", None, "small_model_skill_or_tool", None, "ipv6-canonical-text", "Bounded IOC extraction into STIX 2.1."),
    (75, 3, "Execute automated host isolation or credential-revocation containment actions on live production systems.", False, None, None, None, "judgment_or_relationship", "not_checkable", None, None, "High-blast-radius live containment requires security-ops authorization/judgment."),

    # Card 76: SOC analyst (Software & IT)
    (76, 1, "Classify structured/semi-structured SIEM alerts into a closed triage disposition (true_positive, benign, needs_investigation) with cited fields -> triage JSON.", True, "Verify disposition in closed enum and cited alert fields match input.", "OASIS STIX 2.1", "published_standard", None, "small_model_skill_or_tool", None, None, "Bounded alert triage classification."),
    (76, 2, "Decide whether an ambiguous security incident warrants executive/legal breach escalation.", False, None, None, None, "judgment_or_relationship", "not_checkable", None, None, "Incident escalation involves legal and operational risk judgment."),
    (76, 3, "Compile a chronological SOC incident timeline JSON from bounded alert and analyst note records -> timeline JSON.", True, "Verify chronological RFC 3339 ordering and source-record ID citations.", "RFC 3339 (Timestamps)", "published_standard", None, "small_model_skill_or_tool", None, "rfc3339-validate-repair", "Bounded incident documentation."),

    # Card 77: Identity-and-access administrator (Software & IT)
    (77, 1, "Validate structured account provisioning requests against allowed role catalog and CIDR rules -> provisioning decision JSON.", True, "Verify exact allowed/compliant decision and conflict flags.", "NIST SP 800-53 Rev. 5", "published_standard", None, "no_llm_needed", "rbac_network_audit", "cidr-subnet-calc", "Deterministic provisioning policy check."),
    (77, 2, "Audit structured user-role assignments for segregation-of-duties (SoD) conflicts -> access review JSON.", True, "Verify exact sod_violation boolean.", "NIST SP 800-53 Rev. 5", "published_standard", None, "no_llm_needed", "rbac_network_audit", None, "Deterministic RBAC access review."),
    (77, 3, "Enforce deterministic RBAC and IP-allowlist policy rules across structured identity records -> enforcement JSON.", True, "Verify exact sod_violation, ip_allowed, and compliant flags.", "NIST SP 800-53 Rev. 5", "published_standard", None, "no_llm_needed", "rbac_network_audit", None, "Deterministic policy enforcement."),

    # Card 78: IT asset manager (Software & IT)
    (78, 1, "Clean, normalize, and deduplicate structured IT hardware/asset inventory records -> canonical asset list and duplicate count JSON.", True, "Verify canonical keys and exact duplicate count.", "RFC 4180 (CSV)", "published_standard", None, "no_llm_needed", "record_clean_dedup", "csv-rfc4180-serialize", "Deterministic asset inventory deduplication."),
    (78, 2, "Track software license expiration dates against current date and renewal window -> overdue/due_soon/ok license IDs JSON.", True, "Verify exact bucket assignments.", "ISO 8601 (W3C Date and Time Formats)", "published_standard", None, "no_llm_needed", "deadline_obligation_tracker", None, "Deterministic license tracking."),
    (78, 3, "Schedule hardware refresh notifications from purchase/warranty end dates and offset rules -> refresh schedule JSON.", True, "Verify exact overdue/due_soon/ok refresh IDs.", "ISO 8601 (W3C Date and Time Formats)", "published_standard", None, "no_llm_needed", "deadline_obligation_tracker", None, "Deterministic refresh scheduling."),

    # Card 79: Technical writer (Software & IT)
    (79, 1, "Generate structured release notes grouped by Conventional Commit type (feat, fix, breaking) from a git commit log -> release notes JSON/Markdown.", True, "Verify every commit SHA/type is placed in the right section and no commit is invented.", "Conventional Commits 1.0.0", "published_standard", None, "small_model_skill_or_tool", None, None, "Directly adjacent to P90 conventional-commit."),
    (79, 2, "Author comprehensive end-user product manuals requiring pedagogical structure and clear prose.", False, None, None, None, "subjective_quality", "not_checkable", None, None, "Pedagogical clarity and manual prose quality are subjective."),
    (79, 3, "Synthesize a valid OpenAPI 3.1.1 path-item document from a prose route specification -> OpenAPI JSON.", True, "Verify strict OpenAPI 3.1.1 schema validity and exact route/parameter/response fidelity.", "OpenAPI 3.1.1", "published_standard", None, "small_model_skill_or_tool", None, "openapi-path-item", "Matches P90 openapi-path-item (code_solvable=False in standards-families: 0+8/125 pub, 0+3/55 sealed)."),

    # Card 80: Product manager (Software & IT)
    (80, 1, "Classify bounded customer feedback items into a closed feature-area and sentiment taxonomy -> summary JSON.", True, "Verify every feedback ID has valid tags and counts match input.", None, "reference_based", None, "small_model_skill_or_tool", None, None, "Closed-taxonomy feedback synthesis."),
    (80, 2, "Author product strategy requirements balancing user desirability, engineering trade-offs, and roadmap bets.", False, None, None, None, "judgment_or_relationship", "not_checkable", None, None, "Product prioritization and requirements trade-offs are judgmental."),
    (80, 3, "Draft a structured stakeholder status update JSON strictly from a bounded sprint-completion table -> status JSON.", True, "Verify exact milestone counts and status enums match input table.", None, "constraint_based", None, "small_model_skill_or_tool", None, None, "Grounded structured status summary."),

    # Card 81: Production-line operator (Engineering & Industry)
    (81, 1, "Physically oversee industrial robotic cells and intervene safely on the factory floor.", False, None, None, None, "physical_action", "not_checkable", None, None, "Physical factory-floor supervision."),
    (81, 2, "Execute physical tooling and line changeovers between production runs.", False, None, None, None, "physical_action", "not_checkable", None, None, "Physical mechanical changeover."),
    (81, 3, "Handle physical jams, mechanical faults, and safety stops on a live production line.", False, None, None, None, "physical_action", "not_checkable", None, None, "Physical floor exception handling."),

    # Card 82: Machine operator (Engineering & Industry)
    (82, 1, "Operate and monitor physical CNC/industrial machine controls on the shop floor.", False, None, None, None, "physical_action", "not_checkable", None, None, "Physical machine operation."),
    (82, 2, "Flag out-of-spec statistical sensor drift points in a structured SPC measurement log -> anomaly IDs JSON.", True, "Verify exact set of measurement IDs exceeding control threshold.", None, "constraint_based", None, "no_llm_needed", "numeric_anomaly_detect", None, "Deterministic SPC outlier check."),
    (82, 3, "Physically supervise running industrial equipment for noise, vibration, and safety hazards.", False, None, None, None, "physical_action", "not_checkable", None, None, "Physical sensory equipment supervision."),

    # Card 83: Quality-control inspector (Engineering & Industry)
    (83, 1, "Run industrial camera/computer-vision inspection hardware on physical manufactured parts.", False, None, None, None, "physical_action", "not_checkable", None, None, "Hardware vision inspection (non-text modality)."),
    (83, 2, "Judge borderline cosmetic or functional manufacturing defects in gray areas.", False, None, None, None, "judgment_or_relationship", "not_checkable", None, None, "Borderline defect disposition requires human QC judgment."),
    (83, 3, "Make final lot accept/reject quality disposition decisions with safety and warranty liability.", False, None, None, None, "judgment_or_relationship", "not_checkable", None, None, "Final QC sign-off carries accountability/judgment."),

    # Card 84: Maintenance technician (Engineering & Industry)
    (84, 1, "Predict future mechanical equipment failures from telemetry prior to breakdown.", False, None, None, None, "no_ground_truth", "not_checkable", None, None, "Predictive maintenance failure timing lacks ground truth at prediction time."),
    (84, 2, "Retrieve the matching diagnostic checklist steps from a bounded equipment manual JSON given fault codes -> checklist JSON.", True, "Verify fault code maps to exact manual section and steps.", None, "reference_based", None, "small_model_skill_or_tool", None, None, "Closed-book fault-code lookup."),
    (84, 3, "Schedule preventive maintenance work-order due dates from equipment intervals and offset rules -> dispatch schedule JSON.", True, "Verify exact due/reminder dates.", "ISO 8601 (W3C Date and Time Formats)", "published_standard", None, "no_llm_needed", "schedule_reminder_plan", None, "Deterministic preventive maintenance scheduling."),

    # Card 85: Industrial engineer (Engineering & Industry)
    (85, 1, "Build a discrete-event throughput simulation model from structured station cycle times and routing probabilities -> simulation script + metrics.", True, "Verify script executes and matches analytical queueing bounds on deterministic cases.", None, "constraint_based", None, "needs_larger_model", None, None, "Simulation modeling beyond <=3B."),
    (85, 2, "Design physical factory-floor layouts balancing safety, ergonomics, and material flow.", False, None, None, None, "judgment_or_relationship", "not_checkable", None, None, "Spatial/ergonomic layout design involves multi-objective judgment."),
    (85, 3, "Identify the bottleneck station and critical path from a structured station-duration DAG -> critical path JSON.", True, "Verify exact project duration and critical-path station IDs.", None, "constraint_based", None, "no_llm_needed", "cpm_eta_pricing", None, "Deterministic CPM bottleneck identification."),

    # Card 86: Process engineer (Engineering & Industry)
    (86, 1, "Flag anomalous readings in a structured process-sensor CSV exceeding modified z-score threshold -> anomaly IDs JSON.", True, "Verify exact flagged sensor-reading IDs.", "RFC 4180 (CSV)", "published_standard", None, "no_llm_needed", "numeric_anomaly_detect", None, "Deterministic sensor anomaly flagging."),
    (86, 2, "Tune live physical chemical/manufacturing process parameters on plant equipment.", False, None, None, None, "physical_action", "not_checkable", None, None, "Physical plant parameter tuning."),
    (86, 3, "Conduct experimental root-cause engineering trials to improve physical manufacturing yields.", False, None, None, None, "no_ground_truth", "not_checkable", None, None, "Experimental yield optimization lacks deterministic ground truth."),

    # Card 87: CAD drafter (Engineering & Industry)
    (87, 1, "Create 2D/3D engineering CAD geometry and assemblies from conceptual design briefs.", False, None, None, None, "physical_action", "not_checkable", None, None, "CAD geometric modeling is non-text visual/spatial CAD authoring."),
    (87, 2, "Sort drawing revision identifiers by SemVer/revision precedence and flag obsolete superseded drawings -> revision index JSON.", True, "Verify exact sorted revision order and expired IDs.", "SemVer 2.0.0", "published_standard", None, "no_llm_needed", "version_retention_index", "semver-precedence-sort", "Deterministic revision indexing."),
    (87, 3, "Check structured CAD title-block/layer metadata JSON against required drawing-standards fields -> check JSON.", True, "Verify exact missing/invalid metadata field codes.", "JSON Schema 2020-12", "published_standard", None, "no_llm_needed", "tabular_schema_validate", "json-schema-validate-report", "Deterministic drawing metadata lint."),

    # Card 88: Mechanical engineer (Engineering & Industry)
    (88, 1, "Explore novel mechanical design concepts trading off manufacturability, weight, and aesthetics.", False, None, None, None, "subjective_quality", "not_checkable", None, None, "Open-ended mechanical concept exploration."),
    (88, 2, "Write and verify closed-form structural/thermal engineering calculation code from given loads and material properties -> calculation JSON.", True, "Verify numerical answers match analytical equations within tolerance and units reconcile.", None, "constraint_based", None, "needs_larger_model", None, None, "Domain-heavy engineering calculations beyond <=3B."),
    (88, 3, "Flag out-of-tolerance numeric anomalies in structured mechanical test-rig CSV logs -> anomaly IDs JSON.", True, "Verify exact outlier IDs.", "RFC 4180 (CSV)", "published_standard", None, "no_llm_needed", "numeric_anomaly_detect", None, "Deterministic test-log outlier check."),

    # Card 89: Electrical engineer (Engineering & Industry)
    (89, 1, "Review electrical schematics and PCB netlists for design-rule violations and electrical safety -> review findings JSON.", True, "Verify detected rule violations match known injected schematic faults.", None, "constraint_based", None, "needs_larger_model", None, None, "Specialized circuit-domain analysis beyond <=3B."),
    (89, 2, "Author SPICE/circuit simulation netlists from component specs -> valid netlist producing expected operating point.", True, "Verify simulation output voltages/currents within tolerance.", None, "constraint_based", None, "needs_larger_model", None, None, "Domain-specific simulation authoring beyond <=3B."),
    (89, 3, "Trace electrical faults across physical hardware boards using oscilloscopes and multimeters.", False, None, None, None, "physical_action", "not_checkable", None, None, "Physical bench troubleshooting."),

    # Card 90: Civil engineer (Engineering & Industry)
    (90, 1, "Compute exact material takeoff totals from a structured bill-of-quantities JSON and unit-price table -> takeoff total JSON.", True, "Verify cent-exact BOM total.", None, "constraint_based", None, "no_llm_needed", "cpm_eta_pricing", None, "Deterministic BOM takeoff arithmetic."),
    (90, 2, "Verify civil structural design calculations against building-code load combinations -> compliance JSON.", True, "Verify load-factor arithmetic and code-check pass/fail flags.", None, "reference_based", None, "needs_larger_model", None, None, "Specialized structural code checks beyond <=3B."),
    (90, 3, "Assess multi-factor construction schedule risk from uncertain permitting, subcontractor, and weather disruptions.", False, None, None, None, "no_ground_truth", "not_checkable", None, None, "Schedule risk forecasting has no deterministic ground truth."),

    # Card 91: Construction estimator (Engineering & Industry)
    (91, 1, "Extract item names, quantities, and units from messy specification text into a structured takeoff JSON -> takeoff JSON.", True, "Verify JSON schema, valid units, and exact grounding of quantities in input text.", "RFC 8259 (JSON)", "published_standard", None, "small_model_skill_or_tool", None, None, "Messy spec text extraction."),
    (91, 2, "Price a structured bill-of-materials JSON against a unit-price table -> cent-exact material cost total JSON.", True, "Verify exact bom_total to the cent.", None, "constraint_based", None, "no_llm_needed", "cpm_eta_pricing", None, "Deterministic material pricing arithmetic."),
    (91, 3, "Compare a bounded bid-scope text against a mandatory scope-checklist JSON to flag omitted trade items -> scope-gap JSON.", True, "Verify every flagged gap is absent from bid text and belongs to checklist.", None, "reference_based", None, "small_model_skill_or_tool", None, None, "Bounded scope-gap check."),

    # Card 92: Construction scheduler (Engineering & Industry)
    (92, 1, "Order construction activities with explicit predecessor dependencies into a valid topological sequence -> ordered task list JSON.", True, "Verify every predecessor finishes before its successor and all tasks are included.", None, "constraint_based", None, "no_llm_needed", "cpm_eta_pricing", None, "Deterministic topological sort / CPM pass."),
    (92, 2, "Compute project duration and critical-path node IDs from a structured construction task DAG -> critical path JSON.", True, "Verify exact project_duration and critical_path list.", None, "constraint_based", None, "no_llm_needed", "cpm_eta_pricing", None, "Deterministic critical-path method (CPM)."),
    (92, 3, "Adjust field schedules around uncertain future local weather forecasts and site conditions.", False, None, None, None, "no_ground_truth", "not_checkable", None, None, "Future weather uncertainty lacks deterministic ground truth."),

    # Card 93: Site superintendent (Engineering & Industry)
    (93, 1, "Consolidate bounded daily field-log text entries into a single structured JSON summary (crew counts, completed work, delays) -> consolidated log JSON.", True, "Verify crew-count sums and source-log ID citations.", None, "constraint_based", None, "small_model_skill_or_tool", None, None, "Bounded log consolidation."),
    (93, 2, "Track live physical material deliveries and site staging on an active construction jobsite.", False, None, None, None, "requires_private_data", "not_checkable", None, None, "Live jobsite delivery status."),
    (93, 3, "Build a 2-week look-ahead activity list from a structured master schedule JSON filtered by date window -> look-ahead JSON.", True, "Verify exact activity IDs falling inside the 14-day window.", "ISO 8601 (W3C Date and Time Formats)", "published_standard", None, "no_llm_needed", "deadline_obligation_tracker", None, "Deterministic date-window filtering."),

    # Card 94: Building inspector (Engineering & Industry)
    (94, 1, "Physically visit construction sites to photograph, measure, and capture field evidence.", False, None, None, None, "physical_action", "not_checkable", None, None, "Physical on-site inspection."),
    (94, 2, "Validate a structured building-inspection checklist submission for required fields and pass/fail enums -> completeness JSON.", True, "Verify exact missing/invalid field codes.", "JSON Schema 2020-12", "published_standard", None, "no_llm_needed", "tabular_schema_validate", "json-schema-validate-report", "Deterministic checklist validation."),
    (94, 3, "Convert bounded field inspection notes into a structured violation/finding report JSON citing code sections -> report JSON.", True, "Verify schema, valid code-section IDs from reference list, and grounded note quotes.", None, "reference_based", None, "small_model_skill_or_tool", None, None, "Bounded field-note structuring."),

    # Card 95: Surveying technician (Engineering & Industry)
    (95, 1, "Physically pilot drones and operate surveying sensors in the field to collect geospatial imagery.", False, None, None, None, "physical_action", "not_checkable", None, None, "Physical field drone operation."),
    (95, 2, "Convert DMS/DDM boundary coordinates to signed decimal degrees and verify closed-polygon closure -> validated coordinates JSON.", True, "Verify exact decimal-degree conversion per ISO 6709 and polygon closure tolerance.", None, "constraint_based", None, "small_model_skill_or_tool", None, "iso6709-coord-convert", "Unmeasured locally; overlaps P90 iso6709-coord-convert (code_solvable=True: 115+10/125 pub, 51+4/55 sealed)."),
    (95, 3, "Physically inspect terrain, monuments, and ground conditions on site.", False, None, None, None, "physical_action", "not_checkable", None, None, "Physical on-site verification."),

    # Card 96: Warehouse supervisor (Engineering & Industry)
    (96, 1, "Allocate shift labor across warehouse zones under explicit volume and labor constraints -> allocation plan JSON.", True, "Verify total assigned workers <= available headcount and zone minimums satisfied.", None, "constraint_based", None, "needs_larger_model", None, None, "Multi-constraint resource optimization beyond <=3B."),
    (96, 2, "Plan physical warehouse SKU slotting layouts balancing pick velocity, weight, and aisle geometry.", False, None, None, None, "judgment_or_relationship", "not_checkable", None, None, "Physical slotting involves operational/ergonomic trade-offs."),
    (96, 3, "Resolve live warehouse floor exceptions (damaged pallets, carrier delays, safety incidents).", False, None, None, None, "physical_action", "not_checkable", None, None, "Physical live floor exception handling."),

    # Card 97: Energy trader (Engineering & Industry)
    (97, 1, "Forecast future electricity demand and wholesale market prices.", False, None, None, None, "no_ground_truth", "not_checkable", None, None, "Future energy market prices lack deterministic ground truth."),
    (97, 2, "Model stochastic energy portfolio market risk under uncertain weather and outage scenarios.", False, None, None, None, "no_ground_truth", "not_checkable", None, None, "Forward risk modeling lacks objective ground truth."),
    (97, 3, "Flag structured energy-trading positions breaching numeric exposure limits -> breach report JSON.", True, "Verify exact threshold breach flags and failing rule codes.", None, "constraint_based", None, "no_llm_needed", "eligibility_dti_rules", None, "Deterministic exposure-limit check."),

    # Card 98: Grid operator (Engineering & Industry)
    (98, 1, "Optimize real-time economic power-grid dispatch under live physical transmission constraints.", False, None, None, None, "requires_private_data", "not_checkable", None, None, "Live grid telemetry and SCADA control loop."),
    (98, 2, "Flag statistical voltage/frequency anomalies in a structured grid-telemetry CSV log -> anomaly IDs JSON.", True, "Verify exact flagged reading IDs.", "RFC 4180 (CSV)", "published_standard", None, "no_llm_needed", "numeric_anomaly_detect", None, "Deterministic telemetry anomaly flagging."),
    (98, 3, "Maintain live physical electrical grid reliability and emergency stability.", False, None, None, None, "physical_action", "not_checkable", None, None, "Safety-critical live physical grid control."),

    # Card 99: Renewable-energy technician (Engineering & Industry)
    (99, 1, "Retrieve structured remote telemetry fault alerts from live turbine/inverter SCADA systems.", False, None, None, None, "requires_private_data", "not_checkable", None, None, "Live proprietary SCADA telemetry feed."),
    (99, 2, "Parse incoming maintenance dispatch text into a structured work-order JSON (site ID, asset ID, priority, fault code) -> work-order JSON.", True, "Verify JSON schema, valid priority enum, and grounded asset ID.", "RFC 8259 (JSON)", "published_standard", None, "small_model_skill_or_tool", None, None, "Bounded work-order extraction."),
    (99, 3, "Physically climb, inspect, and service wind turbines or solar arrays in the field.", False, None, None, None, "physical_action", "not_checkable", None, None, "Physical field inspection."),

    # Card 100: Environmental compliance specialist (Engineering & Industry)
    (100, 1, "Track structured environmental permit expiration dates against current date -> overdue/due_soon/ok permit IDs JSON.", True, "Verify exact bucket assignments.", "ISO 8601 (W3C Date and Time Formats)", "published_standard", None, "no_llm_needed", "deadline_obligation_tracker", None, "Deterministic permit tracking."),
    (100, 2, "Monitor regulatory filing deadlines against current date and alert window -> overdue/due_soon/ok deadline IDs JSON.", True, "Verify exact deadline buckets.", "ISO 8601 (W3C Date and Time Formats)", "published_standard", None, "no_llm_needed", "deadline_obligation_tracker", None, "Deterministic deadline monitoring."),
    (100, 3, "Monitor live federal/state regulatory dockets and assess open-ended legal applicability to company facilities.", False, None, None, None, "judgment_or_relationship", "not_checkable", None, None, "Regulatory applicability judgment over evolving external law."),
]
