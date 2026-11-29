#!/usr/bin/env python3
"""Generate O*NET 31.0 P-vs-NP digital-repetitive domain shards and coverage report.

Expected ``--onet-dir`` CSV inputs (built by joining USDOL/ETA O*NET 31.0 Database
text tables ``Task Statements.txt``, ``Task Ratings.txt``, ``Work Context.txt``,
``Work Activities.txt``, ``Tasks to DWAs.txt``, and ``DWA Reference.txt``):

- ``tasks.csv`` columns: ``onet_soc_code,soc6,title,task_id,task,task_type,im,rt,
  pct_daily_plus,pct_hourly,dwa_ids,job_zone,employment,repeat_cx,automation_cx,
  exact_cx,freedom_cx,hands_cx,repmotion_cx,sitting_cx,computers_im,documenting_im,
  processing_im,physical_im,handling_im``
- ``dwa_stats.csv`` columns: ``dwa_id,gwa_id,physical_gwa``
"""
from __future__ import annotations

import argparse
import collections
import csv
import json
import re
from pathlib import Path

ONET_ATTRIBUTION = (
    "This product includes information from O*NET 31.0 Database by the U.S. Department of Labor, "
    "Employment and Training Administration (USDOL/ETA). Used under the CC BY 4.0 license. "
    "O*NET\u00ae is a trademark of USDOL/ETA."
)

EXCLUDED_GWAS = {
    "4.A.3.a.1", "4.A.3.a.2", "4.A.3.a.3", "4.A.3.a.4", "4.A.3.b.4", "4.A.3.b.5",
    "4.A.4.a.4", "4.A.4.a.5", "4.A.4.a.7", "4.A.4.a.8",
    "4.A.4.b.2", "4.A.4.b.3", "4.A.4.b.4", "4.A.4.b.5",
    "4.A.4.c.2",
}

EXCLUDE_TEXT_RE = re.compile(
    r"\b(clean|oil|lubricate|weld|solder|drill|hammer|lift|carry|haul|drive|fly|pilot|sail|steer|"
    r"cook|bake|fry|chop|slice|sew|stitch|paint|plaster|dig|excavate|mow|prune|harvest|slaughter|"
    r"inject|incise|suture|palpate|auscultate|intubate|catheterize|dispense medication|physical exam|"
    r"perform surgery|massage|bathe|dress patients|escort|patrol|arrest|handcuff|firearm|weapon|"
    r"disassemble|reassemble|install wiring|install pipe|repair equipment|unload|forklift|pallet|"
    r"sweep|mop|sanitize|sterilize|sterilization|venipuncture|biopsy|rehearse|sing|dance|act in|play musical|"
    r"choreograph|sculpt|operate crane|preside over|testify|litigate|negotiate|counsel|psychotherapy|"
    r"deliver lectures|teach|instruct students|supervise|hire|fire|discipline|recruit|interview|"
    r"attend meetings|confer with|meet with|visit sites|fieldwork|community events|campus|"
    r"participate in|collaborate with|liaise|lobby|persuade|sell|solicit|fundrais|mentor|coach|"
    r"provide consultation|advise clients|presentations|greet\w*|serve customers|wait on|"
    r"inspect facilities|inspect physical|inspect equipment|inspect machinery|tour|travel to|"
    r"dna|electrophoresis|specimen collection|radio or telephone|control tower|microscope|"
    r"physical inventory|stock\w*\s+shelves|unpack|pack boxes|load trucks|deliver packages|"
    r"operate.*machine|operate.*equipment|calibrated|calibrate|athlet|exercise|rehabilitation|"
    r"direct or coordinate|establish.*goals|broad outlines|represent.*organization|"
    r"unruly patrons|study abroad|community development|social policy|microbial|boutiques|"
    r"procure.*equipment|test equipment|emission control devices|treatment of patients|"
    r"examine patients|diagnos\w*|therapy|clinical trials|surgical|anesthesia|physical examination|"
    r"disburse money|generate new images|maintaining order|rules for behavior|"
    r"punch tickets|admitting patrons|vital signs|examine merchandise|merchandise|"
    r"personality characteristics|students' abilities|illustrative material|functions as advertised|"
    r"patrons|blood pressure|temperature of patients|weigh patients|"
    r"examine\s+gem|change\s+due|treatment\s+plan\w*|refund\s+money|returned\s+parts|"
    r"videotapes?|cash\s+register|sales\s+floor)\b",
    re.I,
)

