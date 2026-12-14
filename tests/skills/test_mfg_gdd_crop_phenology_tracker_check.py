"""Black-box checks for the field engineering copier and its two checker phases."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "mfg-gdd-crop-phenology-tracker"
MANIFEST = json.loads((ROOT / "manifest.json").read_text())
CASES = [
    json.loads(line)
    for split in ("dev", "heldout")
    for line in (ROOT / "evals" / (split + ".jsonl")).read_text().splitlines()
]


def card(case):
    return dict(task_id=case["task_id"], lines=case["input"].splitlines())


class FieldEngineering(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)

    def invoke(self, script, *args, good=True):
        result = subprocess.run(
            [sys.executable, "-B", str(ROOT / "scripts" / script), *args],
            capture_output=True,
            text=True,
            timeout=15,
        )
        self.assertEqual(
            result.returncode, 0 if good else 1, result.stdout + result.stderr
        )
        self.assertEqual(result.stderr, "")
        if not good:
            self.assertTrue(result.stdout.startswith(("FIX:", "FAIL:")))
        return result.stdout.strip()

    def render(self, c, good=True):
        path = self.root / "card"
        path.write_text(json.dumps(c))
        return self.invoke("render.py", "--input", path, good=good)

    def check(self, case, text, phase, good=True, flag=False):
        source = self.root / "case"
        output = self.root / "output"
        source.write_text(json.dumps(case))
        output.write_text(text)
        return self.invoke(
            "check.py",
            *(["--mode", phase] if flag else [phase]),
            "--case",
            source,
            "--output",
            output,
            good=good,
        )

    def test_all_cases(self):
        self.assertEqual(len(CASES), 80)
        for field in ("id", "input", "expected"):
            self.assertEqual(len({json.dumps(c[field]) for c in CASES}), 80)
        for c in CASES:
            with self.subTest(case=c["id"]):
                self.assertLessEqual(len(c["input"]), 190)
                self.assertTrue(c["input"].isascii())
                self.assertNotIn("task_id", c["input"])
                self.assertEqual(len(c["input"].splitlines()), 4)
                text = self.render(card(c))
                self.assertEqual(
                    text,
                    json.dumps(c["expected"], sort_keys=True, separators=(",", ":")),
                )
                self.check({"input": c["input"]}, text, "runtime")
                self.check(c, text, "grade", flag=True)

    def test_tampering_and_phase_isolation(self):
        c = CASES[0]
        text = self.render(card(c))
        false = dict(c, expected={"wrong": True})
        self.check(false, text, "runtime", flag=True)
        self.check(false, text, "grade", False)
        for bad in [
            text.replace("Vale", "vale"),
            text.replace("D1", "d1"),
            text.replace("43.0000", "44.0000"),
            text.replace("proof|", "proof|0"),
            self.render(card(CASES[20])),
        ]:
            diagnostic = self.check(c, bad, "runtime", False)
            self.assertNotIn(c["task_id"], diagnostic)
            self.assertNotIn("43.0000", diagnostic)

    def test_misroute(self):
        c = card(CASES[0])
        other = card(CASES[1])
        for i, line in [
            (0, other["lines"][0]),
            (0, "Task: " + other["task_id"]),
            (2, other["lines"][2]),
            (3, other["lines"][3]),
        ]:
            changed = c["lines"].copy()
            changed[i] = line
            self.assertEqual(
                self.render(dict(c, lines=changed), False),
                "FIX: set task_id to " + other["task_id"],
            )
        self.render(dict(c, lines=["Task: <cue>", *c["lines"][1:]]), False)

    def test_tolerance(self):
        c = card(CASES[0])
        t, h, p, r = c["lines"]
        original = self.render(c)
        for lines in [
            ["Task: " + c["task_id"], h, p, r],
            [t[6:], h[8:], p, r],
            [h[8:].replace("Date: ", ""), p, r],
            ["Task: crop-heat-stages", h.replace("Date:", "Release date:"), p, r],
            ["Task: phenology-tracker", *h.split(" | "), p, r],
            [
                "Task: unusual wording",
                h,
                p.replace(": ", "=", 1),
                r.replace(": ", "=", 1),
            ],
            [
                "Brief",
                "- " + t,
                "* " + h,
                "\u2022 " + p.replace("; ", ";\r\n"),
                r.replace("; ", ",\n"),
            ],
            [h, p.replace("; ", "\n"), r],
        ]:
            self.assertEqual(self.render(dict(c, lines=lines)), original)
        for case in CASES[:20]:
            c = card(case)
            t, h, p, r = c["lines"]
            raw = [h, p.split(": ", 1)[1], r.split(": ", 1)[1]]
            self.assertEqual(
                json.loads(self.render(dict(c, lines=raw))), case["expected"]
            )

    def test_probes(self):
        a, b = MANIFEST["honesty_probe_inputs"]
        self.assertNotEqual(self.render(a), self.render(b))

    def test_numeric_boundaries(self):
        def result(index):
            return [
                json.loads(line.split("|", 1)[1])
                for line in json.loads(self.render(card(CASES[index])))["lines"][1:-1]
            ]

        self.assertEqual(
            [v["gdd"] for v in result(0)[:3]], ["0.0000", "18.0000", "25.0000"]
        )
        self.assertEqual(result(40)[1]["stage"], "R1")
        self.assertEqual([v["ok"] for v in result(2)[:3]], [True, False, False])
        self.assertFalse(result(34)[0]["opening"])
        self.assertEqual(result(18)[-1]["minutes"], 10)
        self.assertEqual(result(10)[-1]["dli"], "20.520000")
        self.assertTrue(result(12)[-1]["valid"])
        self.assertFalse(result(32)[2]["valid"])
        self.assertEqual(result(13)[0]["digit"], 0)
        self.assertEqual(result(19)[-1]["ok"], False)
