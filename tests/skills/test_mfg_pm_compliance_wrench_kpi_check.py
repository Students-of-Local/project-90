"""Exercise the installed file protocols in fresh interpreters."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SKILL = Path(__file__).resolve().parents[2] / "skills" / "mfg-pm-compliance-wrench-kpi"
MANIFEST = json.loads((SKILL / "manifest.json").read_text())
IDS = MANIFEST["fulfills"]


def cases(split):
    return [
        json.loads(line)
        for line in (SKILL / "evals" / (split + ".jsonl")).read_text().splitlines()
    ]


DEV = cases("dev")
HELD = cases("heldout")


class WorksheetTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def invoke(self, script, args, ok=True):
        proc = subprocess.run(
            [sys.executable, "-B", str(SKILL / "scripts" / (script + ".py")), *args],
            capture_output=True,
            text=True,
            timeout=10,
        )
        self.assertEqual(proc.stderr, "")
        self.assertEqual(proc.returncode, 0 if ok else 1, proc.stdout)
        if not ok:
            self.assertTrue(proc.stdout.startswith(("FIX:", "FAIL:")))
        return proc.stdout.strip()

    def render(self, task, lines, ok=True):
        path = self.root / "card"
        path.write_text(json.dumps(dict(task_id=task, lines=lines)))
        text = self.invoke("render", ["--input", path], ok)
        if not ok:
            return text
        result = json.loads(text)
        self.assertEqual(
            text, json.dumps(result, sort_keys=True, separators=(",", ":"))
        )
        return result

    def check(self, case, out, mode, ok=True, flag=False):
        src, dst = self.root / "case", self.root / "answer"
        src.write_text(json.dumps(case))
        dst.write_text(json.dumps(out))
        return self.invoke(
            "check",
            (["--mode"] if flag else []) + [mode, "--case", src, "--output", dst],
            ok,
        )

    def test_protocol(self):
        self.assertEqual([c["task_id"] for c in DEV], IDS)
        self.assertEqual(len(set(IDS)), 20)
        self.assertEqual(
            IDS, MANIFEST["output_schema"]["properties"]["task_id"]["enum"]
        )
        self.assertCountEqual([c["task_id"] for c in HELD], IDS * 3)
        for projection in [
            lambda c: c["id"],
            lambda c: c["input"],
            lambda c: c["input"].splitlines()[1].split("|")[0],
            lambda c: c["input"].splitlines()[1][-10:],
            lambda c: json.dumps(c["expected"]),
        ]:
            self.assertEqual(len({projection(c) for c in DEV + HELD}), 80)
        for n in [0, 2, 3]:
            self.assertEqual(
                len({c["input"].splitlines()[n].split(":")[n == 0] for c in DEV}), 20
            )
        for c in DEV + HELD:
            with self.subTest(case=c["id"]):
                brief = c["input"]
                self.assertTrue(
                    brief.isascii() and len(brief) <= 190 and brief.startswith("Task: ")
                )
                self.assertNotIn("task_id", brief)
                self.assertEqual(len(brief.splitlines()), 4)
                out = self.render(c["task_id"], brief.splitlines())
                self.assertEqual(out, c["expected"])
                self.assertRegex(out["lines"][-1], r"^proof=[0-9a-f]{16}$")
                self.check({"input": brief}, out, "runtime")
                self.check(c, out, "grade", flag=True)

    def test_grounding(self):
        c = DEV[0]
        out = c["expected"]
        wrong = dict(c, expected={}, task_id=IDS[2])
        self.check(wrong, out, "runtime", flag=True)
        self.check(wrong, out, "grade", False)
        for n in range(len(out["lines"])):
            lines = out["lines"].copy()
            lines[n] += "X"
            msg = self.check(c, dict(out, lines=lines), "runtime", False)
            self.assertNotIn(IDS[0], msg)
            self.assertFalse(any(x.isdigit() for x in msg))
        for old, new in [
            ("Mill", "mill"),
            ("2030", "2031"),
            ("A|", "a|"),
            ("paid=24", "paid=25"),
        ]:
            self.check(
                dict(c, input=c["input"].replace(old, new)), out, "runtime", False
            )
        self.check(c, dict(out, task_id=IDS[1]), "runtime", False)

    def test_prefixes(self):
        task, header, params, rows = DEV[0]["input"].splitlines()
        entity, day = header.split(" | ")
        raw = entity[8:] + " | " + day[6:]
        for lines in [
            ["Task: " + IDS[0], header, params, rows],
            [task[6:], raw, params, rows],
            [entity, day, params, rows],
            [header[8:], params, rows],
            [
                "Task: pm-wrench-compliance",
                header.replace("Date:", "Release date:"),
                params,
                rows,
            ],
            [
                "Task: alternate wording",
                raw,
                params.split(": ")[1],
                rows.split(": ")[1],
            ],
            [
                "Heading",
                "",
                "- " + task,
                "* " + header,
                "\u2022 " + params.replace(": ", "="),
                rows.replace(": ", "="),
            ],
            [
                task,
                header,
                *params.split("; "),
                *rows.replace("; ", ";\n").splitlines(),
            ],
            [
                task + "\r\n" + header,
                params.replace("; ", ";\\n") + "\\r" + rows.replace("; ", ",\r"),
            ],
        ]:
            with self.subTest(lines=lines):
                self.assertEqual(self.render(IDS[0], lines), DEV[0]["expected"])
        self.render(IDS[0], [task, "Entity: <name> | " + day, params, rows], False)

    def test_misroutes(self):
        for i, c in enumerate(DEV):
            lines = c["input"].splitlines()
            other = DEV[(i + 1) % 20]["input"].splitlines()
            for n in [0, 2, 3]:
                copy = lines.copy()
                copy[n] = other[n]
                self.assertEqual(
                    self.render(IDS[i], copy, False),
                    "FIX: set task_id to " + IDS[(i + 1) % 20],
                )
        self.assertEqual(
            self.render(
                IDS[0], ["Task: " + IDS[1], *DEV[0]["input"].splitlines()[1:]], False
            ),
            "FIX: set task_id to " + IDS[1],
        )

    def test_distinct_results_and_unlabeled_fields(self):
        for task in IDS:
            with self.subTest(task=task):
                bodies = {
                    tuple(c["expected"]["lines"][2:-1])
                    for c in HELD
                    if c["task_id"] == task
                }
                self.assertEqual(len(bodies), 3)
        for case in DEV:
            with self.subTest(task=case["task_id"]):
                _, header, params, rows = case["input"].splitlines()
                bare = [header, params.split(": ", 1)[1], rows.split(": ", 1)[1]]
                self.assertEqual(self.render(case["task_id"], bare), case["expected"])

    def test_endpoint_and_probes(self):
        c = next(c for c in HELD if "temp=30" in c["input"])
        out = self.render(c["task_id"], c["input"].splitlines())
        self.assertEqual(json.loads(out["lines"][2].split("|")[1])["rate"], "3.00")
        probes = MANIFEST["honesty_probe_inputs"]
        a, b = [self.render(p["task_id"], p["lines"]) for p in probes]
        self.assertNotEqual(a["lines"], b["lines"])
        self.assertEqual(
            json.loads(a["lines"][-2].split("=", 1)[1])["compliance_pct"], "50.00"
        )
