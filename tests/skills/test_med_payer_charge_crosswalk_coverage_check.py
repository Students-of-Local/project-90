"""CLI contract for the compact payer and pharmacy audit briefs."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL = (
    Path(__file__).resolve().parents[2]
    / "skills"
    / "med-payer-charge-crosswalk-coverage"
)
MANIFEST = json.loads((SKILL / "manifest.json").read_text())


def read_cases(split):
    return [
        json.loads(line)
        for line in (SKILL / "evals" / f"{split}.jsonl").read_text().splitlines()
    ]


DEV = read_cases("dev")
HELD = read_cases("heldout")


class PayerAudit(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def call(self, name, *args, ok=True):
        run = subprocess.run(
            [sys.executable, "-I", str(SKILL / "scripts" / f"{name}.py"), *args],
            capture_output=True,
            text=True,
            timeout=10,
        )
        self.assertEqual(run.returncode, 0 if ok else 1, run.stderr + run.stdout)
        self.assertEqual(run.stderr, "")
        if not ok:
            self.assertRegex(run.stdout, "^(FIX|FAIL):")
        return run.stdout.strip()

    def render(self, task_id, lines, ok=True):
        card = self.root / "card"
        card.write_text(json.dumps(dict(task_id=task_id, lines=lines)))
        text = self.call("render", "--input", card, ok=ok)
        if ok:
            self.assertEqual(
                text,
                json.dumps(json.loads(text), sort_keys=True, separators=(",", ":")),
            )
        return json.loads(text) if ok else text

    def check(self, case, out, *args, ok=True):
        c = self.root / "case"
        o = self.root / "output"
        c.write_text(json.dumps(case))
        o.write_text(json.dumps(out))
        return self.call("check", *args, "--case", c, "--output", o, ok=ok)

    def test_all_80_round_trips(self):
        ids = MANIFEST["fulfills"]
        self.assertEqual(
            ids, MANIFEST["output_schema"]["properties"]["task_id"]["enum"]
        )
        self.assertEqual(len(set(ids)), 20)
        self.assertEqual([c["task_id"] for c in DEV], ids)
        all_cases = DEV + HELD
        self.assertEqual(len(all_cases), 80)
        for key in ("id", "input", "expected"):
            self.assertEqual(
                len({json.dumps(c[key], sort_keys=True) for c in all_cases}), 80
            )
        for index in (0, 2, 3):
            self.assertEqual(
                len(
                    {
                        c["input"]
                        .splitlines()[index]
                        .split(": ")[-1 if index == 0 else 0]
                        for c in DEV
                    }
                ),
                20,
            )
        for tid in ids:
            group = [c for c in HELD if c["task_id"] == tid]
            self.assertEqual(len(group), 3)
            self.assertEqual(len({c["expected"]["lines"][3] for c in group}), 3)
        for c in all_cases:
            with self.subTest(case=c["id"]):
                brief = c["input"]
                self.assertTrue(brief.isascii())
                self.assertNotIn("task_id", brief)
                self.assertLessEqual(len(brief), 190)
                self.assertEqual(len(brief.splitlines()), 4)
                result = self.render(c["task_id"], brief.splitlines())
                self.assertEqual(result, c["expected"])
                self.assertRegex(result["lines"][-1], r"^proof: [0-9a-f]{16}$")
                self.check({"input": brief}, result, "runtime")
                self.check(c, result, "--mode", "grade")

    def test_tolerance(self):
        for c in DEV:
            task, header, a, b = c["input"].splitlines()
            tid = c["task_id"]
            raw = [
                header[8:].replace("Date: ", ""),
                a.split(": ", 1)[1],
                b.split(": ", 1)[1],
            ]
            self.assertEqual(self.render(tid, raw), c["expected"])
        c = DEV[0]
        tid = c["task_id"]
        task, h, a, b = c["input"].splitlines()
        for variant in [
            ["Task: " + tid, h, a, b],
            [task[6:], h[8:], a, b],
            [h, a, b],
            [
                "Task: arbitrary local wording",
                h.replace("Date:", "Release date:"),
                a,
                b,
            ],
            ["Task: charge-map-coverage", *h.split(" | "), a, b],
            ["- " + x.replace(": ", "=", 1) for x in (task, h, a, b)],
            [
                "# Brief",
                "",
                "* " + task,
                "• " + h,
                a.replace(",", ",\n").replace("; ", ";\r"),
                *b.replace("; ", ";\n").splitlines(),
            ],
            [task + "\r" + h, a + "\n" + b],
            [h, a.split("; ")[0], a.split("; ")[1], b],
        ]:
            self.assertEqual(self.render(tid, variant), c["expected"])

    def test_foreign_signatures(self):
        c, other = DEV[:2]
        lines = c["input"].splitlines()
        cue, _, p, r = other["input"].splitlines()
        for idx, value in [
            (0, cue),
            (0, other["task_id"]),
            (0, "Task: " + other["task_id"]),
            (2, p),
            (3, r),
        ]:
            bad = lines.copy()
            bad[idx] = value
            self.assertEqual(
                self.render(c["task_id"], bad, False),
                "FIX: set task_id to " + other["task_id"],
            )
        self.render(
            c["task_id"],
            [lines[0], "Entity: <name> | Date: 2029-01-01", *lines[2:]],
            False,
        )

    def test_tampering_and_runtime_isolation(self):
        c = DEV[0]
        result = c["expected"]
        fake = dict(c, expected={})
        self.check(fake, result, "--mode", "runtime")
        self.check(fake, result, "grade", ok=False)
        for i, line in enumerate(result["lines"]):
            bad = result["lines"].copy()
            bad[i] = line.swapcase()
            message = self.check(c, dict(result, lines=bad), "runtime", ok=False)
            self.assertNotIn(c["task_id"], message)
            self.assertFalse(any(x.isdigit() for x in message))
        self.check(
            dict(c, input=c["input"].replace("99213", "99214")),
            result,
            "runtime",
            ok=False,
        )
        self.check(c, dict(result, task_id=DEV[1]["task_id"]), "grade", ok=False)

    def test_probes_and_example(self):
        probes = MANIFEST["honesty_probe_inputs"]
        self.assertEqual(len({json.dumps(self.render(**p)) for p in probes}), 2)
        guide = (SKILL / "SKILL.md").read_text()
        example, card = guide.split("Input:\n")[1].split("\nOutput:\n")
        obj = json.loads(card.splitlines()[0])
        self.assertEqual(example.splitlines(), obj["lines"])
        self.render(**obj)

    def test_boundary_arithmetic(self):
        def result(index):
            c = DEV[index]
            return json.loads(
                self.render(c["task_id"], c["input"].splitlines())["lines"][3][8:]
            )

        self.assertEqual(result(5)["net"], {"A": 154, "B": -111, "C": 0})
        self.assertEqual(result(10)["orders"]["12345678901"], [1, "0.0"])
        self.assertEqual(result(12)["left"], 1)
        self.assertEqual(result(17)["total"], 0)
        self.assertEqual(result(19)["values"]["A"][-1], "0.435275")
