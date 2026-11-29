"""Global quality, attribution, and anti-slop checks for the 10,000+ Project 90 task registry."""
from __future__ import annotations

import collections
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from p90.catalog import load_all_registry_tasks  # noqa: E402

ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{2,64}$")
BAD_CHECKER_RE = re.compile(r"(?:llm[-_ ]?judge|subjective|human[-_ ]?only|vibe[-_ ]?check)", re.I)
CENT_RECON_CHECKER_RE = re.compile(r"(?:exact-cent|cent-reconcil|cent-sum|cent-math|cent-tieout|\bcent\b|\bcents\b)", re.I)
AST_CHECKER_RE = re.compile(r"ast-schema-validate", re.I)
ONET_PREFIX_RE = re.compile(r"^O\*NET\s+[0-9.-]+\s+\([^)]+\):\s*")

MONEY_CONTEXT_RE = re.compile(
    r"\b(?:invoice\w*|receipt\w*|budget\w*|payroll|tax\w*|ledger\w*|debit\w*|credit\w*|"
    r"billing|bill|bills|superbill\w*|charge\w*|cost\w*|price\w*|pricing|wage\w*|salar\w*|fee|fees|"
    r"accounting|bookkeep\w*|payment\w*|revenue\w*|expens\w*|reconcil\w*|"
    r"financial\w*|apprais\w*|valuat\w*|premium\w*|claim\w*|dollar\w*|cent\w*|usd|eur|gbp|"
    r"currency|currencies|escrow|amortiz\w*|apr|roi|irr|npv|ebitda|cash|"
    r"fund\w*|loan\w*|mortgage\w*|bond\w*|equit\w*|dividend\w*|royalt\w*|commission\w*|"
    r"refund\w*|rebate\w*|discount\w*|margin\w*|markup\w*|tariff\w*|freight|"
    r"quote\w*|bid\w*|stipend\w*|pension\w*|401k|hsa|fsa|garnish\w*|deduct\w*|withhold\w*|"
    r"overtime|gross|subtotal\w*|payout\w*|settlement\w*|income|fmv|w-2|irs|gaap|fasb|"
    r"reimburs\w*|allowance\w*|grant\w*|tuition|rent|hoa|subrogat\w*|"
    r"coinsurance|acv|rcv|copay|eob|era|remit\w*|money|monetary|bank\w*|spend\w*|"
    r"tie-out|tieout|chargeback\w*|penalty|penalties|finan\w*|stripe|quota\w*|"
    r"arr|mrr|tcv|ssp|accrual\w*|payable\w*|receivable\w*|paycheck\w*|paystub\w*|per-diem|"
    r"forfeiture\w*|back-pay|in-kind|earning\w*|endowment\w*|voucher\w*|dockage|postage|"
    r"service-line\s+charges?|billing\s+charges?|service\s+charges?|auto-gratuity|"
    r"shipping\s+rate|carrier\s+rate|best\s+rate|fares?|swift\s+mt942|1099-b|p&l|gain/loss|"
    r"meal\s+pay|half-shift\s+pay|flsa|daily\s+ot|weekly\s+ot|paid\s+at|"
    r"dollar\s+value|appraised\s+value|trunk\s+value|fair\s+market\s+value|"
    r"interest\s+rate\w*|net\s+pay|net\s+income|net\s+worth|net\s+proceeds|tip\s+pool|split\s+bill|"
    r"gift\s+card|gift\s+tax|late\s+fee|parking\s+fine|library\s+fine|principal\s+sum|"
    r"customs\s+dut(?:y|ies)|import\s+dut(?:y|ies)|cam\s+reconcil\w*|common\s+area\s+maintenance|"
    r"balance\s+sheet|trial\s+balance|account\s+balance|ledger\s+balance|credit\s+balance|"
    r"profit\s+and\s+loss|loss\s+run|loss\s+ratio|loss\s+reserve\w*|cash\s+reserve\w*|budget\s+variance)\b|\$|\bpaid\s+<",
    re.I,
)

CODE_CONTEXT_RE = re.compile(
    r"\b(?:software|programming|programmer\w*|source\s+code|computer\s+code|coding|"
    r"sql|script|scripts|scripting|query|queries|bug|bugs|software\s+defect\w*|"
    r"xml|json|yaml|toml|html|css|regex|schema|schemas|database|databases|api|apis|"
    r"algorithm\w*|compiler\w*|debug\w*|computer\s+program\w*|web\s+application\w*|"
    r"application\s+software|codebase|firmware|ast|lint\w*|refactor\w*|dockerfile|terraform|"
    r"python|rust|typescript|javascript|java|golang|bash|shell)\b",
    re.I,
)


