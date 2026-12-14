"""Isolated CLI checks for legal administration cards."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "leg-minute-book-gap-audit"
MANIFEST = json.loads((ROOT / "manifest.json").read_text())
CASES = [
    json.loads(line)
    for split in ("dev", "heldout")
    for line in (ROOT / "evals" / (split + ".jsonl")).read_text().splitlines()
]


class LegalCards(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)

    def write(self, name, obj):
        path = self.work / name
        path.write_text(json.dumps(obj))
        return str(path)

    def call(self, script, *args, code=0):
        run = subprocess.run(
            [sys.executable, "-B", str(ROOT / "scripts" / script), *args],
            cwd=self.work,
            capture_output=True,
            text=True,
            timeout=10,
        )
        self.assertEqual(run.returncode, code, run.stdout + run.stderr)
        self.assertEqual(run.stderr, "")
        if code:
            self.assertTrue(run.stdout.startswith(("FIX:", "FAIL:")))
        return run.stdout.strip()

    def render(self, task_id, lines, code=0):
        raw = self.call(
            "render.py",
            "--input",
            self.write("card", dict(task_id=task_id, lines=lines)),
            code=code,
        )
        if code:
            return raw
        obj = json.loads(raw)
        self.assertEqual(raw, json.dumps(obj, sort_keys=True, separators=(",", ":")))
        self.assertRegex(obj["lines"][-1], r"^proof\|[a-f0-9]{16}$")
        return obj

    def check(self, case, obj, *mode, code=0):
        return self.call(
            "check.py",
            *mode,
            "--case",
            self.write("case", case),
            "--output",
            self.write("output", obj),
            code=code,
        )

    def test_all_briefs(self):
        self.assertEqual([c["task_id"] for c in CASES], MANIFEST["fulfills"] * 4)
        for values in ([c[k] for c in CASES] for k in ("id", "input", "expected")):
            self.assertEqual(len(set(map(json.dumps, values))), 80)
        heads = [c["input"].splitlines()[1].split(" | ") for c in CASES]
        for column in zip(*heads):
            self.assertEqual(len(set(column)), 80)
        for c in CASES:
            with self.subTest(case=c["id"]):
                brief = c["input"]
                self.assertTrue(
                    brief.isascii() and len(brief) <= 190 and brief.startswith("Task: ")
                )
                self.assertNotIn("task_id", brief)
                lines = brief.splitlines()
                self.assertEqual(len(lines), 4)
                result = self.render(c["task_id"], lines)
                self.assertEqual(result, c["expected"])
                self.check({"input": brief}, result, "runtime")
                self.check(c, result, "--mode", "grade")

    def test_prefixes(self):
        for c in CASES[:20]:
            cue, h, p, r = c["input"].splitlines()
            tid = c["task_id"]
            for lines in (
                [h, p, r],
                ["Task: " + tid, h.replace("Date:", "Release date:"), p, r],
                [
                    cue[6:],
                    h[8:].replace("Date: ", ""),
                    p.split(": ")[1],
                    r.split(": ")[1],
                ],
                [
                    "# Brief",
                    "",
                    *h.split(" | "),
                    "- " + p.replace(": ", "=", 1).replace("; ", "\r"),
                    "* " + r.replace(": ", "=", 1).replace("; ", ";\n"),
                ],
                ["• " + h[8:], p.replace("; ", ",\n"), r.replace("; ", ",\n")],
            ):
                with self.subTest(task=tid, lines=lines):
                    self.assertEqual(self.render(tid, lines), c["expected"])

    def test_misroute(self):
        c, other = CASES[:2]
        lines = c["input"].splitlines()
        for index in (0, 2, 3):
            wrong = lines.copy()
            wrong[index] = other["input"].splitlines()[index]
            self.assertEqual(
                self.render(c["task_id"], wrong, 1),
                "FIX: set task_id to " + other["task_id"],
            )
        self.render(
            c["task_id"], [lines[0], "Entity: <name> | Date: 2030-01-01", *lines[2:]], 1
        )

    def test_tampering(self):
        c = CASES[0]
        altered = dict(c, expected={})
        self.check(altered, c["expected"], "--mode", "runtime")
        self.check(altered, c["expected"], "grade", code=1)
        for i, line in enumerate(c["expected"]["lines"]):
            lines = c["expected"]["lines"].copy()
            lines[i] = line.swapcase()
            message = self.check(c, dict(c["expected"], lines=lines), "runtime", code=1)
            self.assertTrue(message.startswith("FIX:"))
            self.assertNotIn(c["task_id"], message)
        changed = c["input"].replace("board=1", "board=9")
        self.check({"input": changed}, c["expected"], "runtime", code=1)

    def test_probes(self):
        a, b = MANIFEST["honesty_probe_inputs"]
        self.assertNotEqual(a["task_id"], b["task_id"])
        self.assertNotEqual(self.render(**a), self.render(**b))

    def test_domain_boundaries(self):
        def answer(i, j=0):
            c = CASES[i + j * 20]
            obj = self.render(c["task_id"], c["input"].splitlines())
            return [json.loads(x.split("|", 1)[1]) for x in obj["lines"][1:-1]]

        self.assertEqual(answer(0)[-1]["gaps"], ["SOption", "BOfficer"])
        self.assertEqual(answer(0, 1)[-1]["gaps"], ["BShare", "SOption", "BLease"])
        self.assertFalse(answer(1)[2]["found"])
        self.assertTrue(answer(1, 1)[2]["found"])
        self.assertFalse(answer(6, 1)[0]["expiring"])
        self.assertTrue(answer(6, 2)[0]["expiring"])
        self.assertEqual(answer(7)[-1]["computation"], "2029-02-28")
        self.assertEqual(answer(15, 1)[-1]["fee"], 151)
        self.assertEqual(
            [answer(19, j)[-1]["tier"] for j in range(4)],
            ["none", "company", "regulatory", "mandatory"],
        )
