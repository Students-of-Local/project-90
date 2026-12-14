"""Exercise the standalone renderer and both checker phases in fresh processes."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "mfg-iata-cargo-xml-uld-lint"
MANIFEST = json.loads((ROOT / "manifest.json").read_text())
CASES = [
    json.loads(line)
    for split in ("dev", "heldout")
    for line in (ROOT / "evals" / (split + ".jsonl")).read_text().splitlines()
]


def card(case):
    return dict(task_id=case["task_id"], lines=case["input"].splitlines())


class CargoEngineering(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.source = Path(tmp.name) / "case"
        self.output = Path(tmp.name) / "answer"

    def cli(self, script, *args, ok=True):
        proc = subprocess.run(
            [sys.executable, "-B", ROOT / "scripts" / script, *args],
            capture_output=True,
            text=True,
            timeout=10,
        )
        self.assertEqual(proc.returncode, 0 if ok else 1, proc.stdout + proc.stderr)
        self.assertEqual(proc.stderr, "")
        if not ok:
            self.assertTrue(proc.stdout.startswith(("FIX:", "FAIL:")))
        return proc.stdout.strip()

    def render(self, obj, ok=True):
        self.source.write_text(json.dumps(obj))
        raw = self.cli("render.py", "--input", self.source, ok=ok)
        if not ok:
            return raw
        self.assertEqual(
            raw, json.dumps(json.loads(raw), sort_keys=True, separators=(",", ":"))
        )
        return json.loads(raw)

    def check(self, case, value, phase="runtime", ok=True):
        self.source.write_text(json.dumps(case))
        self.output.write_text(json.dumps(value))
        return self.cli(
            "check.py",
            *phase.split(),
            "--case",
            self.source,
            "--output",
            self.output,
            ok=ok,
        )

    def test_roundtrip(self):
        self.assertEqual(len(CASES), 80)
        self.assertEqual([c["task_id"] for c in CASES], MANIFEST["fulfills"] * 4)
        for field in ("id", "input", "expected"):
            self.assertEqual(len({json.dumps(c[field]) for c in CASES}), 80)
        for case in CASES:
            with self.subTest(case=case["id"]):
                self.assertTrue(case["input"].isascii())
                self.assertLessEqual(len(case["input"]), 190)
                self.assertNotIn("task_id", case["input"])
                self.assertEqual(len(card(case)["lines"]), 4)
                result = self.render(card(case))
                self.assertEqual(result, case["expected"])
                self.check({"input": case["input"]}, result)
                self.check(case, result, "--mode grade")
                self.assertRegex(result["lines"][-1], r"^proof: [0-9a-f]{16}$")

    def test_prefixes(self):
        obj = card(CASES[0])
        t, e, p, r = obj["lines"]
        name, day = e[8:].split(" | Date: ")
        for lines in (
            [obj["task_id"], e, p, r],
            ["Task: " + obj["task_id"], e, p, r],
            [t[6:], e, p, r],
            [e, p, r],
            ["Task: cargo-uld-lint", name + " | " + day, p, r],
            [
                "Task: revised dispatch",
                name + " | Date: " + day,
                p.split(": ")[1],
                r.split(": ")[1],
            ],
            [t, e.replace("Date:", "Release date:"), p, r],
            [t, "Entity: " + name, "Date: " + day, p, r],
            [
                "Brief",
                "- " + t,
                "* " + e,
                "\u2022 " + p.replace("; ", ";\n"),
                *r.replace("; ", ";\r").splitlines(),
            ],
            [t + "\\n" + e, p.replace("; ", ";\\r"), r],
            [t, e, p.replace("; ", "\n"), r],
            [x.replace(": ", "=", 1) for x in [t, e, p, r]],
        ):
            with self.subTest(lines=lines):
                self.assertEqual(
                    self.render(dict(obj, lines=lines)), CASES[0]["expected"]
                )
        self.render(dict(obj, lines=[t, "Entity: <name> | " + day, p, r]), False)

    def test_foreign_signatures(self):
        obj = card(CASES[0])
        other = card(CASES[1])
        for k, v in [
            (0, other["lines"][0]),
            (0, "Task: " + other["task_id"]),
            (0, other["lines"][0][6:]),
            (2, other["lines"][2]),
            (3, other["lines"][3]),
        ]:
            lines = obj["lines"].copy()
            lines[k] = v
            self.assertEqual(
                self.render(dict(obj, lines=lines), False),
                "FIX: set task_id to " + other["task_id"],
            )

    def test_reject_tamper(self):
        c = CASES[0]
        value = c["expected"]
        for k in range(5):
            lines = value["lines"].copy()
            lines[k] = lines[k].swapcase()
            diagnostic = self.check(
                c, dict(value, lines=lines), "--mode runtime", False
            )
            self.assertNotIn(c["task_id"], diagnostic)
        self.check(c, CASES[20]["expected"], ok=False)
        forged = dict(c, expected={})
        self.check(forged, value)
        self.check(forged, value, "grade", False)
        self.check(c, dict(value, extra=1), "grade", False)

    def test_probes(self):
        a, b = map(self.render, MANIFEST["honesty_probe_inputs"])
        self.assertNotEqual(a["lines"][3], b["lines"][3])

    def test_independent_boundaries(self):
        def answer(n):
            return json.loads(self.render(card(CASES[n]))["lines"][3].split(": ", 1)[1])

        self.assertTrue(answer(0)["ok"])
        self.assertFalse(answer(40)["ok"])
        self.assertTrue(answer(21)["ok"])
        self.assertTrue(answer(41)["conflict"])
        self.assertEqual(answer(61)["q"], "1.1")
        self.assertEqual(answer(3)["total"], 7)
        self.assertEqual(answer(8)["A"]["leak"], "2026-02-28")
        self.assertEqual(answer(9)["R"]["distance"], "180")
        self.assertEqual(answer(10)["collisions"], ["B", "C"])
        self.assertEqual(answer(14)["B"]["kw"], "92.973333")
        self.assertFalse(answer(58)["ok"])
        self.assertEqual(answer(19)["cfh"]["A"], 270)

    def test_all_routes_without_labels(self):
        for c in CASES[:20]:
            obj = card(c)
            _, entity, params, rows = obj["lines"]
            with self.subTest(task=c["task_id"]):
                lines = [
                    "Task: " + c["task_id"].split("-", 2)[2],
                    entity[8:].replace("Date: ", ""),
                    params.split(": ", 1)[1],
                    rows.split(": ", 1)[1],
                ]
                self.assertEqual(self.render(dict(obj, lines=lines)), c["expected"])
                lines = [entity, params + ",", rows.split(": ", 1)[1]]
                self.assertEqual(self.render(dict(obj, lines=lines)), c["expected"])

    def test_longest_length_selects_schedule(self):
        obj = card(CASES[19])
        obj["lines"][3] = "Branches: A|M|10|0; B|A|30|190; C|A|20|20"
        short = json.loads(self.render(obj)["lines"][3][8:])
        self.assertEqual(short["sizes"]["B"], "1/2")
        obj["lines"][3] = obj["lines"][3].replace("M|10", "M|11")
        long = json.loads(self.render(obj)["lines"][3][8:])
        self.assertEqual(long["sizes"]["B"], "3/4")
