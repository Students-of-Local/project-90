"""Hand-curated, model-drafted (unreviewed) task candidate classifications for Clairvoyance cards 101-200 (300 outcomes)."""
from __future__ import annotations

# Tuple schema:
# (card_num, outcome_idx, candidate_task, checkable, checker_sketch,
#  std_key, std_basis, not_checkable_reason, triage, baseline_id, p90_family_id, notes)
OUTCOME_SPECS_B: list[tuple] = [
    # Card 101: Medical receptionist (Healthcare)
    (101, 1, "Extract patient demographics and insurance member ID from messy intake form text into HL7 FHIR Patient JSON -> Patient JSON.", True, "Verify JSON schema, ISO birthDate, and grounded fields from intake text.", "HL7 FHIR R4", "published_standard", None, "small_model_skill_or_tool", None, "iso8601-date-normalize", "Messy intake extraction into FHIR Patient fields."),
    (101, 2, "Generate appointment reminder dispatch dates from visit date and offset rules -> dispatch schedule JSON.", True, "Verify exact dispatch dates and patient contact placeholder.", "ISO 8601 (W3C Date and Time Formats)", "published_standard", None, "no_llm_needed", "schedule_reminder_plan", None, "Deterministic visit reminder schedule."),
    (101, 3, "Query live payer EDI 270/271 eligibility clearinghouses for real-time patient insurance coverage.", False, None, None, None, "requires_private_data", "not_checkable", None, None, "Requires live proprietary payer eligibility clearinghouse."),

    # Card 102: Medical coder (Healthcare)
    (102, 1, "Suggest candidate CMS ICD-10-CM codes from a bounded clinical encounter note excerpt -> code list JSON with supporting text spans.", True, "Verify every code matches valid ICD-10-CM regex/table and cites an exact span from input note.", "CMS ICD-10", "published_standard", None, "small_model_skill_or_tool", None, None, "Bounded code suggestion with span grounding."),
    (102, 2, "Validate structured healthcare claim NPI check digits and 10-to-11 FDA NDC formatting -> claim validation JSON.", True, "Verify exact CMS NPI Luhn validity and 5-4-2 11-digit NDC.", "CMS NPI Standard", "published_standard", None, "no_llm_needed", "healthcare_claim_edits", "npi-check-digit", "Deterministic claim-edit validation; overlaps P90 npi-check-digit and ndc-10-to-11."),
    (102, 3, "Identify complex multi-comorbidity inpatient cases requiring senior certified coder and clinician query judgment.", False, None, None, None, "judgment_or_relationship", "not_checkable", None, None, "Complex clinical coding ambiguity requires human judgment."),

    # Card 103: Medical biller (Healthcare)
    (103, 1, "Validate structured healthcare claim identifiers (CMS NPI Luhn check digit, 11-digit FDA NDC) prior to submission -> claim-ready JSON.", True, "Verify exact NPI validity and normalized 11-digit NDC.", "CMS NPI Standard", "published_standard", None, "no_llm_needed", "healthcare_claim_edits", "npi-check-digit", "Deterministic pre-submission claim edits."),
    (103, 2, "Check structured medical claim records for missing required billing fields and invalid enums -> missing-field report JSON.", True, "Verify exact validity flag and sorted missing/invalid field codes.", "JSON Schema 2020-12", "published_standard", None, "no_llm_needed", "tabular_schema_validate", "json-schema-validate-report", "Deterministic missing-field check."),
    (103, 3, "Apply deterministic payer eligibility/coverage threshold rules to a structured claim record -> pass/fail edits JSON.", True, "Verify exact eligible boolean and sorted failing edit codes.", "HL7 FHIR R4", "published_standard", None, "no_llm_needed", "eligibility_dti_rules", None, "Deterministic payer rule evaluation."),

    # Card 104: Clinical documentation specialist (Healthcare)
    (104, 1, "Summarize a bounded clinical encounter note into structured FHIR-aligned JSON (chief complaint, assessment, plan) -> summary JSON.", True, "Verify JSON schema and exact span grounding in encounter text.", "HL7 FHIR R4", "published_standard", None, "small_model_skill_or_tool", None, None, "Bounded clinical extraction/summarization."),
    (104, 2, "Check a clinical note against a mandatory documentation-elements checklist to flag missing specificity -> gap JSON.", True, "Verify every flagged gap corresponds to an absent required element.", "HL7 FHIR R4", "published_standard", None, "small_model_skill_or_tool", None, None, "Bounded checklist gap detection."),
    (104, 3, "Draft a neutral, non-leading clinician clarification query from flagged documentation gaps -> query JSON.", True, "Verify every query references an actual flagged gap and contains no leading diagnosis suggestion.", None, "constraint_based", None, "small_model_skill_or_tool", None, None, "Constrained query drafting."),

    # Card 105: Medical scribe (Healthcare)
    (105, 1, "Capture live clinical visit audio and nonverbal bedside context in real time.", False, None, None, None, "physical_action", "not_checkable", None, None, "Live multimodal audio/bedside capture."),
    (105, 2, "Convert a bounded visit transcript into a structured SOAP note JSON (Subjective, Objective, Assessment, Plan) -> SOAP JSON.", True, "Verify all four SOAP sections populated strictly from transcript facts with zero invented vitals/meds.", "HL7 FHIR R4", "published_standard", None, "small_model_skill_or_tool", None, None, "Bounded structured clinical drafting."),
    (105, 3, "Verify a structured draft clinical note contains all required sign-off metadata fields before clinician attestation -> readiness JSON.", True, "Verify exact missing-field codes.", "JSON Schema 2020-12", "published_standard", None, "no_llm_needed", "tabular_schema_validate", "json-schema-validate-report", "Deterministic pre-sign-off completeness check."),

    # Card 106: Radiologist (Healthcare)
    (106, 1, "Triage raw DICOM medical imaging pixel volumes for urgent pathology.", False, None, None, None, "physical_action", "not_checkable", None, None, "Medical image vision modality outside text-only <=3B scope."),
    (106, 2, "Detect and localize visual abnormalities in radiology scans.", False, None, None, None, "physical_action", "not_checkable", None, None, "Medical image interpretation (non-text modality)."),
    (106, 3, "Confirm diagnostic radiology findings and sign off final clinical reports with medical liability.", False, None, None, None, "judgment_or_relationship", "not_checkable", None, None, "Licensed clinical diagnostic sign-off."),

    # Card 107: Pathologist (Healthcare)
    (107, 1, "Flag regions of interest on whole-slide histopathology microscopy images.", False, None, None, None, "physical_action", "not_checkable", None, None, "Digital pathology vision modality."),
    (107, 2, "Quantify cellular morphology and staining patterns in microscopy images.", False, None, None, None, "physical_action", "not_checkable", None, None, "Histopathology image quantification."),
    (107, 3, "Confirm final pathological tissue diagnosis with clinical accountability.", False, None, None, None, "judgment_or_relationship", "not_checkable", None, None, "Licensed medical diagnostic judgment."),

    # Card 108: Pharmacist (Healthcare)
    (108, 1, "Check a structured patient medication list against a deterministic drug-drug interaction pair table -> sorted interaction alerts JSON.", True, "Verify exact interaction alert codes and normalized FDA 11-digit NDC.", "FDA NDC Directory", "published_standard", None, "no_llm_needed", "healthcare_claim_edits", "ndc-10-to-11", "Deterministic interaction table lookup + NDC normalization."),
    (108, 2, "Populate a structured prior-authorization form JSON from bounded patient diagnosis/Rx notes -> PA JSON.", True, "Verify schema, valid ICD-10/NDC format, and grounded clinical criteria.", "HL7 FHIR R4", "published_standard", None, "small_model_skill_or_tool", None, None, "Bounded form extraction."),
    (108, 3, "Counsel patients face-to-face on medication adherence, side effects, and clinical concerns.", False, None, None, None, "judgment_or_relationship", "not_checkable", None, None, "Clinical patient counseling requires human judgment and empathy."),

    # Card 109: Pharmacy technician (Healthcare)
    (109, 1, "Physically count, compound, label, and dispense prescription medications.", False, None, None, None, "physical_action", "not_checkable", None, None, "Physical medication dispensing."),
    (109, 2, "Compare structured pharmacy SKU on-hand quantities against reorder points -> sorted reorder SKU list JSON.", True, "Verify exact reorder_skus list.", "FDA NDC Directory", "published_standard", None, "no_llm_needed", "metadata_webvtt_ops", None, "Deterministic inventory reorder check."),
    (109, 3, "Normalize 10-digit hyphenated FDA NDCs to 11-digit 5-4-2 format and verify NPI check digits for pharmacist verification -> prep JSON.", True, "Verify exact 11-digit NDC and NPI validity.", "FDA NDC Directory", "published_standard", None, "no_llm_needed", "healthcare_claim_edits", "ndc-10-to-11", "Deterministic NDC/NPI normalization."),

    # Card 110: Registered nurse (Healthcare)
    (110, 1, "Convert bounded nursing shift notes into structured flowsheet JSON (vitals, meds given, timestamps) -> charting JSON.", True, "Verify schema, RFC 3339 timestamps, and exact numeric vital signs from notes.", "HL7 FHIR R4", "published_standard", None, "small_model_skill_or_tool", None, None, "Bounded nursing-note extraction."),
    (110, 2, "Format a structured SBAR shift handoff JSON strictly from a bounded patient chart summary -> SBAR JSON.", True, "Verify all SBAR keys populated and every allergy/med/vital grounded in chart input.", "HL7 FHIR R4", "published_standard", None, "small_model_skill_or_tool", None, None, "Constrained SBAR formatting."),
    (110, 3, "Perform bedside clinical assessment and intervene physically when patient risk alerts fire.", False, None, None, None, "physical_action", "not_checkable", None, None, "Physical bedside clinical intervention."),

    # Card 111: Physician (Healthcare)
    (111, 1, "Synthesize long multi-visit longitudinal EHR notes into a structured problem-list timeline JSON -> clinical timeline JSON.", True, "Verify chronological order and exact source-note citations for every diagnosis/med.", "HL7 FHIR R4", "published_standard", None, "needs_larger_model", None, None, "Long-context clinical record synthesis beyond <=3B."),
    (111, 2, "Retrieve and appraise clinical trial evidence from medical literature for complex patient presentations.", True, "Verify retrieved citations exist in corpus and match patient inclusion criteria.", None, "reference_based", None, "needs_larger_model", None, None, "Broad biomedical literature appraisal beyond <=3B."),
    (111, 3, "Formulate clinical differential diagnoses and direct patient care under uncertainty.", False, None, None, None, "judgment_or_relationship", "not_checkable", None, None, "Clinical diagnostic judgment and medical responsibility."),

    # Card 112: Care coordinator (Healthcare)
    (112, 1, "Track structured patient referral due dates against current date -> overdue/due_soon/ok referral IDs JSON.", True, "Verify exact deadline buckets.", "HL7 FHIR R4", "published_standard", None, "no_llm_needed", "deadline_obligation_tracker", None, "Deterministic referral deadline tracking."),
    (112, 2, "Identify missing preventive care items for a patient record against required clinical guideline items -> missing items JSON.", True, "Verify exact missing items and compliance flag.", "HL7 FHIR R4", "published_standard", None, "no_llm_needed", "training_attendance_audit", None, "Deterministic set-difference care-gap check."),
    (112, 3, "Conduct empathetic phone/community patient outreach to overcome social barriers to care.", False, None, None, None, "judgment_or_relationship", "not_checkable", None, None, "Human relationship outreach."),

    # Card 113: Health-information manager (Healthcare)
    (113, 1, "Classify health-record document excerpts into a closed HIM document-type taxonomy -> classified JSON.", True, "Verify document type is in closed HIM allowlist and matches label.", "HL7 FHIR R4", "published_standard", None, "small_model_skill_or_tool", None, None, "Closed-set clinical document classification."),
    (113, 2, "Review sensitive HIPAA release-of-information requests involving legal subpoenas, psychotherapy notes, or contested consent.", False, None, None, None, "judgment_or_relationship", "not_checkable", None, None, "Regulated privacy/legal release judgment."),
    (113, 3, "Audit structured EHR metadata records for missing required fields, duplicates, and retention expiry -> quality audit JSON.", True, "Verify exact missing/invalid fields or expired retention IDs.", "JSON Schema 2020-12", "published_standard", None, "no_llm_needed", "version_retention_index", None, "Deterministic metadata/retention audit."),

    # Card 114: Clinical-trial coordinator (Healthcare)
    (114, 1, "Track structured clinical-trial protocol visit windows against current date -> overdue/due_soon/ok visit IDs JSON.", True, "Verify exact bucket assignments.", "ISO 8601 (W3C Date and Time Formats)", "published_standard", None, "no_llm_needed", "deadline_obligation_tracker", None, "Deterministic protocol-visit window tracking."),
    (114, 2, "Validate structured eCRF clinical-trial records for missing fields and out-of-range values -> data query list JSON.", True, "Verify exact validity flag and sorted field-error codes.", "JSON Schema 2020-12", "published_standard", None, "no_llm_needed", "tabular_schema_validate", "json-schema-validate-report", "Deterministic eCRF edit checks."),
    (114, 3, "Screen and counsel prospective clinical-trial participants through informed consent.", False, None, None, None, "judgment_or_relationship", "not_checkable", None, None, "Informed consent and recruitment require human ethics/judgment."),

    # Card 115: Clinical research associate (Healthcare)
    (115, 1, "Cross-check structured site eCRF exports for schema completeness and out-of-range fields -> review report JSON.", True, "Verify exact sorted field-error codes.", "JSON Schema 2020-12", "published_standard", None, "no_llm_needed", "tabular_schema_validate", "json-schema-validate-report", "Deterministic site-data schema check."),
    (115, 2, "Flag statistical outliers and duplicate subject entries in structured trial site logs -> anomaly IDs JSON.", True, "Verify exact flagged record IDs.", None, "constraint_based", None, "no_llm_needed", "numeric_anomaly_detect", None, "Deterministic inconsistency/outlier check."),
    (115, 3, "Draft a structured site-monitoring visit report JSON synthesizing multi-source site audit findings -> monitoring report JSON.", True, "Verify all logged protocol deviations and subject IDs are cited accurately.", "HL7 FHIR R4", "published_standard", None, "needs_larger_model", None, None, "Long-context multi-document monitoring synthesis beyond <=3B."),

    # Card 116: Bioinformatician (Healthcare)
    (116, 1, "Write sequence-processing QC/parsing scripts (FASTA/FASTQ/VCF) from an explicit specification -> script passing fixture tests.", True, "Verify script reproduces exact reference QC stats and filtered records.", None, "constraint_based", None, "needs_larger_model", None, None, "Specialized bioinformatics code generation beyond <=3B."),
    (116, 2, "Author reproducible bioinformatics workflow pipeline configs (Nextflow/Snakemake/WDL) -> valid workflow passing dry-run lint.", True, "Verify pipeline DAG parses and passes static schema/dry-run validation.", None, "constraint_based", None, "needs_larger_model", None, None, "Multi-stage bioinformatics pipeline authoring beyond <=3B."),
    (116, 3, "Design publication-quality biological data visualizations conveying scientific insight.", False, None, None, None, "subjective_quality", "not_checkable", None, None, "Scientific figure visual clarity/aesthetics are subjective."),

    # Card 117: Laboratory technician (Healthcare)
    (117, 1, "Physically pipette reagents and run wet-lab analytical assays on clinical specimens.", False, None, None, None, "physical_action", "not_checkable", None, None, "Physical wet-lab work."),
    (117, 2, "Validate and deduplicate structured LIMS sample chain-of-custody records -> clean sample log JSON.", True, "Verify canonical sample IDs and exact duplicate count.", "W3C PROV-DM", "published_standard", None, "no_llm_needed", "record_clean_dedup", None, "Deterministic sample-log tracking."),
    (117, 3, "Investigate physical specimen hemolysis, contamination, or instrument calibration faults on the bench.", False, None, None, None, "physical_action", "not_checkable", None, None, "Physical bench exception handling."),

    # Card 118: Epidemiologist (Healthcare)
    (118, 1, "Flag anomalous case-count spikes in structured public-health surveillance tables exceeding z-score threshold -> anomaly IDs JSON.", True, "Verify exact flagged reporting-period IDs.", "RFC 4180 (CSV)", "published_standard", None, "no_llm_needed", "numeric_anomaly_detect", None, "Deterministic surveillance anomaly flagging."),
    (118, 2, "Model future infectious-disease transmission trajectories under uncertain behavioral interventions.", False, None, None, None, "no_ground_truth", "not_checkable", None, None, "Forward epidemic forecasts have no ground truth at generation time."),
    (118, 3, "Synthesize findings and methodological bias across multiple epidemiological study papers -> structured evidence table JSON.", True, "Verify extracted sample sizes, effect estimates, and study IDs match source papers.", None, "constraint_based", None, "needs_larger_model", None, None, "Multi-paper scientific synthesis beyond <=3B."),

    # Card 119: Public-health educator (Healthcare)
    (119, 1, "Adapt health-education handouts to match culturally sensitive community contexts and reading engagement.", False, None, None, None, "subjective_quality", "not_checkable", None, None, "Culturally resonant public-health writing is subjective."),
    (119, 2, "Translate bounded public-health notice strings using a mandatory verified medical glossary -> target JSON preserving glossary terms.", True, "Verify BCP 47 tag, placeholder preservation, and mandatory glossary terms.", "RFC 5646 (BCP 47 Language Tags)", "published_standard", None, "small_model_skill_or_tool", None, "bcp47-tag-canonicalize", "Constrained glossary-checked translation."),
    (119, 3, "Classify bounded community feedback survey comments into a closed topic/sentiment codebook -> summary JSON.", True, "Verify every comment has a valid codebook label and exact category counts.", None, "reference_based", None, "small_model_skill_or_tool", None, None, "Closed-codebook feedback classification."),

    # Card 120: Mental-health counselor (Healthcare)
    (120, 1, "Generate appointment reminder dispatch dates for scheduled therapy sessions -> dispatch schedule JSON.", True, "Verify exact reminder dates.", "ISO 8601 (W3C Date and Time Formats)", "published_standard", None, "no_llm_needed", "schedule_reminder_plan", None, "Deterministic administrative scheduling."),
    (120, 2, "Author therapeutic worksheets tailored to an individual client's clinical formulation and trauma history.", False, None, None, None, "judgment_or_relationship", "not_checkable", None, None, "Clinical therapeutic material selection requires licensed judgment."),
    (120, 3, "Structure bounded de-identified session notes into a fixed clinical progress-note JSON schema -> structured note JSON.", True, "Verify JSON schema and verbatim grounding to provided note text.", "HL7 FHIR R4", "published_standard", None, "small_model_skill_or_tool", None, None, "Bounded structured note formatting."),

    # Card 121: Teacher (Education & Media)
    (121, 1, "Create engaging differentiated lesson plans tailored to classroom culture and student motivation.", False, None, None, None, "subjective_quality", "not_checkable", None, None, "Pedagogical engagement and lesson creativity are subjective."),
    (121, 2, "Provide empathetic, developmentally attuned formative feedback to individual students.", False, None, None, None, "judgment_or_relationship", "not_checkable", None, None, "Pedagogical mentoring and formative judgment."),
    (121, 3, "Format a bounded lesson outline JSON into structured handout/checklist items meeting fixed constraints -> handout JSON.", True, "Verify schema, learning-objective coverage, and exact reference grounding.", None, "constraint_based", None, "small_model_skill_or_tool", None, None, "Constrained material formatting."),

    # Card 122: Teaching assistant (Education & Media)
    (122, 1, "Grade structured short-answer/multiple-choice submissions against an explicit answer key and point rubric JSON -> score JSON.", True, "Verify total score equals sum of item points and objective key matches.", None, "reference_based", None, "small_model_skill_or_tool", None, None, "Rubric-bounded grading support."),
    (122, 2, "Generate practice math/syntax exercises with verifiable deterministic answer keys -> exercise+key JSON.", True, "Verify generated problem answers pass deterministic solver/checker.", None, "constraint_based", None, "small_model_skill_or_tool", None, None, "Verifiable practice-problem generation."),
    (122, 3, "Compute student attendance percentage and threshold compliance from structured session rosters -> attendance JSON.", True, "Verify exact attendance_pct, missing sessions, and compliant boolean.", None, "constraint_based", None, "no_llm_needed", "training_attendance_audit", None, "Deterministic attendance rollup."),

    # Card 123: Instructional designer (Education & Media)
    (123, 1, "Design a coherent multi-week course syllabus balancing pedagogical flow and learner engagement.", False, None, None, None, "subjective_quality", "not_checkable", None, None, "Curriculum design quality is subjective."),
    (123, 2, "Draft structured quiz items JSON aligned to provided learning-objective IDs with exact single-correct keys -> quiz JSON.", True, "Verify JSON schema, every objective ID covered, and exactly one valid answer key per item.", "RFC 8259 (JSON)", "published_standard", None, "small_model_skill_or_tool", None, None, "Constrained quiz structuring."),
    (123, 3, "Audit course HTML pages for WCAG 2.2 static accessibility compliance (alt text, heading order, contrast) -> audit JSON.", True, "Verify exact sorted WCAG violation codes.", "W3C WCAG 2.2", "published_standard", None, "no_llm_needed", "wcag_html_audit", "css-color-convert", "Deterministic WCAG static HTML audit."),

    # Card 124: Academic advisor (Education & Media)
    (124, 1, "Audit a student's completed course list against degree-requirement rules -> completion_pct and missing courses JSON.", True, "Verify exact completion percentage, missing required courses, and graduation-eligible flag.", None, "constraint_based", None, "no_llm_needed", "training_attendance_audit", None, "Deterministic degree-progress audit."),
    (124, 2, "Recommend course combinations aligned to a student's personal career aspirations and workload capacity.", False, None, None, None, "judgment_or_relationship", "not_checkable", None, None, "Holistic academic advising judgment."),
    (124, 3, "Flag students whose structured attendance/GPA records fall below institutional early-alert thresholds -> alert flags JSON.", True, "Verify exact threshold-breach boolean and failing rule codes.", None, "constraint_based", None, "no_llm_needed", "eligibility_dti_rules", None, "Deterministic early-alert threshold flagging."),

    # Card 125: Admissions officer (Education & Media)
    (125, 1, "Check structured applicant document packets for required transcripts, scores, and valid metadata -> completeness JSON.", True, "Verify exact missing/invalid field codes.", "JSON Schema 2020-12", "published_standard", None, "no_llm_needed", "tabular_schema_validate", "json-schema-validate-report", "Deterministic admissions doc check."),
    (125, 2, "Schedule admissions status-notification dispatches from decision dates and offset rules -> dispatch schedule JSON.", True, "Verify exact dispatch dates and recipient placeholders.", "ISO 8601 (W3C Date and Time Formats)", "published_standard", None, "no_llm_needed", "schedule_reminder_plan", None, "Deterministic communications schedule."),
    (125, 3, "Evaluate applicants holistically in personal, socioeconomic, and institutional-fit context.", False, None, None, None, "judgment_or_relationship", "not_checkable", None, None, "Holistic admissions evaluation is irreducibly judgmental."),

    # Card 126: Registrar (Education & Media)
    (126, 1, "Validate structured course-enrollment requests against prerequisite completion rules -> enrollment eligibility JSON.", True, "Verify exact missing prerequisites and eligibility flag.", None, "constraint_based", None, "no_llm_needed", "training_attendance_audit", None, "Deterministic prerequisite/enrollment check."),
    (126, 2, "Assemble a verified transcript summary JSON from structured term grade records -> transcript JSON.", True, "Verify exact completed course list and completion percentage.", None, "constraint_based", None, "no_llm_needed", "training_attendance_audit", None, "Deterministic transcript rollup."),
    (126, 3, "Clean, normalize, and deduplicate structured student academic records by student ID -> cleaned records JSON.", True, "Verify canonical records and exact duplicate count.", "RFC 4180 (CSV)", "published_standard", None, "no_llm_needed", "record_clean_dedup", None, "Deterministic record update/dedup."),

    # Card 127: Librarian (Education & Media)
    (127, 1, "Map a bounded book/article abstract into a closed Dublin Core subject/type vocabulary -> discovery metadata JSON.", True, "Verify Dublin Core keys and subject tags belong to closed allowlist.", "Dublin Core DCMI Terms", "published_standard", None, "small_model_skill_or_tool", None, None, "Closed-vocabulary bibliographic tagging."),
    (127, 2, "Validate ISBN-13 check digits and clean/deduplicate structured catalog metadata records -> clean catalog JSON.", True, "Verify exact ISBN-13 validity and canonical deduplicated records.", "Dublin Core DCMI Terms", "published_standard", None, "no_llm_needed", "metadata_webvtt_ops", "isbn-10-13-convert", "Deterministic ISBN/metadata validation; overlaps P90 isbn-10-13-convert."),
    (127, 3, "Conduct interactive reference interviews guiding patrons through open-ended scholarly inquiries.", False, None, None, None, "judgment_or_relationship", "not_checkable", None, None, "Open-ended human research advising."),

    # Card 128: Research assistant (Education & Media)
    (128, 1, "Screen a bounded set of paper abstracts against explicit PICOS inclusion/exclusion criteria -> screening JSON.", True, "Verify decision enum matches labeled criteria and every exclusion cites a reason code.", None, "reference_based", None, "small_model_skill_or_tool", None, None, "Bounded systematic-review screening."),
    (128, 2, "Extract study design, sample size N, and primary quantitative outcome from bounded paper excerpts -> extraction JSON.", True, "Verify exact numeric values and verbatim quote spans from input text.", "RFC 8259 (JSON)", "published_standard", None, "small_model_skill_or_tool", None, None, "Bounded literature data extraction."),
    (128, 3, "Convert messy formatted academic citation strings into verified BibTeX entries -> BibTeX string.", True, "Verify BibTeX syntax, exact author/year/title/DOI fields against reference.", "Dublin Core DCMI Terms", "published_standard", None, "small_model_skill_or_tool", None, "bibtex-from-crossref", "Matches P90 bibtex-from-crossref (code_solvable=False in standards-families: 36+10/125 pub, 4+4/55 sealed)."),

    # Card 129: Grant writer (Education & Media)
    (129, 1, "Write persuasive scientific/nonprofit grant narratives competing for reviewer enthusiasm.", False, None, None, None, "subjective_quality", "not_checkable", None, None, "Persuasive grant narrative quality is subjective."),
    (129, 2, "Check a structured grant submission package against mandatory RFP checklist fields and page/budget caps -> compliance JSON.", True, "Verify exact missing/invalid requirement codes.", "JSON Schema 2020-12", "published_standard", None, "no_llm_needed", "tabular_schema_validate", "json-schema-validate-report", "Deterministic RFP completeness check."),
    (129, 3, "Map grant claims in a bounded draft to cited bibliography IDs and flag uncited claims -> evidence-map JSON.", True, "Verify every mapped citation ID exists in bibliography and claims are verbatim spans.", None, "constraint_based", None, "small_model_skill_or_tool", None, None, "Bounded claim-to-citation mapping."),

    # Card 130: Editor (Education & Media)
    (130, 1, "Flag deterministic house-style rule violations (banned phrases, passive-regex, capitalization, punctuation) in bounded text -> edit JSON.", True, "Verify every flagged span exists at reported offset and matches house-style rule ID.", None, "reference_based", None, "small_model_skill_or_tool", None, None, "Constrained copy-editing against explicit style sheet."),
    (130, 2, "Suggest developmental narrative reorganization and pacing improvements for an article or book.", False, None, None, None, "subjective_quality", "not_checkable", None, None, "Developmental structural editing is subjective."),
    (130, 3, "Extract verifiable factual claims (dates, numbers, proper-noun attributions) from a bounded draft for fact-checking -> claim-list JSON.", True, "Verify every extracted claim is a verbatim span from draft with entity/number tags.", None, "constraint_based", None, "small_model_skill_or_tool", None, None, "Bounded factual-claim extraction."),

    # Card 131: Journalist (Education & Media)
    (131, 1, "Transcribe recorded interview audio into text (audio modality outside text-only <=3B LLM scope).", False, None, None, None, "physical_action", "not_checkable", None, None, "Audio ASR modality."),
    (131, 2, "Search a bounded document dump for entities, dates, and keyword hits -> indexed citation JSON.", True, "Verify every returned document ID and quoted snippet exists verbatim in corpus.", None, "constraint_based", None, "small_model_skill_or_tool", None, None, "Bounded document-corpus search/extraction."),
    (131, 3, "Report and draft an original journalistic story balancing public interest, angle, and voice.", False, None, None, None, "subjective_quality", "not_checkable", None, None, "Journalistic writing and editorial judgment are subjective."),

    # Card 132: Video editor (Education & Media)
    (132, 1, "Watch raw video footage to select emotionally compelling highlights and visual moments.", False, None, None, None, "subjective_quality", "not_checkable", None, None, "Video aesthetic selection (non-text + subjective)."),
    (132, 2, "Assemble video/audio rough cuts with narrative pacing and transitions.", False, None, None, None, "subjective_quality", "not_checkable", None, None, "Video editing craft is subjective and non-text."),
    (132, 3, "Format millisecond subtitle timestamps into strictly valid W3C WebVTT cue blocks -> WebVTT file.", True, "Verify exact HH:MM:SS.mmm --> HH:MM:SS.mmm cue syntax and monotonic timing.", "W3C WebVTT", "published_standard", None, "no_llm_needed", "metadata_webvtt_ops", "rfc3339-validate-repair", "Deterministic WebVTT caption formatting."),

    # Card 133: Graphic designer (Education & Media)
    (133, 1, "Generate original visual brand concepts and art direction.", False, None, None, None, "subjective_quality", "not_checkable", None, None, "Visual art direction is subjective and non-text."),
    (133, 2, "Produce aesthetic visual design variants across posters, ads, and brand assets.", False, None, None, None, "subjective_quality", "not_checkable", None, None, "Visual design aesthetics are subjective."),
    (133, 3, "Compose balanced typographic and grid page layouts.", False, None, None, None, "subjective_quality", "not_checkable", None, None, "Visual layout aesthetics are subjective."),

    # Card 134: Animator (Education & Media)
    (134, 1, "Draw visual storyboards establishing cinematography and character acting.", False, None, None, None, "subjective_quality", "not_checkable", None, None, "Visual storytelling is subjective and non-text."),
    (134, 2, "Create smooth intermediate motion frames (in-betweens) preserving character appeal.", False, None, None, None, "subjective_quality", "not_checkable", None, None, "Visual animation motion craft."),
    (134, 3, "Tag animation asset metadata descriptions into a closed production taxonomy -> asset-tag JSON.", True, "Verify schema and tags belong to closed studio taxonomy.", "Dublin Core DCMI Terms", "published_standard", None, "small_model_skill_or_tool", None, None, "Closed-taxonomy asset metadata tagging."),

    # Card 135: Photographer (Education & Media)
    (135, 1, "Cull thousands of raw photographs by aesthetic composition, expression, and artistic intent.", False, None, None, None, "subjective_quality", "not_checkable", None, None, "Aesthetic photo culling (non-text + subjective)."),
    (135, 2, "Retouch skin, lighting, and color grading across photo shoots.", False, None, None, None, "subjective_quality", "not_checkable", None, None, "Visual photo retouching is subjective and non-text."),
    (135, 3, "Validate structured photo-gallery export manifest metadata (filenames, resolution, delivery links) -> manifest validation JSON.", True, "Verify exact missing/invalid metadata fields.", "JSON Schema 2020-12", "published_standard", None, "no_llm_needed", "tabular_schema_validate", "json-schema-validate-report", "Deterministic gallery delivery manifest check."),

    # Card 136: Music producer (Education & Media)
    (136, 1, "Denoise, EQ, and repair raw recorded audio stems.", False, None, None, None, "physical_action", "not_checkable", None, None, "Audio signal processing (non-text modality)."),
    (136, 2, "Explore musical chord progressions, instrumentation, and song arrangements.", False, None, None, None, "subjective_quality", "not_checkable", None, None, "Musical arrangement aesthetics are subjective."),
    (136, 3, "Validate and normalize structured audio release metadata (ISRC/ISBN-like IDs, track durations, Dublin Core fields) -> metadata JSON.", True, "Verify exact identifier check digit and canonical fields.", "Dublin Core DCMI Terms", "published_standard", None, "no_llm_needed", "metadata_webvtt_ops", "isbn-10-13-convert", "Deterministic release metadata check."),

    # Card 137: Game designer (Education & Media)
    (137, 1, "Build playable interactive game prototypes exploring fun mechanics.", False, None, None, None, "subjective_quality", "not_checkable", None, None, "Game feel and fun are subjective."),
    (137, 2, "Write creative in-character narrative game dialogue.", False, None, None, None, "subjective_quality", "not_checkable", None, None, "Creative dialogue quality is subjective."),
    (137, 3, "Classify bounded playtest feedback logs into a closed bug/balance/UX taxonomy -> playtest summary JSON.", True, "Verify every feedback entry has valid taxonomy tag and exact counts.", None, "reference_based", None, "small_model_skill_or_tool", None, None, "Closed-taxonomy playtest summarization."),

    # Card 138: UX researcher (Education & Media)
    (138, 1, "Transcribe usability session audio/video recordings into text.", False, None, None, None, "physical_action", "not_checkable", None, None, "Audio/video ASR modality."),
    (138, 2, "Cluster bounded usability-session notes into a closed UX heuristic codebook -> clustered notes JSON.", True, "Verify every note ID maps to a valid codebook category.", None, "reference_based", None, "small_model_skill_or_tool", None, None, "Closed-codebook UX tagging."),
    (138, 3, "Interpret qualitative user behaviors into novel product opportunity themes.", False, None, None, None, "subjective_quality", "not_checkable", None, None, "Open-ended qualitative theme synthesis is subjective."),

    # Card 139: UX/UI designer (Education & Media)
    (139, 1, "Design visually polished UI component variants in Figma/design systems.", False, None, None, None, "subjective_quality", "not_checkable", None, None, "Visual UI design quality is subjective."),
    (139, 2, "Draft UX microcopy variants optimizing tone, warmth, and user conversion.", False, None, None, None, "subjective_quality", "not_checkable", None, None, "UX microcopy voice is subjective."),
    (139, 3, "Run deterministic W3C WCAG 2.2 static HTML checks (img alt, heading order, AA 4.5:1 sRGB contrast) -> accessibility report JSON.", True, "Verify exact sorted WCAG violation codes and pass flag.", "W3C WCAG 2.2", "published_standard", None, "no_llm_needed", "wcag_html_audit", "css-color-convert", "Deterministic WCAG static HTML/contrast audit."),

    # Card 140: Archivist (Education & Media)
    (140, 1, "Physically handle fragile archival materials and run flatbed/overhead optical scanning hardware.", False, None, None, None, "physical_action", "not_checkable", None, None, "Physical digitization hardware."),
    (140, 2, "Validate archival holding identifiers (ISBN-13/ISSN check digits) and required Dublin Core fields -> validated holding JSON.", True, "Verify exact check digit and required metadata completeness.", "Dublin Core DCMI Terms", "published_standard", None, "no_llm_needed", "metadata_webvtt_ops", "isbn-10-13-convert", "Deterministic identifier/metadata validation."),
    (140, 3, "Match a patron's natural-language archival inquiry against a bounded holdings catalog table -> matching call-numbers JSON.", True, "Verify every returned call number exists in catalog and matches query terms.", "Dublin Core DCMI Terms", "published_standard", None, "small_model_skill_or_tool", None, None, "Bounded archival retrieval."),

    # Card 141: Cashier (Retail & Hospitality)
    (141, 1, "Supervise physical self-checkout lanes, verify age IDs, and handle physical barcode scans.", False, None, None, None, "physical_action", "not_checkable", None, None, "Physical retail lane operation."),
    (141, 2, "Compute exact order subtotal, tax, discount, and change due from structured POS line items -> receipt total JSON.", True, "Verify cent-exact bill total.", None, "constraint_based", None, "no_llm_needed", "rate_fee_calculator", None, "Deterministic POS payment arithmetic."),
    (141, 3, "Resolve physical checkout hiccups (damaged barcodes, unweighed produce, upset shoppers).", False, None, None, None, "physical_action", "not_checkable", None, None, "Physical/in-person checkout intervention."),

    # Card 142: Inventory clerk (Retail & Hospitality)
    (142, 1, "Compare structured on-hand SKU counts against reorder points -> sorted reorder SKU list JSON.", True, "Verify exact reorder_skus list.", None, "constraint_based", None, "no_llm_needed", "metadata_webvtt_ops", None, "Deterministic inventory threshold check."),
    (142, 2, "Forecast future seasonal restock quantities under uncertain retail demand.", False, None, None, None, "no_ground_truth", "not_checkable", None, None, "Future demand forecasting lacks deterministic ground truth."),
    (142, 3, "Flag numeric count discrepancies exceeding statistical threshold in a structured cycle-count log -> discrepancy IDs JSON.", True, "Verify exact flagged discrepancy IDs.", None, "constraint_based", None, "no_llm_needed", "numeric_anomaly_detect", None, "Deterministic discrepancy flagging."),

    # Card 143: Store manager (Retail & Hospitality)
    (143, 1, "Aggregate structured store sales and staffing hours by shift/region -> KPI summary JSON.", True, "Verify exact filtered segment IDs and totals.", None, "constraint_based", None, "no_llm_needed", "tax_kpi_segment", None, "Deterministic sales/staffing rollup."),
    (143, 2, "Make discretionary store staffing and merchandising adjustments in response to uncertain forecasts.", False, None, None, None, "judgment_or_relationship", "not_checkable", None, None, "Discretionary retail management decisions."),
    (143, 3, "Investigate physical store theft, employee integrity issues, and shrink prevention.", False, None, None, None, "judgment_or_relationship", "not_checkable", None, None, "Physical loss prevention and human judgment."),

    # Card 144: Personal shopper (Retail & Hospitality)
    (144, 1, "Recommend clothing or gifts tailored to a shopper's personal style and occasion.", False, None, None, None, "subjective_quality", "not_checkable", None, None, "Personal style curation is subjective."),
    (144, 2, "Curate cohesive lifestyle product baskets matching aesthetic preferences.", False, None, None, None, "subjective_quality", "not_checkable", None, None, "Aesthetic curation is subjective."),
    (144, 3, "Deliver warm, high-touch personal hospitality service.", False, None, None, None, "judgment_or_relationship", "not_checkable", None, None, "Interpersonal hospitality service."),

    # Card 145: Restaurant host (Retail & Hospitality)
    (145, 1, "Match a party's requested dining time against structured table busy intervals -> earliest open UTC seating slot JSON.", True, "Verify zero overlap with existing table bookings.", "RFC 5545 (iCalendar)", "published_standard", None, "no_llm_needed", "calendar_slot_matcher", "ics-rrule-expand", "Deterministic reservation slot matching."),
    (145, 2, "Balance live dining-room floor pacing across kitchen load, server sections, and VIP guests.", False, None, None, None, "judgment_or_relationship", "not_checkable", None, None, "Live dining-room judgment."),
    (145, 3, "Manage live walk-in waitlists and physically seat arriving restaurant guests.", False, None, None, None, "physical_action", "not_checkable", None, None, "Live physical floor hosting."),

    # Card 146: Server (Retail & Hospitality)
    (146, 1, "Take live tableside orders and enter modifiers into POS handhelds during physical dining service.", False, None, None, None, "physical_action", "not_checkable", None, None, "Physical tableside service."),
    (146, 2, "Check a structured customer allergen list against a structured dish-ingredient table -> flagged dishes JSON.", True, "Verify exact allergen-dish conflict list.", None, "constraint_based", None, "no_llm_needed", "healthcare_claim_edits", None, "Deterministic pairwise allergen lookup (same set-intersection table logic as drug-interaction lookup)."),
    (146, 3, "Physically present checks, process tableside cards/cash, and close guest tabs.", False, None, None, None, "physical_action", "not_checkable", None, None, "Physical tableside payment handling."),

    # Card 147: Fast-food cook (Retail & Hospitality)
    (147, 1, "Physically operate automated fryers, grills, and kitchen stations.", False, None, None, None, "physical_action", "not_checkable", None, None, "Physical kitchen work."),
    (147, 2, "Physically chop, portion, and prep food ingredients under food-safety standards.", False, None, None, None, "physical_action", "not_checkable", None, None, "Physical food preparation."),
    (147, 3, "Adapt physically during rush spikes, equipment failures, and custom food modifications.", False, None, None, None, "physical_action", "not_checkable", None, None, "Physical kitchen adaptation."),

    # Card 148: Restaurant manager (Retail & Hospitality)
    (148, 1, "Forecast future daily restaurant cover counts under weather and local-event uncertainty.", False, None, None, None, "no_ground_truth", "not_checkable", None, None, "Future demand forecast lacks deterministic ground truth."),
    (148, 2, "Manage shift staff morale, coaching, and live labor cuts on the restaurant floor.", False, None, None, None, "judgment_or_relationship", "not_checkable", None, None, "People management and floor judgment."),
    (148, 3, "Compare structured kitchen ingredient stock levels against par/reorder points -> reorder list JSON.", True, "Verify exact reorder SKU list.", None, "constraint_based", None, "no_llm_needed", "metadata_webvtt_ops", None, "Deterministic par-level reorder check."),

    # Card 149: Hotel front-desk agent (Retail & Hospitality)
    (149, 1, "Validate a structured guest pre-arrival check-in record for required ID, email, and stay fields -> check-in validity JSON.", True, "Verify exact validity boolean and missing-field codes.", "JSON Schema 2020-12", "published_standard", None, "no_llm_needed", "tabular_schema_validate", "json-schema-validate-report", "Deterministic digital check-in validation."),
    (149, 2, "Encode and physically hand over room keycards or resolve door-lock hardware failures.", False, None, None, None, "physical_action", "not_checkable", None, None, "Physical key/lock delivery."),
    (149, 3, "Parse a guest's free-text stay-modification email into a structured reservation-change JSON -> change JSON.", True, "Verify schema, valid ISO dates, and grounded reservation ID.", "ISO 8601 (W3C Date and Time Formats)", "published_standard", None, "small_model_skill_or_tool", None, "iso8601-date-normalize", "Bounded change-request extraction."),

    # Card 150: Housekeeping supervisor (Retail & Hospitality)
    (150, 1, "Assign dirty rooms to available housekeepers satisfying room-credit caps and floor constraints -> assignment JSON.", True, "Verify every dirty room assigned once and credit caps respected.", None, "constraint_based", None, "needs_larger_model", None, None, "Combinatorial shift/zone assignment beyond <=3B."),
    (150, 2, "Schedule room inspection slots against housekeeping completion intervals -> earliest conflict-free slot JSON.", True, "Verify zero interval overlap.", "RFC 5545 (iCalendar)", "published_standard", None, "no_llm_needed", "calendar_slot_matcher", "ics-rrule-expand", "Deterministic inspection slot scheduling."),
    (150, 3, "Check structured linen/amenity closet counts against reorder thresholds -> reorder SKU list JSON.", True, "Verify exact reorder SKU list.", None, "constraint_based", None, "no_llm_needed", "metadata_webvtt_ops", None, "Deterministic par-level replenishment."),

    # Card 151: Travel agent (Retail & Hospitality)
    (151, 1, "Compare bounded travel package quotes JSON against explicit price, stopover, and duration constraints -> ranked options JSON.", True, "Verify exact sort order and constraint filtering.", None, "constraint_based", None, "small_model_skill_or_tool", None, None, "Unmeasured scriptable/tool candidate for structured comparisons."),
    (151, 2, "Compile messy booking confirmations into a chronological RFC 3339 travel itinerary JSON -> itinerary JSON.", True, "Verify valid timestamps, chronological order, and verbatim booking refs.", "RFC 3339 (Timestamps)", "published_standard", None, "small_model_skill_or_tool", None, "tz-to-rfc3339-utc", "Messy confirmation extraction."),
    (151, 3, "Check a structured travel booking against corporate/fare policy thresholds -> compliant boolean and violation codes JSON.", True, "Verify exact eligibility/compliance boolean and failing rules.", None, "constraint_based", None, "no_llm_needed", "eligibility_dti_rules", None, "Deterministic travel-policy threshold check."),

    # Card 152: Airline gate agent (Retail & Hospitality)
    (152, 1, "Match disrupted passengers to earliest conflict-free alternative flight departure windows -> rebooking slot JSON.", True, "Verify connection buffer and zero schedule overlap.", "RFC 5545 (iCalendar)", "published_standard", None, "no_llm_needed", "calendar_slot_matcher", "tz-to-rfc3339-utc", "Deterministic connection-window matching."),
    (152, 2, "Generate deterministic flight-status notification schedules from departure/delay times and offset rules -> dispatch JSON.", True, "Verify exact dispatch schedule.", "ISO 8601 (W3C Date and Time Formats)", "published_standard", None, "no_llm_needed", "schedule_reminder_plan", None, "Deterministic notification dispatch."),
    (152, 3, "Manage distressed passengers at a crowded airport gate during irregular operations and overbooking.", False, None, None, None, "judgment_or_relationship", "not_checkable", None, None, "Live human de-escalation and gate crowd management."),

    # Card 153: Fleet dispatcher (Retail & Hospitality)
    (153, 1, "Compute vehicle-routing paths over multi-stop time windows and capacity constraints -> route plan JSON.", True, "Verify all stops visited, capacity not exceeded, and time windows met.", None, "constraint_based", None, "needs_larger_model", None, None, "Combinatorial VRP optimization beyond <=3B."),
    (153, 2, "Assign jobs to available drivers from structured driver-availability intervals -> assignment slot JSON.", True, "Verify zero interval overlap with driver busy windows.", "RFC 5545 (iCalendar)", "published_standard", None, "no_llm_needed", "calendar_slot_matcher", "ics-rrule-expand", "Deterministic driver-slot assignment."),
    (153, 3, "Compute deterministic critical-path arrival ETA and total transit duration from structured leg durations -> ETA JSON.", True, "Verify exact total transit duration and critical legs.", None, "constraint_based", None, "no_llm_needed", "cpm_eta_pricing", None, "Deterministic transit-duration arithmetic."),

    # Card 154: Real-estate agent (Retail & Hospitality)
    (154, 1, "Draft compelling residential real-estate marketing descriptions highlighting lifestyle appeal.", False, None, None, None, "subjective_quality", "not_checkable", None, None, "Real-estate marketing prose is subjective."),
    (154, 2, "Filter a structured MLS-style comparable-sales table by neighborhood, square-footage range, and recency -> comps summary JSON.", True, "Verify exact matching property IDs and median price-per-sqft arithmetic.", None, "constraint_based", None, "no_llm_needed", "tax_kpi_segment", None, "Deterministic comparable-property filtering."),
    (154, 3, "Schedule buyer/seller lead follow-up reminders from inquiry date and cadence offsets -> follow-up schedule JSON.", True, "Verify exact dispatch dates and recipient emails.", "ISO 8601 (W3C Date and Time Formats)", "published_standard", None, "no_llm_needed", "schedule_reminder_plan", None, "Deterministic lead follow-up schedule."),

    # Card 155: Property manager (Retail & Hospitality)
    (155, 1, "Schedule monthly rent reminder dispatches from rent due dates and offset rules -> reminder schedule JSON.", True, "Verify exact send dates and tenant email placeholders.", "ISO 8601 (W3C Date and Time Formats)", "published_standard", None, "no_llm_needed", "schedule_reminder_plan", None, "Deterministic rent reminder plan."),
    (155, 2, "Classify free-text tenant maintenance requests into a closed trade/urgency enum (plumbing/HVAC/electrical + emergency/routine) -> ticket JSON.", True, "Verify trade and urgency in closed enum and unit number extracted.", None, "reference_based", None, "small_model_skill_or_tool", None, None, "Bounded maintenance triage."),
    (155, 3, "Draft a templated tenant maintenance-status update JSON strictly from work-order status fields -> update JSON.", True, "Verify exact ticket ID, scheduled date, and vendor name match input JSON.", None, "constraint_based", None, "small_model_skill_or_tool", None, None, "Constrained status-update drafting."),

    # Card 156: Leasing agent (Retail & Hospitality)
    (156, 1, "Evaluate structured rental applicant income-to-rent ratio and credit score against leasing thresholds -> qualification JSON.", True, "Verify exact ratio, eligible boolean, and failing rules.", None, "constraint_based", None, "no_llm_needed", "eligibility_dti_rules", None, "Deterministic leasing qualification rules."),
    (156, 2, "Match prospective tenant and leasing-agent calendars to find the earliest conflict-free tour slot -> tour slot JSON.", True, "Verify zero interval overlap.", "RFC 5545 (iCalendar)", "published_standard", None, "no_llm_needed", "calendar_slot_matcher", "ics-rrule-expand", "Deterministic tour scheduling."),
    (156, 3, "Populate a standard residential lease template with structured tenant, unit, rent, and term fields -> populated lease.", True, "Verify all required lease fields match input JSON exactly and zero unreplaced placeholders remain.", None, "constraint_based", None, "small_model_skill_or_tool", None, None, "Constrained lease template filling."),

    # Card 157: Appraiser (Retail & Hospitality)
    (157, 1, "Filter structured comparable property sales by region and price/size thresholds -> comparable IDs JSON.", True, "Verify exact filtered comparable IDs.", None, "constraint_based", None, "no_llm_needed", "tax_kpi_segment", None, "Deterministic comparable filtering."),
    (157, 2, "Gather live local real-estate market sentiment, neighborhood trends, and private MLS commentary.", False, None, None, None, "requires_private_data", "not_checkable", None, None, "Requires live proprietary MLS/market data."),
    (157, 3, "Form an independent USPAP-compliant real-estate market value opinion weighing condition and location adjustments.", False, None, None, None, "judgment_or_relationship", "not_checkable", None, None, "Licensed appraisal valuation judgment."),

    # Card 158: Event planner (Retail & Hospitality)
    (158, 1, "Reconcile structured event vendor quotes against budget line items and compute exact variance -> budget status JSON.", True, "Verify cent-exact total cost and budget variance.", None, "constraint_based", None, "no_llm_needed", "ledger_three_way_match", None, "Deterministic vendor/budget arithmetic."),
    (158, 2, "Compute exact event run-sheet start/end timestamps and total duration from ordered cue durations -> run sheet JSON.", True, "Verify exact cumulative duration and critical cue path.", None, "constraint_based", None, "no_llm_needed", "cpm_eta_pricing", None, "Deterministic run-sheet timeline arithmetic."),
    (158, 3, "Design creative contingency plans for unpredictable live-event disruptions (weather, speaker cancellations, crowd issues).", False, None, None, None, "judgment_or_relationship", "not_checkable", None, None, "Open-ended contingency planning lacks deterministic ground truth."),

    # Card 159: Wedding planner (Retail & Hospitality)
    (159, 1, "Compute cumulative wedding-day timeline start/end slots from ordered event durations and dependencies -> timeline JSON.", True, "Verify exact duration and critical path.", None, "constraint_based", None, "no_llm_needed", "cpm_eta_pricing", None, "Deterministic timeline calculation."),
    (159, 2, "Compare structured vendor quote tables on exact price and included deliverables -> normalized comparison JSON.", True, "Verify cent-exact total cost per vendor and required field coverage.", None, "constraint_based", None, "small_model_skill_or_tool", None, None, "Bounded vendor quote normalization."),
    (159, 3, "Manage emotionally sensitive guest seating, family dynamics, and etiquette communications.", False, None, None, None, "judgment_or_relationship", "not_checkable", None, None, "Interpersonal family/guest diplomacy."),

    # Card 160: Casino operations analyst (Retail & Hospitality)
    (160, 1, "Monitor live casino floor table-game and cage cash transactions in real time.", False, None, None, None, "requires_private_data", "not_checkable", None, None, "Live proprietary floor transaction feeds."),
    (160, 2, "Filter structured player loyalty records into tier segments by spend and region rules -> segment IDs JSON.", True, "Verify exact sorted segment IDs.", None, "constraint_based", None, "no_llm_needed", "tax_kpi_segment", None, "Deterministic loyalty tier segmentation."),
    (160, 3, "Flag anomalous betting/cash-out records exceeding robust z-score threshold in structured logs -> anomaly IDs JSON.", True, "Verify exact flagged transaction IDs.", None, "constraint_based", None, "no_llm_needed", "numeric_anomaly_detect", None, "Deterministic anomaly detection."),

    # Card 161: Truck driver (Logistics & Agriculture)
    (161, 1, "Physically operate a commercial heavy truck alongside ADAS driver-assistance systems on public roads.", False, None, None, None, "physical_action", "not_checkable", None, None, "Physical vehicle driving."),
    (161, 2, "Physically drive a commercial truck following GPS route turns and road regulations.", False, None, None, None, "physical_action", "not_checkable", None, None, "Physical driving execution."),
    (161, 3, "Handle physical roadside breakdowns, dock delays, and cargo-securement exceptions.", False, None, None, None, "physical_action", "not_checkable", None, None, "Physical field exception handling."),

    # Card 162: Delivery driver (Logistics & Agriculture)
    (162, 1, "Physically drive and walk parcel routes to customer doorsteps.", False, None, None, None, "physical_action", "not_checkable", None, None, "Physical last-mile delivery."),
    (162, 2, "Physically capture doorstep delivery photos and recipient signatures.", False, None, None, None, "physical_action", "not_checkable", None, None, "Physical field proof capture."),
    (162, 3, "Generate delivery notification dispatch schedules from estimated delivery times and offset rules -> notice schedule JSON.", True, "Verify exact dispatch schedule and recipient placeholders.", "ISO 8601 (W3C Date and Time Formats)", "published_standard", None, "no_llm_needed", "schedule_reminder_plan", None, "Deterministic customer notice dispatch."),

    # Card 163: Rail dispatcher (Logistics & Agriculture)
    (163, 1, "Compute conflict-free rail track routing schedules across multi-train single-track sidings -> dispatch plan JSON.", True, "Verify zero headway/occupancy conflicts and arrival bounds.", None, "constraint_based", None, "needs_larger_model", None, None, "Complex combinatorial rail scheduling beyond <=3B."),
    (163, 2, "Detect overlapping track-occupancy time intervals on a structured block timetable -> conflict-free slot / overlap JSON.", True, "Verify zero overlap with occupied intervals.", "RFC 5545 (iCalendar)", "published_standard", None, "no_llm_needed", "calendar_slot_matcher", None, "Deterministic interval conflict detection."),
    (163, 3, "Maintain live physical railway movement safety and emergency authority.", False, None, None, None, "physical_action", "not_checkable", None, None, "Safety-critical live physical rail control."),

    # Card 164: Air-traffic controller (Logistics & Agriculture)
    (164, 1, "Predict live 4D airspace separation conflicts from real-time radar and weather dynamics.", False, None, None, None, "no_ground_truth", "not_checkable", None, None, "Live real-time trajectory prediction under weather/pilot uncertainty."),
    (164, 2, "Balance live controller sector workload under dynamic traffic flow.", False, None, None, None, "judgment_or_relationship", "not_checkable", None, None, "Live human ATC operational judgment."),
    (164, 3, "Issue live voice clearances directing physical aircraft trajectories.", False, None, None, None, "physical_action", "not_checkable", None, None, "Safety-critical physical air-traffic control."),

    # Card 165: Ship broker (Logistics & Agriculture)
    (165, 1, "Match structured cargo volume/port requirements against available vessel schedules -> matched vessel JSON.", True, "Verify vessel capacity >= cargo and laycan window overlap.", None, "constraint_based", None, "small_model_skill_or_tool", None, None, "Unmeasured scriptable/tool candidate for structured laycan matching."),
    (165, 2, "Benchmark live maritime charter freight rates across private broker fixtures.", False, None, None, None, "requires_private_data", "not_checkable", None, None, "Depends on proprietary live fixture markets."),
    (165, 3, "Populate structured bill-of-lading/charter recap JSON from bounded voyage fixture notes -> shipping doc JSON.", True, "Verify schema, valid ISO dates, and grounded port/tonnage fields.", "OASIS UBL 2.1", "published_standard", None, "small_model_skill_or_tool", None, "country-code-normalize", "Bounded shipping document extraction."),

    # Card 166: Freight forwarder (Logistics & Agriculture)
    (166, 1, "Extract shipper, consignee, weight, origin/destination country, and incoterm from messy booking email -> booking JSON.", True, "Verify JSON schema, valid ISO country codes, and grounded weight/port fields.", "OASIS UBL 2.1", "published_standard", None, "small_model_skill_or_tool", None, "country-code-normalize", "Messy freight booking extraction; overlaps P90 country-code-normalize."),
    (166, 2, "Check structured shipping document records for required fields (invoice, packing list, country, weight) -> completeness JSON.", True, "Verify exact validity flag and sorted missing-field codes.", "JSON Schema 2020-12", "published_standard", None, "no_llm_needed", "tabular_schema_validate", "json-schema-validate-report", "Deterministic shipping doc completeness check."),
    (166, 3, "Track live physical ocean/air container GPS and carrier EDI milestone feeds.", False, None, None, None, "requires_private_data", "not_checkable", None, None, "Live external carrier tracking feeds."),

    # Card 167: Customs broker (Logistics & Agriculture)
    (167, 1, "Suggest candidate USITC HTSUS tariff codes from a bounded commercial-invoice product description -> HTSUS JSON with evidence spans.", True, "Verify HTSUS code format matches USITC 10-digit pattern and cites exact product spec tokens.", "USITC HTSUS", "published_standard", None, "small_model_skill_or_tool", None, None, "Bounded tariff classification candidate."),
    (167, 2, "Compute exact ad-valorem customs duty from structured declared value and tiered duty-rate schedule -> filing fee JSON.", True, "Verify cent-exact duty calculation.", "USITC HTSUS", "published_standard", None, "no_llm_needed", "rate_fee_calculator", None, "Deterministic customs duty calculation."),
    (167, 3, "Resolve contested customs classification rulings, antidumping applicability, and agency holds.", False, None, None, None, "judgment_or_relationship", "not_checkable", None, None, "Regulatory customs legal judgment."),

    # Card 168: Logistics coordinator (Logistics & Agriculture)
    (168, 1, "Select optimal carrier and multi-leg route under cost, transit-time, and capacity constraints -> routing plan JSON.", True, "Verify all shipments routed within capacity and deadline constraints.", None, "constraint_based", None, "needs_larger_model", None, None, "Multi-constraint carrier optimization beyond <=3B."),
    (168, 2, "Compute deterministic end-to-end transit duration and critical path from structured multi-leg schedule DAG -> ETA JSON.", True, "Verify exact project_duration and critical legs.", None, "constraint_based", None, "no_llm_needed", "cpm_eta_pricing", None, "Deterministic ETA leg arithmetic."),
    (168, 3, "Generate customer shipment-update dispatch schedules from ETA/due dates and offset rules -> dispatch schedule JSON.", True, "Verify exact dispatch dates and customer email placeholders.", "ISO 8601 (W3C Date and Time Formats)", "published_standard", None, "no_llm_needed", "schedule_reminder_plan", None, "Deterministic customer-update scheduling."),

    # Card 169: Warehouse picker (Logistics & Agriculture)
    (169, 1, "Physically pick warehouse items guided by pick-to-light bin indicators.", False, None, None, None, "physical_action", "not_checkable", None, None, "Physical warehouse picking."),
    (169, 2, "Physically collaborate with autonomous mobile warehouse robots on the floor.", False, None, None, None, "physical_action", "not_checkable", None, None, "Physical human-robot floor work."),
    (169, 3, "Compute shortest aisle-picking order for a bounded list of warehouse bin coordinates -> ordered pick path JSON.", True, "Verify all required bins visited once and total Manhattan distance <= threshold.", None, "constraint_based", None, "needs_larger_model", None, None, "Combinatorial pick-path TSP beyond <=3B (classical solver would be better)."),

    # Card 170: Forklift operator (Logistics & Agriculture)
    (170, 1, "Physically drive a forklift within structured warehouse pallet zones.", False, None, None, None, "physical_action", "not_checkable", None, None, "Physical forklift operation."),
    (170, 2, "Physically handle damaged pallets, blocked aisles, and dock exceptions.", False, None, None, None, "physical_action", "not_checkable", None, None, "Physical floor exception handling."),
    (170, 3, "Physically lift, balance, and stack heavy palletized loads safely.", False, None, None, None, "physical_action", "not_checkable", None, None, "Physical load handling."),

    # Card 171: Supply-chain planner (Logistics & Agriculture)
    (171, 1, "Forecast future multi-echelon product demand across uncertain markets.", False, None, None, None, "no_ground_truth", "not_checkable", None, None, "Future demand forecast lacks deterministic ground truth."),
    (171, 2, "Compare structured SKU inventory positions against safety-stock/reorder thresholds -> reorder SKU list JSON.", True, "Verify exact reorder_skus list.", None, "constraint_based", None, "no_llm_needed", "metadata_webvtt_ops", None, "Deterministic reorder-point calculation."),
    (171, 3, "Model geopolitical, weather, and supplier-bankruptcy supply-chain risks.", False, None, None, None, "no_ground_truth", "not_checkable", None, None, "Uncertain macro risk modeling has no deterministic ground truth."),

    # Card 172: Procurement specialist (Logistics & Agriculture)
    (172, 1, "Check structured purchase-requisition submissions for required fields, cost centers, and non-negative amounts -> validation JSON.", True, "Verify exact validity boolean and missing/invalid field codes.", "OASIS UBL 2.1", "published_standard", None, "no_llm_needed", "tabular_schema_validate", "json-schema-validate-report", "Deterministic requisition validation."),
    (172, 2, "Compute exact total quote prices from structured supplier BOMs and unit-price tables -> priced comparison JSON.", True, "Verify cent-exact bom_total per quote.", "OASIS UBL 2.1", "published_standard", None, "no_llm_needed", "cpm_eta_pricing", None, "Deterministic supplier quote arithmetic."),
    (172, 3, "Track vendor contract renewal dates against current date and alert window -> overdue/due_soon/ok contract IDs JSON.", True, "Verify exact deadline buckets.", "ISO 8601 (W3C Date and Time Formats)", "published_standard", None, "no_llm_needed", "deadline_obligation_tracker", None, "Deterministic renewal flagging."),

    # Card 173: Buyer (Logistics & Agriculture)
    (173, 1, "Discover and vet new external manufacturing suppliers across global markets.", False, None, None, None, "requires_private_data", "not_checkable", None, None, "Requires live external supplier markets and site vetting."),
    (173, 2, "Compare structured vendor unit prices against a benchmark price table -> exact BOM cost and variance JSON.", True, "Verify cent-exact total cost and variance.", None, "constraint_based", None, "no_llm_needed", "cpm_eta_pricing", None, "Deterministic price-table benchmarking."),
    (173, 3, "Draft commercial negotiation strategies and fallback positions balancing supplier leverage and relationships.", False, None, None, None, "judgment_or_relationship", "not_checkable", None, None, "Negotiation strategy is judgmental/relational."),

    # Card 174: Farm equipment operator (Logistics & Agriculture)
    (174, 1, "Physically operate GPS-guided tractors and harvesters across agricultural fields.", False, None, None, None, "physical_action", "not_checkable", None, None, "Physical agricultural machinery operation."),
    (174, 2, "Physically deploy and pilot agricultural spraying/scouting drones.", False, None, None, None, "physical_action", "not_checkable", None, None, "Physical drone operation."),
    (174, 3, "Execute physical planting, tillage, and harvest field work.", False, None, None, None, "physical_action", "not_checkable", None, None, "Physical field labor."),

    # Card 175: Agronomist (Logistics & Agriculture)
    (175, 1, "Interpret multispectral satellite/drone crop imagery for stress and disease.", False, None, None, None, "physical_action", "not_checkable", None, None, "Remote-sensing imagery modality."),
    (175, 2, "Flag out-of-range soil moisture/nutrient anomalies in structured field-sensor CSV logs -> anomaly IDs JSON.", True, "Verify exact flagged sensor-reading IDs.", "RFC 4180 (CSV)", "published_standard", None, "no_llm_needed", "numeric_anomaly_detect", None, "Deterministic soil-sensor anomaly check."),
    (175, 3, "Recommend field-specific agronomic fertilizer or pesticide interventions under local weather/ecological trade-offs.", False, None, None, None, "judgment_or_relationship", "not_checkable", None, None, "Agronomic field prescriptions involve biological/weather judgment."),

    # Card 176: Livestock manager (Logistics & Agriculture)
    (176, 1, "Flag anomalous feed-intake or weight readings in structured herd-sensor logs -> anomaly IDs JSON.", True, "Verify exact flagged animal/reading IDs.", None, "constraint_based", None, "no_llm_needed", "numeric_anomaly_detect", None, "Deterministic herd telemetry outlier check."),
    (176, 2, "Monitor physical animal breeding cycles, veterinary health, and herd behavior on the farm.", False, None, None, None, "physical_action", "not_checkable", None, None, "Physical animal husbandry."),
    (176, 3, "Validate and deduplicate structured animal lot/ear-tag traceability records -> clean traceability log JSON.", True, "Verify canonical IDs and exact duplicate count.", "W3C PROV-DM", "published_standard", None, "no_llm_needed", "record_clean_dedup", None, "Deterministic traceability record maintenance."),

    # Card 177: Fisheries observer (Logistics & Agriculture)
    (177, 1, "Visually identify and classify physical fish species aboard fishing vessels.", False, None, None, None, "physical_action", "not_checkable", None, None, "Physical/visual at-sea biological identification."),
    (177, 2, "Physically measure catch lengths, tag specimens, and record compliance evidence at sea.", False, None, None, None, "physical_action", "not_checkable", None, None, "Physical field evidence collection."),
    (177, 3, "Validate structured fisheries observer catch-log submissions for required fields and valid codes -> completeness JSON.", True, "Verify exact missing/invalid field codes.", "JSON Schema 2020-12", "published_standard", None, "no_llm_needed", "tabular_schema_validate", "json-schema-validate-report", "Deterministic audit-log schema check."),

    # Card 178: Forestry technician (Logistics & Agriculture)
    (178, 1, "Conduct physical timber-cruising field plots and LiDAR/aerial forest mapping.", False, None, None, None, "physical_action", "not_checkable", None, None, "Physical field/geospatial mapping."),
    (178, 2, "Assess dynamic wildfire risk across uncertain weather, fuel moisture, and topography.", False, None, None, None, "no_ground_truth", "not_checkable", None, None, "Fire-risk forecasting has no deterministic ground truth."),
    (178, 3, "Physically inspect forest stands and imagery for bark-beetle or pest infestations.", False, None, None, None, "physical_action", "not_checkable", None, None, "Physical/visual biological inspection."),

    # Card 179: Mining operations controller (Logistics & Agriculture)
    (179, 1, "Monitor live haul-truck and shovel fleet telemetry across an active mine site.", False, None, None, None, "requires_private_data", "not_checkable", None, None, "Live proprietary mine fleet telemetry."),
    (179, 2, "Flag anomalous shift tonnage readings exceeding threshold in structured production logs -> anomaly IDs JSON.", True, "Verify exact flagged shift IDs.", "RFC 4180 (CSV)", "published_standard", None, "no_llm_needed", "numeric_anomaly_detect", None, "Deterministic production-log anomaly check."),
    (179, 3, "Monitor live physical geotechnical, gas, and slope-stability safety alarms.", False, None, None, None, "physical_action", "not_checkable", None, None, "Safety-critical physical mine monitoring."),

    # Card 180: Geologist (Logistics & Agriculture)
    (180, 1, "Flag anomalous elemental assay concentrations in structured geochemical assay CSV tables -> anomaly IDs JSON.", True, "Verify exact flagged sample IDs.", "RFC 4180 (CSV)", "published_standard", None, "no_llm_needed", "numeric_anomaly_detect", None, "Deterministic assay outlier detection."),
    (180, 2, "Build 3D subsurface geological reservoir/ore-body models from sparse borehole data.", False, None, None, None, "no_ground_truth", "not_checkable", None, None, "Subsurface 3D interpolation has unobservable ground truth."),
    (180, 3, "Interpret structural stratigraphy and mineral prospectivity under geological uncertainty.", False, None, None, None, "judgment_or_relationship", "not_checkable", None, None, "Expert scientific interpretation under uncertainty."),

    # Card 181: Government benefits caseworker (Government & Social)
    (181, 1, "Evaluate structured household income and asset records against statutory eligibility thresholds -> eligible boolean and failed rules JSON.", True, "Verify exact ratios, eligible boolean, and sorted failed rule codes.", None, "reference_based", None, "no_llm_needed", "eligibility_dti_rules", None, "Deterministic statutory eligibility rules."),
    (181, 2, "Extract applicant name, household size, income, and document IDs from messy intake form text -> intake JSON.", True, "Verify JSON schema, valid numeric fields, and grounded source spans.", "RFC 8259 (JSON)", "published_standard", None, "small_model_skill_or_tool", None, None, "Messy benefits-intake extraction."),
    (181, 3, "Resolve complex human hardship appeals and emergency welfare exceptions.", False, None, None, None, "judgment_or_relationship", "not_checkable", None, None, "Human hardship adjudication requires discretion and empathy."),

    # Card 182: Tax examiner (Government & Social)
    (182, 1, "Cross-check structured reported income against W-2/1099 sums and statutory tax-bracket math -> mismatch and tax JSON.", True, "Verify exact tax_owed and w2_mismatch boolean.", None, "reference_based", None, "no_llm_needed", "tax_kpi_segment", None, "Deterministic return cross-check."),
    (182, 2, "Flag statistical deduction/income outliers in a structured return batch exceeding z-score threshold -> anomaly IDs JSON.", True, "Verify exact flagged return IDs.", None, "constraint_based", None, "no_llm_needed", "numeric_anomaly_detect", None, "Deterministic return anomaly flagging."),
    (182, 3, "Conduct adversarial tax audits, weigh taxpayer credibility, and issue enforcement penalties.", False, None, None, None, "judgment_or_relationship", "not_checkable", None, None, "Legal enforcement and evidentiary judgment."),

    # Card 183: Permit clerk (Government & Social)
    (183, 1, "Extract applicant, parcel ID, work type, and valuation from messy permit application text -> intake JSON.", True, "Verify JSON schema, valid work-type enum, and grounded values.", "RFC 8259 (JSON)", "published_standard", None, "small_model_skill_or_tool", None, None, "Messy permit-intake extraction."),
    (183, 2, "Check structured permit application records for required fields, valid email, and non-negative valuation -> completeness JSON.", True, "Verify exact validity boolean and sorted missing/invalid field codes.", "JSON Schema 2020-12", "published_standard", None, "no_llm_needed", "tabular_schema_validate", "json-schema-validate-report", "Deterministic permit completeness check."),
    (183, 3, "Compute statutory permit fees from base fee, project valuation/units, and tiered fee schedule -> exact fee JSON.", True, "Verify cent-exact total fee.", None, "reference_based", None, "no_llm_needed", "rate_fee_calculator", None, "Deterministic municipal fee calculation."),

    # Card 184: Licensing specialist (Government & Social)
    (184, 1, "Validate structured licensee exam scores, CE credits, and threshold rules -> qualification decision JSON.", True, "Verify exact eligible boolean and failed rules.", None, "constraint_based", None, "no_llm_needed", "eligibility_dti_rules", None, "Deterministic licensing qualification check."),
    (184, 2, "Track license renewal due dates against current date and renewal window -> overdue/due_soon/ok license IDs JSON.", True, "Verify exact bucket assignments.", "ISO 8601 (W3C Date and Time Formats)", "published_standard", None, "no_llm_needed", "deadline_obligation_tracker", None, "Deterministic renewal tracking."),
    (184, 3, "Generate license expiration notice dispatch dates from expiry dates and statutory offset rules -> dispatch schedule JSON.", True, "Verify exact dispatch dates and recipient emails.", "ISO 8601 (W3C Date and Time Formats)", "published_standard", None, "no_llm_needed", "schedule_reminder_plan", None, "Deterministic renewal notice scheduling."),

    # Card 185: Court clerk (Government & Social)
    (185, 1, "Schedule a conflict-free court hearing slot across courtroom and judge UTC calendars -> hearing slot JSON.", True, "Verify duration and zero overlap with booked dockets.", "RFC 5545 (iCalendar)", "published_standard", None, "no_llm_needed", "calendar_slot_matcher", "ics-rrule-expand", "Deterministic docket slot scheduling."),
    (185, 2, "Check structured electronic court-filing metadata for required docket, party, and fee fields -> filing check JSON.", True, "Verify exact missing/invalid field codes.", "JSON Schema 2020-12", "published_standard", None, "no_llm_needed", "tabular_schema_validate", "json-schema-validate-report", "Deterministic e-filing intake check."),
    (185, 3, "Match a natural-language public-records request to case docket IDs in a bounded court index table -> matching dockets JSON.", True, "Verify every returned docket ID exists in index and matches query terms.", None, "reference_based", None, "small_model_skill_or_tool", None, None, "Bounded docket retrieval."),

    # Card 186: Police intelligence analyst (Government & Social)
    (186, 1, "Deduplicate and link structured incident records sharing exact canonical identifiers -> canonical records JSON.", True, "Verify exact deduplicated keys and duplicate count.", None, "constraint_based", None, "no_llm_needed", "record_clean_dedup", None, "Deterministic exact-key record linkage."),
    (186, 2, "Identify emerging criminal network patterns across incomplete, noisy investigative intelligence.", False, None, None, None, "judgment_or_relationship", "not_checkable", None, None, "Investigative pattern judgment with incomplete ground truth."),
    (186, 3, "Summarize a bounded set of incident report texts into a structured investigative lead JSON with source IDs -> lead JSON.", True, "Verify schema and verbatim citation of every referenced report ID.", None, "constraint_based", None, "small_model_skill_or_tool", None, None, "Bounded grounded lead summary."),

    # Card 187: Emergency dispatcher (Government & Social)
    (187, 1, "Transcribe live, distressed 911 emergency voice calls in real time.", False, None, None, None, "physical_action", "not_checkable", None, None, "Safety-critical live audio ASR modality."),
    (187, 2, "Query live proprietary CAD/GIS caller-location and premise-history emergency databases.", False, None, None, None, "requires_private_data", "not_checkable", None, None, "Requires live proprietary 911 CAD/GIS databases."),
    (187, 3, "Map structured caller symptom/hazard tags to a closed emergency-dispatch protocol card ID -> protocol JSON.", True, "Verify protocol ID exists in closed reference manual and matches input tags.", None, "reference_based", None, "small_model_skill_or_tool", None, None, "Closed-manual protocol lookup (human dispatcher retains live authority)."),

    # Card 188: Social worker (Government & Social)
    (188, 1, "Convert bounded case-visit notes into a structured intake/progress-form JSON -> form JSON.", True, "Verify JSON schema, ISO dates, and groundedness to visit notes.", "RFC 8259 (JSON)", "published_standard", None, "small_model_skill_or_tool", None, None, "Bounded case-paperwork extraction."),
    (188, 2, "Match structured client needs/eligibility tags against a bounded community-services directory JSON -> matching programs JSON.", True, "Verify every returned program ID exists in directory and matches eligibility tags.", None, "reference_based", None, "small_model_skill_or_tool", None, None, "Bounded directory matching."),
    (188, 3, "Track mandatory case follow-up dates against current date -> overdue/due_soon/ok case IDs JSON.", True, "Verify exact deadline buckets.", "ISO 8601 (W3C Date and Time Formats)", "published_standard", None, "no_llm_needed", "deadline_obligation_tracker", None, "Deterministic follow-up deadline flagging."),

    # Card 189: Housing case manager (Government & Social)
    (189, 1, "Evaluate structured applicant income/rent ratios against housing-assistance eligibility thresholds -> eligibility JSON.", True, "Verify exact ratios, eligible boolean, and failed rules.", None, "reference_based", None, "no_llm_needed", "eligibility_dti_rules", None, "Deterministic housing eligibility rules."),
    (189, 2, "Check structured housing-application document metadata for missing required verifications -> completeness JSON.", True, "Verify exact missing/invalid field codes.", "JSON Schema 2020-12", "published_standard", None, "no_llm_needed", "tabular_schema_validate", "json-schema-validate-report", "Deterministic document completeness check."),
    (189, 3, "Coordinate warm human referrals across landlords, shelters, and supportive housing agencies.", False, None, None, None, "judgment_or_relationship", "not_checkable", None, None, "Human relationship coordination."),

    # Card 190: Nonprofit program manager (Government & Social)
    (190, 1, "Aggregate structured program participant outcomes by region/cohort rules -> consolidated grant metrics JSON.", True, "Verify exact filtered cohort IDs and totals.", None, "constraint_based", None, "no_llm_needed", "tax_kpi_segment", None, "Deterministic grant-metric rollup."),
    (190, 2, "Reconcile structured grant budget lines against actual expenditures -> cent-exact variance JSON.", True, "Verify cent-exact variance and matched status.", None, "constraint_based", None, "no_llm_needed", "ledger_three_way_match", None, "Deterministic grant budget reconciliation."),
    (190, 3, "Populate a structured funder progress-report JSON from bounded metric and budget tables -> report JSON.", True, "Verify every reported number matches input metric/budget tables exactly.", None, "constraint_based", None, "small_model_skill_or_tool", None, None, "Constrained funder-report drafting."),

    # Card 191: Fundraising coordinator (Government & Social)
    (191, 1, "Segment structured donor records by deterministic region and minimum-gift rules -> sorted donor segment IDs JSON.", True, "Verify exact sorted list of matching donor IDs.", None, "constraint_based", None, "no_llm_needed", "tax_kpi_segment", None, "Deterministic donor segmentation."),
    (191, 2, "Draft emotionally compelling donor fundraising appeal letters and campaign stories.", False, None, None, None, "subjective_quality", "not_checkable", None, None, "Persuasive fundraising storytelling is subjective."),
    (191, 3, "Forecast future donor campaign response rates and gift revenue.", False, None, None, None, "no_ground_truth", "not_checkable", None, None, "Future donation response forecasts lack deterministic ground truth."),

    # Card 192: Policy analyst (Government & Social)
    (192, 1, "Search a bounded corpus of legislative bill texts for provisions matching explicit statutory keywords -> cited clause JSON.", True, "Verify every returned bill/section ID and quote exists verbatim in corpus.", None, "constraint_based", None, "small_model_skill_or_tool", None, None, "Bounded legislative text search."),
    (192, 2, "Model long-term macroeconomic or social impacts of proposed public policies.", False, None, None, None, "no_ground_truth", "not_checkable", None, None, "Counterfactual policy impact modeling has no ground truth."),
    (192, 3, "Draft a balanced political/policy decision brief weighing competing stakeholder values.", False, None, None, None, "judgment_or_relationship", "not_checkable", None, None, "Value-laden policy framing is judgmental."),

    # Card 193: Legislative aide (Government & Social)
    (193, 1, "Classify bounded constituent mail messages into a closed issue/stance taxonomy and tally counts -> summary JSON.", True, "Verify every message has valid issue/stance enums and counts sum to N.", None, "reference_based", None, "small_model_skill_or_tool", None, None, "Closed-taxonomy mail triage."),
    (193, 2, "Select and populate the approved office response template for a classified constituent issue -> draft letter JSON.", True, "Verify template ID matches issue enum and constituent name/address match input.", None, "reference_based", None, "small_model_skill_or_tool", None, None, "Constrained correspondence templating."),
    (193, 3, "Track structured legislative bill hearing/amendment deadlines against current date -> overdue/due_soon/ok bill IDs JSON.", True, "Verify exact deadline buckets.", "ISO 8601 (W3C Date and Time Formats)", "published_standard", None, "no_llm_needed", "deadline_obligation_tracker", None, "Deterministic bill-deadline tracking."),

    # Card 194: Diplomatic officer (Government & Social)
    (194, 1, "Translate bounded foreign-language diplomatic cable excerpts with a verified terminology glossary -> translated JSON.", True, "Verify BCP 47 language tags and mandatory glossary terms.", "RFC 5646 (BCP 47 Language Tags)", "published_standard", None, "needs_larger_model", None, "bcp47-tag-canonicalize", "High-nuance multilingual geopolitical translation beyond <=3B."),
    (194, 2, "Prepare sensitive geopolitical diplomatic briefing memos weighing strategic statecraft.", False, None, None, None, "judgment_or_relationship", "not_checkable", None, None, "Geopolitical judgment and diplomatic nuance."),
    (194, 3, "Organize high-protocol diplomatic engagements and bilateral relationship diplomacy.", False, None, None, None, "judgment_or_relationship", "not_checkable", None, None, "Interpersonal diplomatic protocol."),

    # Card 195: Compliance officer (Government & Social)
    (195, 1, "Map bounded internal control descriptions to a closed NIST SP 800-53 Rev. 5 control-family taxonomy -> mapping JSON.", True, "Verify every control ID is a valid NIST SP 800-53 Rev. 5 identifier and cites input text.", "NIST SP 800-53 Rev. 5", "published_standard", None, "small_model_skill_or_tool", None, None, "Closed-framework control mapping."),
    (195, 2, "Test structured access/config evidence records against deterministic RBAC and CIDR rules -> test results JSON.", True, "Verify exact SoD, CIDR, and compliant flags.", "NIST SP 800-53 Rev. 5", "published_standard", None, "no_llm_needed", "rbac_network_audit", "cidr-subnet-calc", "Deterministic control-evidence testing."),
    (195, 3, "Compile a structured compliance-assessment summary JSON strictly from control test-result JSON -> report JSON.", True, "Verify pass/fail counts and failing control IDs match input exactly.", "NIST SP 800-53 Rev. 5", "published_standard", None, "small_model_skill_or_tool", None, None, "Constrained compliance-report summary."),

    # Card 196: Internal investigator (Government & Social)
    (196, 1, "Search a bounded internal email/log archive for specified entities, dates, and keywords -> indexed hits JSON.", True, "Verify every cited record ID and quoted snippet appears verbatim in input.", None, "constraint_based", None, "small_model_skill_or_tool", None, None, "Bounded record search."),
    (196, 2, "Assemble a strictly chronological event timeline JSON from bounded timestamped investigation records -> timeline JSON.", True, "Verify RFC 3339 ordering and source-record ID citation on every entry.", "RFC 3339 (Timestamps)", "published_standard", None, "small_model_skill_or_tool", None, "rfc3339-validate-repair", "Bounded timeline construction."),
    (196, 3, "Detect subtle factual contradictions and witness credibility issues across multi-party interview transcripts.", False, None, None, None, "judgment_or_relationship", "not_checkable", None, None, "Credibility and investigative judgment."),

    # Card 197: Accessibility specialist (Government & Social)
    (197, 1, "Run deterministic W3C WCAG 2.2 static HTML accessibility checks (missing alt, heading skips, AA 4.5:1 contrast) -> audit JSON.", True, "Verify exact sorted WCAG violation codes and pass flag.", "W3C WCAG 2.2", "published_standard", None, "no_llm_needed", "wcag_html_audit", "css-color-convert", "Deterministic WCAG 2.2 static audit."),
    (197, 2, "Propose concrete HTML/CSS remediation patches fixing reported WCAG 2.2 static violations -> patched HTML passing audit.", True, "Verify patched HTML passes deterministic WCAG 2.2 static checker with zero violations.", "W3C WCAG 2.2", "published_standard", None, "small_model_skill_or_tool", None, None, "Checkable HTML remediation against static WCAG checker."),
    (197, 3, "Validate holistic inclusive design and screen-reader usability with real disabled users.", False, None, None, None, "judgment_or_relationship", "not_checkable", None, None, "Human assistive-technology usability validation."),

    # Card 198: Disaster-response coordinator (Government & Social)
    (198, 1, "Integrate live multi-agency emergency alert streams, radar maps, and field sensor feeds.", False, None, None, None, "requires_private_data", "not_checkable", None, None, "Live real-time multi-agency feeds."),
    (198, 2, "Compare structured emergency shelter/supply inventory against minimum stock thresholds -> reorder/shortage SKU list JSON.", True, "Verify exact shortage SKU list.", None, "constraint_based", None, "no_llm_needed", "metadata_webvtt_ops", None, "Deterministic supply-threshold tracking."),
    (198, 3, "Compile a structured ICS situation-report (SitRep) JSON strictly from bounded incident log records -> SitRep JSON.", True, "Verify schema, exact resource counts, and source-log IDs match input.", "RFC 3339 (Timestamps)", "published_standard", None, "small_model_skill_or_tool", None, None, "Constrained SitRep formatting."),

    # Card 199: Community outreach coordinator (Government & Social)
    (199, 1, "Segment structured community contact records by region and engagement thresholds -> sorted segment IDs JSON.", True, "Verify exact sorted segment IDs.", None, "constraint_based", None, "no_llm_needed", "tax_kpi_segment", None, "Deterministic audience segmentation."),
    (199, 2, "Translate bounded community notice templates using a verified bilingual glossary -> multilingual JSON.", True, "Verify BCP 47 language tags, placeholder preservation, and glossary adherence.", "RFC 5646 (BCP 47 Language Tags)", "published_standard", None, "small_model_skill_or_tool", None, "bcp47-tag-canonicalize", "Constrained multilingual drafting."),
    (199, 3, "Aggregate structured outreach event attendance/RSVP records into completion/turnout percentages -> engagement JSON.", True, "Verify exact attendance percentages and counts.", None, "constraint_based", None, "no_llm_needed", "training_attendance_audit", None, "Deterministic engagement rollup."),

    # Card 200: Ethics and AI-governance analyst (Government & Social)
    (200, 1, "Validate structured AI model-inventory records for required NIST AI RMF metadata fields (model ID, version, license, owner) -> completeness JSON.", True, "Verify exact validity flag and missing/invalid field codes.", "NIST AI RMF 1.0", "published_standard", None, "no_llm_needed", "tabular_schema_validate", "json-schema-validate-report", "Deterministic model-inventory schema check."),
    (200, 2, "Conduct socio-technical ethical and societal-harm risk assessments of novel AI deployments.", False, None, None, None, "judgment_or_relationship", "not_checkable", None, None, "Ethical risk assessment involves normative human judgment."),
    (200, 3, "Track structured AI governance control-review deadlines against current date -> overdue/due_soon/ok control IDs JSON.", True, "Verify exact deadline buckets.", "NIST AI RMF 1.0", "published_standard", None, "no_llm_needed", "deadline_obligation_tracker", None, "Deterministic control-review schedule tracking."),
]
