import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills" / "gov-re-prepaid-perdiem-interest"
RENDER = SKILL / "scripts" / "render.py"
CHECK = SKILL / "scripts" / "check.py"

EXPECTED_IDS = [
    "gov-re-prepaid-perdiem-interest",
    "gov-re-prepaid-unearned-rent-tie",
    "gov-re-radon-sewer-wdo-extract",
    "gov-re-rent-control-cap-audit",
    "gov-re-rentroll-bank-deposit-tie",
    "gov-re-repair-credit-addendum",
    "gov-re-res-disclosure-checklist",
    "gov-re-reso-mls-schema-lint",
    "gov-re-retail-pct-rent-breakpoint",
    "gov-re-roof-rul-hail-extract",
    "gov-re-rubs-water-trash-alloc",
    "gov-re-seller-finance-note-audit",
    "gov-re-septic-perc-capacity-chk",
    "gov-re-smoke-co-unit-inspect",
    "gov-re-snda-lender-term-match",
    "gov-re-solar-ucc1-payoff-audit",
    "gov-re-special-assessment-split",
    "gov-re-str-municipal-night-cap",
    "gov-re-sublease-profit-split",
    "gov-re-submeter-electric-tie",
]


def load_jsonl(name):
    return [json.loads(line) for line in (SKILL / "evals" / name).read_text().splitlines() if line.strip()]


CASES = load_jsonl("dev.jsonl") + load_jsonl("heldout.jsonl")
DEV = load_jsonl("dev.jsonl")
HELDOUT = load_jsonl("heldout.jsonl")


def run_render(lines, task_id):
    with tempfile.TemporaryDirectory() as tmp:
        card = Path(tmp) / "card.json"
        card.write_text(json.dumps({"task_id": task_id, "lines": lines}))
        proc = subprocess.run([sys.executable, str(RENDER), "--input", str(card)], capture_output=True, text=True)
    return proc


def run_check(phase, case, output):
    with tempfile.TemporaryDirectory() as tmp:
        case_file = Path(tmp) / "case.json"
        out_file = Path(tmp) / "output.txt"
        case_file.write_text(json.dumps(case))
        out_file.write_text(output)
        proc = subprocess.run(
            [sys.executable, str(CHECK), phase, "--case", str(case_file), "--output", str(out_file)],
            capture_output=True,
            text=True,
        )
    return proc


def card_text(result):
    return json.dumps(result, sort_keys=True, separators=(",", ":"))


class RoundTripTest(unittest.TestCase):
    def test_80_cli_round_trips(self):
        for case in CASES:
            with self.subTest(case=case["id"]):
                rendered = run_render(case["input"].splitlines(), case["task_id"])
                self.assertEqual(rendered.returncode, 0, rendered.stdout + rendered.stderr)
                result = json.loads(rendered.stdout)
                self.assertEqual(result["task_id"], case["expected"]["task_id"])
                self.assertEqual(result["lines"], case["expected"]["lines"])
                text = json.dumps({"task_id": result["task_id"], "lines": result["lines"]}, sort_keys=True, separators=(",", ":"))
                runtime = run_check("runtime", {"id": "runtime", "input": case["input"]}, text)
                self.assertEqual(runtime.returncode, 0, runtime.stdout + runtime.stderr)
                self.assertEqual(runtime.stdout.strip(), "PASS")
                grade = run_check("grade", case, text)
                self.assertEqual(grade.returncode, 0, grade.stdout + grade.stderr)
                self.assertEqual(grade.stdout.strip(), "PASS")

    def test_mode_alias_matches_positional(self):
        case = DEV[0]
        result = json.loads(run_render(case["input"].splitlines(), case["task_id"]).stdout)
        text = json.dumps({"task_id": result["task_id"], "lines": result["lines"]}, sort_keys=True, separators=(",", ":"))
        with tempfile.TemporaryDirectory() as tmp:
            case_file = Path(tmp) / "case.json"
            out_file = Path(tmp) / "output.txt"
            case_file.write_text(json.dumps({"id": "runtime", "input": case["input"]}))
            out_file.write_text(text)
            proc = subprocess.run(
                [sys.executable, str(CHECK), "--mode", "runtime", "--case", str(case_file), "--output", str(out_file)],
                capture_output=True,
                text=True,
            )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)


