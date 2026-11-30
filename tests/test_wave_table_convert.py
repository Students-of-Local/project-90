"""Tests for the table-convert Project 90 skill, generator, renderer, and checker."""
from __future__ import annotations

import ast
import csv
import importlib.util
import io
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from p90.runner import run_checker, run_renderer  # noqa: E402
from p90.schema import load_jsonl, validate_skill  # noqa: E402
from p90.security import scan_path  # noqa: E402

SKILL_DIR = ROOT / "skills" / "table-convert"
GENERATOR_PATH = ROOT / "scripts" / "eval_generators" / "table-convert.py"
TEST_PATH = Path(__file__).resolve()

BANNED_TOKENS = (
    "don" + "ovan",
    "ba" + "ney",
    "d" + "ba" + "ney",
    "ba" + "ney75",
    "par" + "ish1",
    "rec" + "tory1",
    "cha" + "pel1",
    "mag" + "nus",
    "poly" + "carp",
    "he" + "lives",
)


def _load_generator_module() -> Any:
    spec = importlib.util.spec_from_file_location("gen_table_convert", GENERATOR_PATH)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _row_to_labeled_cells(cols: list[str], row: list[str]) -> list[dict[str, str]]:
    return [{"column": col, "value": val} for col, val in zip(cols, row)]


