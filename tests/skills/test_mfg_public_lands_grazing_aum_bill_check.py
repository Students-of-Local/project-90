"""Exercise production CLIs from disposable input and output files."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = (
    Path(__file__).resolve().parents[2] / "skills" / "mfg-public-lands-grazing-aum-bill"
)
MANIFEST = json.loads((ROOT / "manifest.json").read_text())


def cases(split):
    return [
        json.loads(s)
        for s in (ROOT / "evals" / (split + ".jsonl")).read_text().splitlines()
    ]


DEV = cases("dev")
HELD = cases("heldout")


class FieldCards(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name)

    def invoke(self, script, *args, fail=False):
        result = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / script), *args],
            capture_output=True,
            text=True,
            timeout=10,
        )
        self.assertEqual(result.returncode, int(fail), result.stdout + result.stderr)
        self.assertEqual(result.stderr, "")
        if fail:
            self.assertRegex(result.stdout, "^(FIX|FAIL):")
        return result.stdout.strip()

    def render(self, task, lines, fail=False):
        card = self.path / "card"
        card.write_text(json.dumps(dict(task_id=task, lines=lines)))
        raw = self.invoke("render.py", "--input", card, fail=fail)
        if fail:
            return raw
        obj = json.loads(raw)
        self.assertEqual(raw, json.dumps(obj, sort_keys=True, separators=(",", ":")))
        return obj

    def check(self, case, answer, mode, fail=False, flag=False):
        src, dst = self.path / "case", self.path / "answer"
        src.write_text(json.dumps(case))
        dst.write_text(json.dumps(answer))
        return self.invoke(
            "check.py",
            *(["--mode"] if flag else []),
            mode,
            "--case",
            src,
            "--output",
            dst,
            fail=fail,
        )

    def test_all_eighty(self):
        self.assertEqual([c["task_id"] for c in DEV], MANIFEST["fulfills"])
        self.assertEqual(
            [c["task_id"] for c in HELD],
            [tid for tid in MANIFEST["fulfills"] for _ in range(3)],
        )
        all_cases = DEV + HELD
        for field in ("id", "input", "expected"):
            self.assertEqual(len({json.dumps(c[field]) for c in all_cases}), 80)
        stamps = [c["input"].splitlines()[1].split(" | ") for c in all_cases]
        for column in zip(*stamps):
            self.assertEqual(len(set(column)), 80)
        for i, c in enumerate(all_cases):
            with self.subTest(case=c["id"]):
                brief = c["input"]
                self.assertTrue(brief.isascii() and len(brief) <= 190)
                self.assertNotIn("task_id", brief)
                self.assertEqual(len(brief.splitlines()), 4)
                answer = self.render(c["task_id"], brief.splitlines())
                self.assertEqual(c["expected"], answer)
                self.assertRegex(answer["lines"][-1], r"^proof=[0-9a-f]{16}$")
                self.check({"input": brief}, answer, "runtime", flag=i % 2)
                self.check(c, answer, "grade", flag=not i % 2)

    def test_distinct_heldout_calculations(self):
        for task in MANIFEST["fulfills"]:
            rows = set()
            for case in HELD:
                if case["task_id"] == task:
                    records = len(case["input"].splitlines()[3].split("; "))
                    rows.add(tuple(case["expected"]["lines"][3 + records : -1]))
            self.assertEqual(len(rows), 3, task)

    def test_tolerance(self):
        for c in DEV:
            tid = c["task_id"]
            cue, stamp, p, r = c["input"].splitlines()
            simple = stamp.removeprefix("Entity: ")
            variants = [
                ["Task: " + tid, stamp, p, r],
                [simple.replace("Date: ", ""), p.split(": ")[1], r.split(": ")[1]],
                [cue[6:], simple, p.replace(": ", "="), r.replace(": ", "=")],
                ["Task: " + tid[4:], stamp.replace("Date:", "Release date:"), p, r],
                [
                    "Task: " + cue[6:].replace(" ", "-"),
                    *stamp.split(" | "),
                    *p.replace("; ", ";\n", 1).splitlines(),
                    *r.replace("; ", ",\n", 1).splitlines(),
                ],
                [
                    "Heading",
                    "",
                    "Task: review this report",
                    "- " + stamp,
                    "* " + p + "\r\n• " + r,
                ],
            ]
            for lines in variants:
                with self.subTest(tid=tid, lines=lines):
                    self.assertEqual(self.render(tid, lines), c["expected"])

    def test_foreign_signatures(self):
        for i, c in enumerate(DEV):
            other = DEV[i - 1]
            for index in (0, 2, 3):
                lines = c["input"].splitlines()
                lines[index] = other["input"].splitlines()[index]
                self.assertEqual(
                    self.render(c["task_id"], lines, True),
                    "FIX: set task_id to " + other["task_id"],
                )
        lines = DEV[0]["input"].splitlines()
        lines[0] = "Task: " + DEV[1]["task_id"]
        self.assertEqual(
            self.render(DEV[0]["task_id"], lines, True),
            "FIX: set task_id to " + DEV[1]["task_id"],
        )
        lines[0] = "Task: <cue>"
        self.render(DEV[0]["task_id"], lines, True)

    def test_reject_tampering(self):
        c = DEV[0]
        answer = c["expected"]
        for index in (0, 1, 3, -2, -1):
            lines = answer["lines"].copy()
            lines[index] = lines[index].swapcase() + "0"
            msg = self.check(c, dict(answer, lines=lines), "runtime", True)
            self.assertNotIn(c["task_id"], msg)
            self.assertNotRegex(msg, r"\d")
        for old, new in (("Cedar", "cedar"), ("A|", "a|"), ("cap=60", "cap=61")):
            self.check(
                dict(c, input=c["input"].replace(old, new)), answer, "runtime", True
            )
        poisoned = dict(c, expected=HELD[0]["expected"])
        self.check(poisoned, answer, "runtime")
        self.check(poisoned, answer, "grade", True)
        self.check(c, dict(answer, task_id=DEV[1]["task_id"]), "grade", True)

    def test_probes_and_example(self):
        a, b = [
            self.render(**{"task": x["task_id"], "lines": x["lines"]})
            for x in MANIFEST["honesty_probe_inputs"]
        ]
        self.assertNotEqual(a["lines"], b["lines"])
        text = (ROOT / "SKILL.md").read_text()
        example = json.loads(text.split("Output:")[1].strip().splitlines()[0])
        self.assertEqual(
            example["lines"],
            text.split("Input:")[1].split("Output:")[0].strip().splitlines(),
        )
        self.render(example["task_id"], example["lines"])

    def test_boundary_values(self):
        c = DEV[0]
        lines = c["input"].splitlines()
        lines[2:] = ["Lease: cap=1; cents=135", "Herds: X|1|1|30.416"]
        result = self.render(c["task_id"], lines)["lines"]
        self.assertIn("over=false", result)
        self.assertIn('fee_cents="135"', result)
        radon = HELD[5 * 3 + 2]["expected"]["lines"]
        self.assertIn("under4=false", radon)
        self.assertIn('mean="4.000000"', radon)
        self.assertIn('tier="LQG"', HELD[9 * 3 + 1]["expected"]["lines"])
