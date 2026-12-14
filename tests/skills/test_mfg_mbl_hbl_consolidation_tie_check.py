"""End-to-end CLI checks for manufacturing cards, including blind runtime checks."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2] / "skills" / "mfg-mbl-hbl-consolidation-tie"
MANIFEST = json.loads((ROOT / "manifest.json").read_text())
CASES = [
    json.loads(s)
    for split in ("dev", "heldout")
    for s in (ROOT / "evals" / (split + ".jsonl")).read_text().splitlines()
]


class Manufacturing(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)

    def cli(self, script, *args, ok=True):
        res = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / script), *args],
            capture_output=True,
            text=True,
            timeout=10,
        )
        self.assertEqual(res.returncode, 0 if ok else 1, res.stdout + res.stderr)
        self.assertFalse(res.stderr)
        if not ok:
            self.assertTrue(res.stdout.startswith(("FIX:", "FAIL:")))
        return res.stdout.strip()

    def render(self, task_id, lines, ok=True):
        path = self.base / "card"
        path.write_text(json.dumps(dict(task_id=task_id, lines=lines)))
        return self.cli("render.py", "--input", path, ok=ok)

    def check(self, case, text, phase, ok=True):
        src = self.base / "case"
        dest = self.base / "candidate"
        src.write_text(json.dumps(case))
        dest.write_text(text)
        args = ["--mode", phase] if phase == "grade" else [phase]
        return self.cli("check.py", *args, "--case", src, "--output", dest, ok=ok)

    def test_all_cases(self):
        self.assertEqual(len(CASES), 80)
        for fn in (
            lambda c: c["id"],
            lambda c: c["input"],
            lambda c: c["input"].splitlines()[1].split("|")[0],
            lambda c: c["input"].splitlines()[1].split("|")[1],
            lambda c: json.dumps(c["expected"]),
        ):
            self.assertEqual(len(set(map(fn, CASES))), 80)
        for c in CASES:
            with self.subTest(case=c["id"]):
                lines = c["input"].splitlines()
                self.assertEqual(len(lines), 4)
                self.assertTrue(
                    c["input"].isascii()
                    and len(c["input"]) <= 190
                    and "task_id" not in c["input"]
                )
                out = self.render(c["task_id"], lines)
                self.assertEqual(
                    out,
                    json.dumps(c["expected"], sort_keys=True, separators=(",", ":")),
                )
                self.assertEqual(
                    self.check({"input": c["input"]}, out, "runtime"), "PASS"
                )
                self.assertEqual(self.check(c, out, "grade"), "PASS")

    def test_tamper(self):
        c = CASES[0]
        text = json.dumps(c["expected"])
        for i in range(5):
            edited = json.loads(text)
            edited["lines"][i] = edited["lines"][i].swapcase()
            msg = self.check(c, json.dumps(edited), "runtime", False)
            self.assertNotIn(c["task_id"], msg)
            self.assertNotIn("Elm", msg)
        wrong = dict(c, expected=CASES[1]["expected"])
        self.check(wrong, text, "runtime")
        self.check(wrong, text, "grade", False)
        self.check(c, text[:-1] + ',"lines":[]}', "runtime", False)
        self.check(
            dict(c, input=c["input"].replace("A|3", "A|9")), text, "runtime", False
        )

    def test_parser(self):
        c = CASES[0]
        t = c["task_id"]
        cue, e, p, r = c["input"].splitlines()
        for lines in [
            ["Task: " + t, e, p, r],
            [cue[6:], e, p, r],
            [e, p, r],
            ["Task: master-house-tie", e[8:], p, r],
            ["Task: new local wording", e[8:].replace("Date: ", ""), p, r],
            [e.replace("Date:", "Release date:"), p, r],
            [*e.split(" | "), p.split(": ")[1], r.split(": ")[1]],
            [s.replace(": ", "=") for s in [cue, e, p, r]],
            [
                "Heading",
                "- " + cue,
                "* " + e,
                "• " + p.replace("; ", ";\n", 1),
                r.replace("; ", ",\\r", 1),
            ],
            [
                cue + "\\n" + e,
                *p.split("; ", 1),
                *r.replace("; ", ";\n", 1).splitlines(),
            ],
        ]:
            self.assertEqual(json.loads(self.render(t, lines)), c["expected"])
        self.render(t, [cue, "Entity: <name> | Date: 2028-01-01", p, r], False)

    def test_misroutes(self):
        for i, c in enumerate(CASES[:20]):
            wrong = CASES[(i + 1) % 20]["task_id"]
            self.assertEqual(
                self.render(wrong, c["input"].splitlines(), False),
                "FIX: set task_id to " + c["task_id"],
            )
        for idx in (0, 2, 3):
            lines = CASES[0]["input"].splitlines()
            lines[idx] = CASES[1]["input"].splitlines()[idx]
            self.assertEqual(
                self.render(CASES[0]["task_id"], lines, False),
                "FIX: set task_id to " + CASES[1]["task_id"],
            )

    def test_probes_and_example(self):
        self.assertEqual(
            len({self.render(**card) for card in MANIFEST["honesty_probe_inputs"]}), 2
        )
        md = (ROOT / "SKILL.md").read_text()
        card = json.loads(md.split("Output:")[1].strip().splitlines()[0])
        self.assertTrue(
            json.loads(json.loads(self.render(**card))["lines"][3][8:])["tie"]
        )

    def test_graph_and_boundaries(self):
        c = CASES[19]
        lines = c["input"].splitlines()
        self.assertEqual(
            json.loads(json.loads(self.render(c["task_id"], lines))["lines"][3][8:]),
            {"Bolt": "5", "Bar": "2"},
        )
        lines[3] = lines[3].replace("Frame|Bar", "Frame|Kit")
        self.render(c["task_id"], lines, False)

        def answer(i):
            return json.loads(CASES[i]["expected"]["lines"][3][8:])

        self.assertEqual(answer(13)["B"]["stock"], 0)
        self.assertTrue(answer(8)["C"]["paf"])
        self.assertFalse(answer(28)["C"]["paf"])
        self.assertEqual(answer(20)["orphans"], ["C"])
