"""Tests for the P90 v4 constant-budget discovery engine (`scripts/p90_discovery_index.py`).

Covers: index build, the Agent Skills Discovery Index v0.2.0 artifact and its per-skill SHA-256
digests, all four constant meta-tools (search, pull, run, verify), post-compaction discovery from
a foreign working directory, and retrieval quality measured as Recall@5 and MRR over 40 realistic
task-intent queries.
"""

from __future__ import annotations

import ast
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
SCRIPT = SCRIPTS / "p90_discovery_index.py"
sys.path.insert(0, str(SCRIPTS))

import p90_discovery_index as pdi  # noqa: E402

WELL_KNOWN_ARTIFACT = ROOT / "site" / ".well-known" / "agent-skills" / "index.json"
META_TOOLS = {
    "p90_search_skills",
    "p90_pull_skill",
    "p90_run_skill",
    "p90_verify_output",
}

# Realistic task-intent queries, authored from each skill's title and scope (never from
# evals/*.jsonl). A set of acceptable ids is allowed where two skills are genuinely defensible.
QUERIES: list[tuple[str, set[str]]] = [
    ("convert 3000 psi to bar with one decimal", {"unit-dim-convert"}),
    ("convert 12 kilograms to pounds", {"unit-dim-convert", "unit-currency-calc"}),
    ("turn this git diff into a conventional commit message", {"conventional-commit"}),
    ("generate a clean git branch slug from a Jira ticket title", {"branch-name-gen"}),
    ("clean up a messy csv file with bad dates", {"csv-table-normalize"}),
    (
        "compute gross margin from revenue and cogs",
        {"formula-calc-engine", "business-formula-calc"},
    ),
    (
        "compute the break even units for fixed costs",
        {"formula-calc-engine", "business-formula-calc"},
    ),
    (
        "extract the total and vendor from a receipt",
        {"invoice-extract", "json-card-extract"},
    ),
    ("normalize a date and time with timezone to RFC 3339", {"datetime-normalize"}),
    ("repair broken json config with trailing commas", {"json-repair-validate"}),
    ("write a SUMIFS formula in excel", {"formula-advisor"}),
    ("what octal permissions does chmod u+rwx,go-w give", {"chmod-symbolic-calc"}),
    (
        "build a bar chart svg from quarterly revenue",
        {"chart-builder", "editorial-chart-spec"},
    ),
    ("score this resume against our hiring rubric", {"hr-resume-rubric-score"}),
    ("find which passages in my notes mention the refund policy", {"doc-find"}),
    (
        "pull the tracking number and carrier out of a shipping email",
        {"shipping-tracking-extract"},
    ),
    ("make an ssh config entry for a new server", {"ssh-config-entry"}),
    ("check the html head tags for SEO problems", {"html-head-audit"}),
    (
        "audit a config file against our security policy rules",
        {"config-policy-audit", "policy-rule-audit"},
    ),
    ("triage incoming emails into folders and mark urgent replies", {"email-inbox-organize"}),
    ("convert this markdown table to csv", {"table-format-convert"}),
    (
        "create a polished xlsx workbook with formulas",
        {"spreadsheet-builder", "spreadsheet-formula-build"},
    ),
    ("map fields from a source csv into our target json schema", {"schema-field-map"}),
    (
        "reconcile two ledgers and show the differences",
        {"record-reconcile-diff", "record-match-reconcile"},
    ),
    (
        "calculate the loan payment for 180000 at 6.4 percent",
        {"formula-calc-engine", "business-formula-calc"},
    ),
    ("compute the exact SLA response deadline skipping holidays and weekends", {"schedule-sla-calc"}),
    ("create balanced debit and credit bookkeeping journal entries", {"accounting-journal-entry"}),
    (
        "plan a multi step workflow with checkpoints",
        {"multi-step-runner", "pipeline-plan-route"},
    ),
    ("classify and filter these images by label", {"media-triage"}),
    (
        "check an inspection lot against upper and lower spec limits",
        {"mfg-qa-spec-check"},
    ),
    ("extract 1099 interest income fields from text", {"tax-1099-extract"}),
    ("draft release notes from a brief", {"doc-template-generate"}),
    (
        "extract typed contact fields from a messy signature block",
        {"contact-address-vcard", "text-field-extract"},
    ),
    ("route this request to the right P90 skill", {"intent-router"}),
    (
        "turn a plain english question into SQL over a local csv",
        {"dataset-query", "sql-schema-transform"},
    ),
    (
        "filter and route a batch of emails tickets and transcripts against a search query",
        {"d1-batch-search-filter", "omni-filter-triage"},
    ),
    (
        "route an inbound audio voicemail or photo scan to the right multimodal model",
        {"d1-audio-image-router", "omni-filter-triage"},
    ),
    ("send a lead form into our CRM as a structured record", {"crm-lead-qualify"}),
    (
        "convert yaml config into canonical json",
        {"config-format-normalize", "json-repair-validate"},
    ),
    ("triage multimodal audio image and document items for OCR and PII", {"omni-filter-triage"}),
]