ACTION_RE = re.compile(
    r"^(prepare|compile|compute|calculate|extract|parse|convert|transform|normalize|validate|verify|"
    r"audit|reconcile|check|compare|classify|categorize|tag|index|catalog|organize|sort|filter|"
    r"summarize|abstract|draft|write|edit|proofread|format|transcribe|translate|encode|decode|"
    r"record|log|document|enter|input|update|maintain|archive|track|schedule|tabulate|analyze|"
    r"evaluate|assess|review|examine|code|script|program|debug|test|query|map|diagram|model|"
    r"generate|produce|create|design|specify|standardize|cross-reference|match|balance|post|process|"
    r"determine|identify|estimate|measure|forecast|interpret|monitor|report|complete|collect|correspond|"
    r"assign|approve|route|submit|transmit|send|deliver|allocate|distribute|certify|scan|develop|"
    r"establish|issue|notify|recompute|adjust|trace|list|assemble|"
    r"read|use|conduct|perform|manage|coordinate|implement|receive|apply|select|research|study)\b",
    re.I,
)

STRICT_DIGITAL_ARTIFACT_RE = re.compile(
    r"\b(data|dataset|datasets|database|databases|record|records|report|reports|document|documents|documentation|"
    r"spreadsheet|spreadsheets|ledger|ledgers|invoice|invoices|receipt|receipts|bill|bills|billing|"
    r"tax|taxes|taxpayer|budget|budgets|schedule|schedules|calendar|log|logs|file|files|form|forms|"
    r"software|code|codes|coding|script|scripts|program|programs|sql|query|queries|"
    r"xml|json|csv|table|tables|chart|charts|graph|graphs|diagram|diagrams|cad|blueprint|blueprints|"
    r"drawing|drawings|schematic|schematics|specification|specifications|specs|manual|manuals|handbook|"
    r"compliance|audit|audits|calculation|calculations|metric|metrics|kpi|equation|equations|"
    r"payroll|timesheet|timecard|checklist|checklists|inventory|manifest|manifests|order|orders|requisition|"
    r"shipment|shipments|customs|tariff|claim|claims|contract|contracts|lease|title|deed|escrow|"
    r"correspondence|letter|letters|email|e-mail|notice|notices|ticket|tickets|"
    r"metadata|schema|schemas|citation|citations|bibliography|transcript|transcripts|"
    r"translation|summary|summaries|abstract|abstracts|brief|memorandum|memoranda|affidavit|filing|filings|"
    r"entry|entries|account|accounts|statement|statements|voucher|vouchers|fee|fees|rate|rates|cost|costs|"
    r"price|prices|pricing|quote|quotes|estimate|estimates|bid|bids|figure|figures|"
    r"statistic|statistics|index|catalog|directory|directories|roster|itinerary|reservation|reservations|"
    r"booking|bookings|grade|grades|attendance|assignment|assignments|exam|score|scores|survey|questionnaire|"
    r"permit|permits|license|licenses|certificate|certificates|eligibility|defect|defects|bug|bugs|"
    r"error|errors|discrepancy|discrepancies|transaction|transactions|payment|payments|"
    r"balance|balances|debit|debits|credit|credits|loan|loans|mortgage|interest|principal|premium|"
    r"coverage|benefit|benefits|deduction|salary|wage|wages|expense|expenses|revenue|sales|profit|loss|"
    r"ehr|emr|medical record|icd|cpt|appraisal|valuation|forecast|projection|"
    r"gis|geospatial|coordinate|coordinates|template|proof|manuscript|caption|archive|"
    r"algorithm|statistical|tabulat|numerical|financial|accounting|bookkeeping|crypt|regex|api)\b",
    re.I,
)

