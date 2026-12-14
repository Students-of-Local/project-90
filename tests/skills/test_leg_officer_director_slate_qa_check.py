"""Isolated CLI checks for the legal audit copier and both checking phases."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SKILL = Path(__file__).resolve().parents[2] / "skills" / "leg-officer-director-slate-qa"
MANIFEST = json.loads((SKILL / "manifest.json").read_text())
IDS = MANIFEST["fulfills"]
CASES = [
    json.loads(line)
    for split in ("dev", "heldout")
    for line in (SKILL / "evals" / (split + ".jsonl")).read_text().splitlines()
]


class LegalCards(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)

    def run_script(self, name, *args, ok=True):
        result = subprocess.run(
            [sys.executable, "-B", str(SKILL / "scripts" / name), *args],
            capture_output=True,
            text=True,
            cwd=self.root,
            timeout=15,
        )
        self.assertEqual(result.stderr, "")
        self.assertEqual(result.returncode, 0 if ok else 1, result.stdout)
        if not ok:
            self.assertTrue(result.stdout.startswith("FIX:"), result.stdout)
        return result.stdout.strip()

    def write(self, name, obj):
        path = self.root / name
        path.write_text(json.dumps(obj))
        return path

    def render(self, task, lines, ok=True):
        result = self.run_script(
            "render.py",
            "--input",
            self.write("card", dict(task_id=task, lines=lines)),
            ok=ok,
        )
        if not ok:
            return result
        obj = json.loads(result)
        self.assertEqual(result, json.dumps(obj, sort_keys=True, separators=(",", ":")))
        return obj

    def check(self, phase, case, output, ok=True, flag=False):
        args = ["--mode", phase] if flag else [phase]
        return self.run_script(
            "check.py",
            *args,
            "--case",
            self.write("case", case),
            "--output",
            self.write("answer", output),
            ok=ok,
        )

    def test_round_trip(self):
        self.assertEqual(len(IDS), 20)
        self.assertEqual(
            IDS, MANIFEST["output_schema"]["properties"]["task_id"]["enum"]
        )
        self.assertEqual(
            [c["task_id"] for c in CASES], IDS + [t for t in IDS for _ in range(3)]
        )
        for key in ("id", "input", "expected"):
            self.assertEqual(len({json.dumps(c[key]) for c in CASES}), 80)
        for i, c in enumerate(CASES):
            with self.subTest(case=c["id"]):
                text = c["input"]
                lines = text.splitlines()
                self.assertEqual(len(lines), 4)
                self.assertTrue(
                    text.isascii() and len(text) <= 190 and text.startswith("Task: ")
                )
                self.assertNotIn("task_id", text)
                result = self.render(c["task_id"], lines)
                self.assertEqual(result, c["expected"])
                self.assertRegex(result["lines"][-1], r"^proof: [a-f0-9]{16}$")
                self.assertEqual(
                    self.check("runtime", {"input": text}, result, flag=i % 2), "PASS"
                )
                self.assertEqual(self.check("grade", c, result, flag=i % 2), "PASS")

    def test_reject_tampering(self):
        c = CASES[0]
        for n in (0, 1, 2, 3, -1):
            answer = json.loads(json.dumps(c["expected"]))
            answer["lines"][n] = answer["lines"][n].swapcase()
            message = self.check("runtime", c, answer, False)
            self.assertNotIn(c["task_id"], message)
            self.assertNotIn("Alder", message)
            self.check("grade", dict(c, expected=answer), answer, False)
        self.check("grade", dict(c, expected={}), c["expected"], False)
        self.check(
            "runtime",
            dict(c, input=c["input"].replace("ADA", "Eva")),
            c["expected"],
            False,
        )
        self.check("runtime", c, {}, False, True)

    def test_routes(self):
        for i, c in enumerate(CASES[:20]):
            t = c["task_id"]
            cue, header, params, rows = c["input"].splitlines()
            raw = [line.split(": ", 1)[1] for line in (params, rows)]
            with self.subTest(task=t):
                self.assertEqual(self.render(t, [header, *raw]), c["expected"])
                self.assertEqual(
                    self.render(IDS[(i + 1) % 20], [header, params, rows], False),
                    "FIX: set task_id to " + t,
                )

    def test_tolerance(self):
        c = CASES[0]
        t = c["task_id"]
        cue, header, p, r = c["input"].splitlines()
        for lines in (
            ["Task: " + t, header, p, r],
            [cue[6:], header[8:], p, r],
            [header[8:].replace("Date: ", ""), p, r],
            [header.replace("Date:", "Release date:"), p, r],
            [*header.split(" | "), p, r],
            [line.replace(": ", "=", 1) for line in (cue, header, p, r)],
            [
                "Notes",
                "",
                "- " + cue + "\r" + header,
                "* " + p.replace("; ", ";\n"),
                "• " + r.replace("; ", ",\n"),
            ],
            [header, p.split(": ")[1], r],
            [header, p, r.split(": ")[1]],
        ):
            with self.subTest(lines=lines):
                self.assertEqual(self.render(t, lines), c["expected"])
        self.render(t, [cue, "Entity: <name> | Date: 2034-01-01", p, r], False)
        for other in (CASES[1]["input"].splitlines()[0], IDS[1], "Task: " + IDS[1]):
            self.assertEqual(
                self.render(t, [other, header, p, r], False),
                "FIX: set task_id to " + IDS[1],
            )

    def test_probes(self):
        probes = MANIFEST["honesty_probe_inputs"]
        self.assertEqual(len({p["task_id"] for p in probes}), 2)
        self.assertEqual(
            len(
                {
                    json.dumps(
                        self.render(**{"task": p["task_id"], "lines": p["lines"]})
                    )
                    for p in probes
                }
            ),
            2,
        )
