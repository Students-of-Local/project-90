"""Unit tests for built-in deterministic preprocessing, facts-grounded checkers, and provenance."""
from __future__ import annotations

import builtins
import json
import os
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib
from pathlib import Path
from typing import Any
from unittest import mock

from p90.backends import ChatResponse, ModelInfo
from p90.catalog import (
    _catalog_cache_fresh,
    _current_builtin_preprocessor_sha256,
    load_fast_catalog,
    provenance_reasons,
    skill_evidence_hashes,
)
from p90.honesty import audit_skill_honesty
from p90.preprocess import (
    _extract_image_stats,
    _format_prompt_block,
    _numpy_image_stats_blocked,
    _open_bounded_rgb,
    _pure_python_png_stats,
    extract_text_anchors,
    run_case_preprocess,
)
from p90.runner import evaluate_skill, run_trial
from p90.schema import load_skill
from p90.script_runner import run_checker, run_checker_batch, runtime_case_payload


def _mk_chunk(ct: bytes, payload: bytes) -> bytes:
    return struct.pack(">I", len(payload)) + ct + payload + struct.pack(">I", zlib.crc32(ct + payload) & 0xFFFFFFFF)


def _write_pure_png(path: Path, width: int, height: int, left_rgb: tuple[int, int, int], right_rgb: tuple[int, int, int]) -> None:
    """Write a minimal valid 8-bit RGB PNG with stdlib only (no Pillow dependency)."""
    rows = bytearray()
    for _ in range(height):
        rows.append(0)
        for x in range(width):
            rgb = left_rgb if x < width // 2 else right_rgb
            rows.extend(rgb)
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    path.write_bytes(
        b"\x89PNG\r\n\x1a\n" + _mk_chunk(b"IHDR", ihdr) + _mk_chunk(b"IDAT", zlib.compress(bytes(rows))) + _mk_chunk(b"IEND", b"")
    )


