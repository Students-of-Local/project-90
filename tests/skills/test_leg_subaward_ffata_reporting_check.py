"""Unit tests for the leg-subaward-ffata-reporting renderer and checker.

Proves the manifest contract (twenty exact task ids in spec order, flat two-key schema,
sampling pins, two distinct honesty probes), the four-line brief shape, unique cues and key
signatures, prefix-agnostic parser tolerance, misroute recovery, input-grounded cross-case
rejection, renderer and checker parity, and an 80/80 CLI round trip through render then check
in both runtime and grade phases, including tampering and negative cases.
"""

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "skills" / "leg-subaward-ffata-reporting"
SCRIPTS = SKILL_DIR / "scripts"
MANIFEST_PATH = SKILL_DIR / "manifest.json"
DEV = SKILL_DIR / "evals" / "dev.jsonl"
HELDOUT = SKILL_DIR / "evals" / "heldout.jsonl"

SPEC_IDS = [
    "leg-subaward-ffata-reporting",
    "leg-subcontracting-flowdown",
    "leg-subcontractor-isa-flowdown",
    "leg-subpoena-cloud-tenant-audit",
    "leg-subpoena-request-matrix",
    "leg-subprocessor-list-diff",
    "leg-subsidiary-bank-sig-rbac",
    "leg-sunshine-open-meetings-chk",
    "leg-supercap-carveout-extract",
    "leg-supply-modern-slavery-check",
    "leg-support-access-pam-check",
    "leg-support-tier-eol-extract",
    "leg-survival-clause-audit",
    "leg-take-or-pay-trueup",
    "leg-talent-release-rights-qa",
    "leg-tar-elusion-binomial-calc",
    "leg-tax-court-90day-petition",
    "leg-tax-lien-redemption-calc",
    "leg-tax-withholding-grossup",
    "leg-tcf-gpp-string-decode",
]

ENV = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


RENDER = _load("leg_ffata_render", SCRIPTS / "render.py")
CHECK = _load("leg_ffata_check", SCRIPTS / "check.py")
MANIFEST = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))