def task_haystack(task: dict) -> str:
    """Return title + scope with any leading O*NET occupation prefix stripped."""
    title = str(task.get("title", "")).strip()
    scope = ONET_PREFIX_RE.sub("", str(task.get("scope", "")).strip())
    return f"{title} {scope}".strip()


def has_money_context(task: dict) -> bool:
    """Return True iff the task text carries explicit financial/money context."""
    return MONEY_CONTEXT_RE.search(task_haystack(task)) is not None


def has_code_context(task: dict) -> bool:
    """Return True iff the task text carries explicit software/computing context."""
    return CODE_CONTEXT_RE.search(task_haystack(task)) is not None

PR3_CANONICAL_IDS = {
    "bcp47-tag-canonicalize",
    "bibtex-from-crossref",
    "branch-name-gen",
    "budget-variance",
    "cidr-subnet-calc",
    "config-migrate",
    "country-code-normalize",
    "cron-posix-schedule",
    "css-color-convert",
    "csv-rfc4180-serialize",
    "currency-minor-units",
    "e164-phone-normalize",
    "email-addr-extract",
    "fhir-r4-patient-observation",
    "gtin-check-digit",
    "hazmat-hmt-lookup",
    "hts-code-format-lookup",
    "http-date-imf-fixdate",
    "iban-normalize-validate",
    "icao9303-mrz-check",
    "icd10cm-code-validate",
    "ics-rrule-expand",
    "idna-to-ascii",
    "incoterms-code-extract",
    "ipv6-canonical-text",
    "isbn-10-13-convert",
    "isin-check-digit",
    "iso-week-date",
    "iso6709-coord-convert",
    "iso8601-date-normalize",
    "iso8601-duration",
    "issn-check-digit",
    "json-merge-patch",
    "json-patch-diff",
    "json-schema-validate-report",
    "jwt-decode-claims",
    "lei-validate-extract",
    "mac-eui48-normalize",
    "marc21-bib-record",
    "markdown-toc-gen",
    "ndc-10-to-11",
    "npi-check-digit",
    "nutrition-label-rounding",
    "openapi-path-item",
    "pan-luhn-validate-mask",
    "payment-posting-remittance",
    "rfc3339-validate-repair",
    "semver-precedence-sort",
    "spdx-expression-normalize",
    "split-bill-calc",
    "tz-to-rfc3339-utc",
    "url-normalize",
    "url-reference-resolve",
    "uuid-inspect",
    "vin-check-digit",
}


