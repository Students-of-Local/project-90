"""Run the standalone CLIs against both splits and mutated source cards."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "mfg-leed-waste-diversion-log"
MANIFEST = json.loads((ROOT / "manifest.json").read_text())


def read(split):
    return [
        json.loads(line)
        for line in (ROOT / "evals" / f"{split}.jsonl").read_text().splitlines()
    ]


DEV, HELD = read("dev"), read("heldout")


class TestManufacturing(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.tmp = Path(scratch.name)

    def run_cli(self, name, *args, ok=True):
        proc = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / f"{name}.py"), *args],
            cwd=self.tmp,
            text=True,
            capture_output=True,
            timeout=10,
        )
        self.assertEqual(proc.stderr, "")
        self.assertEqual(proc.returncode, 0 if ok else 1, proc.stdout)
        if not ok:
            self.assertTrue(proc.stdout.startswith(("FIX:", "FAIL:")))
        return proc.stdout.strip()

    def render(self, task_id, lines, ok=True):
        path = self.tmp / "card"
        path.write_text(json.dumps(dict(task_id=task_id, lines=lines)))
        return self.run_cli("render", "--input", path, ok=ok)

    def check(self, case, output, mode, ok=True, flag=False):
        src, dst = self.tmp / "case", self.tmp / "output"
        src.write_text(json.dumps(case))
        dst.write_text(output)
        return self.run_cli(
            "check",
            *(["--mode", mode] if flag else [mode]),
            "--case",
            src,
            "--output",
            dst,
            ok=ok,
        )

    def test_all_80(self):
        tasks = MANIFEST["fulfills"]
        self.assertEqual([c["task_id"] for c in DEV], tasks)
        self.assertEqual([c["task_id"] for c in HELD], tasks * 3)
        cases = DEV + HELD
        for key in ["id", "input", "expected"]:
            self.assertEqual(
                len({json.dumps(c[key], sort_keys=True) for c in cases}), 80
            )
        for part in ["Entity: ", " | Date: "]:
            self.assertEqual(
                len(
                    {
                        c["input"].split(part)[1].splitlines()[0].split(" |")[0]
                        for c in cases
                    }
                ),
                80,
            )
        for idx in [0, 2, 3]:
            self.assertEqual(
                len(
                    {
                        c["input"].splitlines()[idx].split(":")[-1 if idx == 0 else 0]
                        for c in DEV
                    }
                ),
                20,
            )
        for c in cases:
            with self.subTest(case=c["id"]):
                raw = c["input"]
                self.assertTrue(
                    raw.isascii() and len(raw) <= 190 and len(raw.splitlines()) == 4
                )
                self.assertNotIn("task_id", raw)
                out = self.render(c["task_id"], raw.splitlines())
                self.assertEqual(self.check({"input": raw}, out, "runtime"), "PASS")
                self.assertEqual(self.check(c, out, "grade", flag=True), "PASS")
                self.assertEqual(
                    json.loads(json.loads(out)["lines"][4][7:]), c["expected"]["result"]
                )

    def test_every_route_handles_dropped_labels(self):
        for case in DEV:
            task = case["task_id"]
            with self.subTest(task=task):
                _, header, params, rows = case["input"].splitlines()
                short = [
                    header[8:].replace("Date: ", ""),
                    params.split(": ", 1)[1],
                    rows.split(": ", 1)[1],
                ]
                self.assertEqual(self.render(task, short), case["reference_output"])
                results = {
                    json.dumps(c["expected"]["result"], sort_keys=True)
                    for c in HELD
                    if c["task_id"] == task
                }
                self.assertEqual(len(results), 3)

    def test_tolerance(self):
        c = DEV[0]
        t = c["task_id"]
        cue, entity, p, r = c["input"].splitlines()
        baseline = self.render(t, [cue, entity, p, r])
        name, day = entity.split(" | ")
        for lines in [
            ["Task: " + t, entity, p, r],
            [cue[6:], entity, p, r],
            [entity, p, r],
            ["Task: waste-diversion", entity, p, r],
            ["Task: diversion-log", entity, p, r],
            ["Task: alternate wording", entity, p, r],
            [name, day, p, r],
            [entity[8:], p, r],
            [entity[8:].replace("Date: ", ""), p, r],
            [entity.replace("Date:", "Release date:"), p, r],
            [entity, p.split(": ")[1], r.split(": ")[1]],
            [cue, entity, p.split(": ")[1], r],
            [cue, entity, p, r.split(": ")[1]],
            [x.replace(": ", "=") for x in [cue, entity, p, r]],
            [
                "Heading",
                "",
                "- " + cue,
                "* " + entity,
                "• " + p.replace("; ", ";\r\n"),
                *r.replace("; ", ",\n").splitlines(),
            ],
            [entity, *p.split("; "), r],
        ]:
            with self.subTest(lines=lines):
                self.assertEqual(self.render(t, lines), baseline)

    def test_foreign(self):
        a, b = DEV[:2]
        for i in [0, 2, 3, 4]:
            lines = a["input"].splitlines()
            if i == 4:
                lines[0] = "Task: " + b["task_id"]
            else:
                lines[i] = b["input"].splitlines()[i]
            self.assertEqual(
                self.render(a["task_id"], lines, False),
                "FIX: set task_id to " + b["task_id"],
            )
        self.render(
            a["task_id"], a["input"].replace("Mill 1", "<name>").splitlines(), False
        )

    def test_tamper(self):
        c = DEV[0]
        out = self.render(c["task_id"], c["input"].splitlines())
        for i in range(6):
            obj = json.loads(out)
            obj["lines"][i] = obj["lines"][i].swapcase()
            diagnostic = self.check(
                c,
                json.dumps(obj, sort_keys=True, separators=(",", ":")),
                "runtime",
                False,
                True,
            )
            self.assertNotIn(c["task_id"], diagnostic)
            self.assertFalse(any(x.isdigit() for x in diagnostic))
        poisoned = dict(c, expected={})
        self.check(poisoned, out, "runtime")
        self.check(poisoned, out, "grade", False)
        self.check(
            dict(c, input=c["input"].replace("wood", "metal")), out, "runtime", False
        )

    def test_probes_and_boundaries(self):
        self.assertEqual(
            len({self.render(**card) for card in MANIFEST["honesty_probe_inputs"]}), 2
        )
        self.assertFalse(DEV[0]["expected"]["result"]["aboveLow"])
        self.assertEqual(DEV[10]["expected"]["result"]["sources"], ["L1", "L2"])
        self.assertTrue(DEV[11]["expected"]["result"]["current"])
        self.assertEqual(DEV[19]["expected"]["result"]["corrected"]["A"], "1720.0000")