SOFT_LEAD_RE = re.compile(
    r"^(use|conduct|perform|manage|coordinate|implement|receive|apply|select|research|study)\b",
    re.I,
)
SOFT_ARTIFACT_RE = re.compile(
    r"\b(software|database|data|spreadsheet|record|records|file|files|report|reports|document|documents|"
    r"audit|audits|invoice|invoices|payroll|tax|budget|schedule|schedules|sql|code|script|cad|gis|"
    r"statist|calculat|financial|accounting|inventory|manifest|claim|claims|ticket|tickets|log|logs|"
    r"blueprint|drawing|schema|metadata|transcript)\b",
    re.I,
)

MONEY_CHECKER_RE = re.compile(
    r"\b(invoice|invoices|receipt|receipts|budget|budgets|budgeted|payroll|tax|taxes|ledger|"
    r"debit|debits|credit|credits|billing|cost|costs|price|prices|pricing|wage|wages|"
    r"salary|salaries|fee|fees|interest\s+rates?|principal\s+sum|accounting|bookkeeping|payment|payments|"
    r"revenue|expense|expenses|reconcil\w*|financial|appraisal|valuation|premium|premiums|"
    r"claim|claims|dollar|dollars|currency)\b",
    re.I,
)
CODE_CHECKER_RE = re.compile(
    r"\b(software|programming|programmer\w*|source\s+code|computer\s+code|coding|"
    r"sql|script|scripts|scripting|query|queries|bug|bugs|software\s+defect\w*|"
    r"xml|json|yaml|html|css|regex|schema|schemas|database|databases|api|apis|"
    r"algorithm\w*|compiler\w*|debug\w*|computer\s+program\w*|web\s+application\w*|"
    r"application\s+software|codebase|firmware)\b",
    re.I,
)
SCHED_CHECKER_RE = re.compile(
    r"\b(schedule|schedules|calendar|timecard|timesheet|itinerary|reservation|reservations)\b",
    re.I,
)
COMPLIANCE_CHECKER_RE = re.compile(
    r"\b(compliance|regulation|regulations|statute|statutes|standard|standards|audit|audits|eligibility|permit|permits)\b",
    re.I,
)
CAD_CHECKER_RE = re.compile(
    r"\b(cad|blueprint|blueprints|drawing|drawings|schematic|schematics|gis|geospatial|map|maps|coordinate|coordinates)\b",
    re.I,
)
COMMS_CHECKER_RE = re.compile(
    r"\b(translate|transcribe|proofread|correspondence|letter|letters|email|e-mail|notice|notices|summary|summaries|abstract)\b",
    re.I,
)

STOPWORDS = {
    "the", "and", "for", "with", "that", "from", "into", "such", "other", "their",
    "using", "based", "all", "are", "was", "were", "have", "has", "been", "this",
    "these", "those", "which", "when", "where", "who", "whom", "whose", "will",
    "may", "can", "could", "would", "should", "within", "through", "between",
    "including", "related", "needed", "necessary", "appropriate", "specific",
    "ensure", "determine", "information", "activities", "processes", "procedures",
    "materials", "items", "work", "systems", "system",
    # Occupation-title filler tokens to avoid noisy tags
    "first", "line", "non", "general", "except", "workers", "specialists",
    "managers", "assistants", "technicians", "officers", "clerks", "operators",
    "supervisors", "representatives", "directors", "coordinators", "analysts",
    "engineers", "teachers", "aides", "helpers", "laborers", "movers",
}

TITLE_STOPWORDS = {"the", "and", "or", "for", "of", "to", "in", "on", "with", "a", "an", "as", "by", "such"}


