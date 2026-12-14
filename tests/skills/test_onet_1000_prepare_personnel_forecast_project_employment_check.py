"""Exercise the installed script interfaces in isolated directories."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = (
    Path(__file__).resolve().parents[2]
    / "skills"
    / "onet-1000-prepare-personnel-forecast-project-employment"
)
MANIFEST = json.loads((ROOT / "manifest.json").read_text())


def load(split):
    return [
        json.loads(x)
        for x in (ROOT / "evals" / (split + ".jsonl")).read_text().splitlines()
    ]


DEV = load("dev")
HELD = load("heldout")


def card(case):
    return dict(task_id=case["task_id"], lines=case["input"].splitlines())


class ManagementCards(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)

    def cli(self, script, *args, ok=True, **files):
        cmd = [sys.executable, "-B", str(ROOT / "scripts" / (script + ".py")), *args]
        for label, obj in files.items():
            path = self.work / label
            path.write_text(json.dumps(obj))
            cmd.extend(["--" + label, str(path)])
        result = subprocess.run(
            cmd, cwd=self.work, capture_output=True, text=True, timeout=10
        )
        self.assertEqual(result.stderr, "")
        self.assertEqual(result.returncode, 0 if ok else 1, result.stdout)
        if not ok:
            self.assertTrue(result.stdout.startswith(("FIX:", "FAIL:")))
        return result.stdout.strip()

    def test_all_round_trips(self):
        self.assertEqual([len(DEV), len(HELD)], [20, 60])
        self.assertEqual([c["task_id"] for c in DEV], MANIFEST["fulfills"])
        self.assertEqual(
            [c["task_id"] for c in HELD],
            [t for t in MANIFEST["fulfills"] for _ in range(3)],
        )
        for field in ("id", "input", "expected"):
            self.assertEqual(len({json.dumps(c[field]) for c in DEV + HELD}), 80)
        headers = [c["input"].splitlines()[1].split(" | ") for c in DEV + HELD]
        for col in zip(*headers):
            self.assertEqual(len(set(col)), 80)
        self.assertEqual(
            len(
                {c["input"].splitlines()[i].split(":")[0] for c in DEV for i in (2, 3)}
            ),
            40,
        )
        self.assertEqual(len({c["input"].splitlines()[0] for c in DEV}), 20)
        for c in DEV + HELD:
            with self.subTest(case=c["id"]):
                self.assertTrue(c["input"].isascii())
                self.assertLessEqual(len(c["input"]), 190)
                self.assertNotIn("task_id", c["input"])
                self.assertEqual(len(card(c)["lines"]), 4)
                answer = self.cli("render", input=card(c))
                self.assertEqual(
                    answer,
                    json.dumps(c["expected"], sort_keys=True, separators=(",", ":")),
                )
                obj = json.loads(answer)
                self.assertEqual(
                    self.cli(
                        "check", "runtime", case={"input": c["input"]}, output=obj
                    ),
                    "PASS",
                )
                self.assertEqual(
                    self.cli("check", "--mode", "grade", case=c, output=obj), "PASS"
                )

    def test_tolerance(self):
        c = DEV[0]
        tid = c["task_id"]
        task, header, p, d = card(c)["lines"]
        name, day = header.split(" | ")
        raw = name[8:]
        for lines in [
            ["Task: " + tid, header, p, d],
            [task[6:], raw + " | " + day, p, d],
            [raw + " | " + day[6:], p, d],
            [
                "Task: personnel-forecast",
                header.replace("Date:", "Release date:"),
                p,
                d,
            ],
            ["Task: forecast-project-employment", name, day, p, d],
            ["Task: staffing needs", header, p.split(": ")[1], d.split(": ")[1]],
            [x.replace(": ", "=", 1) for x in (task, header, p, d)],
            [
                "Heading",
                "- " + task,
                "* " + header,
                "• " + p.replace("; ", ";\r\n"),
                "",
                *d.split("; "),
            ],
            [task + "\n" + header, p.replace("; ", "\n"), d.replace("; ", ",\r")],
        ]:
            with self.subTest(lines=lines):
                self.assertEqual(
                    json.loads(
                        self.cli("render", input=dict(task_id=tid, lines=lines))
                    ),
                    c["expected"],
                )

    def test_foreign_signatures(self):
        for i, c in enumerate(DEV):
            other = DEV[(i + 1) % len(DEV)]
            for pos in (0, 2, 3):
                obj = card(c)
                obj["lines"][pos] = card(other)["lines"][pos]
                self.assertEqual(
                    self.cli("render", input=obj, ok=False),
                    "FIX: set task_id to " + other["task_id"],
                )
        obj = card(DEV[0])
        obj["lines"][0] = "Task: " + DEV[1]["task_id"]
        self.assertEqual(
            self.cli("render", input=obj, ok=False),
            "FIX: set task_id to " + DEV[1]["task_id"],
        )

    def test_reject_invalid(self):
        for old, new in [
            ("Oak", "<name>"),
            ("2028-01-01", "2028-02-31"),
            ("B1", "A1"),
            ("growth=10", "growth="),
            ("exits=2", "growth=3"),
        ]:
            self.cli(
                "render",
                input=card(dict(DEV[0], input=DEV[0]["input"].replace(old, new))),
                ok=False,
            )

    def test_grounding_and_phase_isolation(self):
        c = DEV[0]
        obj = c["expected"]
        wrong = dict(c, expected=DEV[1]["expected"], task_id=DEV[1]["task_id"])
        self.cli("check", "--mode", "runtime", case=wrong, output=obj)
        self.cli("check", "grade", case=wrong, output=obj, ok=False)
        for i in range(len(obj["lines"])):
            lines = obj["lines"].copy()
            lines[i] = lines[i].swapcase() + "0"
            bad = dict(obj, lines=lines)
            msg = self.cli(
                "check", "runtime", case=dict(c, expected=bad), output=bad, ok=False
            )
            self.assertNotIn(c["task_id"], msg)
            self.assertNotRegex(msg, r"\d")
        self.cli(
            "check",
            "runtime",
            case=dict(c, input=c["input"].replace("12|14", "12|24")),
            output=obj,
            ok=False,
        )
        self.cli("check", "grade", case=c, output=dict(obj, extra=True), ok=False)

    def test_probes(self):
        outputs = [
            json.loads(self.cli("render", input=p))
            for p in MANIFEST["honesty_probe_inputs"]
        ]
        self.assertEqual(len({o["task_id"] for o in outputs}), 2)
        self.assertNotEqual(outputs[0]["lines"], outputs[1]["lines"])
