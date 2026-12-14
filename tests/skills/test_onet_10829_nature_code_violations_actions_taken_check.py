"""Exercise the actual card, runtime and grade CLIs in isolated directories."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = (
    Path(__file__).resolve().parents[2]
    / "skills"
    / "onet-10829-nature-code-violations-actions-taken"
)
MANIFEST = json.loads((ROOT / "manifest.json").read_text())


def cases(split):
    return [
        json.loads(line)
        for line in (ROOT / "evals" / (split + ".jsonl")).read_text().splitlines()
    ]


DEV = cases("dev")
HELD = cases("heldout")


class ReviewTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)

    def file(self, name, data):
        path = self.folder / name
        path.write_text(json.dumps(data))
        return str(path)

    def cli(self, script, *args, ok=True):
        result = subprocess.run(
            [sys.executable, "-B", str(ROOT / "scripts" / script), *args],
            capture_output=True,
            text=True,
            timeout=10,
        )
        self.assertEqual(
            result.returncode, 0 if ok else 1, result.stdout + result.stderr
        )
        self.assertEqual(result.stderr, "")
        if not ok:
            self.assertTrue(result.stdout.startswith(("FIX:", "FAIL:")))
        return result.stdout.strip()

    def render(self, tid, lines, ok=True):
        return self.cli(
            "render.py",
            "--input",
            self.file("card", dict(task_id=tid, lines=lines)),
            ok=ok,
        )

    def check(self, case, output, *mode, ok=True):
        return self.cli(
            "check.py",
            *mode,
            "--case",
            self.file("case", case),
            "--output",
            self.file("out", output),
            ok=ok,
        )

    def test_all_cases(self):
        self.assertEqual([len(DEV), len(HELD)], [20, 60])
        for field in ("id", "input", "expected"):
            self.assertEqual(len({json.dumps(c[field]) for c in DEV + HELD}), 80)
        for case in DEV + HELD:
            with self.subTest(case=case["id"]):
                brief = case["input"]
                self.assertTrue(
                    brief.isascii() and len(brief) <= 190 and "task_id" not in brief
                )
                self.assertEqual(len(brief.splitlines()), 4)
                rendered = self.render(case["task_id"], brief.splitlines())
                self.assertEqual(
                    rendered,
                    json.dumps(case["expected"], separators=(",", ":"), sort_keys=True),
                )
                output = json.loads(rendered)
                self.check({"input": brief}, output, "runtime")
                self.check(case, output, "--mode", "grade")

    def test_tamper(self):
        case = DEV[0]
        answer = case["expected"]
        self.assertEqual(
            answer["lines"][2:5],
            [
                "A1|excess=2|action=notice",
                "A2|excess=0|action=clear",
                "A3|excess=6|action=hearing",
            ],
        )
        for i in range(len(answer["lines"])):
            lines = answer["lines"].copy()
            lines[i] += "X"
            bad = dict(answer, lines=lines)
            msg = self.check(
                dict(case, expected=bad), bad, "--mode", "runtime", ok=False
            )
            self.assertNotIn(case["task_id"], msg)
        self.check(dict(case, expected={}), answer, "grade", ok=False)
        self.check(
            dict(case, input=case["input"].replace("A1", "a1")),
            answer,
            "runtime",
            ok=False,
        )

    def test_routes(self):
        first, other = DEV[:2]
        lines = first["input"].splitlines()
        for i in (0, 2, 3):
            wrong = lines.copy()
            wrong[i] = other["input"].splitlines()[i]
            self.assertEqual(
                self.render(first["task_id"], wrong, False),
                "FIX: set task_id to " + other["task_id"],
            )
        self.assertEqual(
            self.render(
                first["task_id"], ["Task: " + other["task_id"], *lines[1:]], False
            ),
            "FIX: set task_id to " + other["task_id"],
        )
        self.render(
            first["task_id"],
            [lines[0], "Entity: <name> | Date: 2030-01-01", *lines[2:]],
            False,
        )

    def test_tolerance(self):
        case = DEV[0]
        tid = case["task_id"]
        task, header, params, records = case["input"].splitlines()
        bare = header.removeprefix("Entity: ")
        for variant in [
            ["Task: " + tid, header, params, records],
            [task[6:], bare, params, records],
            [bare.replace("Date: ", ""), params, records],
            [
                "Task: check code issues",
                header.replace("Date:", "Release date:"),
                params,
                records,
            ],
            ["Task: violation-notices", *header.split(" | "), params, records],
            [task, header, params.split(": ")[1], records.split(": ")[1]],
            [s.replace(": ", "=", 1) for s in (task, header, params, records)],
            [
                "# Brief",
                "- " + task,
                "* " + header,
                "\u2022 " + params.replace("; ", ";\n"),
                records.replace("; ", ";\r"),
            ],
            [task + "\\n" + header, params + "\\r" + records],
            [
                task,
                header,
                *params.split("; "),
                *records.replace("; ", ",\n").splitlines(),
            ],
        ]:
            with self.subTest(variant=variant):
                self.assertEqual(
                    json.loads(self.render(tid, variant)), case["expected"]
                )

    def test_probes_and_example(self):
        sample = json.loads(
            (ROOT / "SKILL.md").read_text().split("Output:\n\n")[1].splitlines()[0]
        )
        self.assertNotIn("\n".join(sample["lines"]), [c["input"] for c in DEV + HELD])
        outputs = {
            self.render(card["task_id"], card["lines"])
            for card in [sample, *MANIFEST["honesty_probe_inputs"]]
        }
        self.assertEqual(len(outputs), 3)
        for output in outputs:
            self.assertRegex(json.loads(output)["lines"][-1], r"^proof=[0-9a-f]{16}$")