class TamperTest(unittest.TestCase):
    def variants(self, case):
        expected = case["expected"]
        wrong_task = EXPECTED_IDS[(EXPECTED_IDS.index(case["task_id"]) + 1) % len(EXPECTED_IDS)]
        wrong_entity = list(expected["lines"])
        wrong_entity[0] = wrong_entity[0] + "x"
        wrong_value = list(expected["lines"])
        wrong_value[-1] = wrong_value[-1].split(":")[0] + ": BOGUS"
        dropped = list(expected["lines"])[:-1]
        extra = list(expected["lines"]) + ["Extra: 1"]
        wrong_id = list(expected["lines"])
        wrong_id[2] = "x9" + wrong_id[2][wrong_id[2].find(":"):]
        return {
            "wrong_task": {"task_id": wrong_task, "lines": expected["lines"]},
            "wrong_entity": {"task_id": case["task_id"], "lines": wrong_entity},
            "wrong_id": {"task_id": case["task_id"], "lines": wrong_id},
            "wrong_value": {"task_id": case["task_id"], "lines": wrong_value},
            "dropped_row": {"task_id": case["task_id"], "lines": dropped},
            "extra_row": {"task_id": case["task_id"], "lines": extra},
        }

    def test_each_task_rejects_tampering_in_both_layers(self):
        for case in DEV:
            for name, card in self.variants(case).items():
                with self.subTest(case=case["id"], tamper=name):
                    text = card_text(card)
                    runtime = run_check("runtime", {"id": "runtime", "input": case["input"]}, text)
                    self.assertEqual(runtime.returncode, 1, runtime.stdout + runtime.stderr)
                    grade = run_check("grade", case, text)
                    self.assertEqual(grade.returncode, 1, grade.stdout + grade.stderr)

    def test_runtime_rejects_empty_and_malformed(self):
        case = DEV[0]
        for bad in ("", "{}", "<<<P90_MALFORMED>>>", '{"p90_probe": "x"}'):
            with self.subTest(bad=bad):
                proc = run_check("runtime", {"id": "runtime", "input": case["input"]}, bad)
                self.assertEqual(proc.returncode, 1)
                self.assertTrue(proc.stdout.startswith("FIX:"), proc.stdout)

    def test_runtime_never_names_the_expected_task_id(self):
        case = DEV[0]
        wrong = {"task_id": EXPECTED_IDS[1], "lines": case["expected"]["lines"]}
        proc = run_check("runtime", {"id": "runtime", "input": case["input"]}, card_text(wrong))
        self.assertEqual(proc.returncode, 1)
        self.assertNotIn(case["task_id"], proc.stdout)
        self.assertNotIn("set task_id to", proc.stdout)


class RendererRoutingTest(unittest.TestCase):
    def test_misroute_names_the_owning_task(self):
        other = CASES[0]
        proc = run_render(other["input"].splitlines(), EXPECTED_IDS[1])
        self.assertEqual(proc.returncode, 1)
        self.assertEqual(proc.stdout.strip(), "FIX: set task_id to " + other["task_id"])

    def test_every_task_misroute_is_deterministic(self):
        for case in DEV:
            for index in (1, 7, 19):
                wrong = EXPECTED_IDS[(EXPECTED_IDS.index(case["task_id"]) + index) % len(EXPECTED_IDS)]
                with self.subTest(case=case["id"], wrong=wrong):
                    proc = run_render(case["input"].splitlines(), wrong)
                    self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
                    self.assertEqual(proc.stdout.strip(), "FIX: set task_id to " + case["task_id"])

    def test_placeholder_lines_are_rejected(self):
        case = DEV[0]
        lines = list(case["input"].splitlines())
        lines[2] = "Terms: principal=<AMT>; rate=6.75; basis=365"
        proc = run_render(lines, case["task_id"])
        self.assertEqual(proc.returncode, 1)
        self.assertIn("angle-bracket", proc.stdout)


class ParserToleranceTest(unittest.TestCase):
    def test_bullets_bare_headings_equals_and_case(self):
        case = DEV[0]
        canonical = run_render(case["input"].splitlines(), case["task_id"])
        self.assertEqual(canonical.returncode, 0)
        tolerant = [
            "Closing Brief",
            "- Task: prepaid per diem interest",
            "Entity= Ava Q | Date=2026-01-05",
            "\u2022 TERMS: principal=420000; rate=6.75; basis=365",
            "CLOSINGS: C1,2026-03-11,0;C2,2026-04-01,5;C3,2026-05-01,3",
        ]
        proc = run_render(tolerant, case["task_id"])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertEqual(json.loads(proc.stdout)["lines"], json.loads(canonical.stdout)["lines"])

    def test_unknown_junk_lines_are_ignored(self):
        case = DEV[1]
        canonical = run_render(case["input"].splitlines(), case["task_id"])
        source = case["input"].splitlines()
        lines = ["notes", source[0], source[1], source[2], source[3], "footer"]
        proc = run_render(lines, case["task_id"])
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(json.loads(proc.stdout)["lines"], json.loads(canonical.stdout)["lines"])

    def test_task_line_accepts_cue_task_id_or_omission(self):
        case = DEV[0]
        canonical = json.loads(run_render(case["input"].splitlines(), case["task_id"]).stdout)["lines"]
        source = case["input"].splitlines()
        variants = [
            [source[0].replace("prepaid per diem interest", case["task_id"])] + source[1:],
            source[1:],
        ]
        for lines in variants:
            with self.subTest(lines=lines):
                proc = run_render(lines, case["task_id"])
                self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
                self.assertEqual(json.loads(proc.stdout)["lines"], canonical)

    def test_entity_prefix_may_be_dropped(self):
        case = DEV[0]
        canonical = json.loads(run_render(case["input"].splitlines(), case["task_id"]).stdout)["lines"]
        source = case["input"].splitlines()
        lines = [source[0], source[1].replace("Entity: ", ""), source[2], source[3]]
        proc = run_render(lines, case["task_id"])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertEqual(json.loads(proc.stdout)["lines"], canonical)