def _parse_expected_to_extraction(expected_text: str) -> dict[str, Any]:
    raw = expected_text.strip()
    if raw.startswith("["):
        arr = json.loads(raw)
        cols = list(arr[0].keys())
        rows = [_row_to_labeled_cells(cols, [row[c] for c in cols]) for row in arr]
        fmt = "json"
    elif raw.splitlines()[0].startswith("|"):
        lines = raw.splitlines()
        cols = [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", lines[0][1:-1])]
        rows = [
            _row_to_labeled_cells(
                cols,
                [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", ln[1:-1])],
            )
            for ln in lines[2:]
        ]
        fmt = "markdown"
    else:
        parsed = list(csv.reader(io.StringIO(raw)))
        cols = parsed[0]
        rows = [_row_to_labeled_cells(cols, r) for r in parsed[1:]]
        fmt = "csv"
    return {
        "format": fmt,
        "columns": cols,
        "rows": rows,
        "updates": [],
        "drops": [],
        "sort_by": "",
        "sort_desc": False,
        "dedupe": False,
    }


def _extract_entities(cases: list[dict[str, Any]]) -> tuple[set[str], set[str]]:
    headers: set[str] = set()
    cells: set[str] = set()
    for c in cases:
        raw = str(c["expected"]).strip()
        if raw.startswith("["):
            arr = json.loads(raw)
            cols = list(arr[0].keys())
            raw_rows = [[row[col] for col in cols] for row in arr]
        elif raw.splitlines()[0].startswith("|"):
            lines = raw.splitlines()
            cols = [cell.strip().replace("\\|", "|") for cell in re.split(r"(?<!\\)\|", lines[0][1:-1])]
            raw_rows = [
                [cell.strip().replace("\\|", "|") for cell in re.split(r"(?<!\\)\|", ln[1:-1])]
                for ln in lines[2:]
            ]
        else:
            parsed = list(csv.reader(io.StringIO(raw)))
            cols = parsed[0]
            raw_rows = parsed[1:]
        for h in cols:
            headers.add(h.strip().casefold())
        for r in raw_rows:
            for cell in r:
                norm = cell.strip().casefold()
                if len(norm) >= 3 and not re.fullmatch(r"[-+.$€£0-9,: ]+", norm):
                    cells.add(norm)
    return headers, cells


class TestTableConvertSkill(unittest.TestCase):
    renderer = SKILL_DIR / "scripts" / "render.py"
    checker = SKILL_DIR / "scripts" / "check.py"

    def setUp(self) -> None:
        self.dev_list = load_jsonl(SKILL_DIR / "evals" / "dev.jsonl")
        self.heldout_list = load_jsonl(SKILL_DIR / "evals" / "heldout.jsonl")
        self.dev = {c["id"]: c for c in self.dev_list}
        self.heldout = {c["id"]: c for c in self.heldout_list}

    def test_security_scan_and_schema_validation(self) -> None:
        rep = scan_path(SKILL_DIR, strict=True)
        self.assertTrue(rep.passed, f"Security scan failed: {rep.findings}")
        self.assertEqual(rep.findings, [])
        errs = validate_skill("table-convert", ROOT)
        self.assertEqual(errs, [], f"Skill validation failed: {errs}")
        tasks = json.loads((ROOT / "registry" / "tasks.json").read_text(encoding="utf-8")).get("tasks", [])
        self.assertIn("table-convert", {t["id"] for t in tasks})

    def test_manifest_and_skill_md_discipline(self) -> None:
        manifest = json.loads((SKILL_DIR / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["id"], "table-convert")
        self.assertEqual(manifest["domain"], "data-extract")
        self.assertEqual(manifest["fulfills"], ["table-convert"])
        self.assertLessEqual(manifest["max_params_b"], 3.0)
        self.assertFalse(manifest["think"])
        self.assertEqual(manifest["renderer"], "scripts/render.py")
        self.assertEqual(manifest["checker"], "scripts/check.py")
        self.assertGreater(len(manifest["bare_prompt"]), 40)
        self.assertNotIn("bare_output_schema", manifest)
        schema_str = json.dumps(manifest["output_schema"])
        self.assertNotIn("anyOf", schema_str)
        self.assertNotIn("minLength", schema_str)
        cell_schema = manifest["output_schema"]["properties"]["rows"]["items"]["items"]
        self.assertEqual(cell_schema["required"], ["column", "value"])

        skill_text = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
        lines = skill_text.splitlines()
        self.assertLessEqual(len(lines), 95, f"SKILL.md too long: {len(lines)} lines")
        self.assertNotIn("```", skill_text)
        self.assertIsNone(re.search(r"\b(?:never|do\s+not|don't|must\s+not|cannot)\b", skill_text, re.I))

    def test_renderer_is_pure_function_of_input_only(self) -> None:
        render_src = self.renderer.read_text(encoding="utf-8")
        self.assertNotIn("case_input", render_src)
        self.assertNotIn('case["input"]', render_src)
        self.assertNotIn("case['input']", render_src)
        self.assertNotIn("case.get(", render_src)
        self.assertIsNone(re.search(r"Path\(\s*args\.case\s*\)", render_src))
        self.assertIsNone(re.search(r"FIX:[^\n]*(?:apply\s+override|set\s+\S+\s+to\s+)", render_src, re.I))

        tree = ast.parse(render_src)
        for node in ast.walk(tree):
            if isinstance(node, ast.Subscript) and isinstance(node.value, ast.Name) and node.value.id == "case":
                self.fail("render.py must never subscript `case`")
            if isinstance(node, ast.FunctionDef) and node.name == "main":
                for sub in ast.walk(node):
                    if isinstance(sub, ast.Call) and isinstance(sub.func, ast.Attribute):
                        if (
                            sub.func.attr == "read_text"
                            and isinstance(sub.func.value, ast.Call)
                            and sub.func.value.args
                            and isinstance(sub.func.value.args[0], ast.Attribute)
                            and sub.func.value.args[0].attr == "case"
                        ):
                            self.fail("render.py main() must never read args.case")

        checker_src = self.checker.read_text(encoding="utf-8")
        checker_tree = ast.parse(checker_src)
        for node in checker_tree.body:
            if isinstance(node, ast.FunctionDef) and node.name != "check_grade":
                for sub in ast.walk(node):
                    if isinstance(sub, ast.Constant) and sub.value == "expected":
                        self.fail(f"Layer 1 / helper {node.name} must never access 'expected'")
                if node.name == "check_runtime":
                    rt_src = ast.get_source_segment(checker_src, node) or ""
                    self.assertIsNone(re.search(r"FIX:[^\n]*(?:apply\s+override|set\s+\S+\s+to\s+)", rt_src, re.I))

        # Verify subprocess render.py works without --case and ignores conflicting/nonexistent --case
        sample_payload = json.dumps(
            {
                "format": "csv",
                "columns": ["Key", "Value"],
                "rows": [[{"column": "Key", "value": "K-1"}, {"column": "Value", "value": "Alpha"}]],
                "updates": [],
                "drops": [],
                "sort_by": "",
                "sort_desc": False,
                "dedupe": False,
            }
        )
        with tempfile.TemporaryDirectory(prefix="p90-pure-render-") as tmp:
            tmp_dir = Path(tmp)
            in_file = tmp_dir / "in.json"
            bogus_case = tmp_dir / "bogus_case.json"
            in_file.write_text(sample_payload, encoding="utf-8")
            bogus_case.write_text("{not valid json", encoding="utf-8")

            p_no_case = subprocess.run(
                [sys.executable, str(self.renderer), "--input", str(in_file)],
                capture_output=True,
                text=True,
                check=False,
            )
            p_bogus_case = subprocess.run(
                [sys.executable, str(self.renderer), "--input", str(in_file), "--case", str(bogus_case)],
                capture_output=True,
                text=True,
                check=False,
            )
            p_missing_case = subprocess.run(
                [sys.executable, str(self.renderer), "--input", str(in_file), "--case", str(tmp_dir / "missing.json")],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(p_no_case.returncode, 0, p_no_case.stderr)
            self.assertEqual(p_no_case.stdout.strip(), "Key,Value\nK-1,Alpha")
            self.assertEqual(p_bogus_case.returncode, 0)
            self.assertEqual(p_bogus_case.stdout, p_no_case.stdout)
            self.assertEqual(p_missing_case.returncode, 0)
            self.assertEqual(p_missing_case.stdout, p_no_case.stdout)

    def test_no_forbidden_identifiers_anywhere(self) -> None:
        files_to_check = [
            SKILL_DIR / "manifest.json",
            SKILL_DIR / "SKILL.md",
            SKILL_DIR / "scripts" / "render.py",
            SKILL_DIR / "scripts" / "check.py",
            SKILL_DIR / "evals" / "dev.jsonl",
            SKILL_DIR / "evals" / "heldout.jsonl",
            GENERATOR_PATH,
            TEST_PATH,
        ]
        for path in files_to_check:
            text_cf = path.read_text(encoding="utf-8").casefold()
            for tok in BANNED_TOKENS:
                self.assertNotIn(tok, text_cf, f"Banned token {tok!r} found in {path.name}")

        gen = _load_generator_module()
        for split in ("dev", "heldout"):
            blob = json.dumps(gen.generate_cases(split), ensure_ascii=False).casefold()
            for tok in BANNED_TOKENS:
                self.assertNotIn(tok, blob, f"Banned token {tok!r} found in generated {split} output")

    def test_generator_determinism_and_split_disjointness(self) -> None:
        gen = _load_generator_module()
        dev_a = gen.generate_cases("dev")
        dev_b = gen.generate_cases("dev")
        ho_a = gen.generate_cases("heldout")
        ho_b = gen.generate_cases("heldout")

        self.assertEqual(dev_a, dev_b)
        self.assertEqual(ho_a, ho_b)
        self.assertEqual(dev_a, self.dev_list)
        self.assertEqual(ho_a, self.heldout_list)
        self.assertEqual(len(self.dev_list), 12)
        self.assertEqual(len(self.heldout_list), 12)

        for tier in ("t1", "t2", "t3"):
            self.assertEqual(sum(1 for c in self.dev_list if f"-{tier}-" in c["id"]), 4)
            self.assertEqual(sum(1 for c in self.heldout_list if f"-{tier}-" in c["id"]), 4)

        dev_headers, dev_cells = _extract_entities(self.dev_list)
        ho_headers, ho_cells = _extract_entities(self.heldout_list)
        self.assertEqual(dev_headers & ho_headers, set(), f"Shared headers: {dev_headers & ho_headers}")
        self.assertEqual(dev_cells & ho_cells, set(), f"Shared entity cells: {dev_cells & ho_cells}")

        skill_examples = [
            ("Catalog", "Book", "Shelf", "BK-11", "Northern Atlas", "BK-19", "Botany Guide"),
            ("Condition", "Tool", "Bay", "Lathe", "Bay-1", "Router", "Bay-3", "Planer", "Bay-2", "Chisel", "Bay-0"),
            ("Route", "Driver", "Stops", "East-Loop", "Tessa Holloway", "South-Loop", "Gavin Bell", "West-Loop", "Nóra Quinn", "Nóra"),
        ]
        skill_tokens = {tok.casefold() for group in skill_examples for tok in group}
        self.assertEqual(skill_tokens & (dev_headers | dev_cells), set())
        self.assertEqual(skill_tokens & (ho_headers | ho_cells), set())

    def test_all_dev_and_heldout_golden_outputs_render_without_case(self) -> None:
        with tempfile.TemporaryDirectory(prefix="p90-render-all-") as tmp:
            tmp_dir = Path(tmp)
            for idx, case in enumerate((*self.dev_list, *self.heldout_list)):
                extraction = _parse_expected_to_extraction(str(case["expected"]))
                raw_json = json.dumps(extraction, ensure_ascii=False)

                # Omit --case completely via run_renderer
                rendered = run_renderer(self.renderer, raw_json)
                self.assertTrue(rendered.passed, f"{case['id']}: render failed: {rendered.output}")
                self.assertEqual(rendered.output, case["expected"], f"{case['id']}: rendered != expected")

                # Omit --case explicitly via direct CLI subprocess
                in_file = tmp_dir / f"case_{idx}.json"
                in_file.write_text(raw_json, encoding="utf-8")
                proc = subprocess.run(
                    [sys.executable, str(self.renderer), "--input", str(in_file)],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(proc.returncode, 0, f"{case['id']}: CLI render failed: {proc.stderr}")
                self.assertEqual(proc.stdout.strip(), case["expected"], f"{case['id']}: CLI output != expected")

                runtime_payload = {"id": case["id"], "input": case["input"]}
                rt = run_checker(self.checker, "runtime", runtime_payload, rendered.output)
                self.assertTrue(rt.passed, f"{case['id']}: runtime failed: {rt.output}")

                gr = run_checker(self.checker, "grade", case, rendered.output)
                self.assertTrue(gr.passed, f"{case['id']}: grade failed: {gr.output}")

    def test_renderer_normalization_alignment_overrides_dedupe_and_sort(self) -> None:
        # 1. Wrapper cleanup, NFC Unicode, and Markdown pipe escaping idempotence (no --case)
        raw_no_case = json.dumps(
            {
                "format": " Markdown ",
                "columns": [" **Name:** ", ' "Role" '],
                "rows": [
                    [
                        {"column": " **Name:** ", "value": "  **Ada  Lovelace** "},
                        {"column": "Role", "value": "  `Engineer`  "},
                    ],
                    [
                        {"column": "Role", "value": "Lead \\| Ops"},
                        {"column": "Name", "value": '"Grace Hopper"'},
                    ],
                ],
                "updates": [],
                "drops": [],
                "sort_by": "",
                "sort_desc": False,
                "dedupe": False,
            }
        )
        res = run_renderer(self.renderer, raw_no_case)
        self.assertTrue(res.passed, res.output)
        self.assertIn("| Name         | Role        |", res.output)
        self.assertIn("| Grace Hopper | Lead \\| Ops |", res.output)

        # 2. Dev override + drop + preserved diacritics + folded update key match (no --case)
        c_inv = self.dev["dev-t2-csv-override-unicode"]
        raw_inv = json.dumps(
            {
                "format": "CSV",
                "columns": ["Vendor", "City", "Balance", "Due"],
                "rows": [
                    _row_to_labeled_cells(["Vendor", "City", "Balance", "Due"], ["Renée Laurent", '"Lyon, France"', "-145.50", "2024-02-29"]),
                    _row_to_labeled_cells(["Vendor", "City", "Balance", "Due"], ["Søren Kjeldsen", "Aarhus", "0.00", "2024-03-15"]),
                    _row_to_labeled_cells(["Vendor", "City", "Balance", "Due"], ["Pinecrest Mill", "Boise", "210.00", "2024-04-01"]),
                    _row_to_labeled_cells(["Vendor", "City", "Balance", "Due"], ["Łukasz Nowak", "Gdansk", "580.25", "2024-02-29"]),
                ],
                "updates": [{"row_key": "Soren Kjeldsen", "column": "balance", "new_value": "320.00"}],
                "drops": ["Pinecrest Mill"],
                "sort_by": "",
                "sort_desc": False,
                "dedupe": False,
            },
            ensure_ascii=False,
        )
        r_inv = run_renderer(self.renderer, raw_inv)
        self.assertTrue(r_inv.passed, r_inv.output)
        self.assertEqual(r_inv.output, c_inv["expected"])
        self.assertTrue(run_checker(self.checker, "grade", c_inv, r_inv.output).passed)

        # 3. Shuffled cell pairs + numeric sort + ties + empty tail (no --case)
        c_sort = self.dev["dev-t2-json-boundary-sort"]
        raw_sort = json.dumps(
            {
                "format": "json",
                "columns": ["Batch", "Weight", "Arrival", "Notes"],
                "rows": [
                    [
                        {"column": "Weight", "value": "12.5"},
                        {"column": "Batch", "value": "B-701"},
                        {"column": "Arrival", "value": "2024-02-29"},
                        {"column": "Notes", "value": "Fragile optics"},
                    ],
                    _row_to_labeled_cells(["Batch", "Weight", "Arrival", "Notes"], ["B-702", "0", "2024-03-01", ""]),
                    _row_to_labeled_cells(["Batch", "Weight", "Arrival", "Notes"], ["B-703", "12.5", "2024-03-04", "Cleared by José Méndez"]),
                    _row_to_labeled_cells(["Batch", "Weight", "Arrival", "Notes"], ["B-704", "-2.5", "2024-03-05", "Credit tare adjustment"]),
                ],
                "updates": [],
                "drops": [],
                "sort_by": "weight",
                "sort_desc": False,
                "dedupe": False,
            },
            ensure_ascii=False,
        )
        r_sort = run_renderer(self.renderer, raw_sort)
        self.assertTrue(r_sort.passed, r_sort.output)
        self.assertEqual(r_sort.output, c_sort["expected"])

        # 4. Dedupe + override (no --case)
        c_ded = self.dev["dev-t2-csv-dedupe-distractor"]
        cols_ded = ["Asset", "Seat Owner", "Expires", "Tier"]
        raw_ded = json.dumps(
            {
                "format": "csv",
                "columns": cols_ded,
                "rows": [
                    _row_to_labeled_cells(cols_ded, ["LIC-81", "Maya Lin", "2025-11-30", "Standard"]),
                    _row_to_labeled_cells(cols_ded, ["LIC-82", "Owen Gallagher", "2025-09-15", "Pro"]),
                    _row_to_labeled_cells(cols_ded, ["LIC-82", "Owen Gallagher", "2025-09-15", "Pro"]),
                    _row_to_labeled_cells(cols_ded, ["LIC-83", "Amina Farah", "2026-01-20", "Standard"]),
                ],
                "updates": [{"row_key": "Maya Lin", "column": "Tier", "new_value": "Enterprise"}],
                "drops": [],
                "sort_by": "",
                "sort_desc": False,
                "dedupe": True,
            }
        )
        r_ded = run_renderer(self.renderer, raw_ded)
        self.assertTrue(r_ded.passed, r_ded.output)
        self.assertEqual(r_ded.output, c_ded["expected"])

        # 5. Tier 3 shuffled cell labels aligned purely from --input + update + sort (no --case)
        c_t3 = self.dev["dev-t3-markdown-shuffled"]
        raw_t3 = json.dumps(
            {
                "format": "markdown",
                "columns": ["Service", "Env", "Port", "Owner"],
                "rows": [
                    [
                        {"column": "Port", "value": "8443"},
                        {"column": "Env", "value": "prod"},
                        {"column": "Owner", "value": "Inès Chevalier"},
                        {"column": "Service", "value": "**auth-svc**"},
                    ],
                    [
                        {"column": "Owner", "value": "Priya Nair"},
                        {"column": "Port", "value": "7070"},
                        {"column": "Service", "value": "**ingest-svc**"},
                        {"column": "Env", "value": "prod"},
                    ],
                    [
                        {"column": "Owner", "value": "Tarek Zayd"},
                        {"column": "Service", "value": "search-svc"},
                        {"column": "Env", "value": "**dev**"},
                        {"column": "Port", "value": "9200"},
                    ],
                    [
                        {"column": "Env", "value": "staging"},
                        {"column": "Port", "value": "8025"},
                        {"column": "Service", "value": "**mailer-svc**"},
                        {"column": "Owner", "value": "Liam Foster"},
                    ],
                ],
                "updates": [{"row_key": "search-svc", "column": "Port", "new_value": "8445"}],
                "drops": [],
                "sort_by": "Port",
                "sort_desc": False,
                "dedupe": False,
            },
            ensure_ascii=False,
        )
        r_t3 = run_renderer(self.renderer, raw_t3)
        self.assertTrue(r_t3.passed, r_t3.output)
        self.assertEqual(r_t3.output, c_t3["expected"])

        # 6. Tier 3 descending sort with ties + override (no --case)
        c_t3s = self.dev["dev-t3-markdown-stress"]
        cols_t3s = ["Bin", "Zone", "Item", "Count"]
        raw_t3s = json.dumps(
            {
                "format": "markdown",
                "columns": cols_t3s,
                "rows": [
                    _row_to_labeled_cells(cols_t3s, ["BIN-F3", "North", "Clamp Bracket", "19"]),
                    _row_to_labeled_cells(cols_t3s, ["BIN-A1", "North", "**Copper Coil**", "42"]),
                    _row_to_labeled_cells(cols_t3s, ["BIN-B4", "South", "Steel Gasket", "0"]),
                    _row_to_labeled_cells(cols_t3s, ["BIN-E5", "Central", "**Sensor Cap**", "**19**"]),
                    _row_to_labeled_cells(cols_t3s, ["BIN-D8", "West", "Fiber Spool", "115"]),
                ],
                "updates": [{"row_key": "BIN-B4", "column": "Count", "new_value": "64"}],
                "drops": [],
                "sort_by": "Count",
                "sort_desc": True,
                "dedupe": False,
            }
        )
        r_t3s = run_renderer(self.renderer, raw_t3s)
        self.assertTrue(r_t3s.passed, r_t3s.output)
        self.assertEqual(r_t3s.output, c_t3s["expected"])

    def test_renderer_rejects_invalid_inputs(self) -> None:
        bad_payloads = [
            "",
            "```json\n{}\n```",
            "not json",
            json.dumps({"format": "xml", "columns": ["A", "B"], "rows": [_row_to_labeled_cells(["A", "B"], ["1", "2"])]}),
            json.dumps({"format": "csv", "columns": ["A", "B"], "rows": [["1", "2"]]}),
            json.dumps({"format": "csv", "columns": ["A", "B"], "rows": [[{"column": "A", "value": "1"}]]}),
            json.dumps({"format": "csv", "columns": ["A", "B"], "rows": [[{"column": "C", "value": "1"}, {"column": "B", "value": "2"}]]}),
            json.dumps({"format": "csv", "columns": ["A", "B"], "rows": [[{"column": "A", "value": "1"}, {"column": "A", "value": "2"}]]}),
            json.dumps({"format": "csv", "columns": ["A", "A"], "rows": [_row_to_labeled_cells(["A", "B"], ["1", "2"])]}),
            json.dumps({"format": "csv", "columns": ["A", "B"], "rows": [_row_to_labeled_cells(["A", "B"], ["1", "2"])], "sort_by": "Missing"}),
            json.dumps(
                {
                    "format": "csv",
                    "columns": ["A", "B"],
                    "rows": [_row_to_labeled_cells(["A", "B"], ["1", "2"])],
                    "updates": [{"row_key": "1", "column": "Missing", "new_value": "9"}],
                }
            ),
            json.dumps(
                {
                    "format": "csv",
                    "columns": ["A", "B"],
                    "rows": [_row_to_labeled_cells(["A", "B"], ["1", "2"])],
                    "updates": [{"row_key": "NoSuchRow", "column": "B", "new_value": "9"}],
                }
            ),
            json.dumps({"format": "csv", "columns": ["A", "B"], "rows": [_row_to_labeled_cells(["A", "B"], ["1", "2"])], "drops": ["1"]}),
            json.dumps({"format": "csv", "columns": ["A", "B"], "rows": [_row_to_labeled_cells(["A", "B"], ["1", "2"])], "extra": 1}),
        ]
        for raw in bad_payloads:
            res = run_renderer(self.renderer, raw)
            self.assertFalse(res.passed, f"Expected renderer failure for {raw!r}")
            self.assertIn("FIX:", res.output)

    def test_checker_rejects_runtime_and_grade_failures(self) -> None:
        c_md = self.dev["dev-t1-markdown-ascii"]
        rt_md = {"id": c_md["id"], "input": c_md["input"]}
        c_csv = self.dev["dev-t1-csv-prose"]
        rt_csv = {"id": c_csv["id"], "input": c_csv["input"]}
        c_json = self.dev["dev-t1-json-ascii"]
        rt_json = {"id": c_json["id"], "input": c_json["input"]}
        c_sort = self.dev["dev-t2-json-boundary-sort"]
        rt_sort = {"id": c_sort["id"], "input": c_sort["input"]}

        # Empty, fences, preamble
        for bad in ("", "```markdown\n| A | B |\n```", "Here is the table:\n| A | B |"):
            res = run_checker(self.checker, "runtime", rt_md, bad)
            self.assertFalse(res.passed)
            self.assertIn("FIX:", res.output)

        # Wrong format (CSV when Markdown requested, Markdown when CSV requested, CSV when JSON requested)
        self.assertFalse(run_checker(self.checker, "runtime", rt_md, c_csv["expected"]).passed)
        self.assertFalse(run_checker(self.checker, "runtime", rt_csv, c_md["expected"]).passed)
        self.assertFalse(run_checker(self.checker, "runtime", rt_json, c_csv["expected"]).passed)

        # Unaligned Markdown pipes and short dashes
        unaligned_md = (
            "| Hostname | Region | Memory | Status |\n"
            "| --- | --- | --- | --- |\n"
            "| app-01 | us-east | 16 GB | Active |"
        )
        r_unaligned = run_checker(self.checker, "runtime", rt_md, unaligned_md)
        self.assertFalse(r_unaligned.passed)
        self.assertIn("misaligned", r_unaligned.output)

        # Malformed JSON (numeric instead of string)
        bad_json_type = json.dumps(
            [{"SKU": "HW-201", "Product": "Hex Wrench Set", "Unit Price": "$24.50", "Stock": 18}]
        )
        r_jtype = run_checker(self.checker, "runtime", rt_json, bad_json_type)
        self.assertFalse(r_jtype.passed)
        self.assertIn("must be a string", r_jtype.output)

        # Hallucinated ungrounded cell value
        hallucinated_csv = "Member,Squad,Location,Ext\nGhost User,Platform,Austin,4102"
        r_hall = run_checker(self.checker, "runtime", rt_csv, hallucinated_csv)
        self.assertFalse(r_hall.passed)
        self.assertIn("does not preserve", r_hall.output)

        # Unsorted JSON when ascending sort requested
        unsorted_json = json.dumps(
            [
                {"Batch": "B-701", "Weight": "12.5", "Arrival": "2024-02-29", "Notes": "Fragile optics"},
                {"Batch": "B-704", "Weight": "-2.5", "Arrival": "2024-03-05", "Notes": "Credit tare adjustment"},
            ]
        )
        r_unsort = run_checker(self.checker, "runtime", rt_sort, unsorted_json)
        self.assertFalse(r_unsort.passed)
        self.assertIn("not sorted ascending", r_unsort.output)

        # Grade rejects valid runtime table that misses an override or drop
        c_inv = self.dev["dev-t2-csv-override-unicode"]
        missed_override_csv = (
            'Vendor,City,Balance,Due\n'
            'Renée Laurent,"Lyon, France",-145.50,2024-02-29\n'
            'Søren Kjeldsen,Aarhus,0.00,2024-03-15\n'
            'Łukasz Nowak,Gdansk,580.25,2024-02-29'
        )
        self.assertTrue(run_checker(self.checker, "runtime", {"id": c_inv["id"], "input": c_inv["input"]}, missed_override_csv).passed)
        r_grade_fail = run_checker(self.checker, "grade", c_inv, missed_override_csv)
        self.assertFalse(r_grade_fail.passed)
        self.assertIn("FAIL:", r_grade_fail.output)


if __name__ == "__main__":
    unittest.main()
