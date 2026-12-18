"""Unit tests for the p90 schema validator, search, certification gate, and scoreboard."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from p90.backends import LocalBackend, _parse_params_b, strip_think_tags  # noqa: E402
from p90.security import scan_session  # noqa: E402
from p90.catalog import build_catalog, evaluate_certification, search_catalog  # noqa: E402
from p90.cli import build_parser  # noqa: E402
from p90.runner import _strip_frontmatter  # noqa: E402
from p90.schema import discover_skills, validate_repo  # noqa: E402
from p90.scoreboard import render_scoreboard  # noqa: E402


class TestP90Core(unittest.TestCase):
    def test_repo_validates_cleanly(self) -> None:
        errors = validate_repo(ROOT)
        self.assertEqual(errors, [], f"Repo validation failed: {errors}")
        skills = discover_skills(ROOT)
        self.assertIn("conventional-commit", skills)
        self.assertIn("invoice-extract", skills)

    def test_verify_fails_when_a_committed_certificate_no_longer_verifies(self) -> None:
        from types import SimpleNamespace

        from p90 import cli

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "results" / "demo").mkdir(parents=True)
            (root / "results" / "demo" / "p90-cert.json").write_text("{}", encoding="utf-8")
            failed = SimpleNamespace(certified=False, reasons=["demo: evidence has no trials array"])
            clean = SimpleNamespace(passed=True, findings=[])
            with mock.patch("p90.cli.repo_root", return_value=root), \
                    mock.patch("p90.cli.scan_skills_dir", return_value=clean), \
                    mock.patch("p90.cli.scan_path", return_value=clean), \
                    mock.patch("p90.cli.validate_repo", return_value=[]), \
                    mock.patch("p90.cli.attempts.budget_errors", return_value=[]), \
                    mock.patch("p90.cli.discover_skills", return_value=["demo"]), \
                    mock.patch("p90.cli.evaluate_certification", return_value=failed):
                self.assertEqual(cli._cmd_verify(SimpleNamespace()), 1)

    def test_portable_p90_meta_skill_exists(self) -> None:
        p90_skill = ROOT / "skill" / "SKILL.md"
        self.assertTrue(p90_skill.is_file())
        text = p90_skill.read_text(encoding="utf-8")
        self.assertIn("name: P90", text)
        self.assertIn("p90 search", text)
        self.assertIn("NOT", text)

    def test_parse_params_b(self) -> None:
        self.assertEqual(_parse_params_b("1.7B"), 1.7)
        self.assertEqual(_parse_params_b("500M"), 0.5)
        self.assertEqual(_parse_params_b(1_700_000_000), 1.7)
        self.assertEqual(_parse_params_b("hf.co/LiquidAI/LFM3-1.7B-GGUF:Q4_K_M"), 1.7)
        self.assertIsNone(_parse_params_b("unknown-model"))

    def test_strip_think_tags(self) -> None:
        cleaned, thoughts = strip_think_tags("<think>step 1\nstep 2</think>\nfeat(cli): add flag")
        self.assertEqual(cleaned, "feat(cli): add flag")
        self.assertIn("step 1", thoughts)

    def test_strip_frontmatter_and_cli_parser(self) -> None:
        raw = "---\nname: demo\ndescription: x\n---\n\n# Body\nhello"
        self.assertEqual(_strip_frontmatter(raw), "# Body\nhello")
        parser = build_parser()
        self.assertEqual(parser.parse_args(["verify"]).cmd, "verify")
        self.assertEqual(parser.parse_args(["search", "git", "commit"]).cmd, "search")
        self.assertEqual(parser.parse_args(["certify", "conventional-commit"]).cmd, "certify")
        self.assertEqual(parser.parse_args(["build-site"]).cmd, "build-site")

    def test_official_skills_pass_p90_certification(self) -> None:
        for sid in ("conventional-commit", "invoice-extract"):
            rep = evaluate_certification(sid, ROOT, official=True)
            self.assertTrue(rep.certified, f"{sid} failed certification: {rep.reasons}")
            self.assertTrue(rep.security_passed)
            self.assertEqual(rep.distilled_failures, 0)
            self.assertLessEqual(rep.parameter_count_b or 99.0, 3.0)
            self.assertIn("Monorepo skill in Students-of-Local/project-90", rep.safety_note)

    def test_third_party_cert_disclaimer_never_claims_safety(self) -> None:
        rep = evaluate_certification("conventional-commit", ROOT, official=False)
        self.assertTrue(rep.certified)
        self.assertFalse(rep.official)
        self.assertIn("NOT vetted for security/safety", rep.safety_note)

    def test_certification_rejects_nonzero_failures_and_over_3b(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            troot = Path(tmp)
            # Copy conventional-commit skill into temp repo
            import shutil

            shutil.copytree(ROOT / "skills" / "conventional-commit", troot / "skills" / "conventional-commit")
            rdir = troot / "results" / "conventional-commit"
            rdir.mkdir(parents=True)
            bare = json.loads((ROOT / "results" / "conventional-commit" / "heldout_bare.json").read_text(encoding="utf-8"))
            dist = json.loads((ROOT / "results" / "conventional-commit" / "heldout_distilled.json").read_text(encoding="utf-8"))
            dist["summary"]["failures"] = 1
            dist["summary"]["zero_failures"] = False
            dist["model"]["parameter_count_b"] = 7.0
            (rdir / "heldout_bare.json").write_text(json.dumps(bare), encoding="utf-8")
            (rdir / "heldout_distilled.json").write_text(json.dumps(dist), encoding="utf-8")

            rep = evaluate_certification("conventional-commit", troot, official=False)
            self.assertFalse(rep.certified)
            joined = "\n".join(rep.reasons)
            self.assertIn("0 failures", joined)
            self.assertIn("toaster cap", joined)

    @scan_session()
    def test_search_catalog_finds_certified_skills_first(self) -> None:
        cat = build_catalog(ROOT)
        expected_cert = len([s for s in discover_skills(ROOT) if evaluate_certification(s, ROOT, official=True).certified])
        self.assertEqual(cat["stats"]["certified_skills"], expected_cert)
        self.assertGreaterEqual(cat["stats"]["certified_skills"], 2)
        self.assertGreaterEqual(cat["stats"]["tasks_fulfilled"], 3)
        self.assertGreaterEqual(cat["stats"]["total_tasks"], 100)
        self.assertEqual(cat["stats"]["total_blind_failures"], 0)

        hits = search_catalog(cat, "git commit message")
        self.assertTrue(hits)
        self.assertEqual(hits[0]["id"], "conventional-commit")
        self.assertTrue(hits[0]["p90_certified"])

        inv_hits = search_catalog(cat, "extract receipts to json", certified_only=True)
        self.assertTrue(inv_hits)
        self.assertIn(inv_hits[0]["id"], {"receipt-extract", "invoice-extract"})
        self.assertEqual(inv_hits[0]["fulfilled_by_skill"], "invoice-extract")

        none_hits = search_catalog(cat, "xyzzyqzx nonexistentfrob qqqzzz", certified_only=True)
        self.assertEqual(none_hits, [])

    def test_scoreboard_renders_from_temp_results(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            troot = Path(tmp)
            (troot / "registry").mkdir()
            (troot / "registry" / "tasks.json").write_text(
                json.dumps({"tasks": [{"id": "demo", "domain": "dev-git", "priority": 1, "status": "verified"}]}),
                encoding="utf-8",
            )
            rdir = troot / "results" / "demo"
            rdir.mkdir(parents=True)
            base = {
                "skill_id": "demo",
                "domain": "dev-git",
                "model": {"model": "hf.co/LiquidAI/LFM3-1.7B-GGUF:Q4_K_M", "disk_size_gb": 1.1},
                "summary": {
                    "passed": 30,
                    "total": 30,
                    "failures": 0,
                    "pass_rate": 100.0,
                    "zero_failures": True,
                    "avg_attempts": 1.1,
                    "median_tok_per_sec": 95.0,
                },
            }
            (rdir / "heldout_distilled.json").write_text(json.dumps({**base, "mode": "distilled"}), encoding="utf-8")
            (rdir / "heldout_bare.json").write_text(
                json.dumps(
                    {
                        **base,
                        "mode": "bare",
                        "summary": {**base["summary"], "passed": 12, "failures": 18, "pass_rate": 40.0, "zero_failures": False},
                    }
                ),
                encoding="utf-8",
            )
            md = render_scoreboard(troot)
            self.assertIn("P90 CERTIFIED (0 failures)", md)
            self.assertIn("+60.0 pp", md)

    def test_counts_are_computed_from_shards_not_hardcoded(self) -> None:
        import shutil
        from p90.catalog import (
            build_site,
            format_headline,
            format_headline_parts,
            format_readme_badge_line,
            format_readme_summary_line,
            sync_readme_counts,
        )

        with tempfile.TemporaryDirectory() as tmp:
            troot = Path(tmp)
            (troot / "registry" / "domains").mkdir(parents=True)
            shutil.copytree(ROOT / "skills" / "conventional-commit", troot / "skills" / "conventional-commit")
            shutil.copytree(ROOT / "results" / "conventional-commit", troot / "results" / "conventional-commit")

            # Base registry: 2 tasks across 2 domains (1 certified, 1 open)
            (troot / "registry" / "tasks.json").write_text(
                json.dumps(
                    {
                        "tasks": [
                            {"id": "conventional-commit", "domain": "alpha", "title": "Commit", "fulfilled_by": "skills/conventional-commit"},
                            {"id": "open-base", "domain": "beta", "title": "Open base", "fulfilled_by": None},
                        ]
                    }
                ),
                encoding="utf-8",
            )
            # Domain shard: 3 tasks across 2 additional domains (1 tested via instances+selftest, 1 failed selftest, 1 open)
            (troot / "registry" / "domains" / "shard-one.json").write_text(
                json.dumps(
                    {
                        "tasks": [
                            {
                                "id": "tested-draft",
                                "domain": "gamma",
                                "title": "Tested draft",
                                "instances_count": 12,
                                "checker_self_test_passed": True,
                            },
                            {
                                "id": "untested-failed-selftest",
                                "domain": "gamma",
                                "title": "Failed selftest",
                                "instances_count": 12,
                                "checker_self_test_passed": False,
                            },
                            {"id": "open-shard", "domain": "delta", "title": "Open shard", "fulfilled_by": None},
                        ]
                    }
                ),
                encoding="utf-8",
            )
            (troot / "site").mkdir()
            (troot / "site" / "index.html").write_text(
                '<html><head><link rel="icon" href="./favicon.svg"></head><body>'
                '<dd class="v" id="b-trials">0</dd><dd class="s" id="b-failures">0 failures</dd>'
                '<dd class="v" id="b-skills">0</dd>'
                '<span id="b-build">dev</span> <time id="b-asof" datetime="">no results yet</time>'
                '<script type="application/json" id="p90-build">{}</script></body></html>\n',
                encoding="utf-8",
            )
            (troot / "README.md").write_text(
                "  <!-- p90:scope-badge:start -->\n  stale\n  <!-- p90:scope-badge:end -->\n"
                "<!-- p90:status-summary:start -->\nstale\n<!-- p90:status-summary:end -->\n",
                encoding="utf-8",
            )

            cat1 = build_site(troot, out_dir=troot / "site")
            s1 = cat1["stats"]
            self.assertEqual(s1["total_tasks"], 5)
            self.assertEqual(s1["tasks_tested"], 2)
            self.assertEqual(s1["tasks_planned"], 3)
            self.assertEqual(s1["tasks_fulfilled"], 1)
            self.assertEqual(s1["certified_skills"], 1)
            self.assertEqual(s1["domains_count"], 4)
            expected_headline_1 = "P90 Certified: 1 canonical workflow packaged & verified (1 skill) · 3 awaiting tests"
            self.assertEqual(format_headline(s1), expected_headline_1)
            parts1 = format_headline_parts(s1, cat1.get("reference_student"))
            self.assertEqual(parts1["primary"], "P90 Certified: 1 canonical workflow packaged & verified")
            self.assertEqual(parts1["secondary"], "1 skill · LFM3-1.7B + deterministic scripts · 0 failures on held-out gates")
            self.assertEqual(parts1["trials"], "10 unique held-out cases (30 gate runs) · 0 failures")
            self.assertEqual(parts1["registry"], "Task registry: 5 candidates, 3 awaiting tests")

            idx1 = (troot / "site" / "index.html").read_text(encoding="utf-8")
            self.assertIn('id="b-skills">1</dd>', idx1)
            self.assertIn('id="b-trials">30</dd>', idx1)
            self.assertIn('id="b-failures">0 failures (held-out)</dd>', idx1)
            self.assertIn(f'id="b-build">{cat1["build_id"]}</span>', idx1)
            self.assertIn(f'./favicon.svg?v={cat1["build_id"]}', idx1)

            headers = (troot / "site" / "_headers").read_text(encoding="utf-8")
            self.assertIn("Cache-Control: public, max-age=60, must-revalidate", headers)
            self.assertIn("/catalog.json", headers)
            self.assertNotIn("/app.js", headers)

            sb1 = render_scoreboard(troot)
            self.assertIn(expected_headline_1, sb1)
            self.assertIn("5 across 4 domains", sb1)
            self.assertNotIn("across 8 domains", sb1)
            self.assertNotIn("121", sb1)
            self.assertNotIn("1010", sb1)

            sync_readme_counts(troot, cat1)
            readme1 = (troot / "README.md").read_text(encoding="utf-8")
            self.assertIn(format_readme_badge_line(s1), readme1)
            self.assertIn(format_readme_summary_line(s1), readme1)

            # Adding a second shard dynamically updates counts, headline, scoreboard, and build_id
            (troot / "registry" / "domains" / "shard-two.json").write_text(
                json.dumps(
                    {
                        "tasks": [
                            {"id": "extra-1", "domain": "epsilon", "title": "Extra 1"},
                            {"id": "extra-2", "domain": "epsilon", "title": "Extra 2"},
                        ]
                    }
                ),
                encoding="utf-8",
            )
            cat2 = build_site(troot, out_dir=troot / "site")
            s2 = cat2["stats"]
            self.assertEqual(s2["total_tasks"], 7)
            self.assertEqual(s2["tasks_tested"], 2)
            self.assertEqual(s2["tasks_planned"], 5)
            self.assertEqual(s2["domains_count"], 5)
            self.assertNotEqual(cat1["build_id"], cat2["build_id"])

            expected_headline_2 = "P90 Certified: 1 canonical workflow packaged & verified (1 skill) · 5 awaiting tests"
            parts2 = format_headline_parts(s2, cat2.get("reference_student"))
            self.assertEqual(parts2["registry"], "Task registry: 7 candidates, 5 awaiting tests")
            idx2 = (troot / "site" / "index.html").read_text(encoding="utf-8")
            self.assertIn(f'id="b-build">{cat2["build_id"]}</span>', idx2)
            self.assertNotIn(f'id="b-build">{cat1["build_id"]}</span>', idx2)

            sb2 = render_scoreboard(troot)
            self.assertIn("7 across 5 domains", sb2)
            self.assertIn(expected_headline_2, sb2)

    @scan_session()
    def test_repo_outputs_match_computed_stats_and_headline(self) -> None:
        from p90.catalog import (
            format_headline,
            format_headline_parts,
            format_readme_badge_line,
            format_readme_summary_line,
        )

        cat = build_catalog(ROOT)
        s = cat["stats"]
        self.assertEqual(s["tasks_tested"] + s["tasks_planned"], s["total_tasks"])
        self.assertGreater(s["domains_count"], 8)
        headline = format_headline(s)

        index_html = (ROOT / "site" / "index.html").read_text(encoding="utf-8")
        self.assertIn(f'id="b-skills">{s["certified_skills"]:,}</dd>', index_html)
        self.assertIn(f'id="b-trials">{s["total_blind_trials"]:,}</dd>', index_html)
        self.assertIn(f'id="b-build">{cat["build_id"]}</span>', index_html)

        sb_source = (ROOT / "src" / "p90" / "scoreboard.py").read_text(encoding="utf-8")
        self.assertNotIn("across 8 domains", sb_source)

        sb_md = render_scoreboard(ROOT)
        self.assertIn(headline, sb_md)
        self.assertIn(f"{s['total_tasks']:,} across {s['domains_count']} domains", sb_md)
        self.assertNotIn("across 8 domains", sb_md)
        self.assertIn("## Benchmark Tier Split", sb_md)
        self.assertIn("### Tier 1: Unstructured / Messy-Input Extraction Skills", sb_md)
        self.assertIn("### Tier 2: Deterministic Routed Tool Suites", sb_md)
        self.assertIn("n/a (bare lacked tool/schema)", sb_md)
        self.assertNotIn("ops-vl-blood-pressure-log-ocr", sb_md)
        self.assertIn("ops-post-ocr-structured-audit", sb_md)

        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn(format_readme_badge_line(s), readme)
        self.assertIn(format_readme_summary_line(s), readme)
        self.assertIn("90% of repetitive work belongs on a 1.1 GB local stack", readme)

    def test_openai_inspect_model_reads_v1_models_meta_and_props(self) -> None:
        def fake_http(url: str, payload=None, timeout: int = 180):
            if url.endswith("/v1/models"):
                return {
                    "data": [
                        {
                            "id": "LFM3-1.7B-Q4_K_M",
                            "aliases": ["hf.co/LiquidAI/LFM3-1.7B-GGUF:Q4_K_M"],
                            "meta": {
                                "n_params": 1728801600,
                                "size": 1091380480,
                                "ftype": "Q4_K - Medium",
                            },
                        }
                    ]
                }
            if url.endswith("/props"):
                return {"build_info": "b5123"}
            raise AssertionError(f"Unexpected URL: {url}")

        with mock.patch("p90.backends._http_json", side_effect=fake_http):
            info = LocalBackend(backend="openai", base_url="http://127.0.0.1:8090").inspect_model(
                "hf.co/LiquidAI/LFM3-1.7B-GGUF:Q4_K_M"
            )
        self.assertEqual(info.parameter_count_b, 1.729)
        self.assertEqual(info.disk_size_gb, 1.09)
        self.assertEqual(info.quantization, "Q4_K - Medium")
        self.assertEqual(info.server_build_info, "b5123")

        # Fallback to /props when /v1/models lacks ftype and n_params
        def fake_props_fallback(url: str, payload=None, timeout: int = 180):
            if url.endswith("/v1/models"):
                return {"data": [{"id": "custom-alias", "meta": {"size": 1091380480}}]}
            if url.endswith("/props"):
                return {
                    "model_ftype": "Q4_K - Medium",
                    "model_alias": "custom-alias",
                    "model_path": "/models/LFM3-1.7B-Q4_K_M.gguf",
                }
            raise AssertionError(f"Unexpected URL: {url}")

        with mock.patch("p90.backends._http_json", side_effect=fake_props_fallback):
            info_fb = LocalBackend(backend="openai", base_url="http://127.0.0.1:8090").inspect_model("custom-alias")
        self.assertEqual(info_fb.parameter_count_b, 1.7)
        self.assertEqual(info_fb.disk_size_gb, 1.09)
        self.assertEqual(info_fb.quantization, "Q4_K - Medium")

    def test_openai_chat_forwards_chat_template_kwargs_enable_thinking(self) -> None:
        seen_payloads = []

        def fake_http(url: str, payload=None, timeout: int = 180):
            seen_payloads.append((url, payload))
            return {
                "choices": [{"message": {"content": "OK"}}],
                "usage": {"completion_tokens": 2, "prompt_tokens": 16},
                "timings": {"predicted_per_second": 94.58},
            }

        backend = LocalBackend(backend="openai", base_url="http://127.0.0.1:8090")
        with mock.patch("p90.backends._http_json", side_effect=fake_http):
            r_false = backend.chat("LFM3-1.7B-Q4_K_M", [{"role": "user", "content": "hi"}], think=False)
            r_true = backend.chat("LFM3-1.7B-Q4_K_M", [{"role": "user", "content": "hi"}], think=True)
            r_none = backend.chat("LFM3-1.7B-Q4_K_M", [{"role": "user", "content": "hi"}], think=None)

        self.assertEqual(seen_payloads[0][1]["chat_template_kwargs"], {"enable_thinking": False})
        self.assertEqual(seen_payloads[0][1]["reasoning_effort"], "none")
        self.assertNotIn("response_format", seen_payloads[0][1])
        self.assertEqual(seen_payloads[1][1]["chat_template_kwargs"], {"enable_thinking": True})
        self.assertNotIn("reasoning_effort", seen_payloads[1][1])
        self.assertNotIn("chat_template_kwargs", seen_payloads[2][1])
        self.assertEqual(r_false.tok_per_sec, 94.6)
        self.assertEqual(r_true.tok_per_sec, 94.6)
        self.assertEqual(r_none.content, "OK")

    def test_backend_forwards_response_schema_to_openai_and_ollama(self) -> None:
        seen_payloads = []
        schema = {
            "type": "object",
            "properties": {"status": {"type": "string"}},
            "required": ["status"],
            "additionalProperties": False,
        }

        def fake_http(url: str, payload=None, timeout: int = 180):
            seen_payloads.append((url, payload))
            if url.endswith("/api/chat"):
                return {"message": {"content": '{"status":"ok"}'}, "eval_count": 3, "eval_duration": 100000000}
            return {
                "choices": [{"message": {"content": '{"status":"ok"}'}}],
                "usage": {"completion_tokens": 3, "prompt_tokens": 12},
                "timings": {"predicted_per_second": 120.0},
            }

        oa = LocalBackend(backend="openai", base_url="http://127.0.0.1:8090")
        ol = LocalBackend(backend="ollama", base_url="http://127.0.0.1:11434")
        with mock.patch("p90.backends._http_json", side_effect=fake_http):
            oa.chat("LFM3-1.7B", [{"role": "user", "content": "hi"}], think=False, response_schema=schema, schema_name="my_skill")
            ol.chat("lfm3:1.7b", [{"role": "user", "content": "hi"}], think=False, response_schema=schema, schema_name="my_skill")

        self.assertEqual(
            seen_payloads[0][1]["response_format"],
            {"type": "json_schema", "json_schema": {"name": "my_skill", "strict": True, "schema": schema}},
        )
        self.assertEqual(seen_payloads[0][1]["reasoning_effort"], "none")
        self.assertEqual(seen_payloads[1][1]["format"], schema)

    def _make_schema_skill_repo(
        self,
        tmp_dir: Path,
        *,
        include_bare_schema: bool = True,
        shape_changing_renderer: bool = True,
        include_generator: bool = False,
    ) -> Path:
        """Create a minimal temp Project 90 repo containing a schema+renderer demo skill."""
        import shutil

        troot = tmp_dir / "repo"
        (troot / "registry").mkdir(parents=True)
        shutil.copy2(ROOT / "registry" / "tasks.json", troot / "registry" / "tasks.json")
        skill_dir = troot / "skills" / "demo-schema"
        (skill_dir / "scripts").mkdir(parents=True)
        (skill_dir / "evals").mkdir(parents=True)

        token_schema = {
            "type": "object",
            "additionalProperties": False,
            "required": ["token"],
            "properties": {"token": {"type": "string"}},
        }
        answer_schema = {
            "type": "object",
            "additionalProperties": False,
            "required": ["rendered_answer"],
            "properties": {"rendered_answer": {"type": "string"}},
        }

        manifest: dict[str, object] = {
            "id": "demo-schema",
            "title": "Demo Schema",
            "domain": "dev",
            "version": "0.1.0",
            "max_params_b": 1.7,
            "max_attempts": 3,
            "bare_prompt": "Return JSON with key rendered_answer prefixed by OUT:.",
            "output_schema": token_schema if shape_changing_renderer else answer_schema,
            "limits": {"max_tokens": 256, "temperature": 0.1},
        }
        if shape_changing_renderer:
            manifest["renderer"] = "scripts/render.py"
        if include_bare_schema:
            manifest["bare_output_schema"] = answer_schema

        (skill_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        (skill_dir / "SKILL.md").write_text(
            "---\nname: demo-schema\ndescription: Return normalized JSON token.\n---\n\nReturn JSON token.\n",
            encoding="utf-8",
        )
        if shape_changing_renderer:
            (skill_dir / "scripts" / "render.py").write_text(
                "import argparse, json, pathlib, sys\n"
                "p = argparse.ArgumentParser()\n"
                "p.add_argument('--input', required=True)\n"
                "p.add_argument('--case')\n"
                "a = p.parse_args()\n"
                "try:\n"
                "    obj = json.loads(pathlib.Path(a.input).read_text(encoding='utf-8'))\n"
                "    tok = obj['token'].strip()\n"
                "    if not tok:\n"
                "        raise ValueError('empty token')\n"
                "except Exception:\n"
                "    print('FIX: output valid JSON with non-empty string key token'); sys.exit(1)\n"
                "print(json.dumps({'rendered_answer': f'OUT:{tok}'}))\n",
                encoding="utf-8",
            )
        (skill_dir / "scripts" / "check.py").write_text(
            "import argparse, json, pathlib, sys\n"
            "p = argparse.ArgumentParser()\n"
            "p.add_argument('phase', choices=['runtime', 'grade'])\n"
            "p.add_argument('--case', required=True)\n"
            "p.add_argument('--output', required=True)\n"
            "a = p.parse_args()\n"
            "try:\n"
            "    obj = json.loads(pathlib.Path(a.output).read_text(encoding='utf-8'))\n"
            "    ans = obj['rendered_answer']\n"
            "    if not isinstance(ans, str) or not ans.startswith('OUT:'):\n"
            "        raise ValueError('bad rendered_answer')\n"
            "except Exception:\n"
            "    print('FIX: invalid json rendered_answer'); sys.exit(1)\n"
            "if a.phase == 'grade':\n"
            "    exp = json.loads(pathlib.Path(a.case).read_text(encoding='utf-8'))['expected']['rendered_answer']\n"
            "    if ans != exp:\n"
            "        print(f'FAIL: expected {exp!r}, got {ans!r}'); sys.exit(1)\n",
            encoding="utf-8",
        )
        if include_generator:
            gen_dir = troot / "scripts" / "eval_generators"
            gen_dir.mkdir(parents=True, exist_ok=True)
            (gen_dir / "demo-schema.py").write_text("# deterministic generator fixture\n", encoding="utf-8")

        dev_rows = [
            {"id": f"demo-dev-0{i}", "input": f"token-dev-{i}", "expected": {"rendered_answer": f"OUT:token-dev-{i}"}}
            for i in range(1, 6)
        ]
        held_rows = [
            {"id": "demo-held-01", "input": "HELDOUT_CANARY_9f8e7d", "expected": {"rendered_answer": "OUT:HELDOUT_CANARY_9f8e7d"}},
            *[
                {"id": f"demo-held-{i:02d}", "input": f"token-held-{i}", "expected": {"rendered_answer": f"OUT:token-held-{i}"}}
                for i in range(2, 11)
            ],
        ]
        (skill_dir / "evals" / "dev.jsonl").write_text(
            "\n".join(json.dumps(r) for r in dev_rows) + "\n", encoding="utf-8"
        )
        (skill_dir / "evals" / "heldout.jsonl").write_text(
            "\n".join(json.dumps(r) for r in held_rows) + "\n", encoding="utf-8"
        )
        return troot

    def test_run_trial_schema_routing_across_modes(self) -> None:
        from p90.cli import main as p90_main
        from p90.runner import run_trial
        from p90.schema import load_jsonl, load_skill, resolve_bare_output_schema

        with tempfile.TemporaryDirectory() as tmp:
            troot = self._make_schema_skill_repo(Path(tmp) / "with_bare", include_bare_schema=True, shape_changing_renderer=True)
            spec = load_skill("demo-schema", troot)
            case = load_jsonl(spec.dev_path)[0]
            seen_calls: list[dict] = []

            def fake_chat(self_obj, model, messages, *, seed=1, temperature=0.1, max_tokens=1024, think=None, response_schema=None, schema_name="result"):
                seen_calls.append({"response_schema": response_schema, "schema_name": schema_name, "think": think})
                from p90.backends import ChatResponse
                if response_schema == spec.manifest["output_schema"]:
                    payload = {"token": case["input"]}
                else:
                    payload = case["expected"]
                return ChatResponse(content=json.dumps(payload), thinking="", tokens_out=10, tokens_in=20, latency_ms=5.0, tok_per_sec=100.0)

            backend = LocalBackend(backend="openai", base_url="http://127.0.0.1:8090")
            with mock.patch.object(LocalBackend, "chat", fake_chat):
                r_bare = run_trial(spec, case, backend, "LFM3-1.7B", mode="bare", seed=1, temperature=0.1, max_tokens=256, max_attempts=3, think=False)
                r_bschema = run_trial(spec, case, backend, "LFM3-1.7B", mode="bare_schema", seed=1, temperature=0.1, max_tokens=256, max_attempts=3, think=False)
                r_dist = run_trial(spec, case, backend, "LFM3-1.7B", mode="distilled", seed=1, temperature=0.1, max_tokens=512, max_attempts=3, think=False)

            self.assertIsNone(seen_calls[0]["response_schema"])
            self.assertEqual(r_bare.attempts, 1)
            self.assertEqual(seen_calls[1]["response_schema"], spec.manifest["bare_output_schema"])
            self.assertNotEqual(seen_calls[1]["response_schema"], spec.manifest["output_schema"])
            self.assertEqual(r_bschema.attempts, 1)
            self.assertTrue(r_bschema.grade_passed)
            self.assertEqual(seen_calls[2]["response_schema"], spec.manifest["output_schema"])
            self.assertEqual(seen_calls[2]["schema_name"], "demo-schema")
            self.assertTrue(r_dist.grade_passed)

            # Skill with shape-changing renderer and NO bare_output_schema skips bare_schema in ablation
            troot_no_bare = self._make_schema_skill_repo(Path(tmp) / "no_bare", include_bare_schema=False, shape_changing_renderer=True)
            spec_no_bare = load_skill("demo-schema", troot_no_bare)
            self.assertIsNone(resolve_bare_output_schema(spec_no_bare.manifest))
            with self.assertRaises(ValueError):
                run_trial(spec_no_bare, case, backend, "LFM3-1.7B", mode="bare_schema", seed=1, temperature=0.1, max_tokens=256, max_attempts=3, think=False)

            called_modes: list[str] = []

            def fake_eval(skill_id, *, mode, **kwargs):
                called_modes.append(mode)
                return {
                    "summary": {
                        "passed": 1,
                        "total": 1,
                        "failures": 0,
                        "zero_failures": True,
                        "pass_rate": 100.0,
                        "avg_attempts": 1.0,
                        "avg_latency_ms": 5.0,
                        "median_tok_per_sec": 100.0,
                    }
                }

            with (
                mock.patch("p90.cli.repo_root", return_value=troot_no_bare),
                mock.patch("p90.cli.evaluate_skill", side_effect=fake_eval),
            ):
                rc = p90_main(["eval", "demo-schema", "--mode", "ablation", "--split", "dev", "--quiet"])
            self.assertEqual(rc, 0)
            self.assertEqual(called_modes, ["bare", "distilled"])

    def test_evaluate_skill_records_full_provenance_and_sampling_fields(self) -> None:
        from p90.backends import ChatResponse, ModelInfo
        from p90.runner import _sha256_file, evaluate_skill
        from p90.schema import load_jsonl, load_skill

        fake_info = ModelInfo(
            model="hf.co/LiquidAI/LFM3-1.7B-GGUF:Q4_K_M",
            backend="openai",
            base_url="http://127.0.0.1:8090",
            parameter_count_b=1.729,
            quantization="Q4_K - Medium",
            disk_size_gb=1.09,
            server_build_info="b5123",
        )

        with tempfile.TemporaryDirectory() as tmp:
            troot_no_gen = self._make_schema_skill_repo(Path(tmp) / "no_gen", include_generator=False)
            troot_with_gen = self._make_schema_skill_repo(Path(tmp) / "with_gen", include_generator=True)
            schema_dev0 = load_jsonl(load_skill("demo-schema", troot_no_gen).dev_path)[0]

            def fake_chat(self_obj, model, messages, *, seed=1, temperature=0.1, max_tokens=1024, think=None, response_schema=None, schema_name="result"):
                content = json.dumps({"token": schema_dev0["input"]}) if response_schema else "feat(http): add retry support on client timeout"
                return ChatResponse(content=content, thinking="", tokens_out=12, tokens_in=24, latency_ms=8.0, tok_per_sec=150.0)

            with (
                mock.patch.object(LocalBackend, "inspect_model", return_value=fake_info),
                mock.patch.object(LocalBackend, "chat", fake_chat),
            ):
                res_git = evaluate_skill(
                    "conventional-commit",
                    mode="distilled",
                    split="dev",
                    seeds=1,
                    limit=1,
                    model="hf.co/LiquidAI/LFM3-1.7B-GGUF:Q4_K_M",
                    backend_name="openai",
                    base_url="http://127.0.0.1:8090",
                    think=False,
                    verbose=False,
                    root=ROOT,
                )
                res = evaluate_skill(
                    "demo-schema",
                    mode="distilled",
                    split="dev",
                    seeds=1,
                    limit=1,
                    model="hf.co/LiquidAI/LFM3-1.7B-GGUF:Q4_K_M",
                    backend_name="openai",
                    base_url="http://127.0.0.1:8090",
                    think=False,
                    verbose=False,
                    root=troot_no_gen,
                )
                res_gen = evaluate_skill(
                    "demo-schema",
                    mode="distilled",
                    split="dev",
                    seeds=1,
                    limit=1,
                    model="hf.co/LiquidAI/LFM3-1.7B-GGUF:Q4_K_M",
                    backend_name="openai",
                    base_url="http://127.0.0.1:8090",
                    think=False,
                    verbose=False,
                    root=troot_with_gen,
                )

            self.assertEqual(res_git["model"]["server_build_info"], "b5123")
            if (ROOT / ".git").exists():
                self.assertRegex(res_git["git_sha"], r"^[0-9a-f]{40}$")
                self.assertEqual(res_git["provenance"]["git_sha"], res_git["git_sha"])
                self.assertIsInstance(res_git["provenance"]["git_dirty"], bool)
            self.assertEqual(res["sampling"]["reasoning_effort"], "none")
            self.assertTrue(res["sampling"]["structured_output"])
            self.assertRegex(res["sampling"]["output_schema_sha256"], r"^[0-9a-f]{64}$")
            prov = res["provenance"]
            for k in ("manifest_sha256", "skill_md_sha256", "renderer_sha256", "checker_sha256", "split_sha256", "skill_bundle_sha256", "harness_sha256"):
                self.assertRegex(prov[k], r"^[0-9a-f]{64}$")
            self.assertIsNone(prov["generator_sha256"])
            expected_gen_sha = _sha256_file(troot_with_gen / "scripts" / "eval_generators" / "demo-schema.py")
            self.assertEqual(res_gen["provenance"]["generator_sha256"], expected_gen_sha)

    def test_scoreboard_renders_constrained_decoding_ablation_section(self) -> None:
        import shutil
        with tempfile.TemporaryDirectory() as tmp:
            troot = Path(tmp) / "repo"
            shutil.copytree(ROOT / "registry", troot / "registry")
            res_dir = troot / "results" / "demo-skill"
            res_dir.mkdir(parents=True)
            base_meta = {
                "skill_id": "demo-skill",
                "domain": "dev-git",
                "split": "heldout",
                "seeds": 3,
                "model": {"model": "hf.co/LiquidAI/LFM3-1.7B-GGUF:Q4_K_M", "disk_size_gb": 1.09},
                "trials": [],
            }
            for mode, passed, rate in [("bare", 0, 0.0), ("bare_schema", 15, 50.0), ("distilled", 30, 100.0)]:
                payload = {
                    **base_meta,
                    "mode": mode,
                    "summary": {
                        "passed": passed,
                        "total": 30,
                        "failures": 30 - passed,
                        "pass_rate": rate,
                        "zero_failures": passed == 30,
                        "avg_attempts": 1.0,
                        "avg_latency_ms": 500.0,
                        "median_tok_per_sec": 120.0,
                    },
                }
                (res_dir / f"heldout_{mode}.json").write_text(json.dumps(payload), encoding="utf-8")

            md = render_scoreboard(troot)
            self.assertIn("## Held-Out A/B Results (Bare vs. Distilled)", md)
            self.assertIn("## Constrained-Decoding Ablation (Bare vs. Bare+Schema vs. Distilled)", md)
            self.assertIn("| `demo-skill` | 0/30 (0.0%) | 15/30 (50.0%) | 30/30 (100.0%) | +50.0 pp | +50.0 pp |", md)
            self.assertIn("+50.0 pp (vs bare+schema)", md)

    def test_fair_delta_parity_between_catalog_and_scoreboard(self) -> None:
        from types import SimpleNamespace
        from p90.catalog import (
            TIER_ROUTED,
            TIER_UNSTRUCTURED,
            bare_has_schema_parity,
            build_catalog,
            classify_skill_tier,
            compute_fair_delta,
        )

        # Direct unit checks for classify_skill_tier, bare_has_schema_parity, compute_fair_delta
        spec_routed = SimpleNamespace(manifest={"output_schema": {"properties": {"handler": {}, "input": {}}}})
        spec_text = SimpleNamespace(manifest={"output_schema": {"properties": {"type": {}, "subject": {}}}})
        self.assertEqual(classify_skill_tier(spec_routed, [{"input": "raw text"}]), TIER_ROUTED)
        self.assertEqual(classify_skill_tier(spec_text, [{"input": '{"k": 1}'}]), TIER_ROUTED)
        self.assertEqual(classify_skill_tier(spec_text, [{"input": "diff --git a/x b/x"}]), TIER_UNSTRUCTURED)

        self.assertFalse(bare_has_schema_parity(TIER_ROUTED, has_bare_schema=False, has_renderer=True))
        self.assertTrue(bare_has_schema_parity(TIER_ROUTED, has_bare_schema=True, has_renderer=True))
        self.assertFalse(bare_has_schema_parity(TIER_UNSTRUCTURED, has_bare_schema=False, has_renderer=True))
        self.assertTrue(bare_has_schema_parity(TIER_UNSTRUCTURED, has_bare_schema=True, has_renderer=True))
        self.assertTrue(bare_has_schema_parity(TIER_UNSTRUCTURED, has_bare_schema=False, has_renderer=False))

        # Routed with bare_schema compares against bare_schema (100 - 80 = +20.0), NOT bare (0%)
        self.assertEqual(
            compute_fair_delta(TIER_ROUTED, has_renderer=True, bare_pass_rate=0.0, bare_schema_pass_rate=80.0, distilled_pass_rate=100.0),
            (True, 20.0, "+20.0 pp (vs bare+schema)"),
        )
        # Routed without bare_schema omits raw delta
        self.assertEqual(
            compute_fair_delta(TIER_ROUTED, has_renderer=True, bare_pass_rate=0.0, bare_schema_pass_rate=None, distilled_pass_rate=100.0),
            (False, None, "n/a (bare lacked tool/schema)"),
        )
        # Unstructured with renderer and no bare_schema omits raw delta; with bare_schema uses bare_schema
        self.assertEqual(
            compute_fair_delta(TIER_UNSTRUCTURED, has_renderer=True, bare_pass_rate=0.0, bare_schema_pass_rate=None, distilled_pass_rate=100.0),
            (False, None, "n/a (bare lacked tool/schema)"),
        )
        self.assertEqual(
            compute_fair_delta(TIER_UNSTRUCTURED, has_renderer=True, bare_pass_rate=0.0, bare_schema_pass_rate=50.0, distilled_pass_rate=100.0),
            (True, 50.0, "+50.0 pp (vs bare+schema)"),
        )
        # Direct non-renderer extraction skill compares distilled vs bare
        self.assertEqual(
            compute_fair_delta(TIER_UNSTRUCTURED, has_renderer=False, bare_pass_rate=40.0, bare_schema_pass_rate=None, distilled_pass_rate=100.0),
            (True, 60.0, "+60.0 pp"),
        )

        # End-to-end parity between build_catalog() and render_scoreboard() on TIER_ROUTED with & without bare_schema
        import shutil
        with tempfile.TemporaryDirectory() as tmp:
            troot = Path(tmp) / "routed_parity"
            (troot / "registry").mkdir(parents=True)
            (troot / "registry" / "tasks.json").write_text(
                json.dumps({"tasks": [{"id": "conventional-commit", "domain": "dev-git", "title": "Commit"}]}),
                encoding="utf-8",
            )
            shutil.copytree(ROOT / "skills" / "conventional-commit", troot / "skills" / "conventional-commit")
            shutil.copytree(ROOT / "results" / "conventional-commit", troot / "results" / "conventional-commit")
            mf_p = troot / "skills" / "conventional-commit" / "manifest.json"
            mf = json.loads(mf_p.read_text(encoding="utf-8"))
            mf["output_schema"] = {"type": "object", "properties": {"handler": {"type": "string"}, "input": {"type": "object"}}}
            mf_p.write_text(json.dumps(mf, indent=2), encoding="utf-8")

            dist_d = json.loads((troot / "results" / "conventional-commit" / "heldout_distilled.json").read_text(encoding="utf-8"))
            bs_trials = []
            for idx, tr in enumerate(dist_d["trials"]):
                passed = idx < 24
                bs_trials.append({**tr, "mode": "bare_schema", "passed": passed, "grade_passed": passed, "runtime_passed": passed})
            bs_d = {
                **dist_d,
                "mode": "bare_schema",
                "trials": bs_trials,
                "summary": {**dist_d["summary"], "passed": 24, "failures": 6, "pass_rate": 80.0, "zero_failures": False},
            }
            bs_p = troot / "results" / "conventional-commit" / "heldout_bare_schema.json"
            bs_p.write_text(json.dumps(bs_d, indent=2), encoding="utf-8")

            cat_bs = build_catalog(troot)
            srec_bs = next(s for s in cat_bs["monorepo_skills"] if s["id"] == "conventional-commit")
            self.assertEqual(srec_bs["tier"], TIER_ROUTED)
            self.assertTrue(srec_bs["bare_has_schema_parity"])
            self.assertEqual(srec_bs["evidence"]["delta_pp"], 20.0)
            md_bs = render_scoreboard(troot)
            self.assertIn("+20.0 pp (vs bare+schema)", md_bs)
            self.assertNotIn("+100.0 pp", md_bs)

            bs_p.unlink()
            cat_nobs = build_catalog(troot)
            srec_nobs = next(s for s in cat_nobs["monorepo_skills"] if s["id"] == "conventional-commit")
            self.assertEqual(srec_nobs["tier"], TIER_ROUTED)
            self.assertFalse(srec_nobs["bare_has_schema_parity"])
            self.assertIsNone(srec_nobs["evidence"]["delta_pp"])
            md_nobs = render_scoreboard(troot)
            self.assertIn("n/a (bare lacked tool/schema)", md_nobs)
            self.assertNotIn("+100.0 pp", md_nobs)

    def test_export_training_jsonl_strictly_dev_only_and_verified(self) -> None:
        from p90.runner import run_checker
        from p90.schema import load_jsonl, load_skill
        from p90.training import export_training_jsonl

        with tempfile.TemporaryDirectory() as tmp:
            troot = self._make_schema_skill_repo(Path(tmp) / "repo_data")
            troot_no_bare = self._make_schema_skill_repo(Path(tmp) / "repo_no_bare", include_bare_schema=False)
            out_root = Path(tmp) / "train_root.jsonl"
            summary_root = export_training_jsonl(["conventional-commit", "invoice-extract"], out_root, root=ROOT)
            self.assertTrue(summary_root["heldout_excluded"])
            self.assertEqual(summary_root["split"], "dev")
            self.assertGreater(summary_root["rlvr_only_count"], 0)
            root_rows = [json.loads(line) for line in out_root.read_text(encoding="utf-8").splitlines() if line.strip()]
            self.assertEqual(len(root_rows), summary_root["records_total"])
            self.assertTrue(any(r["record_type"] == "rlvr" and "messages" not in r for r in root_rows))

            out_path = Path(tmp) / "train_schema.jsonl"
            summary = export_training_jsonl(["demo-schema"], out_path, root=troot)
            self.assertTrue(summary["heldout_excluded"])
            self.assertEqual(summary["split"], "dev")
            raw_text = out_path.read_text(encoding="utf-8")
            self.assertNotIn("HELDOUT_CANARY_9f8e7d", raw_text)
            rows = [json.loads(line) for line in raw_text.splitlines() if line.strip()]
            self.assertEqual(len(rows), summary["records_total"])
            self.assertGreater(summary["sft_ready_count"], 0)

            spec = load_skill("demo-schema", troot)
            heldout_ids = {(spec.manifest["id"], c["id"]) for c in load_jsonl(spec.heldout_path)}
            dev_map = {(spec.manifest["id"], c["id"]): c for c in load_jsonl(spec.dev_path)}

            for rec in rows:
                self.assertEqual(rec["split"], "dev")
                self.assertTrue(rec["heldout_excluded"])
                self.assertNotIn((rec["skill_id"], rec["case_id"]), heldout_ids)
                self.assertEqual(rec["bare_output_schema"], spec.manifest["bare_output_schema"])
                if rec["record_type"] == "sft+rlvr":
                    case = dev_map[(rec["skill_id"], rec["case_id"])]
                    target = rec["messages"][-1]["content"]
                    self.assertTrue(run_checker(spec.checker_path, "grade", case, target).passed)

            out_no_bare = Path(tmp) / "train_no_bare.jsonl"
            export_training_jsonl(["demo-schema"], out_no_bare, root=troot_no_bare)
            no_bare_rows = [json.loads(line) for line in out_no_bare.read_text(encoding="utf-8").splitlines() if line.strip()]
            self.assertTrue(all(r["bare_output_schema"] is None for r in no_bare_rows))

            # Disjointness guard refuses export when heldout content or ID leaks into dev.jsonl
            leaked_row = json.loads(spec.heldout_path.read_text(encoding="utf-8").splitlines()[0])
            spec.dev_path.write_text(spec.dev_path.read_text(encoding="utf-8") + json.dumps(leaked_row) + "\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                export_training_jsonl(["demo-schema"], Path(tmp) / "blocked.jsonl", root=troot)

    def test_evaluate_skill_first_seed_offsets_the_seeds(self) -> None:
        # The factory's confirming dev run (rule 6) starts after the first run's seeds so it does not replay them.
        from p90.backends import ChatResponse, LocalBackend, ModelInfo
        from p90.runner import evaluate_skill

        fake_info = ModelInfo(model="LFM3-1.7B", backend="openai", base_url="http://127.0.0.1:8090", parameter_count_b=1.729,
                              quantization="Q4_K - Medium", disk_size_gb=1.09)
        sent: list[int] = []

        def fake_chat(self_obj, model, messages, *, seed=1, **kw):
            sent.append(seed)
            return ChatResponse(content="{}", thinking="", tokens_out=4, tokens_in=20, latency_ms=2.0, tok_per_sec=100.0)

        with tempfile.TemporaryDirectory() as tmp:
            troot = self._make_schema_skill_repo(Path(tmp))
            with self.assertRaises(ValueError):
                evaluate_skill("demo-schema", mode="distilled", split="heldout", seeds=1, first_seed=2, model="LFM3-1.7B",
                               verbose=False, root=troot)
            with self.assertRaises(ValueError):
                evaluate_skill("demo-schema", mode="distilled", split="dev", seeds=1, first_seed=0, model="LFM3-1.7B",
                               verbose=False, root=troot)
            with (
                mock.patch.object(LocalBackend, "inspect_model", return_value=fake_info),
                mock.patch.object(LocalBackend, "chat", fake_chat),
            ):
                res = evaluate_skill("demo-schema", mode="distilled", split="dev", seeds=2, first_seed=4, limit=1,
                                     model="LFM3-1.7B", backend_name="openai", base_url="http://127.0.0.1:8090",
                                     max_attempts=1, verbose=False, root=troot)
        self.assertEqual([t["seed"] for t in res["trials"]], [4, 5])
        self.assertEqual(sorted(set(sent)), [4, 5])

    def test_evaluate_skill_workers_and_retry_temperature(self) -> None:
        from p90.backends import ChatResponse, LocalBackend, ModelInfo
        from p90.runner import evaluate_skill
        from p90.schema import load_jsonl, load_skill

        fake_info = ModelInfo(
            model="hf.co/LiquidAI/LFM3-1.7B-GGUF:Q4_K_M",
            backend="openai",
            base_url="http://127.0.0.1:8090",
            parameter_count_b=1.729,
            quantization="Q4_K - Medium",
            disk_size_gb=1.09,
        )
        with tempfile.TemporaryDirectory() as tmp:
            troot = self._make_schema_skill_repo(Path(tmp))
            with self.assertRaises(ValueError):
                evaluate_skill("demo-schema", mode="distilled", split="heldout", seeds=1, model="LFM3-1.7B", workers=4, verbose=False, root=troot)

            import threading

            seen_temps: list[float] = []
            retry_lengths: list[int] = []
            lock = threading.Lock()
            spec = load_skill("demo-schema", troot)
            dev_inputs = [c["input"] for c in load_jsonl(spec.dev_path)[:2]]

            def fake_chat(self_obj, model, messages, *, seed=1, temperature=0.1, max_tokens=1024, think=None, response_schema=None, schema_name="result"):
                msg_blob = "\n".join(str(m.get("content", "")) for m in messages)
                with lock:
                    seen_temps.append(temperature)
                    if seed >= 1000:
                        retry_lengths.append(len(messages))
                if "token-dev-1" in msg_blob and seed in {1, 1001}:
                    return ChatResponse(content="{}", thinking="", tokens_out=4, tokens_in=20, latency_ms=2.0, tok_per_sec=100.0)
                for tok in dev_inputs:
                    if tok in msg_blob:
                        return ChatResponse(content=json.dumps({"token": tok}), thinking="", tokens_out=10, tokens_in=20, latency_ms=5.0, tok_per_sec=100.0)
                return ChatResponse(content=json.dumps({"token": dev_inputs[0]}), thinking="", tokens_out=10, tokens_in=20, latency_ms=5.0, tok_per_sec=100.0)

            with (
                mock.patch.object(LocalBackend, "inspect_model", return_value=fake_info),
                mock.patch.object(LocalBackend, "chat", fake_chat),
            ):
                res = evaluate_skill(
                    "demo-schema",
                    mode="distilled",
                    split="dev",
                    seeds=2,
                    limit=2,
                    workers=4,
                    model="hf.co/LiquidAI/LFM3-1.7B-GGUF:Q4_K_M",
                    backend_name="openai",
                    base_url="http://127.0.0.1:8090",
                    think=False,
                    verbose=False,
                    root=troot,
                )

            self.assertEqual(res["sampling"]["workers"], 4)
            self.assertNotIn("retry_temperature_escalation", res["sampling"])
            self.assertEqual([(t["seed"], t["case_id"]) for t in res["trials"]], [
                (1, "demo-dev-01"),
                (1, "demo-dev-02"),
                (2, "demo-dev-01"),
                (2, "demo-dev-02"),
            ])
            self.assertEqual(res["summary"]["passed"], 4)
            self.assertEqual(set(seen_temps), {0.1})
            self.assertEqual(len(seen_temps), 6)
            self.assertEqual(retry_lengths, [4, 4])

    def test_openrouter_backend_auth_and_minimal_reasoning_payload(self) -> None:
        import os
        from p90.backends import LocalBackend, _auth_headers_for_url, _is_openrouter_url

        self.assertTrue(_is_openrouter_url("https://openrouter.ai/api"))
        self.assertTrue(_is_openrouter_url("https://sub.openrouter.ai/api"))
        self.assertFalse(_is_openrouter_url("https://evil-openrouter.ai/api"))
        self.assertFalse(_is_openrouter_url("http://127.0.0.1:8090"))

        with mock.patch.dict(os.environ, {"P90_OPENROUTER_KEY": "test-or-key"}, clear=False):
            hdrs = _auth_headers_for_url("https://openrouter.ai/api")
            self.assertEqual(hdrs.get("Authorization"), "Bearer test-or-key")
            self.assertEqual(_auth_headers_for_url("http://127.0.0.1:8090"), {})

            captured: dict[str, Any] = {}

            def fake_http(url, payload=None, timeout=180, extra_headers=None, retries=0):
                captured["url"] = url
                captured["payload"] = payload
                captured["headers"] = extra_headers
                captured["retries"] = retries
                return {
                    "choices": [{"message": {"content": "{\"ok\":true}", "reasoning": "short"}}],
                    "usage": {"prompt_tokens": 10, "completion_tokens": 20},
                }

            backend = LocalBackend(backend="openai", base_url="https://openrouter.ai/api")
            with mock.patch("p90.backends._http_json", side_effect=fake_http):
                resp = backend.chat(
                    model="liquid/lfm-3-1.7b",
                    messages=[{"role": "user", "content": "hi"}],
                    think=False,
                    response_schema={"type": "object", "properties": {"ok": {"type": "boolean"}}},
                )
            self.assertEqual(resp.content, '{"ok":true}')
            self.assertEqual(resp.thinking, "short")
            self.assertEqual(captured["payload"].get("reasoning"), {"effort": "minimal"})
            self.assertNotIn("reasoning_effort", captured["payload"])
            self.assertNotIn("chat_template_kwargs", captured["payload"])
            self.assertNotIn("strict", captured["payload"]["response_format"]["json_schema"])
            self.assertEqual(captured["headers"].get("Authorization"), "Bearer test-or-key")
            self.assertGreaterEqual(captured["retries"], 1)

    def test_evidence_allows_failed_baseline_reasoning_budget_exhaustion_only(self) -> None:
        from p90.catalog import evidence_reasons

        base_ev = {
            "skill_id": "demo",
            "mode": "bare_schema",
            "split": "heldout",
            "seeds": 1,
            "summary": {"passed": 0, "total": 1, "failures": 1, "pass_rate": 0.0},
            "trials": [{
                "case_id": "c1",
                "seed": 1,
                "mode": "bare_schema",
                "grade_passed": False,
                "tokens_out": 3072,
                "final_output": "",
            }],
        }
        # Failed bare_schema with tokens_out > 0 (exhausted reasoning budget) has NO empty-output reason
        r_ok = evidence_reasons("demo", base_ev, mode="bare_schema", heldout_ids=["c1"], spec=None)
        self.assertFalse(any("empty final_output" in r for r in r_ok), msg=r_ok)

        # Zero tokens_out (broken server) is still rejected
        broken = json.loads(json.dumps(base_ev))
        broken["trials"][0]["tokens_out"] = 0
        r_zero = evidence_reasons("demo", broken, mode="bare_schema", heldout_ids=["c1"], spec=None)
        self.assertTrue(any("empty final_output" in r for r in r_zero), msg=r_zero)

        # Distilled empty final_output is ALWAYS rejected even with tokens_out > 0
        dist_bad = json.loads(json.dumps(base_ev))
        dist_bad["mode"] = "distilled"
        dist_bad["trials"][0]["mode"] = "distilled"
        r_dist = evidence_reasons("demo", dist_bad, mode="distilled", heldout_ids=["c1"], spec=None)
        self.assertTrue(any("empty final_output" in r for r in r_dist), msg=r_dist)


if __name__ == "__main__":
    unittest.main()