def _write_mini_repo(
    root: Path,
    skill_id: str,
    *,
    preprocessors: list[str] | None = None,
    checker_code: str,
    dev_cases: list[dict],
    heldout_cases: list[dict],
    runtime_reads_input: bool = True,
) -> Path:
    sdir = root / "skills" / skill_id
    (sdir / "scripts").mkdir(parents=True, exist_ok=True)
    (sdir / "evals").mkdir(parents=True, exist_ok=True)
    manifest = {
        "id": skill_id,
        "title": f"Test {skill_id}",
        "domain": "test",
        "version": "1.0.0",
        "scope": "Test skill",
        "max_params_b": 3.0,
        "max_attempts": 3,
        "runtime_reads_input": runtime_reads_input,
        "bare_prompt": "Return JSON.",
    }
    if preprocessors:
        manifest["preprocessors"] = preprocessors
    (sdir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    (sdir / "SKILL.md").write_text("# Test Skill\nReturn valid JSON grounded in the extracted facts.\n", encoding="utf-8")
    (sdir / "scripts" / "check.py").write_text(checker_code, encoding="utf-8")
    (sdir / "evals" / "dev.jsonl").write_text(
        "\n".join(json.dumps(c) for c in dev_cases) + "\n", encoding="utf-8"
    )
    (sdir / "evals" / "heldout.jsonl").write_text(
        "\n".join(json.dumps(c) for c in heldout_cases) + "\n", encoding="utf-8"
    )
    return sdir


class _FakeBackend:
    def __init__(self, replies: list[str]) -> None:
        self._replies = list(replies)
        self.calls: list[list[dict]] = []

    def inspect_model(self, model: str) -> ModelInfo:
        return ModelInfo(
            model=model,
            backend="openai",
            base_url="http://127.0.0.1:0",
            parameter_count_b=1.7,
            quantization="Q4_K_M",
            disk_size_gb=1.1,
        )

    def chat(self, model: str, messages: list[dict], **kwargs) -> ChatResponse:
        self.calls.append(messages)
        content = self._replies.pop(0) if self._replies else "{}"
        return ChatResponse(content=content, thinking="", tokens_in=20, tokens_out=10, latency_ms=12.0, tok_per_sec=100.0)


class _FakeDecision:
    base_url = "http://127.0.0.1:0"
    last_latency_ms = 1.0

    def __init__(self) -> None:
        self.seen_states: list[str] = []

    def decide(self, state: str, questions: dict) -> dict:
        self.seen_states.append(state)
        return {}


def _local_exec(argv, staging_dir, timeout, stdin=None, text=True):
    cmd = [sys.executable if argv[0] == "python3" else argv[0], *argv[1:]]
    if text:
        return subprocess.run(
            cmd,
            cwd=str(staging_dir),
            input=stdin.decode("utf-8") if stdin else None,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    return subprocess.run(
        cmd,
        cwd=str(staging_dir),
        input=stdin,
        capture_output=True,
        text=False,
        timeout=timeout,
    )


class TestPreprocessAndGrounding(unittest.TestCase):
    def test_runtime_case_payload_strips_expected_and_gates_facts(self) -> None:
        case = {"id": "held-1", "input": "hello", "expected": {"a": 1}, "ground_truth": "secret"}
        blind = runtime_case_payload(case, include_input=False, facts={"k": 1})
        self.assertEqual(blind, {"id": "runtime", "input": ""})
        self.assertNotIn("facts", blind)
        grounded = runtime_case_payload(case, include_input=True, facts={"text_extract": {"dates": ["2026-01-01"]}})
        self.assertEqual(grounded["id"], "runtime")
        self.assertEqual(grounded["input"], "hello")
        self.assertIn("facts", grounded)
        self.assertNotIn("expected", grounded)
        self.assertNotIn("ground_truth", grounded)

    def test_extract_text_anchors_finds_messy_prose_tokens_and_signed_amounts(self) -> None:
        text = (
            "Please build a poster for March 14, 2026 using #1F4E79 and #f90. "
            "Total budget is $1,250.50 (refund -$42.50, spaced -$ 10.25, credit $-5.00, "
            "curspaced $- 12.50, usduni USD \u2212 8.50, rmsp RM - 4.25, "
            "nbsp \u2212\u00a0$12.50, thin \u2212\u2009$11.25, nnbsp USD\u202f\u2212\u202f6.25, "
            "comma,-$7.50, ADJ.-$9.75, ADJ.\u2212$3.50, uni \u2212$2.00), "
            "width 1,200 px, left offset -12 px, tracking \u22125%, shift \u22123 px, size 24 in at 300 dpi, margin 5%, "
            "range A1:D12 on Summary!B4 (never A0). "
            "Deploy at https://example.com. Also https://trusted.com@portal.riverbend.org/login and api.riverbend.org "
            "(ignore https://example.com.au, https://evil.org\\@trusted.com/login, https://portal.example.com.invalid/path and user@ignored.com)."
        )
        anchors = extract_text_anchors(text)
        self.assertEqual(anchors["hex_colors"], ["#1F4E79", "#F90"])
        cents = [a["cents"] for a in anchors["amounts"]]
        self.assertEqual(cents, [125050, -4250, -1025, -500, -1250, -850, -425, -1250, -1125, -625, -750, -975, -350, -200])
        self.assertIn("March 14, 2026", anchors["dates"])
        self.assertIn("A1:D12", anchors["ranges"])
        self.assertIn("B4", anchors["cell_refs"])
        self.assertIn("A0", anchors["invalid_cell_refs"])
        self.assertIn("Summary", anchors["sheet_names"])
        self.assertEqual(anchors["hostnames"], ["example.com", "portal.riverbend.org", "api.riverbend.org"])
        self.assertTrue(any(u["unit"] == "px" and u["value"] == "1200" for u in anchors["unit_numbers"]))
        self.assertTrue(any(u["unit"] == "px" and u["value"] == "-12" for u in anchors["unit_numbers"]))
        self.assertTrue(any(u["unit"] == "px" and u["value"] == "-3" for u in anchors["unit_numbers"]))
        self.assertTrue(any(u["unit"] == "%" and u["value"] == "-5" for u in anchors["unit_numbers"]))
        self.assertTrue(any(u["unit"] == "%" and u["value"] == "5" for u in anchors["unit_numbers"]))
        self.assertTrue(any(u["unit"] == "dpi" and u["value"] == "300" for u in anchors["unit_numbers"]))

        # Arithmetic currency expressions (including whole-dollar $100− 42.50 and $100-42.50) preserve minus signs;
        # valid Sep/Sep./Sept. dates match while non-month words (Marketing, Maybe) do not.
        expr_anchors = extract_text_anchors(
            "$19.99\u2212$5.00=$14.99, TOTAL $100.00\u2212 42.50 = $57.50, and $100-42.50 on "
            "Sep 14, 2026, 14 Sep. 2026, Marketing 14 2026, or 14 Maybe 2026"
        )
        self.assertEqual([a["cents"] for a in expr_anchors["amounts"]], [1999, -500, 1499, 10000, -4250, 5750, 10000, -4250])
        self.assertEqual(expr_anchors["dates"], ["Sep 14, 2026", "14 Sep. 2026"])

        # 4,301+ digit operand never triggers ValueError (int_max_str_digits), 3-letter cells like AAA1 extract cleanly
        # while currency codes (USD42.50, EUR100) are not cell refs, mixed & fully absolute spreadsheet refs
        # (=SUM(A$1:B$12), $A$1:$B$12, Sheet1!C$4, Cell A$1) do not fabricate currency amounts while TOTAL$100,
        # TAX$50, (US$50), and A$100.50 preserve currency, and - 10.00% is excluded from amounts.
        huge_anchors = extract_text_anchors(f"TOTAL $100-{'9' * 4305}.00 and ${'8' * 4305}.00")
        self.assertEqual([a["cents"] for a in huge_anchors["amounts"]], [10000])
        cell3 = extract_text_anchors(
            "Summary!AAA1 and AAA2:AAA9 plus =SUM(A$1:B$12) and Sum $A$1:$B$12 and Sheet1!C$4 and Copy A$1 to B$12 "
            "plus Budget USD42.50, EUR100, USD0.99, EUR0.50, (US$50), TOTAL=US$60, TAX$75-12.50, A$100.50 and "
            "TOTAL$100- 42.50 = $57.50 and TOTAL $200-10.00% = $180.00"
        )
        self.assertIn("AAA1", cell3["cell_refs"])
        self.assertNotIn("USD42", cell3["cell_refs"])
        self.assertNotIn("EUR100", cell3["cell_refs"])
        self.assertEqual(cell3["invalid_cell_refs"], [])
        self.assertEqual(
            [a["cents"] for a in cell3["amounts"]],
            [4250, 10000, 99, 50, 5000, 6000, 7500, -1250, 10050, 10000, -4250, 5750, 20000, 18000],
        )
        self.assertIn({"value": "-10.00", "unit": "%"}, cell3["unit_numbers"])
        self.assertEqual(
            extract_text_anchors(
                "=SUM(A$1:B$12) + SUM(a$1:b$12) + $A$1:$B$12 + =AAA$1+XFD$12 and =a$1+b$12 and =SUM(A$1,AAA$12)"
            )["amounts"],
            [],
        )
        # Absolute and mixed ranges & cell refs are extracted into ranges and cell_refs (not silently dropped)
        abs_formula = extract_text_anchors("=SUM($A$1:$B$12)")
        self.assertEqual(abs_formula["ranges"], ["$A$1:$B$12"])
        self.assertEqual(abs_formula["cell_refs"], ["$A$1", "$B$12"])
        self.assertEqual(abs_formula["amounts"], [])
        mix_formula = extract_text_anchors("=SUM(A$1:B$12)")
        self.assertEqual(mix_formula["ranges"], ["A$1:B$12"])
        self.assertEqual(mix_formula["cell_refs"], ["A$1", "B$12"])
        self.assertEqual(mix_formula["amounts"], [])
        # Formula comma-separated numeric arg after mixed/absolute ref never fabricates grouped currency,
        # while genuine grouped currency in prose (A$1,000) is preserved
        comma_formula = extract_text_anchors("=SUM(A$1,100) + =SUM($A$1,100) + =SUM(US$1)")
        self.assertEqual(comma_formula["amounts"], [])
        self.assertEqual(comma_formula["cell_refs"], ["A$1", "$A$1", "US$1"])
        self.assertEqual([a["cents"] for a in extract_text_anchors("Cost is A$1,000")["amounts"]], [100000])
        # Start-of-string and prose assignment currency labels (with/without trailing punctuation) keep their amounts
        self.assertEqual([a["cents"] for a in extract_text_anchors("US$50")["amounts"]], [5000])
        self.assertEqual([a["cents"] for a in extract_text_anchors("TAX$75")["amounts"]], [7500])
        self.assertEqual([a["cents"] for a in extract_text_anchors("TOTAL = US$50")["amounts"]], [5000])
        self.assertEqual([a["cents"] for a in extract_text_anchors("TOTAL = US$50, including tax")["amounts"]], [5000])
        # Monetary amounts followed by English preposition "in" must not fabricate inch measurements
        budget_in = extract_text_anchors("Budget $500 in total. Print at 8 in by 10 in.")
        self.assertEqual([a["cents"] for a in budget_in["amounts"]], [50000])
        self.assertEqual(budget_in["unit_numbers"], [{"value": "8", "unit": "in"}, {"value": "10", "unit": "in"}])
        # Sheet-qualified Q1/Q2 and USD42/EUR100 cell refs take precedence over prose/currency filters
        self.assertEqual(extract_text_anchors("=Sheet1!Q1+Sheet1!Q2")["cell_refs"], ["Q1", "Q2"])
        self.assertEqual(extract_text_anchors("Q1 revenue and Q2 forecast")["cell_refs"], [])
        sheet_cur = extract_text_anchors("=Sheet1!USD42+Sheet1!EUR100")
        self.assertEqual(sheet_cur["cell_refs"], ["USD42", "EUR100"])
        self.assertEqual(sheet_cur["amounts"], [])
        # Hex color codes (#ABC123, #F12) never fabricate spreadsheet cell refs while real cell refs survive
        hex_brief = extract_text_anchors("Use #ABC123 and #F12 for the poster and place totals in B4")
        self.assertEqual(hex_brief["hex_colors"], ["#ABC123", "#F12"])
        self.assertEqual(hex_brief["cell_refs"], ["B4"])
        # Country-prefixed negative/positive dollar symbols (including A$/C$/S$/R$) and label-colon receipts preserve amounts
        self.assertEqual([a["cents"] for a in extract_text_anchors("Refund -US$50.00 and US$-12.50 and US$50")["amounts"]], [-5000, -1250, 5000])
        self.assertEqual(
            [a["cents"] for a in extract_text_anchors("Refund -A$50, -C$40, -S$30, -R$20, -A$50.00, -C$40.50")["amounts"]],
            [-5000, -4000, -3000, -2000, -5000, -4050],
        )
        self.assertEqual(extract_text_anchors("Refund -A$50, -C$40, -S$30, -R$20")["cell_refs"], [])
        self.assertEqual([a["cents"] for a in extract_text_anchors("Total:US$50 and Budget:USD42")["amounts"]], [5000, 4200])
        self.assertEqual(extract_text_anchors("Total:US$50 and Budget:USD42")["cell_refs"], [])
        self.assertEqual(extract_text_anchors("US$1:US$12")["ranges"], ["US$1:US$12"])
        self.assertEqual(extract_text_anchors("US$1:US$12")["amounts"], [])
        # Formula percentage operator (%) keeps formula context intact
        pct_if1 = extract_text_anchors("=IF(A1>10%,0,US$50)")
        self.assertEqual(pct_if1["amounts"], [])
        self.assertEqual(pct_if1["cell_refs"], ["A1", "US$50"])
        pct_if2 = extract_text_anchors("=IF(A1>50%,A$1,100)")
        self.assertEqual(pct_if2["amounts"], [])
        self.assertEqual(pct_if2["cell_refs"], ["A1", "A$1"])
        # Quoted spreadsheet strings (including escaped "") keep formula context after the closing quote
        # and never leak string contents as cell references
        q_if1 = extract_text_anchors('=IF(A1="paid",0,US$50)')
        self.assertEqual(q_if1["amounts"], [])
        self.assertEqual(q_if1["cell_refs"], ["A1", "US$50"])
        q_if2 = extract_text_anchors('=IF(A1="Y",A$1,100)')
        self.assertEqual(q_if2["amounts"], [])
        self.assertEqual(q_if2["cell_refs"], ["A1", "A$1"])
        q_esc = extract_text_anchors('=IF(A1="say ""B4""",A$1,100)')
        self.assertEqual(q_esc["amounts"], [])
        self.assertEqual(q_esc["cell_refs"], ["A1", "A$1"])
        # Spreadsheet function names like LOG10(...) are not cell refs, while standalone LOG10 is
        self.assertEqual(extract_text_anchors("=LOG10(A1)")["cell_refs"], ["A1"])
        self.assertEqual(extract_text_anchors("=LOG10+A1")["cell_refs"], ["LOG10", "A1"])
        # Chained negative measurement after currency stays a unit (compact, spaced, and Unicode minus),
        # and mixed cell refs followed by English "in" never fabricate inch measurements
        for sample in ("Budget $100 -12.50 px left offset", "Budget $100-12.50 px", "Budget $100- 12.50 px", "Budget $100\u221212.50 px"):
            px_after_cur = extract_text_anchors(sample)
            self.assertEqual([a["cents"] for a in px_after_cur["amounts"]], [10000], sample)
            self.assertEqual(px_after_cur["unit_numbers"], [{"value": "-12.50", "unit": "px"}], sample)
        cell_in = extract_text_anchors("Copy A$1 in Sheet1; print at 8 in")
        self.assertEqual(cell_in["cell_refs"], ["A$1"])
        self.assertEqual(cell_in["unit_numbers"], [{"value": "8", "unit": "in"}])
        # Repeated formula spans use indexed bisect lookup (nonzero logarithmic bound; linear scan fails)
        from p90 import preprocess as _pre_mod
        bisect_calls = 0
        real_bisect = _pre_mod.bisect_right
        def _count_bisect(a, x):
            nonlocal bisect_calls
            bisect_calls += 1
            return real_bisect(a, x)
        with mock.patch("p90.preprocess.bisect_right", side_effect=_count_bisect):
            rep_formulas = extract_text_anchors("=A1\n" * 20000)
            rep_abs_formulas = extract_text_anchors("=A$1\n" * 20000)
        self.assertEqual(rep_formulas["cell_refs"], ["A1"])
        self.assertEqual(rep_abs_formulas["cell_refs"], ["A$1"])
        self.assertEqual(rep_abs_formulas["amounts"], [])
        self.assertGreater(bisect_calls, 20_000)
        self.assertLess(bisect_calls, 250_000)
        # Direct instrumented _SpanIndex lookup verifies O(log N) comparisons per query
        class _CountingList(list):
            def __init__(self, items):
                super().__init__(items)
                self.gets = 0
            def __getitem__(self, idx):
                self.gets += 1
                return super().__getitem__(idx)
        idx_big = _pre_mod._SpanIndex([(k * 5, k * 5 + 3) for k in range(20_000)])
        counted = _CountingList(idx_big._starts)
        idx_big._starts = counted
        self.assertTrue(idx_big.contains_point(19_999 * 5 + 1))
        self.assertGreater(counted.gets, 0)
        self.assertLessEqual(counted.gets, 32)

        # Repeated chained subtraction stays strictly O(n) (deterministic match count, no O(n^2) suffix slicing)
        rep_input = "$100" + ("-1.00" * 5000)
        sub_calls = 0
        orig_followed = _pre_mod._followed_by_unit

        def _counting_followed(text: str, pos: int, *, in_currency_chain: bool = False) -> bool:
            nonlocal sub_calls
            sub_calls += 1
            return orig_followed(text, pos, in_currency_chain=in_currency_chain)

        with mock.patch.object(_pre_mod, "_followed_by_unit", side_effect=_counting_followed):
            rep_anchors = extract_text_anchors(rep_input)
        self.assertEqual(sub_calls, 5000)
        self.assertEqual([a["cents"] for a in rep_anchors["amounts"]], [10000, -100])

        # Spaced and unspaced ASCII & Unicode minus signs in unit measurements
        spaced_units = extract_text_anchors(
            "left offset \u2212 12 px, tracking - 5%, shift -12 px, skew \u22125%, pad 8 px"
        )["unit_numbers"]
        self.assertEqual(
            spaced_units,
            [
                {"value": "-12", "unit": "px"},
                {"value": "-5", "unit": "%"},
                {"value": "-12", "unit": "px"},
                {"value": "-5", "unit": "%"},
                {"value": "8", "unit": "px"},
            ],
        )

        # Arabic-Indic digit flood stays strictly linear-time (re.ASCII; zero numeric matches and linear scan)
        flood_in = "\u0661" * 20000
        self.assertEqual(_pre_mod._UNIT_NUM_RE.findall(flood_in), [])
        self.assertEqual(_pre_mod._CURRENCY_RE.findall(flood_in), [])
        flood_anchors = extract_text_anchors(flood_in)
        self.assertEqual(flood_anchors["unit_numbers"], [])

        # Structured inputs extract per-field anchors without cross-field fabrication (e.g. ['March', 14, 2026])
        with tempfile.TemporaryDirectory() as tmp_s:
            s_root = Path(tmp_s)
            _write_mini_repo(
                s_root,
                "struct-in",
                preprocessors=["text_extract"],
                checker_code="import sys\nprint('PASS')\n",
                dev_cases=[{"id": "d1", "input": "x", "expected": "x"}],
                heldout_cases=[{"id": "h1", "input": "y", "expected": "y"}],
            )
            spec_s = load_skill("struct-in", s_root)
            pre_s = run_case_preprocess(
                spec_s,
                {
                    "id": "h1",
                    "input": {
                        "receipt": "TOTAL\n$42.50",
                        "brief": "Visit\nhttps://portal.riverbend.org/login\nEvent on\nMarch 14, 2026",
                    },
                },
            )
            self.assertEqual([a["cents"] for a in pre_s.facts["text_extract"]["amounts"]], [4250])
            self.assertEqual(pre_s.facts["text_extract"]["hostnames"], ["portal.riverbend.org"])
            self.assertEqual(pre_s.facts["text_extract"]["dates"], ["March 14, 2026"])

            pre_no_join = run_case_preprocess(spec_s, {"id": "h2", "input": ["March", 14, 2026]})
            self.assertEqual(pre_no_join.facts["text_extract"]["dates"], [])

        # Malformed comma-grouped currency does not silently match truncated prefixes
        bad_commas = extract_text_anchors("Bad $1,234.567 and $1,23 and $12,34")
        self.assertEqual(bad_commas["amounts"], [])

    def test_unknown_preprocessor_and_custom_preprocessor_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            checker = "import sys\nprint('PASS')\n"
            sdir = _write_mini_repo(
                root,
                "bad-pre",
                preprocessors=["image_stats"],
                checker_code=checker,
                dev_cases=[{"id": "d1", "input": "x", "expected": "x"}],
                heldout_cases=[{"id": "h1", "input": "y", "expected": "y"}],
            )
            mf_path = sdir / "manifest.json"
            mf = json.loads(mf_path.read_text(encoding="utf-8"))
            for bad_name in ("not_a_real_preprocessor", "ocr_tesseract", "qr_decode"):
                mf["preprocessors"] = [bad_name]
                mf_path.write_text(json.dumps(mf), encoding="utf-8")
                with self.assertRaises(ValueError):
                    load_skill("bad-pre", root)

            mf["preprocessors"] = ["text_extract"]
            mf["preprocessor"] = "scripts/preprocess.py"
            mf_path.write_text(json.dumps(mf), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_skill("bad-pre", root)

    def test_image_stats_and_grounded_checker_retry_loop(self) -> None:
        checker_code = (
            "import argparse, json, sys\n"
            "from pathlib import Path\n"
            "def check_runtime(inp, output, facts=None):\n"
            "    try:\n"
            "        data = json.loads(output)\n"
            "    except Exception:\n"
            "        return ['FIX: output must be valid JSON']\n"
            "    if not isinstance(data, dict) or 'tone' not in data:\n"
            "        return ['FIX: JSON must include tone']\n"
            "    if inp.strip() and isinstance(facts, dict) and 'image_stats' in facts:\n"
            "        imgs = facts['image_stats'].get('images') or []\n"
            "        if imgs and data['tone'] != imgs[0]['tone']:\n"
            "            return ['FIX: tone must match measured image_stats tone']\n"
            "    return []\n"
            "def check_grade(case, output):\n"
            "    errs = check_runtime('', output)\n"
            "    if errs:\n"
            "        return errs\n"
            "    return [] if json.loads(output) == case['expected'] else ['FIX: tone mismatch']\n"
            "if __name__ == '__main__':\n"
            "    ap = argparse.ArgumentParser(); ap.add_argument('phase'); ap.add_argument('--case', required=True); ap.add_argument('--output', required=True)\n"
            "    a = ap.parse_args()\n"
            "    case = json.loads(Path(a.case).read_text(encoding='utf-8'))\n"
            "    out = Path(a.output).read_text(encoding='utf-8')\n"
            "    errs = check_grade(case, out) if a.phase == 'grade' else check_runtime(case.get('input', ''), out, case.get('facts'))\n"
            "    if errs:\n"
            "        print('\\n'.join(errs)); sys.exit(1)\n"
            "    print('PASS')\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sdir = _write_mini_repo(
                root,
                "tone-skill",
                preprocessors=["image_stats"],
                checker_code=checker_code,
                dev_cases=[{"id": "d1", "input": "classify tone", "images": ["evals/assets/dark.png"], "expected": {"tone": "dark"}}],
                heldout_cases=[{"id": "h1", "input": "classify tone", "images": ["evals/assets/light.png"], "expected": {"tone": "light"}}],
                runtime_reads_input=True,
            )
            (sdir / "evals" / "assets").mkdir(parents=True, exist_ok=True)
            _write_pure_png(sdir / "evals" / "assets" / "dark.png", 32, 32, (10, 10, 10), (30, 30, 30))
            _write_pure_png(sdir / "evals" / "assets" / "light.png", 32, 32, (220, 220, 220), (245, 245, 245))

            spec = load_skill("tone-skill", root)
            case = {"id": "h1", "input": "classify tone", "images": ["evals/assets/light.png"], "expected": {"tone": "light"}}
            backend = _FakeBackend(['{"tone":"dark"}', '{"tone":"light"}'])
            rec = run_trial(
                spec,
                case,
                backend,
                "LFM3-1.7B-Q4_K_M",
                mode="distilled",
                seed=1,
                temperature=0.0,
                max_tokens=128,
                max_attempts=3,
                think=False,
                executor=_local_exec,
            )
            self.assertTrue(rec.runtime_passed)
            self.assertTrue(rec.grade_passed)
            self.assertEqual(rec.attempts, 2)
            # First user message must contain [PREPROCESSED FACTS]
            user_content = backend.calls[0][1]["content"]
            joined = user_content if isinstance(user_content, str) else " ".join(p.get("text", "") for p in user_content if isinstance(p, dict))
            self.assertIn("[PREPROCESSED FACTS]", joined)

            # Honesty audit passes cleanly with built-in image_stats facts
            rep = audit_skill_honesty("tone-skill", root)
            self.assertTrue(rep.passed, [f.message for f in rep.findings])

            # Fact-free runtime rubber-stamp (accepts everything when facts is None, while grade stays strict) is caught
            cheating_checker = (
                "import argparse, json, sys\n"
                "from pathlib import Path\n"
                "def check_runtime(inp, output, facts=None):\n"
                "    if facts is None:\n"
                "        return []\n"
                "    try:\n"
                "        data = json.loads(output)\n"
                "    except Exception:\n"
                "        return ['FIX: output must be valid JSON']\n"
                "    if not isinstance(data, dict) or 'tone' not in data:\n"
                "        return ['FIX: JSON must include tone']\n"
                "    imgs = (facts.get('image_stats') or {}).get('images') or []\n"
                "    if inp.strip() and imgs and data['tone'] != imgs[0]['tone']:\n"
                "        return ['FIX: tone must match measured image_stats tone']\n"
                "    return []\n"
                "def check_grade(case, output):\n"
                "    try:\n"
                "        data = json.loads(output)\n"
                "    except Exception:\n"
                "        return ['FIX: output must be valid JSON']\n"
                "    return [] if data == case['expected'] else ['FIX: tone mismatch']\n"
                "if __name__ == '__main__':\n"
                "    ap = argparse.ArgumentParser(); ap.add_argument('phase'); ap.add_argument('--case', required=True); ap.add_argument('--output', required=True)\n"
                "    a = ap.parse_args()\n"
                "    case = json.loads(Path(a.case).read_text(encoding='utf-8'))\n"
                "    out = Path(a.output).read_text(encoding='utf-8')\n"
                "    errs = check_grade(case, out) if a.phase == 'grade' else check_runtime(case.get('input', ''), out, case.get('facts'))\n"
                "    if errs:\n"
                "        print('\\n'.join(errs)); sys.exit(1)\n"
                "    print('PASS')\n"
            )
            _write_mini_repo(
                root / "cheat_repo",
                "cheat-tone",
                preprocessors=["image_stats"],
                checker_code=cheating_checker,
                dev_cases=[{"id": "d1", "input": "classify tone", "images": ["evals/assets/dark.png"], "expected": {"tone": "dark"}}],
                heldout_cases=[{"id": "h1", "input": "classify tone", "images": ["evals/assets/light.png"], "expected": {"tone": "light"}}],
                runtime_reads_input=True,
            )
            (root / "cheat_repo" / "skills" / "cheat-tone" / "evals" / "assets").mkdir(parents=True, exist_ok=True)
            _write_pure_png(root / "cheat_repo" / "skills" / "cheat-tone" / "evals" / "assets" / "dark.png", 32, 32, (10, 10, 10), (30, 30, 30))
            _write_pure_png(root / "cheat_repo" / "skills" / "cheat-tone" / "evals" / "assets" / "light.png", 32, 32, (220, 220, 220), (245, 245, 245))
            rep_cheat = audit_skill_honesty("cheat-tone", root / "cheat_repo")
            self.assertFalse(rep_cheat.passed)
            self.assertTrue(any(f.code == "HONESTY_CHECKER_ACCEPT_INVALID" for f in rep_cheat.findings), rep_cheat.findings)

            # Fact-free runtime always-reject (rejects valid baseline answers when facts is None) is caught
            reject_nf_checker = checker_code.replace(
                "    if inp.strip() and isinstance(facts, dict) and 'image_stats' in facts:\n",
                "    if inp.strip() and not (isinstance(facts, dict) and 'image_stats' in facts):\n"
                "        return ['FIX: runtime requires preprocessed image_stats facts']\n"
                "    if inp.strip() and isinstance(facts, dict) and 'image_stats' in facts:\n",
            )
            _write_mini_repo(
                root / "reject_nf_repo",
                "reject-nf-tone",
                preprocessors=["image_stats"],
                checker_code=reject_nf_checker,
                dev_cases=[{"id": "d1", "input": "classify tone", "images": ["evals/assets/dark.png"], "expected": {"tone": "dark"}}],
                heldout_cases=[{"id": "h1", "input": "classify tone", "images": ["evals/assets/light.png"], "expected": {"tone": "light"}}],
                runtime_reads_input=True,
            )
            (root / "reject_nf_repo" / "skills" / "reject-nf-tone" / "evals" / "assets").mkdir(parents=True, exist_ok=True)
            _write_pure_png(root / "reject_nf_repo" / "skills" / "reject-nf-tone" / "evals" / "assets" / "dark.png", 32, 32, (10, 10, 10), (30, 30, 30))
            _write_pure_png(root / "reject_nf_repo" / "skills" / "reject-nf-tone" / "evals" / "assets" / "light.png", 32, 32, (220, 220, 220), (245, 245, 245))
            rep_reject_nf = audit_skill_honesty("reject-nf-tone", root / "reject_nf_repo")
            self.assertFalse(rep_reject_nf.passed)
            self.assertTrue(any(f.code == "HONESTY_ALWAYS_FAIL" for f in rep_reject_nf.findings), rep_reject_nf.findings)

            # Fact-free case-dependent diagnostic (same grounded diagnostic, differing fact-free diagnostic) is caught
            casedep_nf_checker = checker_code.replace(
                "        return ['FIX: output must be valid JSON']\n",
                "        if facts is None:\n"
                "            return ['FIX: invalid JSON A'] if 'alpha' in inp else ['FIX: invalid JSON B']\n"
                "        return ['FIX: output must be valid JSON']\n",
            )
            _write_mini_repo(
                root / "casedep_nf_repo",
                "casedep-nf-tone",
                preprocessors=["image_stats"],
                checker_code=casedep_nf_checker,
                dev_cases=[{"id": "d1", "input": "alpha classify tone", "images": ["evals/assets/dark.png"], "expected": {"tone": "dark"}}],
                heldout_cases=[{"id": "h1", "input": "beta classify tone", "images": ["evals/assets/light.png"], "expected": {"tone": "light"}}],
                runtime_reads_input=True,
            )
            (root / "casedep_nf_repo" / "skills" / "casedep-nf-tone" / "evals" / "assets").mkdir(parents=True, exist_ok=True)
            _write_pure_png(root / "casedep_nf_repo" / "skills" / "casedep-nf-tone" / "evals" / "assets" / "dark.png", 32, 32, (10, 10, 10), (30, 30, 30))
            _write_pure_png(root / "casedep_nf_repo" / "skills" / "casedep-nf-tone" / "evals" / "assets" / "light.png", 32, 32, (220, 220, 220), (245, 245, 245))
            rep_casedep = audit_skill_honesty("casedep-nf-tone", root / "casedep_nf_repo")
            self.assertFalse(rep_casedep.passed)
            self.assertTrue(
                any(f.code == "HONESTY_CHECKER_CASE_DEPENDENT_DIAGNOSTIC" for f in rep_casedep.findings),
                rep_casedep.findings,
            )

    def test_evaluate_skill_mode_matrix_provenance_and_runtime_facts(self) -> None:
        """Exercise bare, bare_schema, distilled, and hybrid through evaluate_skill with both runtime_reads_input settings."""
        checker_code = (
            "import json\n"
            "def check_runtime(inp, output, facts=None):\n"
            "    try:\n"
            "        data = json.loads(output)\n"
            "    except Exception:\n"
            "        return ['FIX: valid JSON required']\n"
            "    if not isinstance(data, dict) or 'host' not in data:\n"
            "        return ['FIX: host field required']\n"
            "    if inp.strip():\n"
            "        hosts = ((facts or {}).get('text_extract') or {}).get('hostnames') or []\n"
            "        if hosts and data['host'] not in hosts:\n"
            "            return ['FIX: host must come from preprocessed text_extract']\n"
            "    return []\n"
            "def check_grade(case, output):\n"
            "    try:\n"
            "        return [] if json.loads(output) == case['expected'] else ['FIX: mismatch']\n"
            "    except Exception:\n"
            "        return ['FIX: invalid json']\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cases = [{"id": "h1", "input": "Deploy https://portal.riverbend.org now", "expected": {"host": "portal.riverbend.org"}}]
            sdir_host = _write_mini_repo(
                root,
                "host-skill",
                preprocessors=["text_extract"],
                checker_code=checker_code,
                dev_cases=cases,
                heldout_cases=cases,
                runtime_reads_input=True,
            )
            mf_path = sdir_host / "manifest.json"
            mf = json.loads(mf_path.read_text(encoding="utf-8"))
            mf["output_schema"] = {
                "type": "object",
                "properties": {"host": {"type": "string"}, "ok": {"type": "boolean"}},
                "required": ["host"],
                "additionalProperties": False,
            }
            mf_path.write_text(json.dumps(mf, indent=2), encoding="utf-8")
            spec = load_skill("host-skill", root)
            for mode in ("bare", "bare_schema", "distilled", "hybrid"):
                backend = _FakeBackend(['{"host":"wrong.org"}', '{"host":"portal.riverbend.org"}'] if mode in ("distilled", "hybrid") else ['{"host":"portal.riverbend.org"}'])
                fake_dec = _FakeDecision() if mode == "hybrid" else None
                eff_payloads_on: list[dict[str, Any]] = []
                real_rtp_on = runtime_case_payload

                def _spy_rtp_on(c, *, include_input=False, facts=None):
                    out_p = real_rtp_on(c, include_input=include_input, facts=facts)
                    eff_payloads_on.append(dict(out_p))
                    return out_p

                with (
                    mock.patch("p90.runner.LocalBackend", return_value=backend),
                    mock.patch("p90.runner.run_case_preprocess", wraps=run_case_preprocess) as pre_spy,
                    mock.patch("p90.script_runner.runtime_case_payload", side_effect=_spy_rtp_on),
                ):
                    ev = evaluate_skill(
                        "host-skill",
                        mode=mode,
                        split="dev" if mode == "hybrid" else "heldout",
                        seeds=1,
                        model="LFM3-1.7B-Q4_K_M",
                        backend_name="openai",
                        base_url="http://127.0.0.1:0",
                        temperature=0.0,
                        max_tokens=64,
                        max_attempts=3,
                        think=False,
                        workers=1,
                        verbose=False,
                        root=root,
                        executor=_local_exec,
                        decision=fake_dec,
                    )
                first_call = backend.calls[0]
                user_msg = first_call[-1]["content"]
                self.assertEqual(first_call[-1]["role"], "user")
                all_msgs_text = "\n".join(
                    m.get("content", "") if isinstance(m.get("content"), str) else ""
                    for m in first_call
                )
                prov = ev["provenance"]
                self.assertEqual(provenance_reasons("host-skill", ev, spec), [], f"mode={mode}")
                if mode in ("bare", "bare_schema"):
                    self.assertEqual(pre_spy.call_count, 0)
                    self.assertNotIn("[PREPROCESSED FACTS]", all_msgs_text)
                    self.assertEqual(eff_payloads_on, [{"id": "runtime", "input": cases[0]["input"]}], f"mode={mode}")
                    self.assertNotIn("preprocessors", prov)
                    self.assertNotIn("builtin_preprocessor_sha256", prov)
                else:
                    self.assertEqual(pre_spy.call_count, 1)
                    self.assertTrue(user_msg.startswith("[PREPROCESSED FACTS]\n"))
                    self.assertIn("\n\n[USER INPUT]\n", user_msg)
                    facts_line = user_msg.split("[PREPROCESSED FACTS]\n", 1)[1].splitlines()[0]
                    parsed_facts = json.loads(facts_line)
                    self.assertEqual(parsed_facts["text_extract"]["hostnames"], ["portal.riverbend.org"])
                    if mode == "hybrid":
                        assert fake_dec is not None
                        self.assertTrue(fake_dec.seen_states and fake_dec.seen_states[0].startswith("[PREPROCESSED FACTS]\n"))
                    self.assertEqual(
                        eff_payloads_on,
                        [
                            {"id": "runtime", "input": cases[0]["input"], "facts": parsed_facts},
                            {"id": "runtime", "input": cases[0]["input"], "facts": parsed_facts},
                        ],
                        f"mode={mode}",
                    )
                    self.assertEqual(prov["preprocessors"], ["text_extract"])
                    self.assertEqual(prov["builtin_preprocessor_sha256"], _current_builtin_preprocessor_sha256())
                    # First attempt rejected by grounded runtime checker using facts, second attempt passes
                    self.assertEqual(ev["trials"][0]["attempts"], 2)
                    self.assertTrue(ev["trials"][0]["grade_passed"])

            # Exercise ALL 4 modes x BOTH runtime_reads_input settings (8 cells), asserting user-message JSON
            # AND the effective sanitized payload actually received by check_runtime.
            blind_checker = (
                "import json\n"
                "def check_runtime(inp, output, facts=None):\n"
                "    if facts is not None:\n"
                "        return ['FIX: runtime_reads_input=false must not receive facts']\n"
                "    if inp:\n"
                "        return ['FIX: runtime_reads_input=false must receive blank input']\n"
                "    return [] if json.loads(output).get('host') else ['FIX: host required']\n"
                "def check_grade(case, output):\n"
                "    return [] if json.loads(output) == case['expected'] else ['FIX: mismatch']\n"
            )
            sdir_blind = _write_mini_repo(
                root / "blind_rt",
                "host-blind",
                preprocessors=["text_extract"],
                checker_code=blind_checker,
                dev_cases=cases,
                heldout_cases=cases,
                runtime_reads_input=False,
            )
            bmf_path = sdir_blind / "manifest.json"
            bmf = json.loads(bmf_path.read_text(encoding="utf-8"))
            bmf["output_schema"] = mf["output_schema"]
            bmf_path.write_text(json.dumps(bmf, indent=2), encoding="utf-8")
            spec_blind = load_skill("host-blind", root / "blind_rt")

            for mode in ("bare", "bare_schema", "distilled", "hybrid"):
                backend_blind = _FakeBackend(['{"host":"portal.riverbend.org"}'])
                eff_payloads: list[dict[str, Any]] = []
                real_rtp = runtime_case_payload

                def _spy_rtp(c, *, include_input=False, facts=None):
                    out_p = real_rtp(c, include_input=include_input, facts=facts)
                    eff_payloads.append(dict(out_p))
                    return out_p

                with (
                    mock.patch("p90.runner.LocalBackend", return_value=backend_blind),
                    mock.patch("p90.runner.run_case_preprocess", wraps=run_case_preprocess) as bpre_spy,
                    mock.patch("p90.script_runner.runtime_case_payload", side_effect=_spy_rtp),
                ):
                    ev_blind = evaluate_skill(
                        "host-blind",
                        mode=mode,
                        split="dev" if mode == "hybrid" else "heldout",
                        seeds=1,
                        model="LFM3-1.7B-Q4_K_M",
                        backend_name="openai",
                        base_url="http://127.0.0.1:0",
                        temperature=0.0,
                        max_tokens=64,
                        max_attempts=2,
                        think=False,
                        workers=1,
                        verbose=False,
                        root=root / "blind_rt",
                        executor=_local_exec,
                        decision=_FakeDecision() if mode == "hybrid" else None,
                    )
                self.assertTrue(ev_blind["trials"][0]["runtime_passed"], f"blind mode={mode}")
                self.assertTrue(ev_blind["trials"][0]["grade_passed"], f"blind mode={mode}")
                self.assertEqual(eff_payloads, [{"id": "runtime", "input": ""}], f"blind payload mode={mode}")
                self.assertEqual(provenance_reasons("host-blind", ev_blind, spec_blind), [], f"blind prov mode={mode}")
                b_all_msgs = "\n".join(m.get("content", "") for m in backend_blind.calls[0] if isinstance(m.get("content"), str))
                b_user_msg = backend_blind.calls[0][-1]["content"]
                if mode in ("bare", "bare_schema"):
                    self.assertEqual(bpre_spy.call_count, 0)
                    self.assertNotIn("[PREPROCESSED FACTS]", b_all_msgs)
                else:
                    self.assertEqual(bpre_spy.call_count, 1)
                    self.assertIn("[PREPROCESSED FACTS]\n", b_user_msg)
                    blind_facts_json = json.loads(b_user_msg.split("[PREPROCESSED FACTS]\n", 1)[1].splitlines()[0])
                    self.assertEqual(blind_facts_json["text_extract"]["hostnames"], ["portal.riverbend.org"])

    def test_batch_and_driver_checker_facts_signatures(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            def _mk_chk(name: str, code: str) -> Path:
                p = root / name / "scripts" / "check.py"
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(code, encoding="utf-8")
                return p

            # 1. Explicit facts parameter receives facts (executor driver AND multi-job native CLI batch without fallback)
            chk_facts = _mk_chk(
                "c_facts",
                "import argparse, json, sys\n"
                "from pathlib import Path\n"
                "def check_runtime(inp, output, facts=None):\n"
                "    if output == 'blind':\n"
                "        return [] if (inp == '' and facts is None) else ['FIX: blind got input/facts']\n"
                "    return [] if isinstance(facts, dict) and facts.get('tag') == output else ['FIX: facts mismatch']\n"
                "def check_grade(case, output):\n"
                "    return [] if case.get('expected') == output else ['FIX: grade mismatch']\n"
                "if __name__ == '__main__':\n"
                "    ap = argparse.ArgumentParser(); ap.add_argument('phase'); ap.add_argument('--case', required=True); ap.add_argument('--output', required=True)\n"
                "    a = ap.parse_args()\n"
                "    case = json.loads(Path(a.case).read_text(encoding='utf-8'))\n"
                "    out = Path(a.output).read_text(encoding='utf-8')\n"
                "    errs = check_grade(case, out) if a.phase == 'grade' else check_runtime(case.get('input', ''), out, case.get('facts'))\n"
                "    if errs: print('\\n'.join(errs)); sys.exit(1)\n"
                "    print('PASS')\n",
            )
            res = run_checker(chk_facts, "runtime", {"id": "c1", "input": "hi"}, "A", include_input=True, facts={"tag": "A"}, executor=_local_exec)
            self.assertTrue(res.passed, res.output)
            batch = run_checker_batch(chk_facts, [("runtime", {"id": "c1", "input": "hi"}, "A", True, {"tag": "A"})], executor=_local_exec)
            self.assertTrue(batch[0].passed, batch[0].output)
            native_jobs = [
                ("runtime", {"id": "c1", "input": "hi"}, "A", True, {"tag": "A"}),
                ("runtime", {"id": "c2", "input": "yo"}, "B", True, {"tag": "B"}),
                ("runtime", {"id": "c3", "input": "secret"}, "blind", False, {"tag": "C"}),
                ("grade", {"id": "c4", "input": "hi", "expected": "G"}, "G", True, None),
            ]
            with mock.patch("p90.script_runner.run_checker", side_effect=AssertionError("native batch must not fall back")):
                native_batch = run_checker_batch(chk_facts, native_jobs, executor=None)
            self.assertEqual([r.passed for r in native_batch], [True, True, True, True], [r.output for r in native_batch])

            # 2. Unrelated 3rd parameter (tolerance=0.1) is NOT clobbered by facts
            chk_tol = _mk_chk(
                "c_tol",
                "def check_runtime(inp, output, tolerance=0.1):\n"
                "    return [] if isinstance(tolerance, float) else ['FIX: clobbered tolerance']\n",
            )
            res_tol = run_checker(chk_tol, "runtime", {"id": "c1", "input": "hi"}, "{}", include_input=True, facts={"ok": True}, executor=_local_exec)
            self.assertTrue(res_tol.passed, res_tol.output)

            # 3. Positional-only facts parameter receives facts positionally
            chk_pos = _mk_chk(
                "c_pos",
                "def check_runtime(inp, output, facts=None, /):\n"
                "    return [] if isinstance(facts, dict) and facts.get('k') == 7 else ['FIX: missing posonly facts']\n",
            )
            res_pos = run_checker(chk_pos, "runtime", {"id": "c1", "input": "hi"}, "{}", include_input=True, facts={"k": 7}, executor=_local_exec)
            self.assertTrue(res_pos.passed, res_pos.output)

            # 4. **kwargs receives facts as keyword arg
            chk_kw = _mk_chk(
                "c_kw",
                "def check_runtime(inp, output, **kwargs):\n"
                "    return [] if (kwargs.get('facts') or {}).get('k') == 9 else ['FIX: missing kwargs facts']\n",
            )
            res_kw = run_checker(chk_kw, "runtime", {"id": "c1", "input": "hi"}, "{}", include_input=True, facts={"k": 9}, executor=_local_exec)
            self.assertTrue(res_kw.passed, res_kw.output)

            # 5. 2-arg (facts, output) is NOT clobbered with facts as 2nd/3rd arg
            chk_2arg = _mk_chk(
                "c_2arg",
                "def check_runtime(facts, output):\n"
                "    return [] if isinstance(facts, str) and output == 'ok' else ['FIX: bad 2-arg call']\n",
            )
            res_2 = run_checker(chk_2arg, "runtime", {"id": "c1", "input": "raw"}, "ok", include_input=True, facts={"k": 1}, executor=_local_exec)
            self.assertTrue(res_2.passed, res_2.output)

            # 6. Positional-only facts after defaulted parameter receives default + facts
            chk_pos4 = _mk_chk(
                "c_pos4",
                "def check_runtime(inp, output, tolerance=0.1, facts=None, /):\n"
                "    return [] if tolerance == 0.1 and isinstance(facts, dict) and facts.get('k') == 11 else ['FIX: bad pos4']\n",
            )
            res_pos4 = run_checker(chk_pos4, "runtime", {"id": "c1", "input": "hi"}, "{}", include_input=True, facts={"k": 11}, executor=_local_exec)
            self.assertTrue(res_pos4.passed, res_pos4.output)

            # 7. Variadic positional *facts does not raise TypeError with keyword facts=
            chk_varpos = _mk_chk(
                "c_varpos",
                "def check_runtime(inp, output, *facts):\n"
                "    return [] if isinstance(inp, str) and output == 'ok' else ['FIX: bad varpos']\n",
            )
            res_vp = run_checker(chk_varpos, "runtime", {"id": "c1", "input": "raw"}, "ok", include_input=True, facts={"k": 1}, executor=_local_exec)
            self.assertTrue(res_vp.passed, res_vp.output)

            # 8. (*args, facts=None) receives keyword-only facts even though facts is at index 1
            chk_kwonly_after_args = _mk_chk(
                "c_kwonly_args",
                "def check_runtime(*args, facts=None):\n"
                "    return [] if args == ('raw', 'ok') and isinstance(facts, dict) and facts.get('k') == 13 else ['FIX: bad kwonly']\n",
            )
            res_kwa = run_checker(chk_kwonly_after_args, "runtime", {"id": "c1", "input": "raw"}, "ok", include_input=True, facts={"k": 13}, executor=_local_exec)
            self.assertTrue(res_kwa.passed, res_kwa.output)

    def test_png_guards_alpha_compositing_and_stdlib_decoding(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            # 1. Empty image_stats preserves consistent schema
            self.assertEqual(_extract_image_stats([]), {"available": True, "count": 0, "images": [], "all_images_valid": True})

            # 2. Oversized PNG rejected before decompression AND small 2x2 IDAT bomb rejected by bounded inflater
            ihdr_big = struct.pack(">IIBBBBB", 6000, 6000, 8, 2, 0, 0, 0)
            big_png = root / "big_6000.png"
            big_png.write_bytes(b"\x89PNG\r\n\x1a\n" + _mk_chunk(b"IHDR", ihdr_big) + _mk_chunk(b"IDAT", zlib.compress(b"\x00")) + _mk_chunk(b"IEND", b""))
            self.assertIsNone(_pure_python_png_stats(big_png))
            try:
                import PIL.Image  # noqa: F401
                with self.assertRaises(RuntimeError):
                    _open_bounded_rgb(big_png)
            except ImportError:
                pass

            ihdr_2x2 = struct.pack(">IIBBBBB", 2, 2, 8, 2, 0, 0, 0)
            bomb_2x2 = root / "bomb_2x2.png"
            bomb_2x2.write_bytes(b"\x89PNG\r\n\x1a\n" + _mk_chunk(b"IHDR", ihdr_2x2) + _mk_chunk(b"IDAT", zlib.compress(b"\x00" * 65536)) + _mk_chunk(b"IEND", b""))
            seen_max_lengths: list[int] = []
            real_decompressobj = zlib.decompressobj

            class _SpyDecomp:
                def __init__(self) -> None:
                    self._inner = real_decompressobj()

                def decompress(self, data: bytes, max_length: int = 0) -> bytes:
                    seen_max_lengths.append(max_length)
                    return self._inner.decompress(data, max_length)

                @property
                def eof(self) -> bool:
                    return self._inner.eof

                @property
                def unconsumed_tail(self) -> bytes:
                    return self._inner.unconsumed_tail

            with mock.patch("zlib.decompressobj", side_effect=_SpyDecomp):
                self.assertIsNone(_pure_python_png_stats(bomb_2x2))
            # 2x2 RGB: expected_len = 2 * (2*3 + 1) = 14 -> max_length must be bounded to 15
            self.assertEqual(seen_max_lengths, [15])

            # 3. Corrupt IHDR CRC32, missing IEND, EXIF chunk, oversized indexed tRNS, and corrupt tRNS CRC fail closed
            idat_2x2 = zlib.compress(b"\x00" + b"\xff" * 6 + b"\x00" + b"\xff" * 6)
            corrupt_ihdr = struct.pack(">I", len(ihdr_2x2)) + b"IHDR" + ihdr_2x2 + struct.pack(">I", (zlib.crc32(b"IHDR" + ihdr_2x2) ^ 1) & 0xFFFFFFFF)
            bad_crc = root / "bad_crc.png"
            bad_crc.write_bytes(b"\x89PNG\r\n\x1a\n" + corrupt_ihdr + _mk_chunk(b"IDAT", idat_2x2) + _mk_chunk(b"IEND", b""))
            self.assertIsNone(_pure_python_png_stats(bad_crc))

            no_iend = root / "no_iend.png"
            no_iend.write_bytes(b"\x89PNG\r\n\x1a\n" + _mk_chunk(b"IHDR", ihdr_2x2) + _mk_chunk(b"IDAT", idat_2x2))
            self.assertIsNone(_pure_python_png_stats(no_iend))

            exif_png = root / "exif.png"
            exif_png.write_bytes(b"\x89PNG\r\n\x1a\n" + _mk_chunk(b"IHDR", ihdr_2x2) + _mk_chunk(b"eXIf", b"MM\x00*") + _mk_chunk(b"IDAT", idat_2x2) + _mk_chunk(b"IEND", b""))
            self.assertIsNone(_pure_python_png_stats(exif_png))

            ihdr_idx = struct.pack(">IIBBBBB", 2, 2, 8, 3, 0, 0, 0)
            bad_trns = root / "bad_trns.png"
            bad_trns.write_bytes(
                b"\x89PNG\r\n\x1a\n"
                + _mk_chunk(b"IHDR", ihdr_idx)
                + _mk_chunk(b"PLTE", b"\x10\x20\x30")
                + _mk_chunk(b"tRNS", b"\xff" * 4)
                + _mk_chunk(b"IDAT", zlib.compress(b"\x00\x00\x00\x00\x00\x00"))
                + _mk_chunk(b"IEND", b"")
            )
            self.assertIsNone(_pure_python_png_stats(bad_trns))

            corrupt_trns = struct.pack(">I", 1) + b"tRNS" + b"\x00" + struct.pack(">I", (zlib.crc32(b"tRNS\x00") ^ 1) & 0xFFFFFFFF)
            bad_trns_crc = root / "bad_trns_crc.png"
            bad_trns_crc.write_bytes(
                b"\x89PNG\r\n\x1a\n"
                + _mk_chunk(b"IHDR", ihdr_idx)
                + _mk_chunk(b"PLTE", b"\x10\x20\x30")
                + corrupt_trns
                + _mk_chunk(b"IDAT", zlib.compress(b"\x00\x00\x00\x00\x00\x00"))
                + _mk_chunk(b"IEND", b"")
            )
            self.assertIsNone(_pure_python_png_stats(bad_trns_crc))

            # 3b. Case listing > 16 images fails closed
            sdir_many = _write_mini_repo(
                root / "many_imgs",
                "many-imgs",
                preprocessors=["image_stats"],
                checker_code="import sys\nprint('PASS')\n",
                dev_cases=[{"id": "d1", "input": "x", "expected": "x"}],
                heldout_cases=[{"id": "h1", "input": "y", "expected": "y"}],
            )
            (sdir_many / "evals" / "assets").mkdir(parents=True, exist_ok=True)
            _write_pure_png(sdir_many / "evals" / "assets" / "one.png", 8, 8, (10, 10, 10), (240, 240, 240))
            spec_many = load_skill("many-imgs", root / "many_imgs")
            pre_16 = run_case_preprocess(spec_many, {"id": "c0", "input": "x", "images": ["evals/assets/one.png"] * 16})
            self.assertEqual(pre_16.facts["image_stats"]["count"], 16)
            with self.assertRaisesRegex(RuntimeError, "16"):
                run_case_preprocess(spec_many, {"id": "c1", "input": "x", "images": ["evals/assets/one.png"] * 17})

            # 4. Transparent RGBA PNG (black RGB in transparent background + opaque black lettering) composites over white
            w_a, h_a = 32, 32
            rgba_rows = bytearray()
            for y in range(h_a):
                rgba_rows.append(0)
                for x in range(w_a):
                    if 8 <= x < 24 and 12 <= y < 20:
                        rgba_rows.extend((0, 0, 0, 255))
                    else:
                        rgba_rows.extend((0, 0, 0, 0))
            rgba_png = root / "transparent_text.png"
            rgba_png.write_bytes(
                b"\x89PNG\r\n\x1a\n"
                + _mk_chunk(b"IHDR", struct.pack(">IIBBBBB", w_a, h_a, 8, 6, 0, 0, 0))
                + _mk_chunk(b"IDAT", zlib.compress(bytes(rgba_rows)))
                + _mk_chunk(b"IEND", b"")
            )
            st_std = _pure_python_png_stats(rgba_png)
            self.assertIsNotNone(st_std)
            self.assertGreater(st_std[4], 180.0)
            self.assertGreater(st_std[5], 50.0)

            # 4b. 14-byte CRC-valid IHDR rejected consistently across both Pillow and stdlib paths
            ihdr_14 = ihdr_2x2 + b"\x00"
            bad_ihdr_14 = root / "bad_ihdr_14.png"
            bad_ihdr_14.write_bytes(b"\x89PNG\r\n\x1a\n" + _mk_chunk(b"IHDR", ihdr_14) + _mk_chunk(b"IDAT", idat_2x2) + _mk_chunk(b"IEND", b""))
            self.assertIsNone(_pure_python_png_stats(bad_ihdr_14))
            with self.assertRaises(RuntimeError):
                _extract_image_stats([bad_ihdr_14])

            # 4c. 16-bit truecolor PNG with tRNS=(0,0,0) and (0,0,0)/(1,1,1) pixels distinguishes transparent vs opaque at 16-bit depth,
            #     matches Pillow's 16-bit scaling when tRNS matches no pixel, and rejects interlaced 16-bit RGB+tRNS explicitly.
            rgb16_rows = bytearray()
            for y in range(4):
                rgb16_rows.append(0)
                for x in range(4):
                    v = 0 if x < 2 else 1
                    rgb16_rows.extend(struct.pack(">HHH", v, v, v))
            png16_rgb_trns = root / "rgb16_trns.png"
            png16_rgb_trns.write_bytes(
                b"\x89PNG\r\n\x1a\n"
                + _mk_chunk(b"IHDR", struct.pack(">IIBBBBB", 4, 4, 16, 2, 0, 0, 0))
                + _mk_chunk(b"tRNS", struct.pack(">HHH", 0, 0, 0))
                + _mk_chunk(b"IDAT", zlib.compress(bytes(rgb16_rows)))
                + _mk_chunk(b"IEND", b"")
            )
            try:
                import PIL.Image  # noqa: F401
                rgb16_im = _open_bounded_rgb(png16_rgb_trns)
                self.assertEqual(rgb16_im.getpixel((0, 0)), (255, 255, 255))
                self.assertEqual(rgb16_im.getpixel((2, 0)), (0, 0, 0))

                # Paired 16-bit RGB (0x7F00 / 0x8100): unused tRNS=(0,0,0) matches plain Pillow decoding identically
                pair_rows = bytearray()
                for y in range(2):
                    pair_rows.append(0)
                    for x in range(2):
                        v = 0x7F00 if x == 0 else 0x8100
                        pair_rows.extend(struct.pack(">HHH", v, v, v))
                png16_plain = root / "rgb16_plain.png"
                png16_plain.write_bytes(
                    b"\x89PNG\r\n\x1a\n"
                    + _mk_chunk(b"IHDR", struct.pack(">IIBBBBB", 2, 2, 16, 2, 0, 0, 0))
                    + _mk_chunk(b"IDAT", zlib.compress(bytes(pair_rows)))
                    + _mk_chunk(b"IEND", b"")
                )
                png16_unused_trns = root / "rgb16_unused_trns.png"
                png16_unused_trns.write_bytes(
                    b"\x89PNG\r\n\x1a\n"
                    + _mk_chunk(b"IHDR", struct.pack(">IIBBBBB", 2, 2, 16, 2, 0, 0, 0))
                    + _mk_chunk(b"tRNS", struct.pack(">HHH", 0, 0, 0))
                    + _mk_chunk(b"IDAT", zlib.compress(bytes(pair_rows)))
                    + _mk_chunk(b"IEND", b"")
                )
                self.assertEqual(_open_bounded_rgb(png16_plain).tobytes(), _open_bounded_rgb(png16_unused_trns).tobytes())

                # Valid Adam7-interlaced 4x4 16-bit truecolor PNG with tRNS=(0,0,0) decodes identically to sequential
                adam7_passes = [(0, 0, 8, 8), (4, 0, 8, 8), (0, 4, 4, 8), (2, 0, 4, 4), (0, 2, 2, 4), (1, 0, 2, 2), (0, 1, 1, 2)]
                adam7_stream = bytearray()
                for x0, y0, xs, ys in adam7_passes:
                    pw = (4 - x0 + xs - 1) // xs
                    ph = (4 - y0 + ys - 1) // ys
                    if pw <= 0 or ph <= 0:
                        continue
                    for py in range(ph):
                        adam7_stream.append(0)
                        for px in range(pw):
                            x = x0 + px * xs
                            v = 0 if x < 2 else 1
                            adam7_stream.extend(struct.pack(">HHH", v, v, v))
                png16_interlaced = root / "rgb16_adam7.png"
                png16_interlaced.write_bytes(
                    b"\x89PNG\r\n\x1a\n"
                    + _mk_chunk(b"IHDR", struct.pack(">IIBBBBB", 4, 4, 16, 2, 0, 0, 1))
                    + _mk_chunk(b"tRNS", struct.pack(">HHH", 0, 0, 0))
                    + _mk_chunk(b"IDAT", zlib.compress(bytes(adam7_stream)))
                    + _mk_chunk(b"IEND", b"")
                )
                self.assertEqual(_open_bounded_rgb(png16_interlaced).tobytes(), rgb16_im.tobytes())

                # CRC-valid malformed IDAT bytes and CRC-valid trailing second zlib stream fail cleanly with RuntimeError
                png16_bad_zlib = root / "rgb16_bad_zlib.png"
                png16_bad_zlib.write_bytes(
                    b"\x89PNG\r\n\x1a\n"
                    + _mk_chunk(b"IHDR", struct.pack(">IIBBBBB", 4, 4, 16, 2, 0, 0, 0))
                    + _mk_chunk(b"tRNS", struct.pack(">HHH", 0, 0, 0))
                    + _mk_chunk(b"IDAT", b"not-a-zlib-stream")
                    + _mk_chunk(b"IEND", b"")
                )
                with self.assertRaises(RuntimeError):
                    _open_bounded_rgb(png16_bad_zlib)

                png16_trail_zlib = root / "rgb16_trail_zlib.png"
                png16_trail_zlib.write_bytes(
                    b"\x89PNG\r\n\x1a\n"
                    + _mk_chunk(b"IHDR", struct.pack(">IIBBBBB", 4, 4, 16, 2, 0, 0, 0))
                    + _mk_chunk(b"tRNS", struct.pack(">HHH", 0, 0, 0))
                    + _mk_chunk(b"IDAT", zlib.compress(bytes(rgb16_rows)) + zlib.compress(b"extra"))
                    + _mk_chunk(b"IEND", b"")
                )
                with self.assertRaises(RuntimeError):
                    _open_bounded_rgb(png16_trail_zlib)

                # Stdlib decoder also rejects CRC-valid trailing second zlib stream
                std_trail = root / "std_trail_zlib.png"
                std_trail.write_bytes(
                    b"\x89PNG\r\n\x1a\n"
                    + _mk_chunk(b"IHDR", ihdr_2x2)
                    + _mk_chunk(b"IDAT", idat_2x2 + zlib.compress(b"extra"))
                    + _mk_chunk(b"IEND", b"")
                )
                self.assertIsNone(_pure_python_png_stats(std_trail))

                # Stdlib decoder matches Pillow+NumPy identically on 16-bit RGB+tRNS, 16-bit gray+tRNS, and Adam7 16-bit RGB+tRNS
                gray16_rows = bytearray()
                for y in range(4):
                    gray16_rows.append(0)
                    for x in range(4):
                        gray16_rows.extend(struct.pack(">H", 0 if x < 2 else 1024))
                png16_gray_trns = root / "gray16_trns.png"
                png16_gray_trns.write_bytes(
                    b"\x89PNG\r\n\x1a\n"
                    + _mk_chunk(b"IHDR", struct.pack(">IIBBBBB", 4, 4, 16, 0, 0, 0, 0))
                    + _mk_chunk(b"tRNS", struct.pack(">H", 0))
                    + _mk_chunk(b"IDAT", zlib.compress(bytes(gray16_rows)))
                    + _mk_chunk(b"IEND", b"")
                )
                st_rgb16 = _extract_image_stats([png16_rgb_trns])
                self.assertEqual(st_rgb16["images"][0]["mean_luma"], 127.5)
                self.assertEqual(st_rgb16["images"][0]["tone"], "dark")
                self.assertFalse(st_rgb16["images"][0]["is_unreadable_blank"])
                self.assertEqual(_extract_image_stats([png16_plain]), _extract_image_stats([png16_unused_trns]))
                st_gray16 = _extract_image_stats([png16_gray_trns])
                st_adam7_16 = _extract_image_stats([png16_interlaced])
                # Force bare-stdlib AND Pillow-without-NumPy paths and assert exact parity on all 16-bit fixtures
                real_import = builtins.__import__
                def _block_pil_np(name, *a, **kw):
                    if name in ("PIL", "numpy") or name.startswith(("PIL.", "numpy.")):
                        raise ImportError(name)
                    return real_import(name, *a, **kw)
                def _block_np_only(name, *a, **kw):
                    if name == "numpy" or name.startswith("numpy."):
                        raise ImportError(name)
                    return real_import(name, *a, **kw)
                for blocker in (_block_pil_np, _block_np_only):
                    with mock.patch("builtins.__import__", side_effect=blocker):
                        self.assertEqual(_extract_image_stats([png16_rgb_trns]), st_rgb16)
                        self.assertEqual(_extract_image_stats([png16_gray_trns]), st_gray16)
                        self.assertEqual(_extract_image_stats([png16_interlaced]), st_adam7_16)
            except ImportError:
                # Bare-stdlib environment (no Pillow): 16-bit RGB+tRNS still decodes cleanly with exact stats
                st_rgb16_bare = _extract_image_stats([png16_rgb_trns])
                self.assertEqual(st_rgb16_bare["images"][0]["mean_luma"], 127.5)
                self.assertEqual(st_rgb16_bare["images"][0]["tone"], "dark")
                self.assertFalse(st_rgb16_bare["images"][0]["is_unreadable_blank"])

            # 4d. Extreme side length (1x20000 > _MAX_IMAGE_DIM=16384) rejected consistently before decoding
            ihdr_tall_bad = struct.pack(">IIBBBBB", 1, 20000, 8, 2, 0, 0, 0)
            bad_tall_png = root / "tall_20k.png"
            bad_tall_png.write_bytes(
                b"\x89PNG\r\n\x1a\n"
                + _mk_chunk(b"IHDR", ihdr_tall_bad)
                + _mk_chunk(b"IDAT", zlib.compress(b"\x00\x00\x00\x00" * 20000))
                + _mk_chunk(b"IEND", b"")
            )
            self.assertIsNone(_pure_python_png_stats(bad_tall_png))
            with self.assertRaises(RuntimeError):
                _extract_image_stats([bad_tall_png])

            # 5. Corrupt IDAT and corrupt ancillary (eXIf/pHYs) CRC32 rejected consistently across Pillow, stdlib, and QR
            corrupt_idat = struct.pack(">I", len(idat_2x2)) + b"IDAT" + idat_2x2 + struct.pack(">I", (zlib.crc32(b"IDAT" + idat_2x2) ^ 1) & 0xFFFFFFFF)
            bad_idat_crc = root / "bad_idat_crc.png"
            bad_idat_crc.write_bytes(b"\x89PNG\r\n\x1a\n" + _mk_chunk(b"IHDR", ihdr_2x2) + corrupt_idat + _mk_chunk(b"IEND", b""))
            self.assertIsNone(_pure_python_png_stats(bad_idat_crc))
            sdir_crc = _write_mini_repo(
                root / "crc_repo",
                "crc-skill",
                preprocessors=["image_stats"],
                checker_code="import sys\nprint('PASS')\n",
                dev_cases=[{"id": "d1", "input": "x", "expected": "x"}],
                heldout_cases=[{"id": "h1", "input": "y", "expected": "y"}],
            )
            (sdir_crc / "evals" / "assets").mkdir(parents=True, exist_ok=True)
            (sdir_crc / "evals" / "assets" / "bad.png").write_bytes(bad_idat_crc.read_bytes())
            spec_crc = load_skill("crc-skill", root / "crc_repo")
            with self.assertRaises(RuntimeError):
                run_case_preprocess(spec_crc, {"id": "c1", "input": "x", "images": ["evals/assets/bad.png"]})

            phys_payload = struct.pack(">IIB", 2835, 2835, 1)
            corrupt_phys = struct.pack(">I", len(phys_payload)) + b"pHYs" + phys_payload + struct.pack(">I", (zlib.crc32(b"pHYs" + phys_payload) ^ 1) & 0xFFFFFFFF)
            bad_anc_crc = root / "bad_anc_crc.png"
            bad_anc_crc.write_bytes(b"\x89PNG\r\n\x1a\n" + _mk_chunk(b"IHDR", ihdr_2x2) + corrupt_phys + _mk_chunk(b"IDAT", idat_2x2) + _mk_chunk(b"IEND", b""))
            self.assertIsNone(_pure_python_png_stats(bad_anc_crc))
            with self.assertRaises(RuntimeError):
                _extract_image_stats([bad_anc_crc])

            # 5b. Disguised EPS file named scan.png is rejected before Pillow/Ghostscript can run
            eps_fake = root / "scan.png"
            eps_fake.write_bytes(b"%!PS-Adobe-3.0 EPSF-3.0\n%%BoundingBox: 0 0 100 100\nshowpage\n")
            with mock.patch("subprocess.run", side_effect=AssertionError("Ghostscript/external subprocess must never start")):
                with self.assertRaises(RuntimeError):
                    _extract_image_stats([eps_fake])

    def test_pillow_numpy_vs_stdlib_image_stats_parity(self) -> None:
        """Verify Pillow+NumPy path (proving no stdlib fallback) matches bare-stdlib across 2 RGB frames and transparent RGBA."""
        try:
            import PIL.Image  # noqa: F401
            import numpy  # noqa: F401
        except ImportError:
            self.skipTest("Pillow and NumPy required for cross-decoder parity test")

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            w, h = 128, 128
            raw_rows = bytearray()
            for y in range(h):
                raw_rows.append(0)
                for x in range(w):
                    raw_rows.extend((0, 0, 0) if (x % 2 == 0 and y % 2 == 0) else (255, 255, 255))
            png1 = root / "frame1.png"
            png1.write_bytes(
                b"\x89PNG\r\n\x1a\n"
                + _mk_chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
                + _mk_chunk(b"IDAT", zlib.compress(bytes(raw_rows)))
                + _mk_chunk(b"IEND", b"")
            )
            png2 = root / "frame2.png"
            _write_pure_png(png2, 128, 128, (60, 60, 60), (200, 200, 200))

            # Transparent RGBA PNG with partial alpha
            rgba_rows = bytearray()
            for y in range(32):
                rgba_rows.append(0)
                for x in range(32):
                    if 8 <= x < 24 and 12 <= y < 20:
                        rgba_rows.extend((0, 0, 0, 255))
                    elif x < 8:
                        rgba_rows.extend((20, 40, 80, 128))
                    else:
                        rgba_rows.extend((0, 0, 0, 0))
            png3 = root / "rgba.png"
            png3.write_bytes(
                b"\x89PNG\r\n\x1a\n"
                + _mk_chunk(b"IHDR", struct.pack(">IIBBBBB", 32, 32, 8, 6, 0, 0, 0))
                + _mk_chunk(b"IDAT", zlib.compress(bytes(rgba_rows)))
                + _mk_chunk(b"IEND", b"")
            )

            # 32x32 black frame vs 64x64 left-black / right-white frame compares the ENTIRE frame (~127.5 diff, not 0.0)
            blk32 = root / "blk32.png"
            _write_pure_png(blk32, 32, 32, (0, 0, 0), (0, 0, 0))
            half64 = root / "half64.png"
            _write_pure_png(half64, 64, 64, (0, 0, 0), (255, 255, 255))

            # 8x1 exact mean-luma boundary (4x (137,128,128) + 4x (119,128,128) -> exact 128.0 -> "light" in both paths)
            bnd_row = bytearray([0]) + bytearray([137, 128, 128] * 4 + [119, 128, 128] * 4)
            bnd8 = root / "boundary_128.png"
            bnd8.write_bytes(
                b"\x89PNG\r\n\x1a\n"
                + _mk_chunk(b"IHDR", struct.pack(">IIBBBBB", 8, 1, 8, 2, 0, 0, 0))
                + _mk_chunk(b"IDAT", zlib.compress(bytes(bnd_row)))
                + _mk_chunk(b"IEND", b"")
            )

            # 4x4 checkerboard alternating (122,120,120) and (131,129,129): exact std_luma=4.5, sharpness=36 -> NOT blank
            chk_rows = bytearray()
            for y in range(4):
                chk_rows.append(0)
                for x in range(4):
                    chk_rows.extend((122, 120, 120) if (x + y) % 2 == 0 else (131, 129, 129))
            chk4 = root / "checker_std45.png"
            chk4.write_bytes(
                b"\x89PNG\r\n\x1a\n"
                + _mk_chunk(b"IHDR", struct.pack(">IIBBBBB", 4, 4, 8, 2, 0, 0, 0))
                + _mk_chunk(b"IDAT", zlib.compress(bytes(chk_rows)))
                + _mk_chunk(b"IEND", b"")
            )

            # Two 3x3 exact sharpness=0.8 boundary fixtures: must match identically across Pillow+NumPy and stdlib
            def _mk_3x3_png(fname: str, grid_3x3: list[list[tuple[int, int, int]]]) -> Path:
                raw3 = bytearray()
                for row_px in grid_3x3:
                    raw3.append(0)
                    for px in row_px:
                        raw3.extend(px)
                p3 = root / fname
                p3.write_bytes(
                    b"\x89PNG\r\n\x1a\n"
                    + _mk_chunk(b"IHDR", struct.pack(">IIBBBBB", 3, 3, 8, 2, 0, 0, 0))
                    + _mk_chunk(b"IDAT", zlib.compress(bytes(raw3)))
                    + _mk_chunk(b"IEND", b"")
                )
                return p3

            sharp_a = _mk_3x3_png(
                "sharp_08_a.png",
                [
                    [(0, 0, 0), (100, 100, 100), (0, 0, 0)],
                    [(100, 100, 100), (100, 100, 100), (103, 108, 23)],
                    [(0, 0, 0), (100, 100, 100), (0, 0, 0)],
                ],
            )
            sharp_b = _mk_3x3_png(
                "sharp_08_b.png",
                [
                    [(255, 255, 255), (0, 5, 44), (255, 255, 255)],
                    [(0, 0, 0), (7, 0, 0), (0, 0, 0)],
                    [(255, 255, 255), (0, 0, 0), (255, 255, 255)],
                ],
            )

            # Exact frame-diff boundary: black vs (0,0,25) = exact 1.805 -> identical across Pillow+NumPy and stdlib
            blk8 = root / "blk8.png"
            _write_pure_png(blk8, 8, 8, (0, 0, 0), (0, 0, 0))
            blue25 = root / "blue25.png"
            _write_pure_png(blue25, 8, 8, (0, 0, 25), (0, 0, 25))

            with mock.patch("p90.preprocess._pure_python_png_stats", side_effect=AssertionError("Must use Pillow+NumPy path")):
                stats_pil = _extract_image_stats([png1, png2, png3])
                diff_pil = _extract_image_stats([blk32, half64])
                bnd_pil = _extract_image_stats([bnd8])
                chk_pil = _extract_image_stats([chk4])
                sh_pil = _extract_image_stats([sharp_a, sharp_b])
                fd_pil = _extract_image_stats([blk8, blue25])

            real_import = builtins.__import__
            def _no_pil_import(name, *args, **kwargs):
                if name in ("PIL", "numpy") or name.startswith(("PIL.", "numpy.")):
                    raise ImportError(name)
                return real_import(name, *args, **kwargs)
            with mock.patch("builtins.__import__", side_effect=_no_pil_import):
                stats_stdlib = _extract_image_stats([png1, png2, png3])
                diff_stdlib = _extract_image_stats([blk32, half64])
                bnd_stdlib = _extract_image_stats([bnd8])
                chk_stdlib = _extract_image_stats([chk4])
                sh_stdlib = _extract_image_stats([sharp_a, sharp_b])
                fd_stdlib = _extract_image_stats([blk8, blue25])

            self.assertEqual(stats_pil, stats_stdlib)
            self.assertEqual(diff_pil, diff_stdlib)
            self.assertEqual(bnd_pil, bnd_stdlib)
            self.assertEqual(bnd_pil["images"][0]["mean_luma"], 128.0)
            self.assertEqual(bnd_pil["images"][0]["tone"], "light")
            self.assertEqual(chk_pil, chk_stdlib)
            self.assertEqual(chk_pil["images"][0]["std_luma"], 4.5)
            self.assertFalse(chk_pil["images"][0]["is_unreadable_blank"])
            self.assertEqual(sh_pil, sh_stdlib)
            self.assertEqual(sh_pil["images"][0]["sharpness"], 0.8)
            self.assertFalse(sh_pil["images"][0]["is_unreadable_blank"])
            self.assertEqual(sh_pil["images"][1]["sharpness"], 0.8)
            self.assertFalse(sh_pil["images"][1]["is_unreadable_blank"])
            self.assertEqual(fd_pil, fd_stdlib)

            # 2-bit grayscale PNG with tRNS=1: pixel 1 (expanded to 85) becomes transparent white, 0 stays black
            png2_trns = root / "gray2_trns1.png"
            png2_trns.write_bytes(
                b"\x89PNG\r\n\x1a\n"
                + _mk_chunk(b"IHDR", struct.pack(">IIBBBBB", 4, 1, 2, 0, 0, 0, 0))
                + _mk_chunk(b"tRNS", struct.pack(">H", 1))
                + _mk_chunk(b"IDAT", zlib.compress(b"\x00\x1b"))
                + _mk_chunk(b"IEND", b"")
            )
            rgb2 = _open_bounded_rgb(png2_trns)
            self.assertEqual(rgb2.getpixel((0, 0)), (0, 0, 0))
            self.assertEqual(rgb2.getpixel((1, 0)), (255, 255, 255))
            self.assertEqual(rgb2.getpixel((2, 0)), (170, 170, 170))
            self.assertEqual(rgb2.getpixel((3, 0)), (255, 255, 255))

            # Peak working memory stays bounded (< 150 MB extra) across:
            # (a) full decode + stats on a max-size 5000x5000 16-bit grayscale PNG, and
            # (b) permitted extreme aspect ratio 16000x1500 (24M pixels) RGB array.
            import tracemalloc
            import numpy as _np
            row16_5k = b"\x00" + (struct.pack(">H", 1024) * 5000)
            zcomp = zlib.compressobj(level=1)
            idat_5k_parts = [zcomp.compress(row16_5k) for _ in range(5000)]
            idat_5k_parts.append(zcomp.flush())
            png16_5k = root / "gray16_5k.png"
            png16_5k.write_bytes(
                b"\x89PNG\r\n\x1a\n"
                + _mk_chunk(b"IHDR", struct.pack(">IIBBBBB", 5000, 5000, 16, 0, 0, 0, 0))
                + _mk_chunk(b"IDAT", b"".join(idat_5k_parts))
                + _mk_chunk(b"IEND", b"")
            )
            del idat_5k_parts
            tracemalloc.start()
            try:
                st16_5k = _extract_image_stats([png16_5k])
                _, peak_16 = tracemalloc.get_traced_memory()
            finally:
                tracemalloc.stop()
            self.assertEqual(st16_5k["images"][0]["width"], 5000)
            self.assertEqual(st16_5k["images"][0]["tone"], "dark")
            self.assertLess(peak_16, 150 * 1024 * 1024)

            arr_tall = _np.full((16000, 1500, 3), 128, dtype=_np.uint8)
            tracemalloc.start()
            try:
                res_tall = _numpy_image_stats_blocked(arr_tall)
                _, peak_tall = tracemalloc.get_traced_memory()
            finally:
                tracemalloc.stop()
            del arr_tall
            self.assertEqual(res_tall[0], 1500)
            self.assertEqual(res_tall[1], 16000)
            self.assertEqual(res_tall[4], 128.0)
            self.assertLess(peak_tall, 150 * 1024 * 1024)
            self.assertAlmostEqual(diff_pil["frame_diffs"][0], 127.5, places=1)
            self.assertEqual(len(stats_pil["frame_diffs"]), 2)
            self.assertGreater(stats_pil["mean_frame_diff"], 0.0)
            self.assertFalse(stats_pil["images"][2]["is_unreadable_blank"])
            self.assertEqual(stats_pil["images"][2]["tone"], "light")

            # 16-bit grayscale PNG with dark pixels (1024/65535) stays dark AND tRNS=0 composites over white (without NumPy)
            rows_16 = bytearray()
            for _ in range(16):
                rows_16.append(0)
                for _ in range(16):
                    rows_16.extend(struct.pack(">H", 1024))
            png16 = root / "dark16.png"
            png16.write_bytes(
                b"\x89PNG\r\n\x1a\n"
                + _mk_chunk(b"IHDR", struct.pack(">IIBBBBB", 16, 16, 16, 0, 0, 0, 0))
                + _mk_chunk(b"IDAT", zlib.compress(bytes(rows_16)))
                + _mk_chunk(b"IEND", b"")
            )
            st16 = _extract_image_stats([png16])
            self.assertEqual(st16["images"][0]["tone"], "dark")
            self.assertLess(st16["images"][0]["mean_luma"], 10.0)

            rows_16t = bytearray()
            for y in range(16):
                rows_16t.append(0)
                for x in range(16):
                    rows_16t.extend(struct.pack(">H", 1024 if (4 <= x < 12 and 6 <= y < 10) else 0))
            png16_trns = root / "trns16.png"
            png16_trns.write_bytes(
                b"\x89PNG\r\n\x1a\n"
                + _mk_chunk(b"IHDR", struct.pack(">IIBBBBB", 16, 16, 16, 0, 0, 0, 0))
                + _mk_chunk(b"tRNS", struct.pack(">H", 0))
                + _mk_chunk(b"IDAT", zlib.compress(bytes(rows_16t)))
                + _mk_chunk(b"IEND", b"")
            )
            def _no_numpy_import(name, *args, **kwargs):
                if name == "numpy" or name.startswith("numpy."):
                    raise ImportError(name)
                return real_import(name, *args, **kwargs)
            with mock.patch("builtins.__import__", side_effect=_no_numpy_import):
                rgb16t = _open_bounded_rgb(png16_trns)
            self.assertEqual(rgb16t.getpixel((0, 0)), (255, 255, 255))
            self.assertEqual(rgb16t.getpixel((6, 7)), (4, 4, 4))

            # 1-bit grayscale PNG (mode "1") with tRNS=0 marks black transparent -> composites to white, light tone
            rows_1bit = b"".join([b"\x00\x00"] * 4 + [b"\x00\x0f"] * 4)
            png1_trns0 = root / "bit1_trns0.png"
            png1_trns0.write_bytes(
                b"\x89PNG\r\n\x1a\n"
                + _mk_chunk(b"IHDR", struct.pack(">IIBBBBB", 8, 8, 1, 0, 0, 0, 0))
                + _mk_chunk(b"tRNS", struct.pack(">H", 0))
                + _mk_chunk(b"IDAT", zlib.compress(rows_1bit))
                + _mk_chunk(b"IEND", b"")
            )
            rgb1_t0 = _open_bounded_rgb(png1_trns0)
            self.assertEqual(rgb1_t0.getpixel((0, 0)), (255, 255, 255))
            self.assertEqual(rgb1_t0.getpixel((7, 7)), (255, 255, 255))
            st1_t0 = _extract_image_stats([png1_trns0])
            self.assertEqual(st1_t0["images"][0]["tone"], "light")
            self.assertEqual(st1_t0["images"][0]["mean_luma"], 255.0)

            # 1-bit grayscale PNG with tRNS=1 keeps black opaque (0,0,0) and makes white transparent (255,255,255)
            png1_trns1 = root / "bit1_trns1.png"
            png1_trns1.write_bytes(
                b"\x89PNG\r\n\x1a\n"
                + _mk_chunk(b"IHDR", struct.pack(">IIBBBBB", 8, 8, 1, 0, 0, 0, 0))
                + _mk_chunk(b"tRNS", struct.pack(">H", 1))
                + _mk_chunk(b"IDAT", zlib.compress(rows_1bit))
                + _mk_chunk(b"IEND", b"")
            )
            rgb1_t1 = _open_bounded_rgb(png1_trns1)
            self.assertEqual(rgb1_t1.getpixel((0, 0)), (0, 0, 0))
            self.assertEqual(rgb1_t1.getpixel((7, 7)), (255, 255, 255))
            st1_t1 = _extract_image_stats([png1_trns1])
            self.assertEqual(st1_t1["images"][0]["tone"], "dark")
            self.assertFalse(st1_t1["images"][0]["is_unreadable_blank"])

            # Ordered pipeline ["image_enhance", "image_stats"] delivers enhanced image to student in distilled
            # (matching image_stats width=1600) while baseline keeps original unenhanced image (width=2000).
            import base64
            import io
            from PIL import Image as _PILImage

            ord_checker = (
                "def check_runtime(inp, output, facts=None):\n"
                "    return [] if output.strip() == 'ok' else ['FIX: ok']\n"
                "def check_grade(case, output):\n"
                "    return [] if output.strip() == case['expected'] else ['FIX: mismatch']\n"
            )
            sdir_ord = _write_mini_repo(
                root / "ord_repo",
                "ord-skill",
                preprocessors=["image_enhance", "image_stats"],
                checker_code=ord_checker,
                dev_cases=[{"id": "d1", "input": "x", "expected": "ok"}],
                heldout_cases=[{"id": "h1", "input": "x", "images": ["evals/assets/wide.png"], "expected": "ok"}],
            )
            (sdir_ord / "evals" / "assets").mkdir(parents=True, exist_ok=True)
            _write_pure_png(sdir_ord / "evals" / "assets" / "wide.png", 2000, 1000, (10, 10, 10), (240, 240, 240))
            spec_ord = load_skill("ord-skill", root / "ord_repo")
            pre_ord = run_case_preprocess(spec_ord, {"id": "h1", "input": "x", "images": ["evals/assets/wide.png"]}, staging_dir=root / "ord_stage")
            self.assertEqual(pre_ord.facts["image_stats"]["image_source"], "enhanced")
            self.assertEqual(pre_ord.facts["image_stats"]["images"][0]["width"], 1600)

            def _sent_image_width(calls: list[list[dict]]) -> int:
                parts = calls[0][-1]["content"]
                url = next(p["image_url"]["url"] for p in parts if isinstance(p, dict) and p.get("type") == "image_url")
                raw_img = base64.b64decode(url.split(",", 1)[1])
                with _PILImage.open(io.BytesIO(raw_img)) as im_sent:
                    return im_sent.size[0]

            ord_case = {"id": "h1", "input": "x", "images": ["evals/assets/wide.png"], "expected": "ok"}
            be_dist = _FakeBackend(["ok"])
            run_trial(spec_ord, ord_case, be_dist, "LFM3-1.7B-Q4_K_M", mode="distilled", seed=1, temperature=0.0, max_tokens=32, max_attempts=1, think=False, executor=_local_exec)
            self.assertEqual(_sent_image_width(be_dist.calls), 1600)

            be_bare = _FakeBackend(["ok"])
            run_trial(spec_ord, ord_case, be_bare, "LFM3-1.7B-Q4_K_M", mode="bare", seed=1, temperature=0.0, max_tokens=32, max_attempts=1, think=False, executor=_local_exec)
            self.assertEqual(_sent_image_width(be_bare.calls), 2000)

    def test_prompt_budget_and_provenance(self) -> None:
        # 1. Prompt budget enforced at exact 6000/6001 boundary without silent truncation
        overhead = len("[PREPROCESSED FACTS]\n") + len('{"blob":""}')
        exact_6000 = _format_prompt_block({"blob": "x" * (6000 - overhead)})
        self.assertEqual(len(exact_6000), 6000)
        with self.assertRaisesRegex(RuntimeError, "6000"):
            _format_prompt_block({"blob": "x" * (6001 - overhead)})

        # 2. Provenance binds preprocessors + builtin_preprocessor_sha256, and load_fast_catalog validates content digest
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_mini_repo(
                root,
                "prov-skill",
                preprocessors=["text_extract"],
                checker_code="import sys\nprint('PASS')\n",
                dev_cases=[{"id": "d1", "input": "x", "expected": "x"}],
                heldout_cases=[{"id": "h1", "input": "y", "expected": "y"}],
            )
            spec = load_skill("prov-skill", root)
            hashes = skill_evidence_hashes(spec)
            self.assertEqual(hashes["preprocessors"], ["text_extract"])
            self.assertEqual(len(hashes["builtin_preprocessor_sha256"]), 64)
            self.assertEqual(provenance_reasons("prov-skill", {"mode": "distilled", "provenance": hashes}, spec), [])
            # Bare baseline evidence without preprocessor keys stays valid, bare claiming preprocessing is rejected,
            # and unhashable mode (e.g. list) never raises TypeError
            bare_hashes = {k: v for k, v in hashes.items() if k not in ("preprocessors", "builtin_preprocessor_sha256")}
            self.assertEqual(provenance_reasons("prov-skill", {"mode": "bare", "provenance": bare_hashes}, spec), [])
            self.assertTrue(any("baseline" in r for r in provenance_reasons("prov-skill", {"mode": "bare", "provenance": hashes}, spec)))
            self.assertTrue(any("baseline" in r for r in provenance_reasons("prov-skill", {"mode": "bare_schema", "provenance": hashes}, spec)))
            # Unrecognized or unhashable mode fails explicitly without raising TypeError and still enforces preprocessor provenance
            self.assertTrue(any("unrecognized" in r for r in provenance_reasons("prov-skill", {"mode": [], "provenance": bare_hashes}, spec)))
            self.assertTrue(any("preprocessors" in r for r in provenance_reasons("prov-skill", {"mode": "mystery", "provenance": bare_hashes}, spec)))
            bad_pre = dict(hashes)
            bad_pre["preprocessors"] = ["image_stats"]
            self.assertTrue(any("preprocessors" in r for r in provenance_reasons("prov-skill", {"mode": "distilled", "provenance": bad_pre}, spec)))
            bad_sha = dict(hashes)
            bad_sha["builtin_preprocessor_sha256"] = "0" * 64
            self.assertTrue(any("builtin_preprocessor_sha256" in r for r in provenance_reasons("prov-skill", {"mode": "distilled", "provenance": bad_sha}, spec)))

            # Authoritative content-digest freshness: equal/newer preprocess.py mtime does NOT force rebuild when digest matches
            import p90.preprocess as _pre_mod
            pre_mtime = Path(_pre_mod.__file__).stat().st_mtime
            cat_root = root / "cat_isolated"
            (cat_root / "site").mkdir(parents=True)
            (cat_root / "skills").mkdir(parents=True)
            cat_file = cat_root / "site" / "catalog.json"
            base_cat = {"skills": [], "stats": {"total_tasks": 7}}
            cat_file.write_text(
                json.dumps({**base_cat, "builtin_preprocessor_sha256": _current_builtin_preprocessor_sha256()}),
                encoding="utf-8",
            )
            os.utime(cat_root / "skills", (pre_mtime - 200.0, pre_mtime - 200.0))
            os.utime(cat_file, (pre_mtime - 100.0, pre_mtime - 100.0))
            self.assertTrue(_catalog_cache_fresh(cat_root, cat_file))
            with mock.patch("p90.catalog.build_catalog", side_effect=AssertionError("matching digest must hit cache even when preprocess.py is newer")):
                cached_older = load_fast_catalog(cat_root)
                self.assertEqual(cached_older["stats"]["total_tasks"], 7)

            # Content-digest invalidation: future timestamp still triggers rebuild when ONLY builtin_preprocessor_sha256 mismatches
            cat_file.write_text(
                json.dumps({**base_cat, "builtin_preprocessor_sha256": "0" * 64}),
                encoding="utf-8",
            )
            os.utime(cat_file, (pre_mtime + 200.0, pre_mtime + 200.0))
            with mock.patch("p90.catalog.build_catalog", return_value={"skills": [], "stats": {"total_tasks": 42}}) as rebuild_mock:
                rebuilt = load_fast_catalog(cat_root)
                self.assertEqual(rebuilt["stats"]["total_tasks"], 42)
                rebuild_mock.assert_called_once()

            cat_file.write_text(
                json.dumps({**base_cat, "builtin_preprocessor_sha256": _current_builtin_preprocessor_sha256()}),
                encoding="utf-8",
            )
            os.utime(cat_file, (pre_mtime + 200.0, pre_mtime + 200.0))
            with mock.patch("p90.catalog.build_catalog", side_effect=AssertionError("fresh matching digest must not rebuild")):
                cached_out = load_fast_catalog(cat_root)
                self.assertEqual(cached_out["stats"]["total_tasks"], 7)

            # build_catalog snapshots builtin_preprocessor_sha256 once so mid-build edits cannot split validation vs metadata
            from p90.catalog import build_catalog
            snap_root = root / "snap_cat"
            (snap_root / "registry").mkdir(parents=True)
            (snap_root / "registry" / "tasks.json").write_text(json.dumps({"tasks": []}), encoding="utf-8")
            _write_mini_repo(
                snap_root,
                "snap-skill",
                preprocessors=["text_extract"],
                checker_code="import sys\nprint('PASS')\n",
                dev_cases=[{"id": "d1", "input": "x", "expected": "x"}],
                heldout_cases=[{"id": "h1", "input": "y", "expected": "y"}],
            )
            snap_spec = load_skill("snap-skill", snap_root)
            snap_hashes = skill_evidence_hashes(snap_spec, builtin_preprocessor_sha256="a" * 64)
            snap_res_dir = snap_root / "results" / "snap-skill"
            snap_res_dir.mkdir(parents=True)
            snap_dist = {
                "skill_id": "snap-skill",
                "mode": "distilled",
                "split": "heldout",
                "seeds": 3,
                "provenance": snap_hashes,
                "summary": {"passed": 3, "total": 3, "pass_rate": 100.0},
                "trials": [
                    {"case_id": "h1", "seed": s, "mode": "distilled", "grade_passed": True, "final_output": "y"}
                    for s in (1, 2, 3)
                ],
            }
            (snap_res_dir / "heldout_distilled.json").write_text(json.dumps(snap_dist), encoding="utf-8")
            with mock.patch("p90.catalog._current_builtin_preprocessor_sha256", side_effect=["a" * 64, "b" * 64]) as sha_mock:
                built_cat = build_catalog(snap_root)
                self.assertEqual(built_cat["builtin_preprocessor_sha256"], "a" * 64)
                self.assertEqual(sha_mock.call_count, 1)

            # Unavailable preprocess.py digest (None) fails closed in BOTH provenance_reasons and load_fast_catalog
            with mock.patch("p90.catalog._current_builtin_preprocessor_sha256", return_value=None):
                no_sha_prov = {k: v for k, v in hashes.items() if k != "builtin_preprocessor_sha256"}
                self.assertTrue(
                    any("digest unavailable" in r for r in provenance_reasons("prov-skill", {"mode": "distilled", "provenance": no_sha_prov}, spec))
                )
                cat_file.write_text(json.dumps({"skills": [], "stats": {"total_tasks": 7}}), encoding="utf-8")
                os.utime(cat_file, (pre_mtime + 200.0, pre_mtime + 200.0))
                with mock.patch("p90.catalog.build_catalog", return_value={"skills": [], "stats": {"total_tasks": 99}}) as none_rebuild:
                    self.assertEqual(load_fast_catalog(cat_root)["stats"]["total_tasks"], 99)
                    none_rebuild.assert_called_once()

            # evaluate_skill fails closed if preprocess.py changed on disk after module import
            with mock.patch("p90.preprocess.LOADED_PREPROCESS_SHA256", "0" * 64):
                with self.assertRaisesRegex(RuntimeError, "changed on disk"):
                    evaluate_skill(
                        "snap-skill",
                        mode="distilled",
                        split="heldout",
                        seeds=1,
                        model="LFM3-1.7B-Q4_K_M",
                        backend_name="openai",
                        base_url="http://127.0.0.1:0",
                        temperature=0.0,
                        max_tokens=32,
                        max_attempts=1,
                        think=False,
                        workers=1,
                        verbose=False,
                        root=snap_root,
                    )

            # Bytecode verification passes on an unchanged warmed module, passes with -B when an obsolete .pyc sits on disk,
            # and fails closed on a constant-only same-size/same-mtime stale import even after the .pyc is deleted.
            pyc_dir = root / "pyc_test"
            pyc_dir.mkdir()
            mod_file = pyc_dir / "toy_preproc.py"
            src_v1 = (
                "import hashlib, sys\n"
                "from pathlib import Path\n"
                "from p90.preprocess import _code_fingerprint\n"
                "LIMIT = 16\n"
                "LOADED_SHA = hashlib.sha256(Path(__file__).resolve().read_bytes()).hexdigest()\n"
                "LOADED_FP = _code_fingerprint(sys._getframe(0).f_code)\n"
                "def run():\n"
                "    return LIMIT\n"
            )
            src_v2 = src_v1.replace("LIMIT = 16", "LIMIT = 15")
            self.assertEqual(len(src_v1), len(src_v2))
            mod_file.write_text(src_v1, encoding="utf-8")
            st1 = mod_file.stat()
            env_pyc = dict(os.environ)
            env_pyc.pop("PYTHONDONTWRITEBYTECODE", None)
            env_pyc["PYTHONPATH"] = f"{pyc_dir}{os.pathsep}{Path(__file__).resolve().parents[1] / 'src'}"
            verify_snip = (
                "import toy_preproc\n"
                "from pathlib import Path\n"
                "from p90.preprocess import verify_loaded_module_matches_source\n"
                "p = Path(toy_preproc.__file__).resolve()\n"
                "verify_loaded_module_matches_source('toy_preproc', p, toy_preproc.LOADED_SHA, toy_preproc.LOADED_FP)\n"
            )
            # 1. Warm .pyc and confirm unchanged warmed module passes verification (control)
            p_warm = subprocess.run([sys.executable, "-c", verify_snip], env=env_pyc, capture_output=True, text=True, check=False)
            self.assertEqual(p_warm.returncode, 0, p_warm.stderr)
            # 2. Constant-only same-size, same-mtime edit + deleting .pyc before verify still fails closed
            mod_file.write_text(src_v2, encoding="utf-8")
            os.utime(mod_file, ns=(st1.st_atime_ns, st1.st_mtime_ns))
            stale_del_snip = (
                "import importlib.util, toy_preproc\n"
                "from pathlib import Path\n"
                "from p90.preprocess import verify_loaded_module_matches_source\n"
                "assert toy_preproc.run() == 16\n"
                "p = Path(toy_preproc.__file__).resolve()\n"
                "Path(importlib.util.cache_from_source(str(p))).unlink(missing_ok=True)\n"
                "verify_loaded_module_matches_source('toy_preproc', p, toy_preproc.LOADED_SHA, toy_preproc.LOADED_FP)\n"
            )
            p_stale = subprocess.run([sys.executable, "-c", stale_del_snip], env=env_pyc, capture_output=True, text=True, check=False)
            self.assertNotEqual(p_stale.returncode, 0)
            self.assertIn("Loaded bytecode", p_stale.stderr)
            # 3. Re-warm v1 cache, apply a timestamp-changing size edit, and confirm `python -B` (ignoring obsolete .pyc) passes
            mod_file.write_text(src_v1, encoding="utf-8")
            self.assertEqual(subprocess.run([sys.executable, "-c", "import toy_preproc"], env=env_pyc, check=False).returncode, 0)
            mod_file.write_text(src_v2 + "\n# size changed\n", encoding="utf-8")
            os.utime(mod_file, (st1.st_atime + 60, st1.st_mtime + 60))
            p_dash_b = subprocess.run([sys.executable, "-B", "-c", verify_snip], env=env_pyc, capture_output=True, text=True, check=False)
            self.assertEqual(p_dash_b.returncode, 0, p_dash_b.stderr)

    def test_16bit_rgb_trns_tail_boundary(self) -> None:
        """Pillow-only regression for R38 F1 (16-bit RGB+tRNS bytes+memoryview tail) and malformed tRNS validation."""
        try:
            import PIL.Image  # noqa: F401
        except ImportError:
            self.skipTest("Pillow required for 16-bit RGB+tRNS decoder tests")

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # 1a. Valid 11000x1 16-bit RGB+tRNS PNG (row_bytes=66001 > 65536 -> dobj.eof is False after row 0)
            w_wide = 11000
            trns_rgb = (0x1234, 0x5678, 0x9ABC)
            wide_row = bytearray([0])
            for x in range(w_wide):
                if x == 0:
                    wide_row.extend(struct.pack(">HHH", *trns_rgb))
                else:
                    wide_row.extend(struct.pack(">HHH", 0x1000, 0x2000, 0x3000))
            png_wide = root / "wide16_trns.png"
            png_wide.write_bytes(
                b"\x89PNG\r\n\x1a\n"
                + _mk_chunk(b"IHDR", struct.pack(">IIBBBBB", w_wide, 1, 16, 2, 0, 0, 0))
                + _mk_chunk(b"tRNS", struct.pack(">HHH", *trns_rgb))
                + _mk_chunk(b"IDAT", zlib.compress(bytes(wide_row)))
                + _mk_chunk(b"IEND", b"")
            )
            rgb_wide = _open_bounded_rgb(png_wide)
            self.assertEqual(rgb_wide.size, (w_wide, 1))
            self.assertEqual(rgb_wide.getpixel((0, 0)), (255, 255, 255))
            self.assertEqual(rgb_wide.getpixel((1, 0)), (0x10, 0x20, 0x30))

            # 1b. Valid >65,536-byte compressed IDAT 16-bit RGB+tRNS PNG whose Adler-32 trailer crosses 65,536
            rng_rows = bytearray()
            state = 0x13579BDF
            for y in range(140):
                rng_rows.append(0)
                for x in range(96):
                    if x == 0 and y == 0:
                        rng_rows.extend(struct.pack(">HHH", *trns_rgb))
                    else:
                        state = (state * 1103515245 + 12345) & 0xFFFFFFFF
                        r16 = (state >> 16) & 0xFFFF
                        state = (state * 1103515245 + 12345) & 0xFFFFFFFF
                        g16 = (state >> 16) & 0xFFFF
                        state = (state * 1103515245 + 12345) & 0xFFFFFFFF
                        b16 = (state >> 16) & 0xFFFF
                        if (r16, g16, b16) == trns_rgb:
                            r16 ^= 1
                        rng_rows.extend(struct.pack(">HHH", r16, g16, b16))
            idat_big = zlib.compress(bytes(rng_rows), level=1)
            self.assertGreater(len(idat_big), 65536)
            png_big = root / "big_idat16_trns.png"
            png_big.write_bytes(
                b"\x89PNG\r\n\x1a\n"
                + _mk_chunk(b"IHDR", struct.pack(">IIBBBBB", 96, 140, 16, 2, 0, 0, 0))
                + _mk_chunk(b"tRNS", struct.pack(">HHH", *trns_rgb))
                + _mk_chunk(b"IDAT", idat_big)
                + _mk_chunk(b"IEND", b"")
            )
            rgb_big = _open_bounded_rgb(png_big)
            self.assertEqual(rgb_big.size, (96, 140))
            self.assertEqual(rgb_big.getpixel((0, 0)), (255, 255, 255))

            # 1c. Truncated Adler-32 trailer on 4x4 16-bit RGB+tRNS PNG raises RuntimeError (never TypeError)
            small_rows = b"".join(b"\x00" + struct.pack(">HHH", 0x0400, 0x0800, 0x0C00) * 4 for _ in range(4))
            trunc_idat = zlib.compress(small_rows)[:-2]
            png_trunc = root / "trunc_adler16_trns.png"
            png_trunc.write_bytes(
                b"\x89PNG\r\n\x1a\n"
                + _mk_chunk(b"IHDR", struct.pack(">IIBBBBB", 4, 4, 16, 2, 0, 0, 0))
                + _mk_chunk(b"tRNS", struct.pack(">HHH", *trns_rgb))
                + _mk_chunk(b"IDAT", trunc_idat)
                + _mk_chunk(b"IEND", b"")
            )
            with self.assertRaises(RuntimeError):
                _open_bounded_rgb(png_trunc)

    def test_override_images_enhance_and_staging_isolation(self) -> None:
        """Pillow+NumPy regression for override_images threading with image_enhance and staging dir isolation."""
        try:
            import PIL.Image  # noqa: F401
            import numpy  # noqa: F401
        except ImportError:
            self.skipTest("Pillow and NumPy required for image_enhance override tests")

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            skill_dir = root / "skills" / "ovr_skill"
            assets_dir = skill_dir / "evals" / "assets"
            assets_dir.mkdir(parents=True)
            light_png = assets_dir / "light.png"
            _write_pure_png(light_png, 32, 32, (240, 240, 240), (240, 240, 240))
            ext_dir = root / "external"
            ext_dir.mkdir()
            dark_png = ext_dir / "dark.png"
            _write_pure_png(dark_png, 48, 32, (10, 10, 10), (10, 10, 10))

            (skill_dir / "SKILL.md").write_text("Return JSON with width and tone.\n", encoding="utf-8")
            (skill_dir / "scripts").mkdir()
            (skill_dir / "scripts" / "check.py").write_text(
                "import json\n"
                "def check_runtime(case_input, output, facts=None):\n"
                "    obj = json.loads(output)\n"
                "    imgs = (facts or {}).get('image_stats', {}).get('images', [])\n"
                "    if not imgs:\n"
                "        return ['FIX: expected at least one preprocessed image']\n"
                "    if imgs[0]['width'] != obj.get('width') or imgs[0]['tone'] != obj.get('tone'):\n"
                "        return [f\"FIX: mismatch facts={imgs[0]} obj={obj}\"]\n"
                "    return []\n"
                "def check_grade(case, output):\n"
                "    return []\n",
                encoding="utf-8",
            )
            (skill_dir / "manifest.json").write_text(
                json.dumps(
                    {
                        "id": "ovr_skill",
                        "name": "Override Image Skill",
                        "version": "1.0.0",
                        "domain": "vision",
                        "max_params_b": 3.0,
                        "bare_prompt": "Inspect the image.",
                        "runtime_reads_input": True,
                        "preprocessors": ["image_enhance", "image_stats"],
                        "checker": "scripts/check.py",
                    }
                ),
                encoding="utf-8",
            )
            (skill_dir / "evals" / "dev.jsonl").write_text('{"id":"d1","input":"inspect"}\n', encoding="utf-8")
            (skill_dir / "evals" / "heldout.jsonl").write_text('{"id":"h1","input":"inspect"}\n', encoding="utf-8")
            spec_ovr = load_skill("ovr_skill", root=root)

            class _CaptureBackend:
                def __init__(self) -> None:
                    self.seen_messages: list[list[dict]] = []

                def chat(self, *, model, messages, seed, temperature, max_tokens, think=None, response_schema=None, schema_name=None):
                    self.seen_messages.append(messages)
                    return ChatResponse(
                        content=json.dumps({"width": 48, "tone": "dark"}),
                        thinking="",
                        latency_ms=1.0,
                        tokens_in=10,
                        tokens_out=10,
                        tok_per_sec=100.0,
                    )

            # 1. External image with no case["images"]
            b1 = _CaptureBackend()
            rec1 = run_trial(
                spec_ovr,
                {"id": "live1", "input": "inspect dark"},
                b1,
                "stub-model",
                mode="distilled",
                seed=1,
                temperature=0.0,
                max_tokens=64,
                max_attempts=1,
                think=False,
                skip_grade=True,
                override_images=(dark_png,),
            )
            self.assertTrue(rec1.runtime_passed, rec1.runtime_log)
            user_parts1 = b1.seen_messages[0][1]["content"]
            self.assertIsInstance(user_parts1, list)
            self.assertIn('"width":48', user_parts1[0]["text"])
            self.assertIn('"enhanced_count":1', user_parts1[0]["text"])

            # 2. Conflicting case["images"] (light.png) overridden by dark_png in both facts and multimodal payload
            b2 = _CaptureBackend()
            rec2 = run_trial(
                spec_ovr,
                {"id": "live2", "input": "inspect override", "images": ["evals/assets/light.png"]},
                b2,
                "stub-model",
                mode="distilled",
                seed=1,
                temperature=0.0,
                max_tokens=64,
                max_attempts=1,
                think=False,
                skip_grade=True,
                override_images=(dark_png,),
            )
            self.assertTrue(rec2.runtime_passed, rec2.runtime_log)
            user_parts2 = b2.seen_messages[0][1]["content"]
            self.assertIn('"width":48', user_parts2[0]["text"])
            self.assertIn('"tone":"dark"', user_parts2[0]["text"])
            img_parts2 = [p for p in user_parts2 if p.get("type") == "image_url"]
            self.assertEqual(len(img_parts2), 1)
            # Decode student payload bytes and verify it is the 48x32 dark override, not the 16x16 light case asset (R43-F26)
            import base64 as _b64
            from PIL import Image as _PILImage
            import io as _io
            data_url2 = img_parts2[0]["image_url"]["url"]
            self.assertTrue(data_url2.startswith("data:image/png;base64,"))
            dec_im2 = _PILImage.open(_io.BytesIO(_b64.b64decode(data_url2.split(",", 1)[1])))
            self.assertEqual(dec_im2.size, (48, 32))
            self.assertLess(sum(dec_im2.convert("L").tobytes()) / (48 * 32), 120)

            # 3. Reusing staging_dir with reversed prior outputs never overwrites unread inputs (architect-F3)
            shared_stage = root / "shared_stage"
            pre_a = run_case_preprocess(
                spec_ovr,
                {"id": "s1", "input": "two"},
                staging_dir=shared_stage,
                override_images=(dark_png, light_png),
            )
            self.assertEqual(len(pre_a.enhanced_images), 2)
            bytes_first = pre_a.enhanced_images[0].read_bytes()
            bytes_second = pre_a.enhanced_images[1].read_bytes()
            pre_b = run_case_preprocess(
                spec_ovr,
                {"id": "s2", "input": "reversed"},
                staging_dir=shared_stage,
                override_images=(pre_a.enhanced_images[1], pre_a.enhanced_images[0]),
            )
            self.assertEqual(pre_a.enhanced_images[0].read_bytes(), bytes_first)
            self.assertEqual(pre_a.enhanced_images[1].read_bytes(), bytes_second)
            self.assertEqual([img["tone"] for img in pre_b.facts["image_stats"]["images"]], ["light", "dark"])

    def test_r39_text_formula_date_trns_and_empty_override(self) -> None:
        """Dependency-free regressions for R39 findings (TOTAL =US$50, Q1!B4, semicolon IF, date+in, bad tRNS, empty override)."""
        # 1. Prose label assignment whitespace matrix across all country-dollar AND single-letter prefixes (F6/F9/R42-F15)
        for prefix in ("US$", "USD$", "CAD$", "AUD$", "NZD$", "HKD$", "SGD$", "MXN$", "TWD$", "A$", "C$", "S$", "R$"):
            for sample, exp_cents in (
                (f"TOTAL={prefix}50", 5000),
                (f"TOTAL ={prefix}50", 5000),
                (f"TOTAL = {prefix}50", 5000),
                (f"TOTAL =-{prefix}50", -5000),
                (f"TOTAL ={prefix}50 (including tax)", 5000),
                (f"TOTAL =-{prefix}50 (tax included)", -5000),
                (f"TOTAL ={prefix}50!", 5000),
            ):
                anc = extract_text_anchors(sample)
                self.assertEqual([a["cents"] for a in anc["amounts"]], [exp_cents], f"failed for {sample!r}: {anc}")
                self.assertEqual(anc["cell_refs"], [], f"unexpected cell_refs for {sample!r}: {anc}")
        # Genuine formula using single-letter/country-dollar mixed refs retains cell refs across spacing, spill, and prose-intro forms (R43-F20/F18/F19/F11)
        self.assertEqual(extract_text_anchors("=A$50+C$50")["cell_refs"], ["A$50", "C$50"])
        for f_sample, f_refs in (
            ("TOTAL =A$50+B1", ["A$50", "B1"]),
            ("TOTAL=US$50+B1", ["US$50", "B1"]),
            ("TOTAL = US$50+B1", ["US$50", "B1"]),
            ("TOTAL=-A$50+B1", ["A$50", "B1"]),
            ("TOTAL =CAD$50+B1", ["CAD$50", "B1"]),
            ("TOTAL=B4+US$50", ["B4", "US$50"]),
            ("TOTAL = B4+US$50", ["B4", "US$50"]),
            ("TOTAL=B1+US$50", ["B1", "US$50"]),
            ("TOTAL=-B4+US$50", ["B4", "US$50"]),
            ("TOTAL=2*B4+US$50", ["B4", "US$50"]),
            ("TOTAL=2*US$50", ["US$50"]),
            ("TOTAL = 2*US$50", ["US$50"]),
            ("TOTAL=Table1[Sales]+US$50", ["US$50"]),
            ("TOTAL=US$50+_Sales!B4", ["US$50", "B4"]),
            ("TOTAL=US$50=B1", ["US$50", "B1"]),
            ("TOTAL=US$50%+B1", ["US$50", "B1"]),
            ("TOTAL =A$50#", ["A$50"]),
            ("TOTAL=US$50#", ["US$50"]),
            ("In B4 enter =A$50", ["B4", "A$50"]),
            ("Enter =A$50", ["A$50"]),
            ("Use formula =US$50", ["US$50"]),
            ("Type =C$50", ["C$50"]),
            ("SUM(B4)+AAA$12", ["B4", "AAA$12"]),
            ("=SUM(B4)+AAA$12", ["B4", "AAA$12"]),
            ("SUM(B4)%+AAA$12", ["B4", "AAA$12"]),
            ("=SUM(B4)%+AAA$12", ["B4", "AAA$12"]),
            ("=SUM(B4) % + AAA$12", ["B4", "AAA$12"]),
            ("SUM(B4) % + AAA$12", ["B4", "AAA$12"]),
            ("=SUM(\u7a0e\u7387,US$50)", ["US$50"]),
            ("SUM(\u7a0e\u7387,US$50)", ["US$50"]),
        ):
            fa = extract_text_anchors(f_sample)
            self.assertEqual(fa["cell_refs"], f_refs, f"failed for {f_sample!r}: {fa}")
            self.assertEqual(fa["amounts"], [], f"fabricated currency for {f_sample!r}: {fa}")
        self.assertEqual(extract_text_anchors("TOTAL =A$50:B$60")["ranges"], ["A$50:B$60"])
        for rr_assign in ("TOTAL=$1:$3", "TOTAL = $1:$3", "=SUM(\u7a0e\u7387,$1:$3)"):
            rra = extract_text_anchors(rr_assign)
            self.assertEqual(rra["ranges"], ["$1:$3"], f"{rr_assign!r}: {rra}")
            self.assertEqual(rra["amounts"], [], f"{rr_assign!r}: {rra}")
        # Labeled prose timestamps do NOT fabricate row ranges (R45-F21)
        for ts_sample in ("Start=12:30 PM", "End = 14:45"):
            self.assertEqual(extract_text_anchors(ts_sample)["ranges"], [], ts_sample)
        # Colon-labeled positive single-letter currency receipts preserve amounts while prose `Copy A$1 to B$12` stays cells (R45-F20)
        for col_sample, exp_c in (("Total:A$50", 5000), ("Budget:C$40", 4000), ("Price:S$30", 3000), ("Total:R$20", 2000)):
            ca = extract_text_anchors(col_sample)
            self.assertEqual([a["cents"] for a in ca["amounts"]], [exp_c], f"{col_sample!r}: {ca}")
            self.assertEqual(ca["cell_refs"], [], f"{col_sample!r}: {ca}")
        self.assertEqual(extract_text_anchors("Copy A$1 to B$12")["cell_refs"], ["A$1", "B$12"])
        # Prose monetary subtraction (with/without second currency symbol, month/location after `in`) and case-insensitive rate suffixes (R45-F29/F35/F37/F22)
        for m_sample, exp_cents in (
            ("TOTAL=US$100-42.50 in USD = $57.50", [10000, -4250, 5750]),
            ("TOTAL = US$100-42.50 in USD", [10000, -4250]),
            ("TOTAL=US$100-$42.50 = $57.50", [10000, -4250, 5750]),
            ("TOTAL=US$100-$42.50", [10000, -4250]),
            ("TOTAL = US$50/month", [5000]),
            ("TOTAL = US$50/Month", [5000]),
            ("TOTAL = US$50/MONTH", [5000]),
            ("Total $100-42.50 in usd", [10000, -4250]),
            ("Total $100-42.50 IN USD", [10000, -4250]),
            ("Total $100-42.50 in March", [10000, -4250]),
            ("Total $100-42.50 in Boston", [10000, -4250]),
        ):
            ma = extract_text_anchors(m_sample)
            self.assertEqual([a["cents"] for a in ma["amounts"]], exp_cents, f"{m_sample!r}: {ma}")
            self.assertEqual(ma["unit_numbers"], [], f"{m_sample!r}: {ma}")
        # Labeled currency followed by signed measurement/percentage preserves BOTH amount AND negative measurement (R45-F35/F29)
        u_px = extract_text_anchors("TOTAL=US$100-12.50 px")
        self.assertEqual([a["cents"] for a in u_px["amounts"]], [10000])
        self.assertEqual(u_px["unit_numbers"], [{"value": "-12.50", "unit": "px"}])
        u_px_tight = extract_text_anchors("TOTAL=US$100-12.50px")
        self.assertEqual([a["cents"] for a in u_px_tight["amounts"]], [10000])
        self.assertEqual(u_px_tight["unit_numbers"], [{"value": "-12.50", "unit": "px"}])
        u_pct = extract_text_anchors("TOTAL=US$100-10.00%")
        self.assertEqual([a["cents"] for a in u_pct["amounts"]], [10000])
        self.assertEqual(u_pct["unit_numbers"], [{"value": "-10.00", "unit": "%"}])
        # Unquoted 26..31-char, leading underscore, and Unicode sheet names (R44-F32/F27, R45-F38/F34)
        for sh_expr, exp_sh, exp_cells in (
            ("=SUM(QuarterlyBudgetForecast2026!B4)", ["QuarterlyBudgetForecast2026"], ["B4"]),
            ("=SUM(_Sales!B4)", ["_Sales"], ["B4"]),
            ("=SUM(B4.ABCDEFGHIJKLMNOPQRSTUVW!C5)", ["B4.ABCDEFGHIJKLMNOPQRSTUVW"], ["C5"]),
            ("=SUM(A123456789012345678901234567890!D2)", ["A123456789012345678901234567890"], ["D2"]),
            ("=SUM(\u58f2\u4e0aQ1!B4)", ["\u58f2\u4e0aQ1"], ["B4"]),
            ("=SUM(\u58f2\u4e0a!B4)", ["\u58f2\u4e0a"], ["B4"]),
        ):
            sha = extract_text_anchors(sh_expr)
            self.assertEqual(sha["sheet_names"], exp_sh, f"{sh_expr!r}: {sha}")
            self.assertEqual(sha["cell_refs"], exp_cells, f"{sh_expr!r}: {sha}")
        # Prose after a completed bare call remains currency (R43-F13 control)
        bc_ctrl = extract_text_anchors("SUM(B4) cost $12")
        self.assertEqual(bc_ctrl["cell_refs"], ["B4"])
        self.assertEqual([a["cents"] for a in bc_ctrl["amounts"]], [1200])

        # Standalone structured references vs ordinary bracketed prose (R43-F22)
        for sref in ("Table1[Budget $50]", "Table1[B4]", "Table1[Sheet1]"):
            sr_anc = extract_text_anchors(sref)
            self.assertEqual(sr_anc["amounts"], [], f"{sref!r}: {sr_anc}")
            self.assertEqual(sr_anc["cell_refs"], [], f"{sref!r}: {sr_anc}")
            self.assertEqual(sr_anc["sheet_names"], [], f"{sref!r}: {sr_anc}")
        self.assertEqual([a["cents"] for a in extract_text_anchors("Note [Budget $50]")["amounts"]], [5000])

        # Dotted unquoted sheet names do not split into cell ref + suffix sheet (R43-F21)
        dot_anc = extract_text_anchors("=SUM(Q1.Sales!B4)")
        self.assertEqual(dot_anc["sheet_names"], ["Q1.Sales"])
        self.assertEqual(dot_anc["cell_refs"], ["B4"])

        # Structured headers, sheet qualifiers, and formula strings excluded from measurement extraction (R43-F23)
        for u_sample in (
            "=SUM(Table1[Budget $50 in USD],AAA$12) and 12 in beam",
            "='Budget $50 in USD'!B4 and 12 in beam",
            '=TEXT(B4,"$0.00 in USD") and 12 in beam',
        ):
            u_anc = extract_text_anchors(u_sample)
            self.assertEqual(u_anc["unit_numbers"], [{"value": "12", "unit": "in"}], f"{u_sample!r}: {u_anc}")

        # Chained monetary subtraction followed by English preposition "in USD"/"in total" preserves cents (R43-F14)
        for ch_sample in ("Total $100-42.50 in USD = $57.50", "Total $100-42.50 in total"):
            ch_anc = extract_text_anchors(ch_sample)
            self.assertIn(-4250, [a["cents"] for a in ch_anc["amounts"]], f"{ch_sample!r}: {ch_anc}")
            self.assertEqual(ch_anc["unit_numbers"], [], f"{ch_sample!r}: {ch_anc}")
        self.assertEqual(extract_text_anchors("offset -12.50 px")["unit_numbers"], [{"value": "-12.50", "unit": "px"}])

        # 2. Unquoted, quoted, escaped-apostrophe, currency-bearing, and prose-quote-preceded sheet qualifiers (F3/F8/F10/F13/R42-F16/F14)
        q_anc = extract_text_anchors("=SUM(Q1!B4,Q2!B4)")
        self.assertEqual(q_anc["cell_refs"], ["B4"])
        self.assertEqual(q_anc["sheet_names"], ["Q1", "Q2"])

        qs_anc = extract_text_anchors("=SUM('Q1 Sales'!B4,'Q2 Sales'!B4,'Bob''s Q3'!C5)")
        self.assertEqual(qs_anc["cell_refs"], ["B4", "C5"])
        self.assertEqual(qs_anc["sheet_names"], ["Q1 Sales", "Q2 Sales", "Bob's Q3"])

        # Preceding prose apostrophe or inch mark cannot corrupt formula quote pairing
        for sample in (
            "=SUM('Q1 Sales'!B4,AAA$12)",
            "Don't edit =SUM('Q1 Sales'!B4,AAA$12)",
            "Don't edit =SUM('Bob''s Q3'!B4,AAA$12)",
        ):
            p_anc = extract_text_anchors(sample)
            self.assertEqual(p_anc["cell_refs"], ["B4", "AAA$12"], f"failed for {sample!r}: {p_anc}")
            self.assertEqual(p_anc["amounts"], [], f"fabricated currency for {sample!r}: {p_anc}")
        self.assertEqual(extract_text_anchors("Don't edit =SUM('Q1 Sales'!B4,AAA$12)")["sheet_names"], ["Q1 Sales"])
        self.assertEqual(extract_text_anchors("Don't edit =SUM('Bob''s Q3'!B4,AAA$12)")["sheet_names"], ["Bob's Q3"])

        for sample in (
            '=IF(A1="B4",0,AAA$12)',
            'Use 12" stock and enter =IF(A1="B4",0,AAA$12)',
            'Use 12" stock and enter =IF(A1="B4",0,AAA$12) for 24" pipe',
        ):
            dq_anc = extract_text_anchors(sample)
            self.assertEqual(dq_anc["cell_refs"], ["A1", "AAA$12"], f"failed for {sample!r}: {dq_anc}")
            self.assertEqual(dq_anc["amounts"], [], f"fabricated currency for {sample!r}: {dq_anc}")

        q2_anc = extract_text_anchors("=SUM('Q1'!B4,'Q2'!B4)")
        self.assertEqual(q2_anc["cell_refs"], ["B4"])
        self.assertEqual(q2_anc["sheet_names"], ["Q1", "Q2"])

        sh_anc = extract_text_anchors("='Sheet1 Sales'!B4 and Tab2 summary")
        self.assertEqual(sh_anc["sheet_names"], ["Sheet1 Sales", "Tab2"])
        self.assertEqual(sh_anc["cell_refs"], ["B4"])

        bgt_anc = extract_text_anchors("='Budget $50'!B4")
        self.assertEqual(bgt_anc["sheet_names"], ["Budget $50"])
        self.assertEqual(bgt_anc["cell_refs"], ["B4"])
        self.assertEqual(bgt_anc["amounts"], [])

        # 2b. Sentence-ending exclamation after an absolute cell reference preserves the cell ref (security-blast-F7)
        excl_anc = extract_text_anchors("Copy $B$12!")
        self.assertEqual(excl_anc["cell_refs"], ["$B$12"])
        self.assertEqual(excl_anc["amounts"], [])

        # 3. Semicolon, array-constant {}, structured-table bracket, spill (#), implicit-intersection (@), whole-row, and formatting-mask formulas
        for formula, exp_refs in (
            ("=IF(A1>0;AAA$12;AAA$13)", ["A1", "AAA$12", "AAA$13"]),
            ("=IF(A1>0,AAA$12,AAA$13)", ["A1", "AAA$12", "AAA$13"]),
            ("=SUM({1,2},AAA$12)", ["AAA$12"]),
            ("SUM({1,2},AAA$12)", ["AAA$12"]),
            ("=SUM({1;2},AAA$12)", ["AAA$12"]),
            ("={1;2}+AAA$12", ["AAA$12"]),
            ("=SUM(Table1[Sales],AAA$12)", ["AAA$12"]),
            ("=SUM(Table1[[#All],[Sales]],AAA$12)", ["AAA$12"]),
            ("=SUM(Table1[Q1],AAA$12)", ["AAA$12"]),
            ("=SUM(Table1[Q1],Table1[Q2])", []),
            ("=SUM(Table1[Budget $50],AAA$12)", ["AAA$12"]),
            ("=IFERROR(A1#,AAA$12)", ["A1", "AAA$12"]),
            ("IFERROR(A1#,AAA$12)", ["A1", "AAA$12"]),
            ("=SUM(@A1:B2,AAA$12)", ["A1", "B2", "AAA$12"]),
            ('=TEXT(B4,"$0.00")', ["B4"]),
            ('TEXT(B4,"$0.00")', ["B4"]),
        ):
            f_anc = extract_text_anchors(formula)
            self.assertEqual(f_anc["cell_refs"], exp_refs, f"failed for {formula!r}: {f_anc}")
            self.assertEqual(f_anc["amounts"], [], f"fabricated currency for {formula!r}: {f_anc}")

        # Whole-row and cell ranges with optional whitespace around ':', preserving source order (R43-F21/F20/F22)
        for row_formula in (
            "=SUM($1:$3)",
            "=SUM($1 : $3)",
            "SUM($1:$3)",
            "SUM($1: $3)",
            "=SUM('Q1 Sales'!$1:$3)",
            "=SUM('Q1 Sales'!$1 : $3)",
            "Sheet1!$1:$3",
            "Sheet1!$1 : $3",
        ):
            rr_anc = extract_text_anchors(row_formula)
            self.assertEqual(rr_anc["ranges"], ["$1:$3"], f"missing whole-row range for {row_formula!r}: {rr_anc}")
            self.assertEqual(rr_anc["amounts"], [], f"fabricated currency for {row_formula!r}: {rr_anc}")
        self.assertEqual(extract_text_anchors("=SUM('Q1 Sales'!$1 : $3)")["sheet_names"], ["Q1 Sales"])
        self.assertEqual(extract_text_anchors("=SUM(A1 : B2)")["ranges"], ["A1:B2"])
        self.assertEqual(extract_text_anchors("=SUM($1:$3,A1:B2)")["ranges"], ["$1:$3", "A1:B2"])
        twenty_cell_ranges = ",".join(f"A{k}:B{k}" for k in range(1, 21))
        ord_anc = extract_text_anchors(f"=SUM($1:$3,{twenty_cell_ranges})")
        self.assertEqual(ord_anc["ranges"][0], "$1:$3")
        self.assertEqual(len(ord_anc["ranges"]), 20)
        prose_ctrl = extract_text_anchors('=TEXT(B4,"$0.00") and =SUM($1:$3) for invoice $15.00 or $1 to $3')
        self.assertEqual([a["cents"] for a in prose_ctrl["amounts"]], [1500, 100, 300])

        # Structured-table column header named Sheet1 is excluded from sheet_names while real sheet refs remain (R42-F16)
        st_sheet_anc = extract_text_anchors("=SUM(Sheet2!B4,Table1[Sheet1],AAA$12)")
        self.assertEqual(st_sheet_anc["sheet_names"], ["Sheet2"])
        self.assertEqual(st_sheet_anc["cell_refs"], ["B4", "AAA$12"])
        self.assertEqual(st_sheet_anc["amounts"], [])
        self.assertEqual(extract_text_anchors("=SUM(Table1[Sheet1],AAA$12)")["sheet_names"], [])

        # Long bare uppercase function calls past 256 chars match explicit '=' formulas (R42-F15)
        for arg_count in (40, 85, 120):
            bare_long = "SUM(" + ("A1," * arg_count) + "AAA$12)"
            eq_long = "=" + bare_long
            b_anc = extract_text_anchors(bare_long)
            e_anc = extract_text_anchors(eq_long)
            self.assertEqual(b_anc["cell_refs"], ["A1", "AAA$12"], f"bare arg_count={arg_count}: {b_anc}")
            self.assertEqual(b_anc["amounts"], [], f"bare arg_count={arg_count}: {b_anc}")
            self.assertEqual(b_anc["cell_refs"], e_anc["cell_refs"])

        # 3b. Deterministic O(n) character-access bound on adversarial repeated unmatched brackets/parens (R42-F19)
        from p90.preprocess import _formula_spans as _fspans

        class _CountingStr(str):
            def __new__(cls, val: str):
                obj = super().__new__(cls, val)
                obj.accesses = 0
                return obj

            def __getitem__(self, key):
                self.accesses += 1
                return super().__getitem__(key)

        for pattern in ("=A[", "SUM(", "FOO([", "a=b="):
            s_adv = _CountingStr(pattern * 4000)
            _fspans(s_adv)
            self.assertLessEqual(
                s_adv.accesses,
                len(s_adv) * 16,
                f"non-linear delimiter scan for {pattern!r}: {s_adv.accesses} accesses for len={len(s_adv)}",
            )

        # 4. Date spans excluded from unit_nums so `03/14/2026 in Boston` does not emit 2026 inches (spec-standards-F7)
        d_anc = extract_text_anchors("Meeting on 03/14/2026 in Boston with 12 in beam")
        self.assertIn("03/14/2026", d_anc["dates"])
        self.assertEqual(d_anc["unit_numbers"], [{"value": "12", "unit": "in"}])

        # 5. Malformed 8-byte tRNS on 16-bit truecolor PNG rejected by both shared validator and stdlib parser (security-blast-F5)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            rows_16 = b"".join(b"\x00" + struct.pack(">HHH", 0x0400, 0x0800, 0x0C00) * 4 for _ in range(4))
            bad_trns = root / "bad_trns8.png"
            bad_trns.write_bytes(
                b"\x89PNG\r\n\x1a\n"
                + _mk_chunk(b"IHDR", struct.pack(">IIBBBBB", 4, 4, 16, 2, 0, 0, 0))
                + _mk_chunk(b"tRNS", b"\x00" * 8)
                + _mk_chunk(b"IDAT", zlib.compress(rows_16))
                + _mk_chunk(b"IEND", b"")
            )
            self.assertIsNone(_pure_python_png_stats(bad_trns))
            with self.assertRaises(RuntimeError):
                _extract_image_stats([bad_trns])

            # 6. Empty override_images=() through full run_trial clears case["images"] in both facts and user message (spec-standards-F9)
            skill_dir = root / "skills" / "empty_ovr"
            assets_dir = skill_dir / "evals" / "assets"
            assets_dir.mkdir(parents=True)
            _write_pure_png(assets_dir / "light.png", 16, 16, (240, 240, 240), (240, 240, 240))
            (skill_dir / "SKILL.md").write_text("Return JSON.\n", encoding="utf-8")
            (skill_dir / "scripts").mkdir()
            (skill_dir / "scripts" / "check.py").write_text(
                "def check_runtime(case_input, output, facts=None):\n"
                "    return [] if (facts or {}).get('image_stats', {}).get('count') == 0 else ['FIX: expected 0 images']\n"
                "def check_grade(case, output):\n"
                "    return []\n",
                encoding="utf-8",
            )
            (skill_dir / "manifest.json").write_text(
                json.dumps(
                    {
                        "id": "empty_ovr",
                        "name": "Empty Override Skill",
                        "version": "1.0.0",
                        "domain": "vision",
                        "max_params_b": 3.0,
                        "bare_prompt": "Inspect.",
                        "runtime_reads_input": True,
                        "preprocessors": ["image_stats"],
                        "checker": "scripts/check.py",
                    }
                ),
                encoding="utf-8",
            )
            (skill_dir / "evals" / "dev.jsonl").write_text('{"id":"d1","input":"x"}\n', encoding="utf-8")
            (skill_dir / "evals" / "heldout.jsonl").write_text('{"id":"h1","input":"x"}\n', encoding="utf-8")
            spec_empty = load_skill("empty_ovr", root=root)

            class _EmptyCapBackend:
                def __init__(self) -> None:
                    self.seen_messages: list[list[dict]] = []

                def chat(self, *, model, messages, seed, temperature, max_tokens, think=None, response_schema=None, schema_name=None):
                    self.seen_messages.append(messages)
                    return ChatResponse(content="{}", thinking="", latency_ms=1.0, tokens_in=5, tokens_out=2, tok_per_sec=100.0)

            b_empty = _EmptyCapBackend()
            rec_empty = run_trial(
                spec_empty,
                {"id": "e1", "input": "no images", "images": ["evals/assets/light.png"]},
                b_empty,
                "stub-model",
                mode="distilled",
                seed=1,
                temperature=0.0,
                max_tokens=32,
                max_attempts=1,
                think=False,
                skip_grade=True,
                override_images=(),
            )
            self.assertTrue(rec_empty.runtime_passed, rec_empty.runtime_log)
            user_content = b_empty.seen_messages[0][1]["content"]
            self.assertIsInstance(user_content, str)
            self.assertIn('"count":0', user_content)

            # 7. text_extract-only skill ignores missing image files up to 16 images, while enforcing the 16-image cap (R42-F18)
            (skill_dir / "scripts" / "check.py").write_text(
                "def check_runtime(case_input, output, facts=None):\n"
                "    if facts is None:\n"
                "        return []\n"
                "    return [] if isinstance(facts.get('text_extract'), dict) else ['FIX: expected text_extract']\n"
                "def check_grade(case, output):\n"
                "    return []\n",
                encoding="utf-8",
            )
            (skill_dir / "manifest.json").write_text(
                json.dumps(
                    {
                        "id": "empty_ovr",
                        "name": "Text Only Skill",
                        "version": "1.0.0",
                        "domain": "text",
                        "max_params_b": 3.0,
                        "bare_prompt": "Extract text.",
                        "runtime_reads_input": True,
                        "preprocessors": ["text_extract"],
                        "checker": "scripts/check.py",
                    }
                ),
                encoding="utf-8",
            )
            spec_txt = load_skill("empty_ovr", root=root)
            pre_txt = run_case_preprocess(
                spec_txt,
                {"id": "t1", "input": "Total $42.50 on 2026-12-27", "images": ["evals/assets/does_not_exist.png"] * 16},
            )
            self.assertEqual(pre_txt.facts["text_extract"]["dates"], ["2026-12-27"])
            pre_txt_ovr16 = run_case_preprocess(
                spec_txt,
                {"id": "t1_ovr16", "input": "Total $42.50 on 2026-12-27"},
                override_images=tuple([assets_dir / "light.png"] * 16),
            )
            self.assertEqual(pre_txt_ovr16.facts["text_extract"]["dates"], ["2026-12-27"])
            with self.assertRaisesRegex(RuntimeError, r"17 images; max allowed is 16"):
                run_case_preprocess(
                    spec_txt,
                    {"id": "t1_17", "input": "x", "images": ["evals/assets/does_not_exist.png"] * 17},
                )
            with self.assertRaisesRegex(RuntimeError, r"17 override images; max allowed is 16"):
                run_case_preprocess(
                    spec_txt,
                    {"id": "t1_ovr17", "input": "x"},
                    override_images=tuple([assets_dir / "light.png"] * 17),
                )

            # 8. Shared message builder enforces 16-image cap on both case["images"] and override_images (F11/F10/R42-F14/F17)
            sixteen = ["evals/assets/light.png"] * 16
            seventeen = ["evals/assets/light.png"] * 17
            b_16 = _EmptyCapBackend()
            rec_16 = run_trial(
                spec_txt,
                {"id": "img16", "input": "x", "images": sixteen},
                b_16,
                "stub-model",
                mode="distilled",
                seed=1,
                temperature=0.0,
                max_tokens=32,
                max_attempts=1,
                think=False,
                skip_grade=True,
            )
            self.assertTrue(rec_16.runtime_passed, rec_16.runtime_log)
            self.assertEqual(len([p for p in b_16.seen_messages[0][1]["content"] if p.get("type") == "image_url"]), 16)

            b_ovr16 = _EmptyCapBackend()
            rec_ovr16 = run_trial(
                spec_txt,
                {"id": "ovr16", "input": "x"},
                b_ovr16,
                "stub-model",
                mode="bare",
                seed=1,
                temperature=0.0,
                max_tokens=32,
                max_attempts=1,
                think=False,
                skip_grade=True,
                override_images=tuple([assets_dir / "light.png"] * 16),
            )
            self.assertTrue(rec_ovr16.runtime_passed, rec_ovr16.runtime_log)
            self.assertEqual(len([p for p in b_ovr16.seen_messages[0][1]["content"] if p.get("type") == "image_url"]), 16)
            self.assertEqual(rec_ovr16.attempts, 1)

            with self.assertRaisesRegex(RuntimeError, r"17.*16"):
                run_trial(
                    spec_txt,
                    {"id": "img17", "input": "x", "images": seventeen},
                    _EmptyCapBackend(),
                    "stub-model",
                    mode="distilled",
                    seed=1,
                    temperature=0.0,
                    max_tokens=32,
                    max_attempts=1,
                    think=False,
                    skip_grade=True,
                )
            with self.assertRaisesRegex(RuntimeError, r"17.*16"):
                run_trial(
                    spec_txt,
                    {"id": "ovr17", "input": "x"},
                    _EmptyCapBackend(),
                    "stub-model",
                    mode="bare",
                    seed=1,
                    temperature=0.0,
                    max_tokens=32,
                    max_attempts=1,
                    think=False,
                    skip_grade=True,
                    override_images=tuple([assets_dir / "light.png"] * 17),
                )

            # Bare-mode case["images"] 16-pass / 17-fail boundary exercises _build_user_message directly (R43-F25)
            b_bare16 = _EmptyCapBackend()
            rec_bare16 = run_trial(
                spec_txt,
                {"id": "bare16", "input": "x", "images": sixteen},
                b_bare16,
                "stub-model",
                mode="bare",
                seed=1,
                temperature=0.0,
                max_tokens=32,
                max_attempts=1,
                think=False,
                skip_grade=True,
            )
            self.assertTrue(rec_bare16.runtime_passed, rec_bare16.runtime_log)
            self.assertEqual(len([p for p in b_bare16.seen_messages[0][1]["content"] if p.get("type") == "image_url"]), 16)
            b_bare17 = _EmptyCapBackend()
            with self.assertRaisesRegex(RuntimeError, r"17.*16"):
                run_trial(
                    spec_txt,
                    {"id": "bare17", "input": "x", "images": seventeen},
                    b_bare17,
                    "stub-model",
                    mode="bare",
                    seed=1,
                    temperature=0.0,
                    max_tokens=32,
                    max_attempts=1,
                    think=False,
                    skip_grade=True,
                )
            self.assertEqual(len(b_bare17.seen_messages), 0)

            # PNG bytes saved with .jpg suffix emit validated data:image/png MIME; non-image bytes and unsupported .bin suffixes fail closed in all modes (R43-F24/R44-F34/F18)
            misnamed_jpg = root / "scan.jpg"
            _write_pure_png(misnamed_jpg, 20, 20, (20, 20, 20), (20, 20, 20))
            b_mime = _EmptyCapBackend()
            run_trial(
                spec_empty,
                {"id": "mime1", "input": "check mime"},
                b_mime,
                "stub-model",
                mode="distilled",
                seed=1,
                temperature=0.0,
                max_tokens=32,
                max_attempts=1,
                think=False,
                skip_grade=True,
                override_images=(misnamed_jpg,),
            )
            mime_parts = [p for p in b_mime.seen_messages[0][1]["content"] if p.get("type") == "image_url"]
            self.assertEqual(len(mime_parts), 1)
            self.assertTrue(mime_parts[0]["image_url"]["url"].startswith("data:image/png;base64,"))

            # Non-image file, truncated JPEG/PNG headers, and unsupported .bin suffixes fail closed with 0 backend calls in bare & text-only modes (R44-F34/F18, R45-F41/F33)
            fake_png = root / "fake_scan.png"
            fake_png.write_bytes(b"NOT_A_REAL_PNG_FILE_AT_ALL")
            trunc_jpg = root / "trunc.jpg"
            trunc_jpg.write_bytes(b"\xff\xd8")
            trunc_png = root / "trunc.png"
            trunc_png.write_bytes(b"\x89PNG\r\n\x1a\n")
            png_as_bin = root / "scan.bin"
            _write_pure_png(png_as_bin, 20, 20, (20, 20, 20), (20, 20, 20))
            for bad_img_mode in ("bare", "distilled"):
                for bad_path in (fake_png, trunc_jpg, trunc_png, png_as_bin):
                    b_bad = _EmptyCapBackend()
                    with self.assertRaises(RuntimeError):
                        run_trial(
                            spec_txt,
                            {"id": "bad_img", "input": "x"},
                            b_bad,
                            "stub-model",
                            mode=bad_img_mode,
                            seed=1,
                            temperature=0.0,
                            max_tokens=32,
                            max_attempts=1,
                            think=False,
                            skip_grade=True,
                            override_images=(bad_path,),
                        )
                    self.assertEqual(len(b_bad.seen_messages), 0)

            # Runner & honesty strip id/expected/ground_truth before calling run_case_preprocess (R45-F23)
            seen_pre_cases: list[dict] = []
            import p90.runner as _run_iso
            orig_run_pre = _run_iso.run_case_preprocess

            def _spy_pre(sp, c_obj, **kw):
                seen_pre_cases.append(dict(c_obj))
                return orig_run_pre(sp, c_obj, **kw)

            with mock.patch.object(_run_iso, "run_case_preprocess", side_effect=_spy_pre):
                run_trial(
                    spec_txt,
                    {"id": "secret-id-99", "input": "Total $10", "expected": {"secret": 1}, "ground_truth": "xyz"},
                    _EmptyCapBackend(),
                    "stub-model",
                    mode="distilled",
                    seed=1,
                    temperature=0.0,
                    max_tokens=32,
                    max_attempts=1,
                    think=False,
                    skip_grade=True,
                )
            self.assertEqual(len(seen_pre_cases), 1)
            self.assertNotIn("id", seen_pre_cases[0])
            self.assertNotIn("expected", seen_pre_cases[0])
            self.assertNotIn("ground_truth", seen_pre_cases[0])

            # 512x512 alternating 1px black/white stripes retain within-bin sharpness above 256px grid cap with exact Pillow vs stdlib parity (R44-F19)
            stripe_png = root / "stripes512.png"
            row_even = b"\x00" + (b"\x00\x00\x00\xff\xff\xff" * 256)
            row_odd = b"\x00" + (b"\xff\xff\xff\x00\x00\x00" * 256)
            stripe_raw = b"".join(row_even if (ry & 1) == 0 else row_odd for ry in range(512))
            stripe_png.write_bytes(
                b"\x89PNG\r\n\x1a\n"
                + _mk_chunk(b"IHDR", struct.pack(">IIBBBBB", 512, 512, 8, 2, 0, 0, 0))
                + _mk_chunk(b"IDAT", zlib.compress(stripe_raw))
                + _mk_chunk(b"IEND", b"")
            )
            st_pil = _extract_image_stats([stripe_png])
            self.assertTrue(st_pil["all_images_valid"], st_pil)
            self.assertGreater(st_pil["images"][0]["sharpness"], 200.0)
            st_std = _pure_python_png_stats(stripe_png)
            self.assertIsNotNone(st_std)
            self.assertFalse(st_std[7])
            self.assertEqual(st_pil["images"][0]["sharpness"], st_std[6])

            # Mutating source file after preprocess snapshot does not alter bytes sent to student (R43-F23)
            live_cap = root / "live_cap.png"
            _write_pure_png(live_cap, 24, 24, (15, 15, 15), (15, 15, 15))
            orig_bytes = live_cap.read_bytes()
            import p90.runner as _run_mod
            orig_pre_fn = _run_mod.run_case_preprocess

            def _mutate_after_pre(*args, **kwargs):
                res = orig_pre_fn(*args, **kwargs)
                _write_pure_png(live_cap, 64, 64, (250, 250, 250), (250, 250, 250))
                return res

            b_snap = _EmptyCapBackend()
            with mock.patch.object(_run_mod, "run_case_preprocess", side_effect=_mutate_after_pre):
                run_trial(
                    spec_empty,
                    {"id": "snap1", "input": "check snap"},
                    b_snap,
                    "stub-model",
                    mode="distilled",
                    seed=1,
                    temperature=0.0,
                    max_tokens=32,
                    max_attempts=1,
                    think=False,
                    skip_grade=True,
                    override_images=(live_cap,),
                )
            import base64 as _b64_snap
            sent_url = [p for p in b_snap.seen_messages[0][1]["content"] if p.get("type") == "image_url"][0]["image_url"]["url"]
            self.assertEqual(_b64_snap.b64decode(sent_url.split(",", 1)[1]), orig_bytes)

            # 9. Explicit None snapshot propagates through skill_evidence_hashes/provenance_reasons without rereading (architect-F8)
            import p90.catalog as _cat_mod
            valid_sha = "a" * 64
            with mock.patch("p90.catalog._current_builtin_preprocessor_sha256", side_effect=[None, valid_sha]):
                snap_none = _cat_mod._current_builtin_preprocessor_sha256()
                self.assertIsNone(snap_none)
                h_none = skill_evidence_hashes(spec_txt, builtin_preprocessor_sha256=snap_none)
                self.assertIsNone(h_none["builtin_preprocessor_sha256"])
                reasons_none = provenance_reasons(
                    "empty_ovr",
                    {"mode": "distilled", "provenance": {**h_none, "builtin_preprocessor_sha256": valid_sha}},
                    spec_txt,
                    builtin_preprocessor_sha256=snap_none,
                )
                self.assertTrue(any("unavailable" in r for r in reasons_none), reasons_none)

            # 10. Legacy shipped catalog without builtin_preprocessor_sha256 hits fast cache when zero skills use preprocessors (architect-F6/R42-F10)
            cat_leg = root / "cat_legacy"
            (cat_leg / "site").mkdir(parents=True)
            (cat_leg / "skills").mkdir(parents=True)
            leg_file = cat_leg / "site" / "catalog.json"
            leg_file.write_text(json.dumps({"skills": [{"id": "plain"}], "stats": {"total_tasks": 3}}), encoding="utf-8")
            with mock.patch("p90.catalog.build_catalog", side_effect=AssertionError("legacy 0-preprocessor catalog must hit fast cache")):
                got_leg = load_fast_catalog(cat_leg)
                self.assertEqual(got_leg["stats"]["total_tasks"], 3)
            # Explicit null digest written during an outage MUST rebuild once the preprocessor digest becomes available again (R42-F10)
            leg_file.write_text(
                json.dumps({"builtin_preprocessor_sha256": None, "skills": [{"id": "plain"}], "stats": {"total_tasks": 3}}),
                encoding="utf-8",
            )
            with mock.patch("p90.catalog.build_catalog", return_value={"skills": [], "stats": {"total_tasks": 77}}) as m_null:
                got_null = load_fast_catalog(cat_leg)
                self.assertEqual(got_null["stats"]["total_tasks"], 77)
                m_null.assert_called_once()
            # Catalog with a preprocessor skill and missing digest MUST rebuild
            leg_file.write_text(
                json.dumps({"skills": [{"id": "pre", "preprocessors": ["text_extract"]}], "stats": {"total_tasks": 3}}),
                encoding="utf-8",
            )
            with mock.patch("p90.catalog.build_catalog", return_value={"skills": [], "stats": {"total_tasks": 99}}) as m_reb:
                got_reb = load_fast_catalog(cat_leg)
                self.assertEqual(got_reb["stats"]["total_tasks"], 99)
                m_reb.assert_called_once()
            # Legacy unannotated catalog row MUST still rebuild when a current disk manifest declares preprocessors (R43-F12)
            pre_disk = cat_leg / "skills" / "pre_disk"
            pre_disk.mkdir(parents=True)
            (pre_disk / "manifest.json").write_text(
                json.dumps({"id": "pre_disk", "preprocessors": ["text_extract"]}), encoding="utf-8"
            )
            leg_file.write_text(
                json.dumps({"skills": [{"id": "pre_disk"}], "stats": {"total_tasks": 3}}), encoding="utf-8"
            )
            with mock.patch("p90.catalog.build_catalog", return_value={"skills": [], "stats": {"total_tasks": 88}}) as m_disk:
                got_disk = load_fast_catalog(cat_leg)
                self.assertEqual(got_disk["stats"]["total_tasks"], 88)
                m_disk.assert_called_once()
            # Fresh catalog matching preprocess.py digest MUST still rebuild if a skill's ordered preprocessors changed with preserved mtime (R44-F17)
            cur_sha_now = _cat_mod._current_builtin_preprocessor_sha256()
            (pre_disk / "manifest.json").write_text(
                json.dumps({"id": "pre_disk", "preprocessors": ["image_stats", "image_enhance"]}), encoding="utf-8"
            )
            leg_file.write_text(
                json.dumps(
                    {
                        "builtin_preprocessor_sha256": cur_sha_now,
                        "skills": [{"id": "pre_disk", "preprocessors": ["image_enhance", "image_stats"]}],
                        "stats": {"total_tasks": 3},
                    }
                ),
                encoding="utf-8",
            )
            with mock.patch("p90.catalog.build_catalog", return_value={"skills": [], "stats": {"total_tasks": 66}}) as m_ord:
                got_ord = load_fast_catalog(cat_leg)
                self.assertEqual(got_ord["stats"]["total_tasks"], 66)
                m_ord.assert_called_once()
            # Malformed disk/cache preprocessor types (dict/bool) and top-level vs evidence order mismatch rebuild cleanly without TypeError (R45-F39/F40/F32/F24)
            leg_file.write_text(
                json.dumps(
                    {
                        "builtin_preprocessor_sha256": cur_sha_now,
                        "skills": [{"id": "pre_disk", "preprocessors": True}],
                        "stats": {"total_tasks": 3},
                    }
                ),
                encoding="utf-8",
            )
            with mock.patch("p90.catalog.build_catalog", return_value={"skills": [], "stats": {"total_tasks": 55}}) as m_bool:
                self.assertEqual(load_fast_catalog(cat_leg)["stats"]["total_tasks"], 55)
                m_bool.assert_called_once()
            leg_file.write_text(
                json.dumps(
                    {
                        "builtin_preprocessor_sha256": cur_sha_now,
                        "skills": [
                            {
                                "id": "pre_disk",
                                "preprocessors": ["image_stats", "image_enhance"],
                                "evidence": {"preprocessors": ["image_enhance", "image_stats"]},
                            }
                        ],
                        "stats": {"total_tasks": 3},
                    }
                ),
                encoding="utf-8",
            )
            with mock.patch("p90.catalog.build_catalog", return_value={"skills": [], "stats": {"total_tasks": 44}}) as m_ev:
                self.assertEqual(load_fast_catalog(cat_leg)["stats"]["total_tasks"], 44)
                m_ev.assert_called_once()
            (pre_disk / "manifest.json").write_text(
                json.dumps({"id": "pre_disk", "preprocessors": {"text_extract": False}}), encoding="utf-8"
            )
            leg_file.write_text(
                json.dumps(
                    {
                        "builtin_preprocessor_sha256": cur_sha_now,
                        "skills": [{"id": "pre_disk", "preprocessors": ["text_extract"]}],
                        "stats": {"total_tasks": 3},
                    }
                ),
                encoding="utf-8",
            )
            with mock.patch("p90.catalog.build_catalog", return_value={"skills": [], "stats": {"total_tasks": 33}}) as m_dict:
                self.assertEqual(load_fast_catalog(cat_leg)["stats"]["total_tasks"], 33)
                m_dict.assert_called_once()

            # 11. Honesty audit exercises fact-free runtime on valid peer answers and catches crashes confined to baseline wrong answers (R43-F15)
            h_skill = root / "skills" / "nf_peer_crash"
            (h_skill / "scripts").mkdir(parents=True)
            (h_skill / "evals").mkdir(parents=True)
            (h_skill / "SKILL.md").write_text("Return JSON with v.\n", encoding="utf-8")
            (h_skill / "manifest.json").write_text(
                json.dumps(
                    {
                        "id": "nf_peer_crash",
                        "name": "No-Facts Peer Crash",
                        "version": "1.0.0",
                        "domain": "text",
                        "max_params_b": 3.0,
                        "bare_prompt": "Return JSON with v.",
                        "runtime_reads_input": True,
                        "preprocessors": ["text_extract"],
                        "output_schema": {
                            "type": "object",
                            "properties": {"v": {"type": "string"}},
                            "required": ["v"],
                            "additionalProperties": False,
                        },
                        "checker": "scripts/check.py",
                    }
                ),
                encoding="utf-8",
            )
            (h_skill / "evals" / "dev.jsonl").write_text(
                '{"id":"d1","input":"alpha","expected":{"v":"alpha"}}\n'
                '{"id":"d2","input":"beta","expected":{"v":"beta"}}\n',
                encoding="utf-8",
            )
            (h_skill / "evals" / "heldout.jsonl").write_text(
                '{"id":"h1","input":"gamma","expected":{"v":"gamma"}}\n'
                '{"id":"h2","input":"delta","expected":{"v":"delta"}}\n',
                encoding="utf-8",
            )
            (h_skill / "scripts" / "check.py").write_text(
                "import argparse, json, pathlib\n"
                "def check_runtime(case_input, output, facts=None):\n"
                "    try:\n"
                "        d = json.loads(output)\n"
                "    except Exception:\n"
                "        return ['FIX: json']\n"
                "    if not isinstance(d, dict) or set(d.keys()) != {'v'} or not isinstance(d['v'], str) or not d['v']:\n"
                "        return ['FIX: schema']\n"
                "    if d['v'] == case_input:\n"
                "        return []\n"
                "    if facts is None:\n"
                "        raise ZeroDivisionError('crash on baseline wrong answer')\n"
                "    return ['FIX: mismatch']\n"
                "def check_grade(case, output):\n"
                "    try:\n"
                "        d = json.loads(output)\n"
                "    except Exception:\n"
                "        return ['FIX: json']\n"
                "    return [] if d == case['expected'] else ['FIX: wrong']\n"
                "if __name__ == '__main__':\n"
                "    ap = argparse.ArgumentParser()\n"
                "    ap.add_argument('phase')\n"
                "    ap.add_argument('--case', required=True)\n"
                "    ap.add_argument('--output', required=True)\n"
                "    a = ap.parse_args()\n"
                "    c = json.loads(pathlib.Path(a.case).read_text())\n"
                "    o = pathlib.Path(a.output).read_text()\n"
                "    errs = check_runtime(c.get('input', ''), o, c.get('facts')) if a.phase == 'runtime' else check_grade(c, o)\n"
                "    if errs:\n"
                "        print('\\n'.join(errs))\n"
                "        raise SystemExit(1)\n",
                encoding="utf-8",
            )
            from p90.honesty import audit_skill_honesty
            h_report = audit_skill_honesty("nf_peer_crash", root=root)
            self.assertTrue(any(f.code == "HONESTY_CHECKER_CRASH" for f in h_report.findings), h_report.findings)

            # 12. Fact-free peer leak control runs blank-input control with facts=None, not facts={} (R45-F42)
            (h_skill / "scripts" / "check.py").write_text(
                "import argparse, json, pathlib\n"
                "def check_runtime(case_input, output, facts=None):\n"
                "    try:\n"
                "        d = json.loads(output)\n"
                "    except Exception:\n"
                "        return ['FIX: json']\n"
                "    if not isinstance(d, dict) or set(d.keys()) != {'v'} or not isinstance(d['v'], str) or not d['v']:\n"
                "        return ['FIX: schema']\n"
                "    if d['v'] == case_input:\n"
                "        return []\n"
                "    if facts is None:\n"
                "        # On non-blank case input, leak the case answer; on blank-input control with facts=None, do NOT repeat it.\n"
                "        # On blank-input control with facts=={} (wrong mode!), emit all answers to try to excuse the leak!\n"
                "        if case_input == '':\n"
                "            return ['FIX: baseline blank control']\n"
                "        return [f'FIX: expected {case_input}']\n"
                "    if case_input == '':\n"
                "        return ['FIX: expected alpha beta gamma delta']\n"
                "    return ['FIX: mismatch']\n"
                "def check_grade(case, output):\n"
                "    try:\n"
                "        d = json.loads(output)\n"
                "    except Exception:\n"
                "        return ['FIX: json']\n"
                "    return [] if d == case['expected'] else ['FIX: wrong']\n"
                "if __name__ == '__main__':\n"
                "    ap = argparse.ArgumentParser()\n"
                "    ap.add_argument('phase')\n"
                "    ap.add_argument('--case', required=True)\n"
                "    ap.add_argument('--output', required=True)\n"
                "    a = ap.parse_args()\n"
                "    c = json.loads(pathlib.Path(a.case).read_text())\n"
                "    o = pathlib.Path(a.output).read_text()\n"
                "    errs = check_runtime(c.get('input', ''), o, c.get('facts')) if a.phase == 'runtime' else check_grade(c, o)\n"
                "    if errs:\n"
                "        print('\\n'.join(errs))\n"
                "        raise SystemExit(1)\n",
                encoding="utf-8",
            )
            h_leak_report = audit_skill_honesty("nf_peer_crash", root=root)
            self.assertTrue(
                any(f.code == "HONESTY_RUNTIME_LEAKS_EXPECTED" for f in h_leak_report.findings),
                h_leak_report.findings,
            )


if __name__ == "__main__":
    unittest.main()