class TestRegistryQuality(unittest.TestCase):
    def test_global_registry_exceeds_10k_with_strict_p_vs_np_quality(self) -> None:
        _reg, tasks = load_all_registry_tasks(ROOT)
        self.assertGreaterEqual(len(tasks), 10000, f"Expected >= 10,000 tasks, got {len(tasks)}")

        ids = [t["id"] for t in tasks]
        dup_ids = [k for k, v in collections.Counter(ids).items() if v > 1]
        self.assertEqual(dup_ids, [], f"Duplicate task IDs found: {dup_ids[:10]}")

        norm_titles = [re.sub(r"[^a-z0-9]+", " ", str(t.get("title", "")).lower()).strip() for t in tasks]
        dup_titles = [k for k, v in collections.Counter(norm_titles).items() if v > 1]
        self.assertEqual(dup_titles, [], f"Duplicate normalized titles found: {dup_titles[:10]}")

        id_set = set(ids)
        missing_pr3 = sorted(PR3_CANONICAL_IDS - id_set)
        self.assertEqual(missing_pr3, [], f"Missing canonical PR #3 family IDs: {missing_pr3}")

        for t in tasks:
            tid = t["id"]
            self.assertRegex(tid, ID_RE, f"Invalid kebab-case ID: {tid!r}")
            domain = str(t.get("domain", "")).strip()
            self.assertTrue(domain, f"{tid}: empty domain")
            title = str(t.get("title", "")).strip()
            self.assertGreaterEqual(len(title), 15, f"{tid}: title too short: {title!r}")
            self.assertLessEqual(len(title), 140, f"{tid}: title too long: {title!r}")
            self.assertFalse(
                title.endswith("...") or title.endswith("\u2026"),
                f"{tid}: truncated title is forbidden: {title!r}",
            )
            scope = str(t.get("scope", "")).strip()
            self.assertGreaterEqual(len(scope), 30, f"{tid}: scope too short: {scope!r}")
            checker = str(t.get("checker", "")).strip()
            self.assertTrue(checker, f"{tid}: missing deterministic checker")
            self.assertIsNone(
                BAD_CHECKER_RE.search(checker),
                f"{tid}: non-deterministic checker {checker!r} is forbidden",
            )
            if CENT_RECON_CHECKER_RE.search(checker):
                self.assertTrue(
                    has_money_context(t),
                    f"{tid}: checker {checker!r} claims cent/reconciliation without financial context in {task_haystack(t)!r}",
                )
            if AST_CHECKER_RE.search(checker):
                self.assertTrue(
                    has_code_context(t),
                    f"{tid}: checker {checker!r} claims ast-schema-validate without software context in {task_haystack(t)!r}",
                )
            tags = t.get("tags")
            self.assertIsInstance(tags, list, f"{tid}: tags must be a list")
            self.assertGreaterEqual(len(tags), 2, f"{tid}: expected >= 2 tags, got {tags!r}")

    def test_checker_context_guards_reject_mismatched_tasks(self) -> None:
        # Negative money cases (including O*NET prefix that previously matched \bnet\b)
        self.assertFalse(
            has_money_context(
                {
                    "title": "Maintain accurate and complete student records",
                    "scope": (
                        "O*NET 25-2031.00 (Secondary School Teachers): "
                        "Maintain accurate and complete student records — produce deterministic structured output."
                    ),
                }
            )
        )
        self.assertFalse(
            has_money_context(
                {
                    "title": "Compile bibliographies on subjects of interest",
                    "scope": "O*NET 25-4022.00 (Librarians): Compile bibliographies on subjects of interest to particular groups.",
                }
            )
        )
        self.assertFalse(
            has_money_context(
                {
                    "title": "Summarize total rate of nuclear events",
                    "scope": "O*NET 19-4051.00 (Nuclear Technicians): Summarize total rate of nuclear events.",
                }
            )
        )
        # Positive money cases
        self.assertTrue(
            has_money_context(
                {
                    "title": "Reconcile monthly bank statements and ledger balances",
                    "scope": "O*NET 43-3031.00 (Bookkeeping Clerks): Reconcile monthly bank statements and ledger balance.",
                }
            )
        )
        self.assertTrue(
            has_money_context(
                {
                    "title": "Clinic superbill charges to exact-cent reconciliation",
                    "scope": "Validate CPT line-item charges and sum USD cents to total.",
                }
            )
        )

        # Negative software/AST cases
        self.assertFalse(
            has_code_context(
                {
                    "title": "Develop and coordinate educational programs for residents",
                    "scope": "O*NET 21-1093.00 (Social Assistants): Develop and coordinate educational programs for residents.",
                }
            )
        )
        self.assertFalse(
            has_code_context(
                {
                    "title": "Research health and safety code requirements to inform design",
                    "scope": "O*NET 17-1011.00 (Architects): Research health and safety code requirements to inform design.",
                }
            )
        )
        self.assertFalse(
            has_code_context(
                {
                    "title": "Examine returned parts for defects",
                    "scope": "O*NET 43-4051.00 (Customer Service): Examine returned parts for defects.",
                }
            )
        )
        # Positive software/AST cases
        self.assertTrue(
            has_code_context(
                {
                    "title": "Debug SQL query scripts and validate JSON database schema",
                    "scope": "O*NET 15-1252.00 (Software Developers): Debug SQL query scripts and validate JSON schema.",
                }
            )
        )

    def test_onet_cc_by_4_attribution_present_where_shared(self) -> None:
        onet_shards = sorted((ROOT / "registry" / "domains").glob("onet-*.json"))
        self.assertTrue(onet_shards, "Expected registry/domains/onet-*.json shards")
        for shard_path in onet_shards:
            desc = str(json.loads(shard_path.read_text(encoding="utf-8")).get("description", ""))
            self.assertIn("CC BY 4.0", desc, f"{shard_path.name} missing CC BY 4.0 attribution")
            self.assertIn("USDOL/ETA", desc, f"{shard_path.name} missing USDOL/ETA attribution")

        cov_text = (ROOT / "research" / "ONET-90-COVERAGE.md").read_text(encoding="utf-8")
        self.assertIn("CC BY 4.0", cov_text)
        self.assertIn("USDOL/ETA", cov_text)

        readme_text = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("CC BY 4.0", readme_text)
        self.assertIn("USDOL/ETA", readme_text)

    def test_pr3_standards_tasks_live_in_data_standards_or_tasks(self) -> None:
        ds_path = ROOT / "registry" / "domains" / "p90-10k-data-standards.json"
        self.assertTrue(ds_path.is_file(), "Missing p90-10k-data-standards.json")
        ds_ids = {t["id"] for t in json.loads(ds_path.read_text(encoding="utf-8")).get("tasks", [])}
        base_ids = {
            t["id"]
            for t in json.loads((ROOT / "registry" / "tasks.json").read_text(encoding="utf-8")).get("tasks", [])
        }
        missing = sorted(PR3_CANONICAL_IDS - (ds_ids | base_ids))
        self.assertEqual(missing, [], f"Missing standards IDs from tasks.json + p90-10k-data-standards.json: {missing}")


if __name__ == "__main__":
    unittest.main()
