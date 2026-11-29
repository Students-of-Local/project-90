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
MONEY_CONTEXT_RE = re.compile(
    r"\b(?:invoice\w*|receipt\w*|budget\w*|payroll|tax\w*|ledger\w*|debit\w*|credit\w*|"
    r"billing|bill|bills|cost\w*|price\w*|pricing|wage\w*|salar\w*|fee|fees|interest|"
    r"principal|accounting|bookkeep\w*|payment\w*|revenue\w*|expens\w*|reconcil\w*|"
    r"financial\w*|apprais\w*|valuat\w*|premium\w*|claim\w*|dollar\w*|cent\w*|usd|eur|gbp|"
    r"currency|currencies|escrow|amortiz\w*|apr|roi|irr|npv|ebitda|balance\w*|cash|"
    r"fund\w*|loan\w*|mortgage\w*|bond\w*|equit\w*|dividend\w*|royalt\w*|commission\w*|"
    r"refund\w*|rebate\w*|discount\w*|margin\w*|markup\w*|tariff\w*|dut(?:y|ies)|freight|"
    r"quote\w*|bid\w*|stipend\w*|pension\w*|401k|hsa|fsa|garnish\w*|deduct\w*|withhold\w*|"
    r"overtime|net|gross|total\w*|subtotal\w*|payout\w*|settlement\w*|split|tip\w*|"
    r"reimburs\w*|allowance\w*|grant\w*|tuition|rent|cam|hoa|loss\w*|reserv\w*|subrogat\w*|"
    r"coinsurance|acv|rcv|copay|eob|era|remit\w*|money|monetary|bank\w*|gl|ar|ap|spend\w*|"
    r"tie-out|tieout|variance|chargeback\w*|penalty|penalties|finan\w*|sum\w*|stripe|quota\w*|"
    r"arr|mrr|acv|tcv|ssp|accrual\w*|pay|ot|per-diem|forfeiture\w*|back-pay|gift\w*|rate\w*|"
    r"earning\w*|endowment\w*|voucher\w*|fine\w*|benefit\w*|dockage)\b|\$",
    re.I,
)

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
                hay = f"{title} {scope}"
                self.assertIsNotNone(
                    MONEY_CONTEXT_RE.search(hay),
                    f"{tid}: checker {checker!r} claims cent/reconciliation without financial context in {hay!r}",
                )
            tags = t.get("tags")
            self.assertIsInstance(tags, list, f"{tid}: tags must be a list")
            self.assertGreaterEqual(len(tags), 2, f"{tid}: expected >= 2 tags, got {tags!r}")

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


if __name__ == "__main__":
    unittest.main()