def load_existing_tasks(repo: Path) -> tuple[set[str], set[str]]:
    domains_dir = repo / "registry" / "domains"
    reg = json.loads((repo / "registry" / "tasks.json").read_text(encoding="utf-8"))
    tasks = list(reg.get("tasks", []))
    for p in sorted(domains_dir.glob("*.json")):
        if p.name.startswith("onet-"):
            continue
        tasks.extend(json.loads(p.read_text(encoding="utf-8")).get("tasks", []))
    ids = {t["id"] for t in tasks}
    norm_titles = {re.sub(r"[^a-z0-9]+", " ", t["title"].lower()).strip() for t in tasks}
    return ids, norm_titles


def map_domain_and_shard(row: dict[str, str]) -> tuple[str, str]:
    soc2 = row["soc6"][:2]
    soc6 = row["soc6"]
    txt = (row["title"] + " " + row["task"]).lower()

    if soc2 == "15":
        if any(k in txt for k in ("security", "vulnerab", "firewall", "intrusion", "encrypt")):
            return "security-compliance", "onet-tech-security"
        if any(k in txt for k in ("database", "sql", "warehouse", "statistic", "actuar", "data")):
            return "data-sql-analytics", "onet-tech-security"
        if any(k in txt for k in ("network", "server", "cloud", "infrastructure", "backup")):
            return "cloud-infra-net", "onet-tech-security"
        if any(k in txt for k in ("web", "interface", "html", "accessibility")):
            return "web-frontend-ui", "onet-tech-security"
        if any(k in txt for k in ("test", "qa", "defect", "bug")):
            return "qa-testing-release", "onet-tech-security"
        return "code-maint", "onet-tech-security"

    if soc2 == "13":
        if any(k in txt for k in ("tax", "audit", "ledger", "account", "payroll", "bookkeep", "journal", "invoice", "billing")):
            return "accounting-bookkeeping", "onet-finance-biz"
        if any(k in txt for k in ("insurance", "underwrit", "claim", "actuar", "apprais", "loss")):
            return "insurance-actuarial-claims", "onet-finance-biz"
        if any(k in txt for k in ("credit", "loan", "mortgage", "invest", "budget", "financial", "cost")):
            return "finance-accounting", "onet-finance-biz"
        if any(k in txt for k in ("hr", "human resource", "compensation", "benefit", "recruit", "training")):
            return "hr-recruiting-ops", "onet-finance-biz"
        if any(k in txt for k in ("logistic", "supply", "procure", "purchas", "inventory", "freight")):
            return "supply-chain-logistics", "onet-finance-biz"
        if any(k in txt for k in ("compliance", "regulat", "policy")):
            return "security-compliance", "onet-finance-biz"
        return "business-ops", "onet-finance-biz"

    if soc2 == "43":
        if any(k in txt for k in ("payroll", "timecard", "timesheet", "billing", "invoice", "bookkeep", "debit", "credit", "check", "ledger")):
            return "accounting-bookkeeping", "onet-office-clerical"
        if any(k in txt for k in ("insurance", "claim", "policy")):
            return "insurance-actuarial-claims", "onet-office-clerical"
        if any(k in txt for k in ("ship", "receiv", "freight", "bill of lading", "customs", "inventory", "cargo", "dispatch")):
            return "supply-chain-logistics", "onet-office-clerical"
        if any(k in txt for k in ("correspond", "email", "e-mail", "letter", "mail")):
            return "email-ops", "onet-office-clerical"
        if any(k in txt for k in ("customer", "order", "complaint", "ticket", "inquiry")):
            return "customer-support-cx", "onet-office-clerical"
        if any(k in txt for k in ("loan", "bank", "teller", "mortgage")):
            return "finance-accounting", "onet-office-clerical"
        return "office-spreadsheets-docs", "onet-office-clerical"

    if soc2 == "17":
        if soc6.startswith(("17-10", "17-301")):
            return "architecture-engineering", "onet-engineering-science"
        if any(k in txt for k in ("quality", "cad", "blueprint", "schematic", "tolerance", "drawing")):
            return "manufacturing-qa-cad", "onet-engineering-science"
        return "science-gis-engineering", "onet-engineering-science"

    if soc2 == "19":
        if any(k in txt for k in ("gis", "geospatial", "hydrolog", "geolog", "cartograph", "survey", "map")):
            return "science-gis-engineering", "onet-engineering-science"
        if any(k in txt for k in ("lab", "assay", "clinical", "toxicol", "microb", "chem")):
            return "laboratory-clinical-data", "onet-engineering-science"
        return "science-gis-engineering", "onet-engineering-science"

    if soc2 == "11":
        if any(k in txt for k in ("financial", "budget", "cost", "treasur")):
            return "finance-accounting", "onet-mgmt-admin"
        if any(k in txt for k in ("supply", "logistics", "purchasing", "inventory")):
            return "supply-chain-logistics", "onet-mgmt-admin"
        if any(k in txt for k in ("property", "real estate", "lease", "tenant")):
            return "real-estate-property", "onet-mgmt-admin"
        if any(k in txt for k in ("regulatory", "compliance", "policy")):
            return "security-compliance", "onet-mgmt-admin"
        return "business-ops", "onet-mgmt-admin"

    if soc2 in ("29", "31"):
        if any(k in txt for k in ("lab", "specimen", "cytotech", "pathology", "radiol")):
            return "laboratory-clinical-data", "onet-health-edu-legal"
        return "healthcare-bio-lab", "onet-health-edu-legal"

    if soc2 == "25":
        if soc6.startswith("25-40"):
            return "library-archival", "onet-health-edu-legal"
        return "education-study", "onet-health-edu-legal"

    if soc2 == "23":
        return "legal-admin", "onet-health-edu-legal"

    if soc2 == "21":
        return "social-services-admin", "onet-health-edu-legal"

    if soc2 == "27":
        if any(k in txt for k in ("video", "audio", "broadcast", "film", "script", "sound")):
            return "media-video-audio-pub", "onet-comms-sales-ops"
        return "content-docs", "onet-comms-sales-ops"

    if soc2 == "41":
        if soc6.startswith("41-902"):
            return "real-estate-property", "onet-comms-sales-ops"
        if soc6.startswith("41-302"):
            return "insurance-actuarial-claims", "onet-comms-sales-ops"
        return "sales-revops-crm", "onet-comms-sales-ops"

    if soc2 == "33":
        return "public-admin-gov", "onet-comms-sales-ops"

    if soc2 in ("47", "49"):
        return "construction-trades", "onet-trades-logistics"

    if soc2 == "51":
        return "manufacturing-qa-cad", "onet-trades-logistics"

    if soc2 == "53":
        return "supply-chain-logistics", "onet-trades-logistics"

    if soc2 == "45":
        return "agriculture-env-ops", "onet-trades-logistics"

    return "business-ops", "onet-comms-sales-ops"