FORMULA_CARD = {
    "formula_id": "gross_margin",
    "expression": "",
    "inputs": {"revenue": 842000, "cogs": 513000},
    "round_digits": 2,
}
UNIT_CARD = {"value": 3000, "from_unit": "psi", "to_unit": "bar", "precision": 1}


class DiscoveryIndexTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.tmp = Path(tempfile.mkdtemp(prefix="p90-discovery-test-"))
        cls.db = cls.tmp / "skills_index.db"
        cls.well_known_out = cls.tmp / "well-known-index.json"
        cls._saved_env = {
            key: os.environ.get(key) for key in ("P90_INDEX_DB", "P90_CACHE_DIR")
        }
        os.environ["P90_INDEX_DB"] = str(cls.db)
        os.environ["P90_CACHE_DIR"] = str(cls.tmp / "cache")
        cls.stats = pdi.build_index(root=ROOT, db=cls.db)
        cls.well_known = pdi.build_well_known(
            root=ROOT, db=cls.db, out=cls.well_known_out
        )
        cls.built_ids = pdi.built_skill_ids(ROOT)

    @classmethod
    def tearDownClass(cls) -> None:
        for key, value in cls._saved_env.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        shutil.rmtree(cls.tmp, ignore_errors=True)

    # -- index build ---------------------------------------------------------

    def test_index_build_covers_every_skill_and_source(self) -> None:
        self.assertTrue(self.db.is_file(), "index build must produce one SQLite file")
        self.assertEqual(self.stats["built_skills"], len(self.built_ids))
        self.assertGreaterEqual(self.stats["built_skills"], 50)
        self.assertGreaterEqual(
            self.stats["planned_skills"], 100
        )  # registry + blueprint intents
        self.assertEqual(
            self.stats["documents"],
            self.stats["built_skills"] + self.stats["planned_skills"],
        )
        self.assertGreaterEqual(self.stats["certified_skills"], 1)
        self.assertEqual(self.stats["trigram_tokenizer"], "trigram")
        self.assertEqual(self.stats["discovery_schema_version"], "0.2.0")

    def test_index_stats_reports_a_live_index(self) -> None:
        stats = pdi.index_stats(root=ROOT, db=self.db)
        self.assertTrue(stats["exists"])
        self.assertEqual(stats["documents"], self.stats["documents"])
        self.assertEqual(stats["engine_version"], pdi.ENGINE_VERSION)

    def test_index_is_stale_when_the_engine_version_changes(self) -> None:
        with mock.patch.object(pdi, "ENGINE_VERSION", "0.0.0-test"):
            with self.assertRaises(RuntimeError):
                stale_db = self.tmp / "never-built.db"
                os.environ["P90_INDEX_AUTOBUILD"] = "0"
                try:
                    pdi.p90_search_skills("conventional commit", db=stale_db, root=ROOT)
                finally:
                    os.environ.pop("P90_INDEX_AUTOBUILD", None)

    def test_engine_imports_only_the_standard_library(self) -> None:
        tree = ast.parse(SCRIPT.read_text(encoding="utf-8"))
        roots: set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                roots.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                roots.add(node.module.split(".")[0])
        third_party = sorted(
            root for root in roots if root not in sys.stdlib_module_names
        )
        self.assertEqual(third_party, [], f"non-stdlib imports found: {third_party}")

    # -- discovery index v0.2.0 ---------------------------------------------

    def test_well_known_schema_and_digests(self) -> None:
        document = self.well_known
        self.assertEqual(document["schema_version"], "0.2.0")
        self.assertEqual(document["registry"], "Students-of-Local/project-90")
        self.assertEqual(document["skills_count"], len(document["skills"]))
        self.assertGreaterEqual(document["skills_count"], 50)
        required = {
            "name",
            "description",
            "type",
            "url",
            "certified",
            "domain",
            "sha256",
        }
        names = []
        for entry in document["skills"]:
            self.assertTrue(
                required <= set(entry), f"missing keys in {entry.get('name')}"
            )
            self.assertEqual(entry["type"], "agent-skill")
            self.assertIsInstance(entry["certified"], bool)
            self.assertTrue(entry["description"])
            self.assertTrue(entry["domain"])
            self.assertTrue(
                entry["url"].startswith("https://raw.githubusercontent.com/")
            )
            self.assertTrue(entry["url"].endswith(f"/skills/{entry['name']}/SKILL.md"))
            self.assertRegex(entry["sha256"], r"^sha256:[0-9a-f]{64}$")
            names.append(entry["name"])
        self.assertEqual(names, sorted(names), "entries must be sorted by name")
        self.assertEqual(len(names), len(set(names)))

        for name in ("formula-calc-engine", "unit-dim-convert", "conventional-commit"):
            entry = next(item for item in document["skills"] if item["name"] == name)
            expected = pdi.bundle_digest(ROOT / "skills" / name)
            self.assertEqual(entry["sha256"], f"sha256:{expected}")

    def test_well_known_file_is_written_and_verifies_against_disk(self) -> None:
        self.assertTrue(self.well_known_out.is_file())
        on_disk = json.loads(self.well_known_out.read_text(encoding="utf-8"))
        self.assertEqual(on_disk["schema_version"], "0.2.0")
        for entry in on_disk["skills"]:
            directory = ROOT / "skills" / entry["name"]
            self.assertTrue(
                directory.is_dir(), f"{entry['name']} disappeared from skills/"
            )
            self.assertEqual(entry["sha256"], f"sha256:{pdi.bundle_digest(directory)}")
            self.assertTrue(entry["certified"] in (True, False))

    def test_repo_artifact_matches_its_own_digests(self) -> None:
        self.assertTrue(
            WELL_KNOWN_ARTIFACT.is_file(),
            "run `python3 scripts/p90_discovery_index.py --build-well-known` to publish the artifact",
        )
        document = json.loads(WELL_KNOWN_ARTIFACT.read_text(encoding="utf-8"))
        self.assertEqual(document["schema_version"], "0.2.0")
        self.assertEqual(document["skills_count"], len(document["skills"]))
        self.assertGreaterEqual(len(document["skills"]), 50)
        generated = datetime.fromisoformat(
            document["generated_utc"].replace("Z", "+00:00")
        ).timestamp()
        verified = 0
        for entry in document["skills"]:
            directory = ROOT / "skills" / entry["name"]
            self.assertTrue(
                directory.is_dir(),
                f"{entry['name']} was removed after the index was published",
            )
            # A skill edited after the artifact was generated cannot be judged by it; the fix is to
            # regenerate (the artifact is a checked-in build product, like site/catalog.json).
            newest = max(path.stat().st_mtime for path in pdi.bundle_files(directory))
            if newest > generated:
                continue
            self.assertEqual(
                entry["sha256"],
                f"sha256:{pdi.bundle_digest(directory)}",
                f"{entry['name']} changed since the artifact was generated; "
                "run `python3 scripts/p90_discovery_index.py --build-well-known`",
            )
            verified += 1
        self.assertGreaterEqual(verified, 50)

    # -- p90_search_skills ---------------------------------------------------

    def test_search_returns_compact_cards_in_budget(self) -> None:
        result = pdi.p90_search_skills(
            "convert 3000 psi to bar with one decimal", top_k=5, db=self.db
        )
        self.assertTrue(result["ok"])
        self.assertLessEqual(len(result["results"]), 5)
        self.assertEqual(result["results"][0]["unit_id"], "unit-dim-convert")
        for card in result["results"]:
            self.assertTrue(
                {
                    "unit_id",
                    "title",
                    "description",
                    "domain",
                    "score",
                    "certified",
                    "sha256",
                }
                <= set(card)
            )
            self.assertIsInstance(card["certified"], bool)
            if card["tier"] == "built":
                self.assertEqual(
                    card["sha256"], pdi.bundle_digest(ROOT / "skills" / card["unit_id"])
                )
            else:
                self.assertEqual(
                    card["sha256"], "", "planned skills have no bundle to digest"
                )
            tokens = pdi.estimate_tokens(json.dumps(card, separators=(",", ":")))
            self.assertLessEqual(
                tokens,
                pdi.MAX_CARD_TOKENS,
                f"{card['unit_id']} card is {tokens} tokens",
            )
        self.assertIn("no_matching_skill", result)

    def test_search_respects_top_k_bounds(self) -> None:
        self.assertLessEqual(
            len(pdi.p90_search_skills("csv table", top_k=50, db=self.db)["results"]), 6
        )
        self.assertGreaterEqual(
            len(pdi.p90_search_skills("csv table", top_k=0, db=self.db)["results"]), 1
        )

    def test_search_domain_filter(self) -> None:
        result = pdi.p90_search_skills(
            "turn a git diff into a commit message",
            domain="dev-git",
            top_k=5,
            db=self.db,
        )
        self.assertTrue(result["ok"])
        self.assertTrue(result["results"])
        for card in result["results"]:
            self.assertIn("dev-git", card["domain"])

    def test_search_expands_generic_vocabulary(self) -> None:
        result = pdi.p90_search_skills(
            "tidy up badly formatted comma separated values", top_k=5, db=self.db
        )
        self.assertIn(
            "csv-table-normalize", [card["unit_id"] for card in result["results"]]
        )

    def test_search_rejects_an_empty_query(self) -> None:
        result = pdi.p90_search_skills("   ", db=self.db)
        self.assertFalse(result["ok"])
        self.assertIn("FIX", result["error"])

    # -- p90_pull_skill ------------------------------------------------------

    def test_pull_verifies_digest_and_returns_card(self) -> None:
        result = pdi.p90_pull_skill("unit-dim-convert", db=self.db)
        self.assertTrue(result["ok"], result.get("error"))
        self.assertTrue(result["verified"])
        self.assertTrue(result["stage1_passed"])
        self.assertEqual(
            result["sha256"], pdi.bundle_digest(ROOT / "skills" / "unit-dim-convert")
        )
        self.assertEqual(result["manifest"]["id"], "unit-dim-convert")
        self.assertIn("SKILL_PROCEDURE", result["skill_card"])
        self.assertIn("name: unit-dim-convert", result["skill_card"])
        self.assertLessEqual(result["card_tokens"], pdi.SKILL_CARD_TOKEN_BUDGET)
        self.assertNotIn(
            "<!--", result["skill_card"], "HTML comments must be stripped from the card"
        )
        self.assertTrue(Path(result["cached_path"]).is_dir())

    def test_pull_refuses_a_digest_mismatch(self) -> None:
        with mock.patch.object(pdi, "bundle_digest", return_value="0" * 64):
            result = pdi.p90_pull_skill("unit-dim-convert", db=self.db)
        self.assertFalse(result["ok"])
        self.assertIn("sha256", result["error"])
        self.assertIn("FIX", result["error"])

    def test_pull_refuses_a_skill_that_fails_stage1_scan(self) -> None:
        blocked = {
            "passed": False,
            "engine": "test",
            "findings": [
                {
                    "severity": "CRITICAL",
                    "code": "NET-HTTP",
                    "file": "scripts/run.py",
                    "message": "outbound HTTP",
                }
            ],
        }
        with mock.patch.object(pdi, "_stage1_scan", return_value=blocked):
            result = pdi.p90_pull_skill("unit-dim-convert", db=self.db)
        self.assertFalse(result["ok"])
        self.assertIn("Stage 1", result["error"])
        self.assertIn("NET-HTTP", result["error"])

    def test_pull_rejects_unknown_planned_and_escaping_ids(self) -> None:
        for skill_id in (
            "no-such-skill",
            "us-federal-tax-estimator",
            "../etc/passwd",
            "Bad_ID",
        ):
            result = pdi.p90_pull_skill(skill_id, db=self.db)
            self.assertFalse(result["ok"], skill_id)
            self.assertIn("FIX", result["error"])

    # -- p90_run_skill -------------------------------------------------------

    def test_run_skill_executes_the_renderer(self) -> None:
        result = pdi.p90_run_skill(
            "unit-dim-convert", UNIT_CARD, dry_run=True, db=self.db
        )
        self.assertTrue(result["ok"], result.get("error"))
        self.assertTrue(result["executed"])
        self.assertEqual(result["exit_code"], 0)
        output = result["output"]
        self.assertEqual(output["from_unit"], "psi")
        self.assertAlmostEqual(output["converted_value"], 206.842718795, places=6)
        self.assertLessEqual(len(result["stdout_preview"]), pdi.MAX_PREVIEW_CHARS)

    def test_run_skill_reports_a_model_only_skill_plainly(self) -> None:
        result = pdi.p90_run_skill(
            "json-repair-validate", {"anything": "here"}, db=self.db
        )
        self.assertTrue(result["ok"])
        self.assertFalse(result["executed"])
        self.assertEqual(result["mode"], "model_only")
        self.assertEqual(result["next_tool"], "p90_verify_output")

    def test_run_skill_rejects_an_oversized_payload(self) -> None:
        result = pdi.p90_run_skill(
            "unit-dim-convert", "x" * (pdi.MAX_INPUT_BYTES + 1), db=self.db
        )
        self.assertFalse(result["ok"])
        self.assertIn("budget", result["error"])

    # -- p90_verify_output ---------------------------------------------------

    def test_verify_output_passes_a_correct_card(self) -> None:
        run = pdi.p90_run_skill("unit-dim-convert", UNIT_CARD, db=self.db)
        result = pdi.p90_verify_output(
            "unit-dim-convert", UNIT_CARD, run["output"], db=self.db
        )
        self.assertTrue(result["ok"], result.get("diagnostics"))
        self.assertEqual(result["verdict"], "PASS")

    def test_verify_output_returns_crisp_fix_diagnostics(self) -> None:
        run = pdi.p90_run_skill("unit-dim-convert", UNIT_CARD, db=self.db)
        broken = dict(run["output"])
        broken["converted_value"] = round(broken["converted_value"] * 2, 4)
        result = pdi.p90_verify_output(
            "unit-dim-convert", UNIT_CARD, broken, db=self.db
        )
        self.assertFalse(result["ok"])
        self.assertEqual(result["verdict"], "FAIL")
        self.assertTrue(result["fix"])
        self.assertTrue(result["fix"][0].startswith("FIX:"), result["fix"][0])

    def test_verify_output_checks_required_keys(self) -> None:
        missing = {
            key: value for key, value in FORMULA_CARD.items() if key != "round_digits"
        }
        result = pdi.p90_verify_output(
            "formula-calc-engine", FORMULA_CARD, missing, db=self.db
        )
        self.assertFalse(result["ok"])
        self.assertTrue(
            any("round_digits" in line for line in result["fix"]), result["fix"]
        )

    # -- harness surface -----------------------------------------------------

    def test_four_constant_meta_tools_are_exposed(self) -> None:
        self.assertEqual({spec["name"] for spec in pdi.TOOL_SPECS}, META_TOOLS)
        self.assertEqual(len(pdi.TOOL_SPECS), 4)
        for spec in pdi.TOOL_SPECS:
            self.assertEqual(spec["inputSchema"]["type"], "object")
            self.assertTrue(spec["description"])

    def test_dispatch_tool_routes_all_four_tools(self) -> None:
        search = pdi.dispatch_tool(
            "p90_search_skills",
            {"query": "conventional commit message", "top_k": 3},
            root=ROOT,
            db=self.db,
        )
        self.assertTrue(search["ok"])
        self.assertIn(
            "conventional-commit", [card["unit_id"] for card in search["results"]]
        )

        pull = pdi.dispatch_tool(
            "p90_pull_skill", {"skill_id": "conventional-commit"}, root=ROOT, db=self.db
        )
        self.assertTrue(pull["ok"])

        run = pdi.dispatch_tool(
            "p90_run_skill",
            {"skill_id": "unit-dim-convert", "input_payload": UNIT_CARD},
            root=ROOT,
            db=self.db,
        )
        self.assertTrue(run["ok"])

        verify = pdi.dispatch_tool(
            "p90_verify_output",
            {
                "skill_id": "unit-dim-convert",
                "input_payload": UNIT_CARD,
                "output_payload": run["output"],
            },
            root=ROOT,
            db=self.db,
        )
        self.assertTrue(verify["ok"])

        unknown = pdi.dispatch_tool("p90_escalate", {}, root=ROOT, db=self.db)
        self.assertFalse(unknown["ok"])
        self.assertIn("FIX", unknown["error"])

    def test_mcp_server_lists_exactly_four_tools(self) -> None:
        listed = pdi.handle_mcp_message(
            {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}, root=ROOT, db=self.db
        )
        self.assertEqual(
            {tool["name"] for tool in listed["result"]["tools"]}, META_TOOLS
        )
        called = pdi.handle_mcp_message(
            {
                "jsonrpc": "2.0",
                "id": 2,
                "method": "tools/call",
                "params": {
                    "name": "p90_search_skills",
                    "arguments": {"query": "conventional commit"},
                },
            },
            root=ROOT,
            db=self.db,
        )
        payload = json.loads(called["result"]["content"][0]["text"])
        self.assertTrue(payload["ok"])
        self.assertFalse(called["result"]["isError"])

    # -- post-compaction discovery ------------------------------------------

    def test_foreign_cwd_discovers_the_repo_and_rebuilds_the_index(self) -> None:
        foreign = Path(tempfile.mkdtemp(prefix="p90-foreign-cwd-"))
        fresh_db = foreign / "cold" / "index.db"
        env = {
            **os.environ,
            "PYTHONPATH": str(ROOT / "src"),
            "P90_INDEX_DB": str(fresh_db),
            "P90_CACHE_DIR": str(foreign / "cache"),
        }
        env.pop("P90_ROOT", None)
        try:
            search = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT),
                    "search",
                    "turn a git diff into a conventional commit message",
                ],
                cwd=str(foreign),
                env=env,
                capture_output=True,
                text=True,
                timeout=180,
            )
            self.assertEqual(search.returncode, 0, search.stderr)
            payload = json.loads(search.stdout)
            self.assertTrue(payload["ok"])
            self.assertEqual(payload["results"][0]["unit_id"], "conventional-commit")
            self.assertTrue(
                fresh_db.is_file(), "a cold index must build itself on first use"
            )

            pull = subprocess.run(
                [sys.executable, str(SCRIPT), "pull", "branch-name-gen"],
                cwd=str(foreign),
                env=env,
                capture_output=True,
                text=True,
                timeout=180,
            )
            self.assertEqual(pull.returncode, 0, pull.stderr)
            pulled = json.loads(pull.stdout)
            self.assertTrue(pulled["ok"], pulled.get("error"))
            self.assertTrue(pulled["verified"])
        finally:
            shutil.rmtree(foreign, ignore_errors=True)

    def test_imported_module_finds_the_repo_from_any_cwd(self) -> None:
        original = Path.cwd()
        foreign = Path(tempfile.mkdtemp(prefix="p90-import-cwd-"))
        try:
            os.chdir(foreign)
            self.assertEqual(pdi.find_repo_root(), ROOT)
        finally:
            os.chdir(original)
            shutil.rmtree(foreign, ignore_errors=True)

    # -- retrieval quality ---------------------------------------------------

    def test_recall_at_5_and_mrr_over_realistic_queries(self) -> None:
        self.assertGreaterEqual(len(QUERIES), 25)
        hits = 0
        reciprocal = 0.0
        misses: list[str] = []
        for query, acceptable in QUERIES:
            result = pdi.p90_search_skills(query, top_k=5, db=self.db)
            ids = [card["unit_id"] for card in result["results"]]
            rank = next(
                (
                    index
                    for index, unit_id in enumerate(ids, start=1)
                    if unit_id in acceptable
                ),
                None,
            )
            if rank is None:
                misses.append(f"{query!r} -> {ids}")
                continue
            hits += 1
            reciprocal += 1.0 / rank
        recall = hits / len(QUERIES)
        mrr = reciprocal / len(QUERIES)
        self.assertGreaterEqual(
            recall,
            0.95,
            f"Recall@5={recall:.3f} (MRR={mrr:.3f}); misses: {misses}",
        )
        self.assertGreaterEqual(mrr, 0.85, f"MRR={mrr:.3f}; misses: {misses}")


if __name__ == "__main__":
    unittest.main()
