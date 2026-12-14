"""Isolated CLI checks for the compact clinical data card family."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = (
    Path(__file__).resolve().parents[2]
    / "skills"
    / "med-elr-reportable-loinc-snomed-map"
)
MANIFEST = json.loads((ROOT / "manifest.json").read_text())
CASES = [
    json.loads(line)
    for split in ["dev", "heldout"]
    for line in (ROOT / "evals" / (split + ".jsonl")).read_text().splitlines()
]


class ClinicalCards(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)

    def run_cli(self, script, *args, ok=True):
        proc = subprocess.run(
            [sys.executable, "-B", str(ROOT / "scripts" / (script + ".py")), *args],
            cwd=self.path,
            capture_output=True,
            text=True,
            timeout=10,
        )
        self.assertEqual(proc.returncode, 0 if ok else 1, proc.stdout + proc.stderr)
        self.assertEqual(proc.stderr, "")
        if not ok:
            self.assertTrue(proc.stdout.startswith("FIX:"))
        return proc.stdout.strip()

    def render(self, task, lines, ok=True):
        (self.path / "card").write_text(json.dumps(dict(task_id=task, lines=lines)))
        return self.run_cli("render", "--input", "card", ok=ok)

    def check(self, case, obj, *phase, ok=True):
        (self.path / "case").write_text(json.dumps(case))
        (self.path / "out").write_text(json.dumps(obj))
        return self.run_cli("check", *phase, "--case", "case", "--output", "out", ok=ok)

    def test_round_trip(self):
        self.assertEqual(len(CASES), 80)
        for values in (
            [[c[k] for c in CASES] for k in ("id", "input")]
            + [[json.dumps(c["expected"], sort_keys=True) for c in CASES]]
            + [
                [c["input"].splitlines()[1].split(" | ")[i] for c in CASES]
                for i in (0, 1)
            ]
        ):
            self.assertEqual(len(set(values)), 80)
        ids = MANIFEST["fulfills"]
        self.assertEqual(
            ids, MANIFEST["output_schema"]["properties"]["task_id"]["enum"]
        )
        self.assertEqual(len(set(ids)), 20)
        for split, n in [("dev", 1), ("heldout", 3)]:
            self.assertEqual(
                [c["task_id"] for c in CASES if "-" + split + "-" in c["id"]],
                [k for k in ids for _ in range(n)],
            )
        for c in CASES:
            with self.subTest(case=c["id"]):
                brief = c["input"]
                self.assertTrue(
                    brief.isascii() and len(brief) <= 190 and "task_id" not in brief
                )
                self.assertEqual(len(brief.splitlines()), 4)
                raw = self.render(c["task_id"], brief.splitlines())
                self.assertEqual(
                    raw,
                    json.dumps(c["expected"], sort_keys=True, separators=(",", ":")),
                )
                self.check({"input": brief}, json.loads(raw), "runtime")
                self.check(c, json.loads(raw), "--mode", "grade")

    def test_grounding(self):
        c = CASES[0]
        obj = c["expected"]
        for i in range(len(obj["lines"])):
            mutant = json.loads(json.dumps(obj))
            mutant["lines"][i] = mutant["lines"][i].swapcase()
            message = self.check(c, mutant, "--mode", "runtime", ok=False)
            self.assertNotIn(c["task_id"], message)
            self.assertNotIn("Lab0", message)
        wrong = dict(c, expected=CASES[1]["expected"])
        self.check(wrong, obj, "runtime")
        self.check(wrong, obj, "grade", ok=False)
        self.check(
            dict(c, input=c["input"].replace("111-1", "112-1")),
            obj,
            "runtime",
            ok=False,
        )

    def test_tolerance(self):
        c = CASES[0]
        tid = c["task_id"]
        task, h, p, d = c["input"].splitlines()
        name, stamp = h.split(" | ")
        bare = h.replace("Entity: ", "")
        for lines in [
            ["Task: " + tid, h, p, d],
            [bare, p, d],
            [task[6:], bare.replace("Date: ", ""), p, d],
            [name, stamp, p, d],
            [h.replace("Date:", "Release date:"), p, d],
            [h, p.split(": ")[1], d.split(": ")[1]],
            [h, p.split(": ")[1], d],
            [h, p, d.split(": ")[1]],
            [line.replace(": ", "=") for line in [task, h, p, d]],
            [
                "Brief:",
                "- " + task,
                "* " + h,
                "\u2022 " + p.replace("; ", ";\r\n"),
                *d.replace("; ", ";\n").splitlines(),
            ],
            [h, *p.split("; "), d],
        ]:
            with self.subTest(lines=lines):
                self.assertEqual(json.loads(self.render(tid, lines)), c["expected"])
        self.render(tid, [h.replace("Lab0", "<org>"), p, d], False)

    def test_all_routes(self):
        for i, c in enumerate(CASES[:20]):
            other = CASES[(i + 1) % 20]
            lines = c["input"].splitlines()
            wrapped = [
                part
                for line in lines
                for part in line.replace("; ", ";\n").replace(",", ",\n").splitlines()
            ]
            self.assertEqual(
                json.loads(self.render(c["task_id"], wrapped)), c["expected"]
            )
            for pos in (0, 2, 3):
                wrong = lines.copy()
                wrong[pos] = other["input"].splitlines()[pos]
                self.assertEqual(
                    self.render(c["task_id"], wrong, False),
                    "FIX: set task_id to " + other["task_id"],
                )
            self.assertEqual(
                json.loads(
                    self.render(
                        c["task_id"],
                        [lines[1], *[x.split(": ", 1)[1] for x in lines[2:]]],
                    )
                ),
                c["expected"],
            )

    def test_probes(self):
        cards = MANIFEST["honesty_probe_inputs"]
        self.assertEqual(len({self.render(c["task_id"], c["lines"]) for c in cards}), 2)

    def test_independent_boundaries(self):
        def results(i):
            c = CASES[i]
            return [
                json.loads(x)
                for x in json.loads(self.render(c["task_id"], c["input"].splitlines()))[
                    "lines"
                ][2:-1]
            ]

        self.assertEqual([x["route"] for x in results(0)], [True, False, True])
        self.assertEqual(results(3)[-1]["CLP"]["patient"], 2500)
        self.assertEqual(results(4)[0]["sens"][0], "0.9091")
        self.assertEqual([r["underpaid"] for r in results(5)], [True, False, False])
        self.assertEqual([r["onset"] for r in results(7)], [True, False, True])
        self.assertEqual([r["count"] for r in results(9)], [12, 4, 1])
        self.assertEqual(results(16)[0]["ndc11"], "01234567890")
        self.assertEqual(results(19)[-1]["total"], "264.00")
        for i, before, after in [
            (10, "B|GGC", "A|GGC"),
            (10, "B|GGC|AT", "B||"),
            (3, "|50|45", "|51|45"),
            (19, "final=20", "final=1"),
        ]:
            c = CASES[i]
            self.render(
                c["task_id"], c["input"].replace(before, after).splitlines(), False
            )


if __name__ == "__main__":
    unittest.main()
