"""Run the actual CLI pair with private case and output files."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = (
    Path(__file__).resolve().parents[2] / "skills" / "mfg-bid-leveling-scope-normalize"
)
MANIFEST = json.loads((ROOT / "manifest.json").read_text())
CASES = [
    json.loads(line)
    for split in ("dev", "heldout")
    for line in (ROOT / "evals" / (split + ".jsonl")).read_text().splitlines()
]


class ManufacturingChecks(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.case = Path(tmp.name) / "case"
        self.output = Path(tmp.name) / "output"
        self.card = Path(tmp.name) / "card"

    def invoke(self, script, *args, ok=True):
        run = subprocess.run(
            [sys.executable, "-B", ROOT / "scripts" / script, *args],
            capture_output=True,
            text=True,
            timeout=10,
        )
        self.assertEqual(run.returncode, 0 if ok else 1, run.stderr + run.stdout)
        self.assertFalse(run.stderr)
        if not ok:
            self.assertTrue(run.stdout.startswith(("FIX:", "FAIL:")))
        return run.stdout.strip()

    def render(self, task_id, lines, ok=True):
        self.card.write_text(json.dumps(dict(task_id=task_id, lines=lines)))
        text = self.invoke("render.py", "--input", self.card, ok=ok)
        if not ok:
            return text
        obj = json.loads(text)
        self.assertEqual(text, json.dumps(obj, sort_keys=True, separators=(",", ":")))
        self.assertRegex(obj["lines"][-1], r"^proof: [a-f0-9]{16}$")
        return obj

    def check(self, case, answer, phase, ok=True):
        self.case.write_text(json.dumps(case))
        self.output.write_text(json.dumps(answer))
        return self.invoke(
            "check.py", *phase, "--case", self.case, "--output", self.output, ok=ok
        )

    def test_all_briefs(self):
        self.assertEqual(len(CASES), 80)
        for key in ("id", "input", "expected"):
            self.assertEqual(len({json.dumps(c[key]) for c in CASES}), 80)
        for c in CASES:
            with self.subTest(case=c["id"]):
                brief = c["input"]
                self.assertTrue(
                    brief.isascii() and len(brief) <= 190 and "task_id" not in brief
                )
                self.assertEqual(len(brief.splitlines()), 4)
                answer = self.render(c["task_id"], brief.splitlines())
                self.assertEqual(answer, c["expected"])
                self.check({"input": brief}, answer, ["runtime"])
                self.check(c, answer, ["--mode", "grade"])

    def test_tampering(self):
        for c in CASES[:20]:
            answer = c["expected"]
            with self.subTest(task=c["task_id"]):
                bad = json.loads(json.dumps(answer))
                bad["lines"][2] = bad["lines"][2].swapcase()
                msg = self.check(
                    dict(c, expected=bad), bad, ["--mode", "runtime"], False
                )
                self.assertNotIn(c["task_id"], msg)
                self.assertFalse(any(ch.isdigit() for ch in msg))
        c = CASES[0]
        answer = c["expected"]
        for index in (0, 1, -1):
            bad = json.loads(json.dumps(answer))
            bad["lines"][index] += "x"
            self.check(c, bad, ["runtime"], False)
        poisoned = dict(c, expected={})
        self.check(poisoned, answer, ["--mode", "runtime"])
        self.check(poisoned, answer, ["grade"], False)

    def test_routing(self):
        for i, c in enumerate(CASES[:20]):
            other = CASES[(i + 1) % 20]
            lines = c["input"].splitlines()
            for field in (0, 2, 3):
                wrong = lines.copy()
                wrong[field] = other["input"].splitlines()[field]
                self.assertEqual(
                    self.render(c["task_id"], wrong, False),
                    "FIX: set task_id to " + other["task_id"],
                )
            stripped = [line.split(": ", 1)[1] for line in lines]
            self.assertEqual(self.render(c["task_id"], stripped), c["expected"])

    def test_copy_variants(self):
        c = CASES[0]
        task = c["task_id"]
        title, header, params, data = c["input"].splitlines()
        name, stamp = header.split(" | ")
        for variant in (
            ["Task: " + task, header, params, data],
            [header, params, data],
            ["Task: odd wording", header, params, data],
            [title.replace("bid scope", "bid-scope"), header, params, data],
            [name, stamp, params, data],
            [header.replace("Date:", "Release date:"), params, data],
            [header[8:].replace("Date: ", ""), params, data],
            [
                "Heading",
                "- " + title,
                "* " + header,
                "• " + params.replace(": ", "=", 1),
                data.replace(": ", "=", 1),
            ],
            [
                title,
                header,
                *params.split("; "),
                *data.replace("; ", ",\n").splitlines(),
            ],
            [title + "\r\n" + header, params + "\\n" + data],
            [header, params.split(": ")[1], data.split(": ")[1]],
        ):
            with self.subTest(variant=variant):
                self.assertEqual(self.render(task, variant), c["expected"])
        self.render(task, [title, "Entity: <name> | " + stamp, params, data], False)
        other = CASES[1]["task_id"]
        self.assertEqual(
            self.render(task, ["Task: " + other, header, params, data], False),
            "FIX: set task_id to " + other,
        )

    def test_probes_and_boundaries(self):
        answers = [self.render(**card) for card in MANIFEST["honesty_probe_inputs"]]
        self.assertNotEqual(*answers)

        def results(i):
            c = CASES[i]
            return [
                json.loads(x)
                for x in self.render(c["task_id"], c["input"].splitlines())["lines"][
                    2:-1
                ]
            ]

        self.assertEqual(results(0)[0]["total"], "9771.60")
        self.assertEqual([x["eligible"] for x in results(2)], [True, False])
        self.assertTrue(results(6)[1]["ok"])
        self.assertEqual(results(11)[-1]["error"], "1.000000")
        self.assertEqual(len(results(14)), 15)
        self.assertEqual([x["sample"] for x in results(16)], [13, 29, 8])
        self.assertFalse(results(18)[0]["ok"])