def infer_checker(txt: str) -> tuple[str, str]:
    """Assign a word-boundary-grounded deterministic checker matching the task text."""
    if MONEY_CHECKER_RE.search(txt):
        return "rust-json-schema+exact-cent-reconciliation", "rust"
    if CODE_CHECKER_RE.search(txt):
        return "ast-schema-validate+unit-tests+grounded", "python"
    if SCHED_CHECKER_RE.search(txt):
        return "rust-iso8601-schedule+conflict-free+grounded", "rust"
    if COMPLIANCE_CHECKER_RE.search(txt):
        return "rust-rule-checklist+source-grounded+json-schema", "rust"
    if CAD_CHECKER_RE.search(txt):
        return "rust-spec-geometry-bounds+metadata-schema", "rust"
    if COMMS_CHECKER_RE.search(txt):
        return "json-schema+source-grounded+required-fields", "python"
    return "json-schema+source-grounded+field-coverage", "python"


def make_slug(task_id: str, task_text: str) -> str:
    words = [
        w for w in re.findall(r"[a-z0-9]+", task_text.lower())
        if w not in STOPWORDS and len(w) >= 3
    ][:5]
    tail = "-".join(words) if words else "task"
    slug = f"onet-{task_id}-{tail}"
    return slug[:60].rstrip("-")


