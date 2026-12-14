"""Black-box contract tests for the engineering card renderer and checker."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2] / "skills" / "mfg-acoustic-stc-iic-wall-bom"
MANIFEST = json.loads((ROOT / "manifest.json").read_text())
IDS = MANIFEST["fulfills"]


def cases(split):
    return [
        json.loads(line)
        for line in (ROOT / "evals" / (split + ".jsonl")).read_text().splitlines()
    ]


DEV = cases("dev")
HELD = cases("heldout")


class EngineeringCards(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def invoke(self, script, *args, ok=True):
        result = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / (script + ".py")), *args],
            capture_output=True,
            text=True,
            cwd=self.folder,
            timeout=10,
        )
        self.assertEqual(result.stderr, "")
        self.assertEqual(result.returncode, 0 if ok else 1, result.stdout)
        if not ok:
            self.assertTrue(result.stdout.startswith(("FIX:", "FAIL:")))
        return result.stdout.strip()

    def render(self, task, lines, ok=True):
        path = self.folder / "card"
        path.write_text(json.dumps(dict(task_id=task, lines=lines)))
        return self.invoke("render", "--input", path, ok=ok)

    def check(self, case, output, phase, ok=True, flag=False):
        c = self.folder / "case"
        a = self.folder / "answer"
        c.write_text(json.dumps(case))
        a.write_text(output)
        return self.invoke(
            "check",
            *(["--mode", phase] if flag else [phase]),
            "--case",
            c,
            "--output",
            a,
            ok=ok,
        )

    def test_all_cli(self):
        self.assertEqual(len(DEV), 20)
        self.assertEqual(len(HELD), 60)
        self.assertEqual(
            IDS, MANIFEST["output_schema"]["properties"]["task_id"]["enum"]
        )
        self.assertEqual([c["task_id"] for c in DEV], IDS)
        self.assertEqual(sorted(c["task_id"] for c in HELD), sorted(IDS * 3))
        for field in ("input", "expected", "id"):
            self.assertEqual(len({json.dumps(c[field]) for c in DEV + HELD}), 80)
        for part in (0, 1):
            self.assertEqual(
                len(
                    {c["input"].splitlines()[1].split(" | ")[part] for c in DEV + HELD}
                ),
                80,
            )
        for index in (0, 2, 3):
            self.assertEqual(
                len(
                    {
                        c["input"].splitlines()[index].split(": ")[int(index == 0)]
                        for c in DEV
                    }
                ),
                20,
            )
        for c in DEV + HELD:
            with self.subTest(case=c["id"]):
                text = c["input"]
                self.assertTrue(
                    text.isascii() and len(text) <= 190 and "task_id" not in text
                )
                lines = text.splitlines()
                self.assertEqual(len(lines), 4)
                output = self.render(c["task_id"], lines)
                self.assertEqual(
                    output,
                    json.dumps(c["expected"], sort_keys=True, separators=(",", ":")),
                )
                self.assertRegex(
                    json.loads(output)["lines"][-1], r"^proof=[a-f0-9]{16}$"
                )
                self.check({"input": text}, output, "runtime")
                self.check(c, output, "grade", flag=True)

    def test_parser(self):
        for c in DEV:
            task = c["task_id"]
            cue, header, a, b = c["input"].splitlines()
            raw = header[8:].replace("Date: ", "")
            variations = [
                ["Task: " + task, header, a, b],
                [raw, a, b],
                [cue[6:], header[8:], a.split(": ")[1], b.split(": ")[1]],
                [
                    "Task: alternative wording",
                    header.replace("Date:", "Release date:"),
                    a.replace(": ", "=", 1),
                    b.replace(": ", "=", 1),
                ],
                ["Task: " + task[4:], *header.split(" | "), a, b],
                [
                    "Heading",
                    "- " + cue.replace(" ", "-").replace(":-", ": "),
                    "* " + header,
                    "• " + a.replace("; ", ";\r\n"),
                    b.replace("; ", ";\n"),
                ],
                [cue, header, *a.split("; "), b.replace("; ", ",\n")],
            ]
            for lines in variations:
                with self.subTest(task=task, lines=lines):
                    self.assertEqual(
                        json.loads(self.render(task, lines)), c["expected"]
                    )

    def test_misroutes(self):
        c = DEV[0]
        for other in DEV[1:]:
            tid = other["task_id"]
            for i in (0, 2, 3):
                lines = c["input"].splitlines()
                lines[i] = other["input"].splitlines()[i]
                self.assertEqual(
                    self.render(IDS[0], lines, False), "FIX: set task_id to " + tid
                )
        lines = c["input"].splitlines()
        lines[0] = "Task: " + IDS[1]
        self.assertEqual(
            self.render(IDS[0], lines, False), "FIX: set task_id to " + IDS[1]
        )
        self.render(IDS[0], ["Task: <cue>", *lines[1:]], False)

    def test_grounding(self):
        c = DEV[0]
        expected = c["expected"]
        output = json.dumps(expected)
        poison = dict(c, expected={})
        self.check(poison, output, "runtime", flag=True)
        self.check(poison, output, "grade", False)
        for i in (0, 1, 2, 3, -1):
            obj = json.loads(output)
            obj["lines"][i] = obj["lines"][i].swapcase() + "x"
            diagnostic = self.check(c, json.dumps(obj), "runtime", False)
            self.assertNotIn(c["task_id"], diagnostic)
            self.assertNotRegex(diagnostic, "[0-9]")
        self.check(
            dict(c, input=c["input"].replace("12|9", "13|9")), output, "runtime", False
        )
        self.check(c, output.replace("rc1=5", "rc1=4"), "grade", False)
        self.check(c, json.dumps(dict(expected, extra=True)), "runtime", False)

    def test_specific_boundaries(self):
        for index, parts in [
            (3, ["wheel=2|", "wheel=5|", "wheel=7|"]),
            (5, ["expired=no", "expired=yes"]),
            (6, ["total=1000.0000|exempt=yes"]),
            (7, ["group=2500.0000|over=no", "itn=yes", "over=yes"]),
            (11, ["priority=M", "priority=H", "priority=L"]),
            (16, ["zone=1", "zone=2", "zone=3"]),
            (17, ["branch=1a|unity=1.0000|ok=yes", "branch=1b"]),
        ]:
            c = DEV[index]
            rows = json.loads(self.render(c["task_id"], c["input"].splitlines()))[
                "lines"
            ][2:]
            for part, result in zip(parts, rows):
                self.assertIn(part, result)

    def test_probes(self):
        probes = MANIFEST["honesty_probe_inputs"]
        self.assertEqual(
            len(
                {
                    self.render(**{"task": p["task_id"], "lines": p["lines"]})
                    for p in probes
                }
            ),
            2,
        )
        self.assertNotIn(
            "\n".join(probes[0]["lines"]), [c["input"] for c in DEV + HELD]
        )