def _cases(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


DEV_CASES = _cases(DEV)
HELDOUT_CASES = _cases(HELDOUT)
ALL_CASES = DEV_CASES + HELDOUT_CASES


def _card(case):
    return json.dumps({"task_id": case["task_id"], "lines": case["input"].splitlines()})


def _render_text(card_text):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "card.json"
        path.write_text(card_text, encoding="utf-8")
        return subprocess.run(
            [sys.executable, str(SCRIPTS / "render.py"), "--input", str(path)],
            capture_output=True, text=True, env=ENV, timeout=60,
        )


def _check_text(phase, case, output_text, mode_flag=False):
    with tempfile.TemporaryDirectory() as tmp:
        case_path = Path(tmp) / "case.json"
        out_path = Path(tmp) / "output.txt"
        case_path.write_text(json.dumps(case), encoding="utf-8")
        out_path.write_text(output_text, encoding="utf-8")
        args = [sys.executable, str(SCRIPTS / "check.py")]
        args += ["--mode", phase] if mode_flag else [phase]
        args += ["--case", str(case_path), "--output", str(out_path)]
        return subprocess.run(args, capture_output=True, text=True, env=ENV, timeout=60)


class ManifestContractTests(unittest.TestCase):
    def test_twenty_spec_ids_are_fulfilled_in_order(self):
        self.assertEqual(MANIFEST["id"], SKILL_DIR.name)
        self.assertEqual(MANIFEST["fulfills"], SPEC_IDS)
        self.assertEqual(len(SPEC_IDS), 20)
        self.assertEqual(MANIFEST["output_schema"]["properties"]["task_id"]["enum"], SPEC_IDS)
        self.assertEqual(sorted(CHECK.SOLVERS), sorted(SPEC_IDS))

    def test_flat_two_key_output_schema(self):
        schema = MANIFEST["output_schema"]
        self.assertEqual(schema["type"], "object")
        self.assertIs(schema["additionalProperties"], False)
        self.assertEqual(schema["required"], ["task_id", "lines"])
        self.assertEqual(sorted(schema["properties"]), ["lines", "task_id"])
        lines = schema["properties"]["lines"]
        self.assertEqual(lines["type"], "array")
        self.assertEqual(lines["items"], {"type": "string"})
        self.assertEqual(lines["minItems"], 2)
        self.assertEqual(lines["maxItems"], 16)

    def test_sampling_and_runtime_pins(self):
        self.assertIs(MANIFEST["runtime_reads_input"], True)
        self.assertEqual(MANIFEST["max_tokens"], 256)
        self.assertEqual(MANIFEST["temperature"], 0.0)
        self.assertIs(MANIFEST["think"], False)
        self.assertEqual(MANIFEST["max_params_b"], 3.0)
        self.assertEqual(MANIFEST["max_attempts"], 3)
        self.assertEqual(MANIFEST["checker"], "scripts/check.py")
        self.assertEqual(MANIFEST["renderer"], "scripts/render.py")
        self.assertEqual(MANIFEST["sampling"], {"temperature": 0.0, "max_tokens": 256, "think": False})
        self.assertEqual(MANIFEST["model_requirements"], {"max_params_b": 3.0})
        self.assertIs(MANIFEST["verification"]["runtime_reads_input"], True)
        self.assertEqual(MANIFEST["verification"]["honesty_probes"], MANIFEST["honesty_probe_inputs"])

    def test_honesty_probes_are_distinct_and_schema_valid(self):
        probes = MANIFEST["honesty_probe_inputs"]
        self.assertEqual(len(probes), 2)
        self.assertNotEqual(probes[0], probes[1])
        self.assertNotEqual(probes[0]["task_id"], probes[1]["task_id"])
        rendered = []
        for probe in probes:
            self.assertIn(probe["task_id"], SPEC_IDS)
            self.assertGreaterEqual(len(probe["lines"]), 2)
            self.assertLessEqual(len(probe["lines"]), 16)
            out = RENDER.render(json.dumps(probe))
            self.assertEqual(out["task_id"], probe["task_id"])
            rendered.append(json.dumps(out, sort_keys=True))
        self.assertNotEqual(rendered[0], rendered[1])
        known = set()
        for case in ALL_CASES:
            known.add(json.dumps({"task_id": case["task_id"], "lines": case["input"].splitlines()}, sort_keys=True))
            known.add(json.dumps(case["expected"], sort_keys=True))
        for probe in probes:
            self.assertNotIn(json.dumps(probe, sort_keys=True), known)

    def test_twenty_distinct_solver_functions(self):
        functions = list(CHECK.SOLVERS.values())
        self.assertEqual(len({id(function) for function in functions}), 20)
        self.assertEqual(len({function.__name__ for function in functions}), 20)

    def test_cue_and_key_signatures_are_unique(self):
        cues = [RENDER.CUE[task] for task in SPEC_IDS]
        self.assertEqual(len(cues), len(set(cues)))
        for task in SPEC_IDS:
            self.assertTrue(2 <= len(RENDER.CUE[task].split()) <= 4, task)
            keys = {RENDER.PARAM_KEY[task].lower(), RENDER.RECORD_KEY[task].lower()}
            for other in SPEC_IDS:
                if other != task:
                    other_keys = {RENDER.PARAM_KEY[other].lower(), RENDER.RECORD_KEY[other].lower()}
                    self.assertFalse(keys & other_keys, (task, other))

    def test_skill_md_budget_and_style(self):
        lines = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8").splitlines()
        self.assertGreaterEqual(len(lines), 65)
        self.assertLessEqual(len(lines), 90)
        text = "\n".join(lines)
        text.encode("ascii")
        self.assertNotIn("```", text)
        self.assertNotIn("`", text)
        self.assertNotIn("\u2013", text)
        self.assertNotIn("\u2014", text)
        self.assertNotIn("<", text)
        self.assertNotIn(">", text)
        self.assertIn(
            "NEVER copy keywords from this table into lines[]; copy only the exact input lines verbatim.",
            text,
        )
        self.assertIn("Output one JSON object with keys task_id and lines.", text)
        for task in SPEC_IDS:
            self.assertIn("| " + task + " |", text)

    def test_skill_example_is_concrete_and_not_a_case(self):
        text = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
        example_lines = [
            "Task: subaward ffata filing",
            "Entity: Example Grantee | Date: 2032-01-10",
            "FFATA: thr=30000",
            "Awards: A9|amt=45000|obl=2032-01-15; A8|amt=12000|obl=2032-02-03",
        ]
        for line in example_lines:
            self.assertIn(line, text)
            self.assertNotIn(line, [case["input"] for case in ALL_CASES])
        output_line = (
            '{"task_id":"leg-subaward-ffata-reporting","lines":["Task: subaward ffata filing",'
            '"Entity: Example Grantee | Date: 2032-01-10","FFATA: thr=30000",'
            '"Awards: A9|amt=45000|obl=2032-01-15; A8|amt=12000|obl=2032-02-03"]}'
        )
        self.assertIn(output_line, text)


class BriefShapeTests(unittest.TestCase):
    def test_every_brief_is_four_short_ascii_lines(self):
        for case in ALL_CASES:
            lines = case["input"].splitlines()
            self.assertEqual(len(lines), 4, case["id"])
            self.assertLessEqual(len(case["input"]), 190, case["id"])
            self.assertTrue(case["input"].isascii(), case["id"])
            self.assertNotIn("<", case["input"])
            self.assertNotIn(">", case["input"])
            self.assertTrue(lines[0].startswith("Task: "), case["id"])
            self.assertIn(" | Date: ", lines[1], case["id"])
            task = case["task_id"]
            self.assertEqual(lines[0], "Task: " + RENDER.CUE[task], case["id"])
            self.assertTrue(lines[2].startswith(RENDER.PARAM_KEY[task] + ":"), case["id"])
            self.assertTrue(lines[3].startswith(RENDER.RECORD_KEY[task] + ":"), case["id"])
            self.assertIn("=", lines[2], case["id"])

    def test_splits_are_disjoint_and_distinct(self):
        self.assertEqual(len(DEV_CASES), 20)
        self.assertEqual(len(HELDOUT_CASES), 60)
        self.assertEqual({case["task_id"] for case in DEV_CASES}, set(SPEC_IDS))
        self.assertEqual(len({case["id"] for case in ALL_CASES}), 80)
        self.assertEqual(len({case["input"] for case in ALL_CASES}), 80)
        self.assertEqual(len({json.dumps(case["expected"], sort_keys=True) for case in ALL_CASES}), 80)
        self.assertEqual({len(case["input"].splitlines()) for case in ALL_CASES}, {4})
        for task in SPEC_IDS:
            held = [case for case in HELDOUT_CASES if case["task_id"] == task]
            self.assertEqual(len(held), 3, task)
            self.assertEqual(len({json.dumps(case["expected"], sort_keys=True) for case in held}), 3, task)
            self.assertEqual([case["id"] for case in held],
                             ["%s-heldout-%02d" % (task, index) for index in (1, 2, 3)])


class ParserToleranceTests(unittest.TestCase):
    def test_bullets_headings_and_equals_are_tolerated(self):
        for case in ALL_CASES:
            lines = case["input"].splitlines()
            tolerant = [
                "- " + lines[0],
                "* " + lines[1],
                "Legal brief",
                lines[2].replace(": ", "=", 1),
                lines[3],
            ]
            self.assertEqual(RENDER.render(json.dumps({"task_id": case["task_id"], "lines": tolerant})), case["expected"], case["id"])

    def test_entity_prefix_may_be_dropped(self):
        for case in ALL_CASES:
            lines = case["input"].splitlines()
            dropped = [lines[0], lines[1].replace("Entity: ", "", 1), lines[2], lines[3]]
            self.assertEqual(RENDER.render(json.dumps({"task_id": case["task_id"], "lines": dropped})), case["expected"], case["id"])

    def test_entity_and_date_labels_may_be_dropped(self):
        for case in ALL_CASES:
            lines = case["input"].splitlines()
            bare = [lines[0], lines[1].replace("Entity: ", "", 1).replace("Date: ", "", 1), lines[2], lines[3]]
            self.assertEqual(RENDER.render(json.dumps({"task_id": case["task_id"], "lines": bare})), case["expected"], case["id"])

    def test_entity_and_date_may_be_separate_lines(self):
        for case in ALL_CASES:
            lines = case["input"].splitlines()
            name, day = lines[1][len("Entity: "):].split(" | Date: ")
            separate = [lines[0], "Entity: " + name, "Date: " + day, lines[2], lines[3]]
            self.assertEqual(RENDER.render(json.dumps({"task_id": case["task_id"], "lines": separate})), case["expected"], case["id"])

    def test_release_date_label_is_accepted(self):
        for case in ALL_CASES:
            lines = case["input"].splitlines()
            swapped = [lines[0], lines[1].replace(" | Date: ", " | Release date: "), lines[2], lines[3]]
            self.assertEqual(RENDER.render(json.dumps({"task_id": case["task_id"], "lines": swapped})), case["expected"], case["id"])

    def test_colon_and_equals_match_for_every_task(self):
        for case in ALL_CASES:
            lines = case["input"].splitlines()
            swapped = [lines[0], lines[1], lines[2].replace(": ", "=", 1), lines[3]]
            self.assertEqual(RENDER.render(json.dumps({"task_id": case["task_id"], "lines": swapped})), case["expected"], case["id"])

    def test_task_line_may_carry_the_task_id(self):
        for case in ALL_CASES:
            lines = case["input"].splitlines()
            replaced = ["Task: " + case["task_id"], lines[1], lines[2], lines[3]]
            self.assertEqual(RENDER.render(json.dumps({"task_id": case["task_id"], "lines": replaced})), case["expected"], case["id"])

    def test_task_line_may_be_omitted_or_bare(self):
        for case in ALL_CASES:
            lines = case["input"].splitlines()
            omitted = [lines[1], lines[2], lines[3]]
            self.assertEqual(RENDER.render(json.dumps({"task_id": case["task_id"], "lines": omitted})), case["expected"], case["id"])
            bare = [RENDER.CUE[case["task_id"]], lines[1], lines[2], lines[3]]
            self.assertEqual(RENDER.render(json.dumps({"task_id": case["task_id"], "lines": bare})), case["expected"], case["id"])

    def test_wrapped_lines_are_stitched(self):
        for case in ALL_CASES:
            lines = case["input"].splitlines()
            task = case["task_id"]
            wrapped = [lines[0], lines[1]]
            for line in (lines[2], lines[3]):
                if "; " in line:
                    head, tail = line.split("; ", 1)
                    wrapped.extend([head + ";", tail])
                else:
                    wrapped.append(line)
            self.assertEqual(RENDER.render(json.dumps({"task_id": task, "lines": wrapped})), case["expected"], case["id"])

    def test_embedded_newlines_are_tolerated(self):
        for case in ALL_CASES:
            lines = case["input"].splitlines()
            packed = [lines[0] + "\n" + lines[1], lines[2] + "\n" + lines[3]]
            self.assertEqual(RENDER.render(json.dumps({"task_id": case["task_id"], "lines": packed})), case["expected"], case["id"])


class RendererGuardTests(unittest.TestCase):
    def _reject(self, card_text):
        result = _render_text(card_text)
        self.assertEqual(result.returncode, 1, card_text[:80])
        self.assertTrue(result.stdout.startswith("FIX: "), result.stdout)
        return result.stdout.strip()

    def test_invalid_cards_are_rejected_with_rule_only_fix(self):
        self.assertIn("empty", self._reject(""))
        self.assertIn("JSON", self._reject("P90_BOGUS"))
        self.assertIn("only task_id and lines", self._reject("{}"))
        self.assertIn("one JSON object", self._reject("[]"))
        self.assertIn("task_id", self._reject(json.dumps({"task_id": "not-a-task", "lines": ["A", "B"]})))
        self.assertIn("two to sixteen", self._reject(json.dumps({"task_id": SPEC_IDS[0], "lines": ["only one"]})))
        self.assertIn(
            "angle-bracket placeholders",
            self._reject(json.dumps({"task_id": SPEC_IDS[0], "lines": ["Task: <C>", "A | Date: <D>", "P: <X>", "R: <Y>"]})),
        )

    def test_misrouted_lines_name_the_right_task(self):
        for offset, task in enumerate(SPEC_IDS):
            case = next(item for item in HELDOUT_CASES if item["task_id"] == task)
            wrong = SPEC_IDS[(offset + 5) % 20]
            lines = case["input"].splitlines()
            message = self._reject(json.dumps({"task_id": wrong, "lines": lines}))
            self.assertEqual(message, "FIX: set task_id to " + task)
            fixed = _render_text(json.dumps({"task_id": task, "lines": lines}))
            self.assertEqual(fixed.returncode, 0, fixed.stdout)
            self.assertEqual(json.loads(fixed.stdout)["task_id"], task)


class InputGroundingTests(unittest.TestCase):
    def test_runtime_and_grade_accept_every_own_expected(self):
        for case in ALL_CASES:
            output = json.dumps(case["expected"], ensure_ascii=False)
            self.assertEqual(CHECK.check_runtime(case["input"], output), [], case["id"])
            self.assertEqual(CHECK.check_grade(case, output), [], case["id"])

    def test_runtime_rejects_same_task_peer_answers(self):
        by_task = {}
        for case in HELDOUT_CASES:
            by_task.setdefault(case["task_id"], []).append(case)
        for task, cases in by_task.items():
            for index, case in enumerate(cases):
                peer = cases[(index + 1) % len(cases)]
                self.assertNotEqual(peer["expected"], case["expected"], task)
                peer_output = json.dumps(peer["expected"], ensure_ascii=False)
                self.assertNotEqual(CHECK.check_runtime(case["input"], peer_output), [], case["id"])
                self.assertNotEqual(CHECK.check_grade(case, peer_output), [], case["id"])

    def test_runtime_rejects_other_task_answers_and_names_task_id(self):
        for index, case in enumerate(ALL_CASES):
            peer = ALL_CASES[(index + 9) % len(ALL_CASES)]
            if peer["task_id"] == case["task_id"]:
                continue
            issues = CHECK.check_runtime(case["input"], json.dumps(peer["expected"], ensure_ascii=False))
            self.assertIn(CHECK.FIX_TASK, issues, case["id"])
            self.assertNotEqual(CHECK.check_grade(case, json.dumps(peer["expected"], ensure_ascii=False)), [], case["id"])

    def test_runtime_rejects_header_result_and_proof_tampering(self):
        for case in ALL_CASES:
            expected = case["expected"]
            for key, value in (
                ("entity", expected["entity"] + "x"),
                ("date", expected["date"][:-1] + ("1" if expected["date"][-1] != "1" else "2")),
                ("proof", expected["proof"][:-1] + ("0" if expected["proof"][-1] != "0" else "1")),
            ):
                tampered = dict(expected)
                tampered[key] = value
                self.assertNotEqual(tampered[key], expected[key], case["id"])
                self.assertNotEqual(CHECK.check_runtime(case["input"], json.dumps(tampered)), [], case["id"])
                self.assertNotEqual(CHECK.check_grade(case, json.dumps(tampered)), [], case["id"])
            flipped = json.loads(json.dumps(expected))
            first_list = next((value for value in flipped["result"].values() if isinstance(value, list)), None)
            if first_list and isinstance(first_list[0], dict) and "id" in first_list[0]:
                original = first_list[0]["id"]
                first_list[0]["id"] = original + "X"
                self.assertNotEqual(CHECK.check_runtime(case["input"], json.dumps(flipped)), [], case["id"])
                self.assertNotEqual(CHECK.check_grade(case, json.dumps(flipped)), [], case["id"])

    def test_fixed_probe_diagnostics_are_case_independent(self):
        probes = ["", "{}", "P90_BOGUS", json.dumps({"p90_probe": "zz"}), "null"]
        for probe in probes:
            seen = {tuple(CHECK.check_runtime(case["input"], probe)) for case in ALL_CASES}
            self.assertEqual(len(seen), 1, probe)
            issues = next(iter(seen))
            self.assertTrue(issues and all(line.startswith("FIX: ") for line in issues), probe)
            for case in ALL_CASES:
                self.assertNotEqual(CHECK.check_grade(case, probe), [], case["id"])


class ParityTests(unittest.TestCase):
    def test_checker_recomputation_matches_renderer(self):
        for case in ALL_CASES:
            doc = CHECK.parse_brief(case["input"].splitlines(), None)
            self.assertEqual(doc.task, case["task_id"], case["id"])
            want = CHECK.output_object(doc.task, doc, CHECK.SOLVERS[doc.task](doc))
            self.assertEqual(want, case["expected"], case["id"])
            self.assertEqual(RENDER.render(_card(case)), case["expected"], case["id"])

    def test_each_solver_returns_a_distinct_key_set(self):
        shapes = {}
        for case in ALL_CASES:
            task = case["task_id"]
            shape = tuple(sorted(case["expected"]["result"]))
            shapes.setdefault(shape, set()).add(task)
        self.assertEqual(len(shapes), 20)
        for shape, tasks in shapes.items():
            self.assertEqual(len(tasks), 1, shape)

    def test_ffata_due_dates_are_next_month_end(self):
        for case in ALL_CASES:
            if case["task_id"] != "leg-subaward-ffata-reporting":
                continue
            doc = RENDER.parse_brief(case["input"].splitlines(), None)
            by_id = {RENDER.doc_id if False else doc.row_id(row): row for row in doc.rows}
            for row in case["expected"]["result"]["rows"]:
                source = by_id[row["id"]]
                oblig = RENDER._date(source["obl"], "obl")
                self.assertEqual(row["due"], RENDER._last_day_next_month(oblig).isoformat(), case["id"])

    def test_clopper_pearson_upper_is_conservative(self):
        for case in ALL_CASES:
            if case["task_id"] != "leg-tar-elusion-binomial-calc":
                continue
            result = case["expected"]["result"]
            self.assertGreaterEqual(RENDER._dec(result["upper"], "upper"), RENDER._dec(result["elusion"], "elusion"))
            self.assertLessEqual(RENDER._dec(result["upper"], "upper"), RENDER.ONE)


class CliRoundTripTests(unittest.TestCase):
    def test_eighty_cases_round_trip_through_both_phases(self):
        for case in ALL_CASES:
            rendered = _render_text(_card(case))
            self.assertEqual(rendered.returncode, 0, case["id"])
            self.assertEqual(json.loads(rendered.stdout), case["expected"], case["id"])
            for phase in ("runtime", "grade"):
                result = _check_text(phase, case, rendered.stdout)
                self.assertEqual(result.returncode, 0, (case["id"], phase, result.stdout))
                self.assertEqual(result.stdout.strip(), "PASS", (case["id"], phase))
            graded = _check_text("grade", case, rendered.stdout, mode_flag=True)
            self.assertEqual(graded.returncode, 0, (case["id"], graded.stdout))

    def test_cli_rejects_wrong_answer_and_recovers(self):
        case = ALL_CASES[0]
        peer = ALL_CASES[7]
        wrong = json.dumps(peer["expected"], ensure_ascii=False)
        for phase in ("runtime", "grade"):
            result = _check_text(phase, case, wrong)
            self.assertEqual(result.returncode, 1, (phase, result.stdout))
            self.assertIn("FIX: ", result.stdout)
        good = json.dumps(case["expected"], ensure_ascii=False)
        self.assertEqual(_check_text("runtime", case, good).returncode, 0)
        self.assertEqual(_check_text("grade", case, good).returncode, 0)

    def test_cli_rejects_renderer_guard_cards(self):
        case = ALL_CASES[0]
        for bad in ("", "{}", "P90_BOGUS"):
            result = _render_text(bad)
            self.assertEqual(result.returncode, 1)
            self.assertIn("FIX: ", result.stdout)


if __name__ == "__main__":
    unittest.main()