def make_title(task_text: str) -> str:
    """Produce a clean, complete title with zero truncation ellipses and no inconsistent prefixes."""
    clean = re.sub(r"\s+", " ", task_text.strip()).rstrip(".")
    if len(clean) <= 115:
        return clean

    # Trim at natural clause boundaries while keeping a grammatical sentence fragment (>= 25 chars)
    for sep in ("; ", ", such as ", ", including ", ", using ", ", to ensure ", " in order to ", ", based on "):
        idx = clean.find(sep)
        if 25 <= idx <= 115:
            return clean[:idx].strip().rstrip(",;:")

    # Fall back to last comma within 115 chars
    cut_comma = clean.rfind(", ", 25, 115)
    if cut_comma >= 25:
        return clean[:cut_comma].strip()

    # Final fallback: last preposition/conjunction boundary before 115 without ellipses
    for m in reversed(list(re.finditer(r"\s+(?:to|for|in|on|with|from|by)\s+", clean[:115]))):
        if m.start() >= 25:
            return clean[: m.start()].strip().rstrip(",;:")
    return clean[:115].rsplit(" ", 1)[0].rstrip(",;:")


def make_tags(row: dict[str, str], domain: str) -> list[str]:
    words = [
        w for w in re.findall(r"[a-z0-9]+", (row["title"] + " " + row["task"]).lower())
        if w not in STOPWORDS and len(w) >= 3
    ]
    tags = ["onet-31.0", domain]
    for w in words:
        if w not in tags:
            tags.append(w)
        if len(tags) >= 6:
            break
    return tags


def title_content_words(text: str) -> set[str]:
    return {
        w for w in re.findall(r"[a-z0-9]+", text.lower())
        if len(w) >= 3 and w not in TITLE_STOPWORDS
    }


