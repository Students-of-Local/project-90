"""Exercise the staged CLI boundary without a model or a shared output directory."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SKILL = Path(__file__).resolve().parents[2] / "skills" / "leg-telemetry-pii-scrub-clause"
MANIFEST = json.loads((SKILL / "manifest.json").read_text())


def cases(split):
    return [json.loads(line) for line in (SKILL / "evals" / (split + ".jsonl")).read_text().splitlines()]


DEV = cases("dev")
BLIND = cases("heldout")


class TestLegalCards(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def put(self, name, obj):
        path = self.root / name
        path.write_text(json.dumps(obj))
        return path

    def cli(self, script, *args, fails=False):
        proc = subprocess.run(
            [sys.executable, str(SKILL / "scripts" / script), *args],
            cwd=self.root, capture_output=True, text=True, timeout=15,
        )
        self.assertEqual(proc.returncode, int(fails), proc.stdout + proc.stderr)
        self.assertEqual(proc.stderr, "")
        if fails:
            self.assertTrue(proc.stdout.startswith("FIX: "), proc.stdout)
        return proc.stdout.strip()

    def render(self, task_id, lines, fails=False):
        source = self.put("card", dict(task_id=task_id, lines=lines))
        text = self.cli("render.py", "--input", source, fails=fails)
        if fails:
            return text
        obj = json.loads(text)
        self.assertEqual(text, json.dumps(obj, separators=(",", ":"), sort_keys=True))
        self.assertEqual(set(obj), {"task_id", "lines"})
        self.assertRegex(obj["lines"][-1], r"^proof=[0-9a-f]{16}$")
        return obj

    def check(self, case, obj, *mode, fails=False):
        return self.cli("check.py", *mode, "--case", self.put("case", case),
                        "--output", self.put("out", obj), fails=fails)

    def test_round_trip(self):
        tasks = MANIFEST["fulfills"]
        self.assertEqual(tasks, MANIFEST["output_schema"]["properties"]["task_id"]["enum"])
        self.assertEqual(len(set(tasks)), 20)
        self.assertEqual([c["task_id"] for c in DEV], tasks)
        self.assertEqual([c["task_id"] for c in BLIND], tasks * 3)
        all_cases = DEV + BLIND
        for field in ("id", "input", "expected"):
            self.assertEqual(len({json.dumps(c[field], sort_keys=True) for c in all_cases}), 80)
        headers = [c["input"].splitlines()[1].split(" | ") for c in all_cases]
        for col in zip(*headers):
            self.assertEqual(len(set(col)), 80)
        for task in tasks:
            results = {c["expected"]["lines"][-2] for c in BLIND if c["task_id"] == task}
            self.assertEqual(len(results), 3)
        for case in all_cases:
            with self.subTest(case=case["id"]):
                brief = case["input"]
                self.assertTrue(brief.isascii() and len(brief) <= 190)
                self.assertNotIn("task_id", brief)
                lines = brief.splitlines()
                self.assertEqual(len(lines), 4)
                self.assertTrue(lines[0].startswith("Task: "))
                obj = self.render(case["task_id"], lines)
                self.assertEqual(obj, case["expected"])
                self.check({"input": brief}, obj, "runtime")
                self.check(case, obj, "--mode", "grade")

    def test_tolerance(self):
        case = DEV[0]
        task = case["task_id"]
        cue, header, params, data = case["input"].splitlines()
        name, day = header.split(" | ")
        body, records = [line.split(": ")[1] for line in (params, data)]
        variants = [
            ["Task: " + task, header, params, data],
            [header, params, data],
            [cue[6:], header[8:], params, data],
            [cue, header[8:].replace("Date: ", ""), params, data],
            [cue, header.replace("Date:", "Release date:"), params, data],
            [cue, name, day, params, data],
            [cue, header, params.replace(": ", "="), data.replace(": ", "=")],
            ["Brief:", "- " + cue, "* " + header, "\u2022 " + params, data],
            [cue, header, params.replace("; ", ";\r\n"), data.replace("; ", ";\n")],
            [cue, header, params.replace("; ", ",\n"), data],
            [cue, header, *params.split("; "), data],
            [header, body, records], [cue, header, params, records], [cue, header, body, data],
        ]
        for lines in variants:
            with self.subTest(lines=lines):
                self.assertEqual(self.render(task, lines), case["expected"])

    def test_misroute(self):
        task, other = [c["task_id"] for c in DEV[:2]]
        foreign = DEV[1]["input"].splitlines()
        for idx, text in [(0, foreign[0]), (0, foreign[0][6:]), (0, "Task: " + other),
                          (2, foreign[2]), (3, foreign[3])]:
            lines = DEV[0]["input"].splitlines()
            lines[idx] = text
            self.assertEqual(self.render(task, lines, True), "FIX: set task_id to " + other)
        self.render(task, ["Entity: <name>"] + foreign, True)

    def test_tamper_and_hidden_answer(self):
        case = DEV[0]
        obj = case["expected"]
        poisoned = dict(case, expected={})
        self.check(poisoned, obj, "--mode", "runtime")
        self.check(poisoned, obj, "grade", fails=True)
        for index in range(len(obj["lines"])):
            altered = list(obj["lines"])
            altered[index] = altered[index].swapcase()
            msg = self.check(case, dict(obj, lines=altered), "runtime", fails=True)
            self.assertNotIn(case["task_id"], msg)
            self.assertNotIn("Aster", msg)
        brief = case["input"].replace("A|pii", "a|pii")
        self.check(dict(case, input=brief), obj, "runtime", fails=True)
        self.check(case, BLIND[0]["expected"], "grade", fails=True)

    def test_probes_and_example(self):
        probes = MANIFEST["honesty_probe_inputs"]
        self.assertEqual(len({p["task_id"] for p in probes}), 2)
        self.assertNotEqual(*[self.render(**p) for p in probes])
        prompt = (SKILL / "SKILL.md").read_text()
        self.assertTrue(prompt.isascii())
        self.assertFalse(set(prompt).intersection("<>" + chr(96)))
        brief, card = prompt.split("\nInput:\n")[1].split("\nOutput:\n")
        example = json.loads(card.strip().splitlines()[0])
        self.assertEqual(example["lines"], brief.strip().splitlines())
        self.assertNotIn(brief.strip(), [c["input"] for c in DEV + BLIND])
        self.render(**example)

    def test_all_signatures_and_raw_fields(self):
        for case in DEV:
            task = case["task_id"]
            cue, header, params, records = case["input"].splitlines()
            raw = [header, params.split(": ", 1)[1], records.split(": ", 1)[1]]
            with self.subTest(task=task):
                self.assertEqual(self.render(task, raw), case["expected"])
                wrapped = [cue, header, *params.split("; "), records.replace("; ", ";\r")]
                self.assertEqual(self.render(task, wrapped), case["expected"])

    def test_calculation_boundaries(self):
        def solve(index, params, rows):
            case = DEV[index]
            lines = case["input"].splitlines()[:2] + [params, rows]
            obj = self.render(case["task_id"], lines)
            self.check({"input": "\n".join(lines)}, obj, "runtime")
            return json.loads(obj["lines"][-2].split("=", 1)[1])

        result = solve(0, "Scrub: ban=pii; min=3; days=14",
                       "Streams: A|log|3|14; B|pii|4|15; C|span|1|1")
        self.assertEqual((result["banned"], result["scrub_violations"], result["expiry_violations"]), (1, 1, 1))
        result = solve(3, "Apr: amount=1000; disc=11.875; tol=0.125",
                       "Flows: A|0|-1000; B|1|1010")
        self.assertEqual(result["apr"], "12.0000")
        self.assertEqual(result["finance_charge"], "10.00")
        self.assertTrue(result["within"])
        result = solve(5, "Revival: mail=2028-12-31; know=2029-01-02; intent=1; late=0",
                       "Notices: A|Bee|2029-01-02")
        self.assertEqual(result["deadline"], "2029-02-28")
