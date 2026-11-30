"""Label ingest and reconcile: malformed labels are refused, and the frame follows the protocol."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from p90 import frame  # noqa: E402
from tests.test_frame import run_cli  # noqa: E402
from tests.test_frame_prompts import FrameFixture  # noqa: E402


def label(task_id: str, inside: bool, reason: str = "rule applied") -> dict:
    return {"task_id": task_id, "a": True, "b": inside, "c": True, "in_frame": inside, "reason": reason}


class LabelFixture(FrameFixture):
    def setUp(self) -> None:
        super().setUp()
        self.place_file()
        self.ids = [str(1000 + i) for i in range(self.rows)]

    def write(self, name: str, rows: list) -> Path:
        path = self.dir / name
        path.write_text("".join((r if isinstance(r, str) else json.dumps(r)) + "\n" for r in rows), encoding="utf-8")
        return path

    def ingest(self, labeler: str, rows: list) -> tuple[int, str, str]:
        path = self.write(f"{labeler}.results.jsonl", rows)
        return run_cli("frame", "ingest", "--frame-dir", str(self.dir), "--labeler", labeler, str(path))


class TestIngest(LabelFixture):
    def test_missing_field_c_is_rejected(self) -> None:
        row = label("1000", True)
        del row["c"]
        code, out, err = self.ingest("haiku", [row])
        self.assertEqual(code, 1)
        self.assertIn('FIX: line 1: missing field "c"', err)
        self.assertEqual(frame.load_labels(self.dir, "haiku"), {})

    def test_bad_rows_are_rejected_and_good_rows_kept(self) -> None:
        bad = [
            "{not json",
            {**label("1001", True), "in_frame": False},
            {**label("1002", True), "a": "true"},
            {**label("1003", True), "extra": 1},
            {**label("1004", True), "task_id": 1004},
            label("99999", True),
            label("1005", True, reason=""),
            label("1006", True, reason="x" * 301),
        ]
        code, out, err = self.ingest("haiku", [label("1000", True), *bad])
        self.assertEqual(code, 1)
        self.assertEqual(err.count("FIX: line"), len(bad))
        for text in ("not valid JSON", "in_frame must equal", 'field "a" must be true or false', 'unknown field "extra"',
                     "string of digits", "was not requested", "reason must be one line"):
            self.assertIn(text, err)
        self.assertEqual(list(frame.load_labels(self.dir, "haiku")), ["1000"])

    def test_labels_cannot_be_re_rolled(self) -> None:
        self.assertEqual(self.ingest("haiku", [label("1000", True)])[0], 0)
        self.assertEqual(self.ingest("haiku", [label("1000", True)])[0], 0)
        code, _, err = self.ingest("haiku", [label("1000", False)])
        self.assertEqual(code, 1)
        self.assertIn("never re-rolled", err)
        self.assertTrue(frame.load_labels(self.dir, "haiku")["1000"]["in_frame"])
        code, _, err = self.ingest("flashlite", [label("1001", True), label("1001", True)])
        self.assertIn("appears twice", err)

    def test_recheck_takes_only_its_200(self) -> None:
        chosen = frame.recheck_ids(frame.load_population(self.dir)[0], self.source["sha256"])
        other = next(t for t in self.ids if t not in chosen)
        code, _, err = self.ingest("recheck", [label(chosen[0], True), label(other, True)])
        self.assertEqual(code, 1)
        self.assertIn(f'task_id "{other}" was not requested from recheck', err)


class TestReconcile(LabelFixture):
    def setUp(self) -> None:
        super().setUp()
        self.haiku = {t: i % 2 == 0 for i, t in enumerate(self.ids)}
        self.split = self.ids[:10]
        self.flash = {t: (not v if t in self.split else v) for t, v in self.haiku.items()}
        self.assertEqual(self.ingest("haiku", [label(t, v) for t, v in self.haiku.items()])[0], 0)
        self.assertEqual(self.ingest("flashlite", [label(t, v) for t, v in self.flash.items()])[0], 0)

    def reconcile(self) -> tuple[int, str, str]:
        return run_cli("frame", "reconcile", "--frame-dir", str(self.dir))

    def test_reconcile_waits_for_adjudication(self) -> None:
        code, _, err = self.reconcile()
        self.assertEqual(code, 1)
        self.assertIn("10 of 10 disagreements lack an adjudicator label", err)
        listed = frame.read_jsonl(self.dir / frame.DISAGREEMENTS_FILE)
        self.assertEqual([row["task_id"] for row in listed], self.split)
        self.assertFalse((self.dir / frame.FRAME_FILE).exists())

    def test_adjudicator_prompts_show_both_labels(self) -> None:
        rows = frame.build_prompts(self.dir, "adjudicator", self.dir / frame.RUBRIC_FILE)
        self.assertEqual([row["task_id"] for row in rows], self.split)
        self.assertIn("Labeler 1:", rows[0]["user"])
        self.assertIn("Labeler 2:", rows[0]["user"])
        self.assertEqual(rows[0]["model"], "claude-sonnet-5-5")

    def test_full_reconcile(self) -> None:
        # The adjudicator puts every disagreement in the frame.
        self.assertEqual(self.ingest("adjudicator", [label(t, True) for t in self.split])[0], 0)
        final = {**self.haiku, **{t: True for t in self.split}}
        chosen = frame.recheck_ids(frame.load_population(self.dir)[0], self.source["sha256"])
        flipped = set(chosen[:3])
        self.assertEqual(self.ingest("recheck", [label(t, final[t] != (t in flipped)) for t in chosen])[0], 0)
        code, out, err = self.reconcile()
        self.assertEqual(code, 0, err)
        meta = json.loads((self.dir / frame.FRAME_META_FILE).read_text(encoding="utf-8"))
        expected_kappa = frame.cohen_kappa([self.haiku[t] for t in self.ids], [self.flash[t] for t in self.ids])
        self.assertAlmostEqual(meta["kappa"]["in_frame"], expected_kappa, places=6)
        self.assertEqual(meta["kappa"]["a"], 1.0)
        self.assertEqual(meta["first_pass"]["disagree"], 10)
        self.assertEqual(meta["adjudicated"], {"in": 10, "out": 0})
        self.assertEqual((meta["label_error"]["n"], meta["label_error"]["errors"]), (200, 3))
        rows = frame.read_jsonl(self.dir / frame.FRAME_FILE)
        self.assertEqual({row["task_id"] for row in rows}, {t for t, v in final.items() if v})
        self.assertEqual(meta["frame"]["tasks"], len(rows))
        self.assertEqual(sum(meta["frame"]["per_group"].values()), len(rows))
        self.assertEqual(meta["frame"]["sha256"], frame.sha256_file(self.dir / frame.FRAME_FILE))