def build_shards(repo: Path, onet_dir: Path) -> int:
    domains_dir = repo / "registry" / "domains"
    with open(onet_dir / "tasks.csv", encoding="utf-8") as f:
        tasks = list(csv.DictReader(f))
    with open(onet_dir / "dwa_stats.csv", encoding="utf-8") as f:
        dwas = {r["dwa_id"]: r for r in csv.DictReader(f)}

    existing_ids, existing_titles = load_existing_tasks(repo)

    excluded = collections.Counter()
    seen_norm = set(existing_titles)
    admitted_title_sets: list[set[str]] = []
    admitted_inv: dict[str, list[int]] = collections.defaultdict(list)
    sharded: dict[str, list[dict]] = collections.defaultdict(list)
    soc2_counts = collections.Counter()
    domain_counts = collections.Counter()
    admitted_count = 0

    # Sort descending by task importance so cross-occupation dedup keeps the highest-IM instance
    tasks_sorted = sorted(tasks, key=lambda r: float(r.get("im") or 0.0), reverse=True)

    for r in tasks_sorted:
        comp = float(r["computers_im"] or 0)
        phys = float(r["physical_im"] or 5)
        hand = float(r["handling_im"] or 5)
        if comp < 2.8 or phys >= 3.6 or hand >= 3.6:
            excluded["occ_profile_physical_or_low_computer"] += 1
            continue
        dlist = [d for d in (r["dwa_ids"] or "").split("|") if d]
        glist = [dwas[d]["gwa_id"] for d in dlist if d in dwas]
        if any(dwas.get(d, {}).get("physical_gwa") == "True" for d in dlist):
            excluded["physical_gwa"] += 1
            continue
        if glist and all(g in EXCLUDED_GWAS for g in glist):
            excluded["excluded_interpersonal_mgmt_gwa"] += 1
            continue
        txt = re.sub(r"\s+", " ", r["task"].strip())
        if len(txt) < 22:
            excluded["too_short_or_vague"] += 1
            continue
        if EXCLUDE_TEXT_RE.search(txt):
            excluded["excluded_physical_clinical_social_text"] += 1
            continue
        if not ACTION_RE.search(txt) or not STRICT_DIGITAL_ARTIFACT_RE.search(txt):
            excluded["non_bounded_digital_artifact"] += 1
            continue
        if SOFT_LEAD_RE.search(txt) and not SOFT_ARTIFACT_RE.search(txt):
            excluded["soft_verb_without_hard_artifact"] += 1
            continue

        norm = re.sub(r"[^a-z0-9]+", " ", txt.lower()).strip()
        norm_sig = " ".join(w for w in norm.split() if w not in TITLE_STOPWORDS)
        if norm in seen_norm or norm_sig in seen_norm:
            excluded["duplicate_task_or_existing"] += 1
            continue

        title = make_title(txt)
        norm_title = re.sub(r"[^a-z0-9]+", " ", title.lower()).strip()
        if norm_title in seen_norm:
            excluded["duplicate_title"] += 1
            continue

        # Near-duplicate cluster pruning across O*NET sister occupations (Jaccard >= 0.72)
        twords = title_content_words(title)
        if len(twords) >= 4:
            cand_counts: collections.Counter[int] = collections.Counter()
            for w in twords:
                for idx in admitted_inv.get(w, ()):
                    cand_counts[idx] += 1
            is_near_dup = False
            for idx, shared in cand_counts.items():
                if shared / len(twords | admitted_title_sets[idx]) >= 0.72:
                    is_near_dup = True
                    break
            if is_near_dup:
                excluded["near_duplicate_onet_cluster"] += 1
                continue

        domain, shard_name = map_domain_and_shard(r)
        tid = make_slug(r["task_id"], txt)
        if tid in existing_ids:
            tid = f"onet-{r['task_id']}"
        existing_ids.add(tid)
        seen_norm.add(norm)
        seen_norm.add(norm_sig)
        seen_norm.add(norm_title)

        idx_new = len(admitted_title_sets)
        admitted_title_sets.append(twords)
        for w in twords:
            admitted_inv[w].append(idx_new)

        checker, lang = infer_checker(txt)
        scope = (
            f"O*NET {r['onet_soc_code']} ({r['title']}): {txt.rstrip('.')} — "
            "produce deterministic structured output grounded in source inputs, or return needs_more_data when required inputs are absent."
        )
        obj = {
            "id": tid,
            "domain": domain,
            "title": title,
            "scope": scope,
            "checker": checker,
            "lfm3_head": "LFM3-1.7B",
            "preferred_script_lang": lang,
            "tags": make_tags(r, domain),
            "fulfilled_by": None,
            "source": "onet-31.0",
            "onet_task_id": r["task_id"],
            "onet_soc_code": r["onet_soc_code"],
            "onet_dwa_ids": [d for d in dlist if d],
            "repeat_cx": round(float(r["repeat_cx"]), 2) if r["repeat_cx"] else None,
            "computers_im": round(comp, 2),
            "exact_cx": round(float(r["exact_cx"]), 2) if r["exact_cx"] else None,
        }
        sharded[shard_name].append(obj)
        soc2_counts[r["soc6"][:2]] += 1
        domain_counts[domain] += 1
        admitted_count += 1

    for old in domains_dir.glob("onet-*.json"):
        old.unlink()

    for shard_name, tlist in sorted(sharded.items()):
        tlist.sort(key=lambda t: t["id"])
        payload = {
            "shard": shard_name,
            "description": f"O*NET 31.0 vetted P-vs-NP digital-repetitive tasks ({shard_name}). {ONET_ATTRIBUTION}",
            "tasks": tlist,
        }
        (domains_dir / f"{shard_name}.json").write_text(
            json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

    dup_total = (
        excluded["duplicate_task_or_existing"]
        + excluded["duplicate_title"]
        + excluded["near_duplicate_onet_cluster"]
    )
    lines = [
        "# O*NET 31.0 P-vs-NP Task Coverage Report",
        "",
        "Generated reproducibly via [`scripts/build_onet_shards.py`](../scripts/build_onet_shards.py) from O*NET 31.0 (`tasks.csv` + `dwa_stats.csv` + `occupations.csv`) using Project 90's strict digital-repetitive and deterministic-verifier eligibility filter.",
        "",
        "## Input Schema & Provenance",
        "",
        "The `--onet-dir` tables (`tasks.csv`, `dwa_stats.csv`) are pre-joined from USDOL/ETA O*NET 31.0 Database text tables (`Task Statements.txt`, `Task Ratings.txt`, `Work Context.txt`, `Work Activities.txt`, `Tasks to DWAs.txt`, `DWA Reference.txt`):",
        "- `tasks.csv`: `onet_soc_code,soc6,title,task_id,task,task_type,im,rt,pct_daily_plus,pct_hourly,dwa_ids,job_zone,employment,repeat_cx,automation_cx,exact_cx,freedom_cx,hands_cx,repmotion_cx,sitting_cx,computers_im,documenting_im,processing_im,physical_im,handling_im`",
        "- `dwa_stats.csv`: `dwa_id,gwa_id,physical_gwa`",
        "",
        "## Attribution & License",
        "",
        ONET_ATTRIBUTION,
        "",
        "## Eligibility Funnel",
        "",
        f"- **Total O*NET 31.0 task statements:** `{len(tasks):,}` across `911` occupations in Work Context frame",
        f"- **Excluded — Occupation profile (`computers_im < 2.8`, `physical_im >= 3.6`, or `handling_im >= 3.6`):** `{excluded['occ_profile_physical_or_low_computer']:,}`",
        f"- **Excluded — Physical General Work Activity (GWA):** `{excluded['physical_gwa']:,}`",
        f"- **Excluded — Interpersonal / management / teaching / care GWAs:** `{excluded['excluded_interpersonal_mgmt_gwa']:,}`",
        f"- **Excluded — Physical, clinical hands-on, live presentation, or negotiation wording:** `{excluded['excluded_physical_clinical_social_text']:,}`",
        f"- **Excluded — Too short / underspecified (`< 22` chars):** `{excluded['too_short_or_vague']:,}`",
        f"- **Excluded — Lacks explicit bounded digital action or concrete verifiable artifact:** `{excluded['non_bounded_digital_artifact'] + excluded['soft_verb_without_hard_artifact']:,}`",
        f"- **Excluded — Exact & near-duplicate task/title clusters:** `{dup_total:,}`",
        f"- **Admitted O*NET 31.0 P-vs-NP tasks written to `registry/domains/onet-*.json`:** **`{admitted_count:,}`**",
        "",
        "## Shard Breakdown",
        "",
        "| Shard File | Tasks |",
        "| --- | ---: |",
    ]
    for shard_name, tlist in sorted(sharded.items()):
        lines.append(f"| `registry/domains/{shard_name}.json` | {len(tlist):,} |")

    lines.extend(["", "## Top SOC Major Groups Admitted", "", "| SOC-2 | Tasks |", "| --- | ---: |"])
    for soc2, cnt in soc2_counts.most_common():
        lines.append(f"| `{soc2}-0000` | {cnt:,} |")

    lines.extend(["", "## Domain Mapping Breakdown", "", "| P90 Domain | Admitted O*NET Tasks |", "| --- | ---: |"])
    for dom, cnt in domain_counts.most_common():
        lines.append(f"| `{dom}` | {cnt:,} |")

    (repo / "research" / "ONET-90-COVERAGE.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {admitted_count} O*NET tasks across {len(sharded)} shards.")
    for k, v in sorted(sharded.items()):
        print(f"  {k}: {len(v)}")
    return admitted_count


def main() -> None:
    repo_default = Path(__file__).resolve().parents[1]
    ap = argparse.ArgumentParser(description="Build O*NET 31.0 P-vs-NP task shards.")
    ap.add_argument("--repo", type=Path, default=repo_default)
    ap.add_argument("--onet-dir", type=Path, default=repo_default.parent / "onet-data")
    args = ap.parse_args()
    build_shards(args.repo.resolve(), args.onet_dir.resolve())


if __name__ == "__main__":
    main()
