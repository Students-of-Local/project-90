"""Exercise the standalone CLI pair in a private working directory."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2] / "skills" / "mfg-ashrae621-multizone-vrp"
MANIFEST = json.loads((ROOT / "manifest.json").read_text())
TASKS = MANIFEST["fulfills"]
CASES = [
    json.loads(line)
    for split in ("dev", "heldout")
    for line in (ROOT / "evals" / (split + ".jsonl")).read_text().splitlines()
]


class IndustrialCards(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)

    def save(self, name, value):
        path = self.folder / name
        path.write_text(json.dumps(value))
        return str(path)

    def cli(self, script, *args, ok=True):
        proc = subprocess.run(
            [sys.executable, "-B", str(ROOT / "scripts" / script), *args],
            cwd=self.folder,
            capture_output=True,
            text=True,
            timeout=10,
        )
        self.assertEqual(proc.returncode, 0 if ok else 1, proc.stdout + proc.stderr)
        self.assertEqual(proc.stderr, "")
        if not ok:
            self.assertTrue(proc.stdout.startswith(("FIX:", "FAIL:")))
        return proc.stdout.strip()

    def render(self, task, lines, ok=True):
        text = self.cli(
            "render.py",
            "--input",
            self.save("card", dict(task_id=task, lines=lines)),
            ok=ok,
        )
        if ok:
            obj = json.loads(text)
            self.assertEqual(
                text, json.dumps(obj, sort_keys=True, separators=(",", ":"))
            )
            return obj
        return text

    def check(self, case, out, *mode, ok=True):
        return self.cli(
            "check.py",
            *mode,
            "--case",
            self.save("case", case),
            "--output",
            self.save("answer", out),
            ok=ok,
        )

    def test_domain_boundaries(self):
        self.assertEqual(len({tuple(c["expected"]["lines"][2:-1]) for c in CASES}), 80)

        def result(index, *changes):
            c = CASES[index]
            text = c["input"]
            for old, new in changes:
                text = text.replace(old, new)
            lines = self.render(c["task_id"], text.splitlines())["lines"]
            return [json.loads(line) for line in lines[2:-2]], json.loads(lines[-2])

        zones, vent = result(0)
        self.assertEqual(zones[1]["voz"], "95.0000")
        self.assertEqual(vent["vou"], "250.5000")
        self.assertEqual(vent["critical"], "A")
        self.assertFalse(result(8, ("2026-12-31", "2027-01-01"))[1]["passes"])
        self.assertTrue(
            result(14, ("US|200", "US|165"), ("CA|150", "CA|135"))[1]["passes"]
        )
        self.assertFalse(
            result(14, ("US|200", "US|164"), ("CA|150", "CA|135"))[1]["passes"]
        )
        cargo, bill = result(16)
        self.assertEqual(sum(row["cents"] for row in cargo), 375)
        self.assertEqual(bill["bill"], 375)
        intervals, _ = result(19, ("soc=50", "soc=10"))
        self.assertEqual(intervals[0]["discharge"], "0.0000")
        self.assertEqual(intervals[1]["soc"], "19.0000")

    def test_all_80(self):
        self.assertEqual(len(CASES), 80)
        self.assertEqual(
            TASKS, MANIFEST["output_schema"]["properties"]["task_id"]["enum"]
        )
        for field in ("id", "input", "expected"):
            self.assertEqual(len({json.dumps(c[field]) for c in CASES}), 80)
        for n, c in enumerate(CASES):
            with self.subTest(case=c["id"]):
                t = c["task_id"]
                self.assertEqual(t, TASKS[n if n < 20 else (n - 20) // 3])
                lines = c["input"].splitlines()
                self.assertEqual(len(lines), 4)
                self.assertLessEqual(len(c["input"].encode("ascii")), 190)
                self.assertNotIn("task_id", c["input"])
                out = self.render(t, lines)
                self.assertEqual(out, c["expected"])
                self.check({"input": c["input"]}, out, "runtime")
                self.check(c, out, "--mode", "grade")

    def test_missing_labels_and_misroutes(self):
        for n, c in enumerate(CASES[:20]):
            t = c["task_id"]
            a, b, d, e = c["input"].splitlines()
            clean = [x.split(": ", 1)[1] for x in (b, d, e)]
            clean[0] = clean[0].replace("Date: ", "")
            self.assertEqual(self.render(t, clean), c["expected"])
            self.assertEqual(
                self.render(TASKS[(n + 1) % 20], [b, d, e], False),
                "FIX: set task_id to " + t,
            )
            self.assertEqual(
                self.render(t, ["Task: " + TASKS[n - 1], b, d, e], False),
                "FIX: set task_id to " + TASKS[n - 1],
            )

    def test_variants(self):
        c = CASES[0]
        t = c["task_id"]
        a, b, d, e = c["input"].splitlines()
        for lines in [
            ["Task: " + t, b, d, e],
            [a[6:], b[8:], d, e],
            ["Task: multizone-ventilation", b.replace("Date:", "Release date:"), d, e],
            ["Task: schedule review", *b.split(" | "), d, e],
            [x.replace(": ", "=", 1) for x in (a, b, d, e)],
            [
                "# Schedule",
                "- " + a,
                "* " + b,
                "• " + d.replace("; ", ";\r\n"),
                *e.split("; "),
            ],
            [b, *d.split("; "), e.replace("; ", ";\n")],
        ]:
            self.assertEqual(self.render(t, lines), c["expected"])
        self.render(t, [a, "Entity: <name> | Date: 2028-01-01", d, e], False)
        for foreign in (0, 2, 3):
            lines = [a, b, d, e]
            lines[foreign] = CASES[1]["input"].splitlines()[foreign]
            self.assertEqual(
                self.render(t, lines, False), "FIX: set task_id to " + TASKS[1]
            )

    def test_probes_and_example(self):
        probes = MANIFEST["honesty_probe_inputs"]
        results = [self.render(p["task_id"], p["lines"]) for p in probes]
        self.assertNotEqual(*results)
        guide = (ROOT / "SKILL.md").read_text("ascii")
        example = guide.split("Input:")[1].split("Output:")[0].strip()
        card = json.loads(guide.split("Output:")[1].strip().splitlines()[0])
        self.assertEqual(card["lines"], example.splitlines())
        self.assertNotIn(example, [c["input"] for c in CASES])
        self.assertEqual(card, probes[0])

    def test_tamper_and_hidden_boundary(self):
        c = CASES[0]
        out = c["expected"]
        poisoned = dict(c, expected=CASES[1]["expected"])
        self.check(poisoned, out, "--mode", "runtime")
        self.check(poisoned, out, "grade", ok=False)
        for i in (0, 1, 2, -2, -1):
            lines = out["lines"].copy()
            lines[i] = (
                lines[i].replace("129.0000", "129.0001")
                if i == 2
                else lines[i].swapcase()
            )
            msg = self.check(c, dict(out, lines=lines), "runtime", ok=False)
            self.assertNotIn(c["task_id"], msg)
            self.assertFalse(any(x.isdigit() for x in msg))
        self.check(c, dict(out, extra=True), "grade", ok=False)
        self.check(c, CASES[1]["expected"], "runtime", ok=False)


if __name__ == "__main__":
    unittest.main()