class ContractTest(unittest.TestCase):
    def setUp(self):
        self.manifest = json.loads((SKILL / "manifest.json").read_text())
        self.skill_md = (SKILL / "SKILL.md").read_text()

    def test_manifest_required_keys_and_order(self):
        for key in ("id", "version", "title", "description",
                    "fulfills", "max_params_b", "max_attempts", "temperature", "max_tokens", "think",
                    "runtime_reads_input", "checker", "renderer", "output_schema", "honesty_probe_inputs",
                    "model_requirements", "sampling", "verification"):
            self.assertIn(key, self.manifest)
        self.assertEqual(self.manifest["fulfills"], EXPECTED_IDS)
        self.assertEqual(self.manifest["output_schema"]["properties"]["task_id"]["enum"], EXPECTED_IDS)
        self.assertEqual(self.manifest["max_params_b"], 3.0)
        self.assertEqual(self.manifest["max_attempts"], 3)
        self.assertEqual(self.manifest["temperature"], 0.0)
        self.assertEqual(self.manifest["max_tokens"], 288)
        self.assertFalse(self.manifest["think"])
        self.assertTrue(self.manifest["runtime_reads_input"])
        self.assertEqual(self.manifest["checker"], "scripts/check.py")
        self.assertEqual(self.manifest["renderer"], "scripts/render.py")
        self.assertEqual(self.manifest["model_requirements"], {"max_params_b": 3.0})
        self.assertEqual(self.manifest["sampling"], {"temperature": 0.0, "max_tokens": 288, "think": False})
        self.assertEqual(self.manifest["verification"]["honesty_probes"], self.manifest["honesty_probe_inputs"])
        self.assertEqual(self.manifest["verification"]["script"], "scripts/check.py")

    def test_skill_md_shape(self):
        self.assertLessEqual(len(self.skill_md.splitlines()), 110)
        self.assertTrue(self.skill_md.isascii())
        self.assertNotIn("`", self.skill_md)
        self.assertNotIn("\u2014", self.skill_md)
        self.assertNotIn("\u2013", self.skill_md)
        self.assertNotIn("unlock", self.skill_md.lower())
        self.assertIn("NEVER copy keywords from this table into lines[]; copy only the exact input lines verbatim.", self.skill_md)
        table = {}
        for line in self.skill_md.splitlines():
            cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
            if len(cells) == 2 and cells[0] in EXPECTED_IDS:
                table[cells[0]] = cells[1]
        self.assertEqual(sorted(table), sorted(EXPECTED_IDS))
        for case in DEV:
            self.assertEqual(table[case["task_id"]], case["input"].splitlines()[0][6:], case["task_id"])

    def test_probe_cards_render_to_distinct_outputs(self):
        probes = self.manifest["honesty_probe_inputs"]
        self.assertEqual(len(probes), 2)
        self.assertNotEqual(probes[0], probes[1])
        outputs = []
        for probe in probes:
            proc = run_render(probe["lines"], probe["task_id"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            result = json.loads(proc.stdout)
            self.assertEqual(result["task_id"], probe["task_id"])
            outputs.append(json.dumps({"task_id": result["task_id"], "lines": result["lines"]}, sort_keys=True))
        self.assertNotEqual(outputs[0], outputs[1])

    def test_brief_shape_and_uniqueness(self):
        self.assertEqual(len(DEV), 20)
        self.assertEqual(len(HELDOUT), 60)
        self.assertFalse({case["input"] for case in DEV} & {case["input"] for case in HELDOUT})
        cues, line3_keys, line4_keys = set(), set(), set()
        per_task_heldout = {}
        for case in CASES:
            lines = case["input"].splitlines()
            self.assertEqual(len(lines), 4, case["id"])
            self.assertTrue(case["input"].isascii(), case["id"])
            self.assertLessEqual(len(case["input"]), 195, case["id"])
            self.assertTrue(lines[0].startswith("Task: "), case["id"])
            self.assertIn(" | Date: ", lines[1], case["id"])
            self.assertRegex(lines[1].split("| Date: ")[1], r"^\d{4}-\d{2}-\d{2}$")
            line3_keys.add(lines[2].split(":", 1)[0])
            line4_keys.add(lines[3].split(":", 1)[0])
            cues.add(lines[0][6:])
            if case in HELDOUT:
                per_task_heldout.setdefault(case["task_id"], set()).add(json.dumps(case["expected"], sort_keys=True))
        self.assertEqual(len(cues), 20)
        self.assertEqual(len(line3_keys), 20)
        self.assertEqual(len(line4_keys), 20)
        for task in EXPECTED_IDS:
            self.assertGreaterEqual(len(per_task_heldout.get(task, set())), 2, task)


if __name__ == "__main__":
    unittest.main()
