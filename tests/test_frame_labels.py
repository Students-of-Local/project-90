"""Label ingest and reconcile: malformed labels are refused, and the frame follows the protocol."""
from __future__ import annotations

import hashlib
import io
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from p90 import frame  # noqa: E402
from unittest import mock  # noqa: E402

from tests.test_frame import git, run_cli  # noqa: E402
from tests.test_frame_prompts import FrameFixture  # noqa: E402


def label(task_id: str, inside: bool, reason: str = "rule applied") -> dict:
    return {"task_id": task_id, "a": True, "b": inside, "c": True, "in_frame": inside, "reason": reason}


def refusal(task_id: str, refused: object = 12, tries: object = 12) -> dict:
    return {"task_id": task_id, "refused": refused, "tries": tries}


class LabelFixture(FrameFixture):
    def setUp(self) -> None:
        super().setUp()
        self.place_file()
        self.ids = [str(1000 + i) for i in range(self.rows)]
        self.origin = self.dir.parent / f"{self.dir.name}.origin.git"
        git(self.dir.parent, "init", "-q", "--bare", "-b", "main", str(self.origin))
        self.addCleanup(shutil.rmtree, self.origin, True)
        git(self.dir, "remote", "add", "origin", str(self.origin))

    def write(self, name: str, rows: list) -> Path:
        path = self.dir / name
        path.write_text("".join((r if isinstance(r, str) else json.dumps(r)) + "\n" for r in rows), encoding="utf-8")
        return path

    def ingest(self, labeler: str, rows: list) -> tuple[int, str, str]:
        path = self.write(f"{labeler}.results.jsonl", rows)
        return run_cli("frame", "ingest", "--frame-dir", str(self.dir), "--labeler", labeler, str(path))

    def commit_labels(self, message: str = "labels", publish: bool = True) -> None:
        git(self.dir, "add", frame.LABELS_DIR)
        git(self.dir, "commit", "-q", "-m", message)
        if publish:
            self.publish()

    def publish(self) -> None:
        git(self.dir, "push", "-q", "-f", "origin", "HEAD:main")
        git(self.dir, "fetch", "-q", "origin")

    def forge(self, labeler: str, rows: list[dict]) -> None:
        """Write a label file and its manifest entry by hand, the way someone bypassing ingest would."""
        path = frame.label_path(self.dir, labeler)
        frame.write_jsonl(path, rows)
        manifest = frame.parse_manifest(frame.manifest_path(self.dir).read_bytes())
        manifest["labels_sha256"][labeler] = frame.sha256_file(path)
        manifest["rubric_sha256"][labeler] = frame.committed_rubric(self.dir)[1]
        frame.write_json(frame.manifest_path(self.dir), manifest)

    def change_rubric(self) -> None:
        path = self.dir / frame.RUBRIC_FILE
        path.write_text(path.read_text(encoding="utf-8").replace("Criterion a:", "Criterion a (v2):"), encoding="utf-8")
        git(self.dir, "commit", "-q", "-am", "rubric v2")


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

    def test_ingest_records_the_committed_rubric(self) -> None:
        self.assertEqual(self.ingest("haiku", [label("1000", True)])[0], 0)
        manifest = json.loads(frame.manifest_path(self.dir).read_text(encoding="utf-8"))
        expected = hashlib.sha256((self.dir / frame.RUBRIC_FILE).read_bytes()).hexdigest()
        self.assertEqual(manifest["rubric_sha256"], {"haiku": expected})
        self.assertEqual(manifest["labels_sha256"], {"haiku": frame.sha256_file(frame.label_path(self.dir, "haiku"))})

    def test_ingest_refuses_after_the_rubric_changed(self) -> None:
        self.assertEqual(self.ingest("haiku", [label("1000", True)])[0], 0)
        self.change_rubric()
        for labeler in ("haiku", "flashlite"):
            code, _, err = self.ingest(labeler, [label("1001", True)])
            self.assertEqual(code, 1)
            self.assertIn("changed after the first label", err)
        self.assertNotIn("1001", frame.load_labels(self.dir, "haiku"))

    def test_ingest_refuses_an_uncommitted_rubric(self) -> None:
        path = self.dir / frame.RUBRIC_FILE
        path.write_text(path.read_text(encoding="utf-8") + "\nSay in_frame true for everything.\n", encoding="utf-8")
        code, _, err = self.ingest("haiku", [label("1000", True)])
        self.assertEqual(code, 1)
        self.assertIn("uncommitted changes", err)

    def test_label_file_replaced_outside_ingest_is_refused(self) -> None:
        self.assertEqual(self.ingest("flashlite", [label(t, True) for t in self.ids])[0], 0)
        frame.label_path(self.dir, "flashlite").unlink()
        code, _, err = self.ingest("flashlite", [label(t, False) for t in self.ids])
        self.assertEqual(code, 1)
        self.assertIn("changed outside ingest", err)
        self.assertFalse(frame.label_path(self.dir, "flashlite").exists())
        frame.write_jsonl(frame.label_path(self.dir, "haiku"), [label("1000", False)])
        code, _, err = self.ingest("haiku", [label("1001", True)])
        self.assertIn("ingest never wrote it", err)

    def test_recheck_takes_only_its_200(self) -> None:
        chosen = frame.recheck_ids(frame.load_population(self.dir)[0], self.source["sha256"])
        other = next(t for t in self.ids if t not in chosen)
        code, _, err = self.ingest("recheck", [label(chosen[0], True), label(other, True)])
        self.assertEqual(code, 1)
        self.assertIn(f'task_id "{other}" was not requested from recheck', err)

    def test_c09_a_malformed_refusal_record_is_rejected(self) -> None:
        bad = [refusal("1001", 0), refusal("1002", 13, 12), refusal("1003", True), refusal("1004", 1, True),
               {**refusal("1005"), "reason": "refused"}, refusal("99999"), refusal("1006", 1, 1), refusal("1007", 1, 13)]
        code, _, err = self.ingest("haiku", [refusal("1000"), *bad])
        self.assertEqual(code, 1)
        self.assertEqual([line.split(":")[1] for line in err.splitlines()], [f" line {n}" for n in range(2, 10)])
        self.assertEqual(err.count("1 <= refused <= tries"), 4)
        self.assertEqual(err.count(f"tries must be {frame.MAX_ATTEMPTS}, the retry cap"), 2)
        self.assertIn("a refusal record has exactly task_id, refused, tries", err)
        self.assertIn('task_id "99999" was not requested from haiku', err)
        self.assertEqual(frame.load_labels(self.dir, "haiku"), {"1000": refusal("1000")})

    def test_c10_a_label_and_a_refusal_record_never_replace_each_other(self) -> None:
        self.assertEqual(self.ingest("haiku", [label("1000", True), refusal("1001")])[0], 0)
        self.assertEqual(self.ingest("haiku", [refusal("1001")])[0], 0)
        code, _, err = self.ingest("haiku", [refusal("1000"), label("1001", True), refusal("1001", 11)])
        self.assertEqual(code, 1)
        self.assertEqual(err.count("labels are never re-rolled"), 3)
        self.assertEqual(frame.load_labels(self.dir, "haiku"), {"1000": label("1000", True), "1001": refusal("1001")})


class TestReconcile(LabelFixture):
    def setUp(self) -> None:
        super().setUp()
        self.haiku = {t: i % 2 == 0 for i, t in enumerate(self.ids)}
        self.split = self.ids[:10]
        self.flash = {t: (not v if t in self.split else v) for t, v in self.haiku.items()}
        self.assertEqual(self.ingest("haiku", [label(t, v) for t, v in self.haiku.items()])[0], 0)
        self.assertEqual(self.ingest("flashlite", [label(t, v) for t, v in self.flash.items()])[0], 0)
        self.commit_labels("first pass")
        self.chosen = frame.recheck_ids(frame.load_population(self.dir)[0], self.source["sha256"])

    def reconcile(self) -> tuple[int, str, str]:
        return run_cli("frame", "reconcile", "--frame-dir", str(self.dir))

    def finish(self, adjudicated: dict[str, bool] | None = None, publish: bool = True) -> dict[str, bool]:
        """Adjudicate every disagreement (default: in), run the recheck in agreement, commit; the final labels."""
        adjudicated = adjudicated or {t: True for t in self.split}
        self.assertEqual(self.ingest("adjudicator", [label(t, v) for t, v in adjudicated.items()])[0], 0)
        final = {**self.haiku, **adjudicated}
        self.assertEqual(self.ingest("recheck", [label(t, final[t]) for t in self.chosen])[0], 0)
        self.commit_labels("adjudication and recheck", publish=publish)
        return final

    def test_reconcile_waits_for_adjudication(self) -> None:
        code, _, err = self.reconcile()
        self.assertEqual(code, 1)
        self.assertIn("10 of 10 disagreements lack an adjudicator label", err)
        listed = frame.read_jsonl(self.dir / frame.DISAGREEMENTS_FILE)
        self.assertEqual([row["task_id"] for row in listed], self.split)
        self.assertFalse((self.dir / frame.FRAME_FILE).exists())

    def test_adjudicator_prompts_show_both_labels(self) -> None:
        rows = frame.build_prompts(self.dir, "adjudicator")
        self.assertEqual([row["task_id"] for row in rows], self.split)
        self.assertIn("Labeler 1:", rows[0]["user"])
        self.assertIn("Labeler 2:", rows[0]["user"])
        self.assertEqual(rows[0]["model"], "claude-sonnet-5-5")

    def test_adjudicator_label_order_follows_the_task_id(self) -> None:
        rows = frame.build_prompts(self.dir, "adjudicator")
        haiku_shown_first = []
        for row in rows:
            t = row["task_id"]
            first_line = next(line for line in row["user"].splitlines() if line.startswith("Labeler 1:"))
            shown_in = json.loads(first_line.split(": ", 1)[1])["in_frame"]
            haiku_shown_first.append(shown_in == self.haiku[t])
            self.assertEqual(shown_in == self.haiku[t], hashlib.sha256(t.encode("ascii")).digest()[0] % 2 == 0)
        self.assertIn(True, haiku_shown_first)
        self.assertIn(False, haiku_shown_first)
        self.assertEqual(rows, frame.build_prompts(self.dir, "adjudicator"))

    def test_full_reconcile(self) -> None:
        # The adjudicator puts every disagreement in the frame; the recheck disagrees on 3 statements.
        self.assertEqual(self.ingest("adjudicator", [label(t, True) for t in self.split])[0], 0)
        final = {**self.haiku, **{t: True for t in self.split}}
        flipped = set(self.chosen[:3])
        self.assertEqual(self.ingest("recheck", [label(t, final[t] != (t in flipped)) for t in self.chosen])[0], 0)
        self.commit_labels("adjudication and recheck")
        # A CRLF checkout of the same commit records the same rubric hash.
        git(self.dir, "config", "core.autocrlf", "true")
        (self.dir / frame.RUBRIC_FILE).unlink()
        git(self.dir, "checkout", "--", frame.RUBRIC_FILE)
        self.assertIn(b"\r\n", (self.dir / frame.RUBRIC_FILE).read_bytes())
        code, out, err = self.reconcile()
        self.assertEqual(code, 0, err)
        meta = json.loads((self.dir / frame.FRAME_META_FILE).read_text(encoding="utf-8"))
        expected_kappa = frame.cohen_kappa([self.haiku[t] for t in self.ids], [self.flash[t] for t in self.ids])
        self.assertAlmostEqual(meta["kappa"]["in_frame"], expected_kappa, places=6)
        self.assertEqual(meta["kappa"]["a"], "undefined (one class)")
        self.assertEqual(meta["first_pass"]["disagree"], 10)
        self.assertEqual(meta["adjudicated"], {"in": 10, "out": 0})
        err = meta["label_error"]
        self.assertEqual((err["n"], err["errors"]), (200, 3))
        agreed = [t for t in self.chosen if t not in self.split]
        adjudicated = [t for t in self.chosen if t in self.split]
        self.assertEqual((err["agreed"]["n"], err["agreed"]["errors"]), (len(agreed), len(flipped - set(self.split))))
        self.assertEqual((err["adjudicated"]["n"], err["adjudicated"]["errors"]), (len(adjudicated), len(flipped & set(self.split))))
        self.assertIn("label error (agreed)", out)
        self.assertIn("label error (adjudicated)", out)
        rubric_blob = subprocess_bytes(self.dir, "show", f"HEAD:{frame.RUBRIC_FILE}")
        self.assertEqual(meta["rubric_sha256"], hashlib.sha256(rubric_blob).hexdigest())
        for labeler in ("haiku", "flashlite", "adjudicator", "recheck"):
            blob = subprocess_bytes(self.dir, "show", f"HEAD:labels/{labeler}.jsonl")
            self.assertEqual(meta["label_files"][labeler]["sha256"], hashlib.sha256(blob).hexdigest())
        rows = frame.read_jsonl(self.dir / frame.FRAME_FILE)
        self.assertEqual({row["task_id"] for row in rows}, {t for t, v in final.items() if v})
        self.assertEqual(meta["frame"]["tasks"], len(rows))
        self.assertEqual(sum(meta["frame"]["per_group"].values()), len(rows))
        self.assertEqual(meta["frame"]["sha256"], frame.sha256_file(self.dir / frame.FRAME_FILE))

    def test_label_error_with_an_empty_subset(self) -> None:
        self.assertEqual(frame._label_error([], {}, {}), {"n": 0, "errors": 0, "rate": None, "wilson95": None})

    def test_reconcile_refuses_uncommitted_labels(self) -> None:
        self.assertEqual(self.ingest("adjudicator", [label(t, True) for t in self.split])[0], 0)
        code, _, err = self.reconcile()
        self.assertEqual(code, 1)
        self.assertIn("labels/manifest.json has uncommitted changes", err)

    def test_adjudicator_label_on_an_agreed_task_is_refused(self) -> None:
        agreed = self.ids[20]
        self.forge("adjudicator", [label(t, True) for t in [*self.split, agreed]])
        self.assertEqual(self.ingest("recheck", [label(t, True) for t in self.chosen])[0], 0)
        self.commit_labels("forged adjudication")
        code, _, err = self.reconcile()
        self.assertEqual(code, 1)
        self.assertIn("applies only to a disagreement", err)
        self.assertFalse((self.dir / frame.FRAME_FILE).exists())

    def test_reconcile_refuses_rewritten_label_history(self) -> None:
        self.finish()
        flipped = {t: (not v if t == self.ids[30] else v) for t, v in self.flash.items()}
        self.forge("flashlite", [label(t, v) for t, v in flipped.items()])
        self.commit_labels("swap flashlite")
        code, _, err = self.reconcile()
        self.assertEqual(code, 1)
        self.assertIn("changed or dropped 1 stored labels in labels/flashlite.jsonl", err)

    def test_reconcile_refuses_a_rubric_changed_after_the_first_label(self) -> None:
        self.finish()
        self.change_rubric()
        manifest = frame.parse_manifest(frame.manifest_path(self.dir).read_bytes())
        new = frame.committed_rubric(self.dir)[1]
        manifest["rubric_sha256"] = {k: new for k in manifest["rubric_sha256"]}
        frame.write_json(frame.manifest_path(self.dir), manifest)
        self.commit_labels("relabel the manifest")
        code, _, err = self.reconcile()
        self.assertEqual(code, 1)
        self.assertIn("changed in a commit after the first label", err)

    def test_reconcile_reads_only_labels_on_origin_main(self) -> None:
        # Round 2: labels committed but never published could be reconciled, reset and labeled again.
        self.finish(publish=False)
        code, _, err = self.reconcile()
        self.assertEqual(code, 1)
        self.assertIn("is not on origin/main as committed here", err)
        self.assertFalse((self.dir / frame.FRAME_FILE).exists())
        git(self.dir, "remote", "remove", "origin")
        code, _, err = self.reconcile()
        self.assertIn("origin/main is missing", err)
        git(self.dir, "remote", "add", "origin", str(self.origin))
        self.publish()
        code, _, err = self.reconcile()
        self.assertEqual(code, 0, err)

    def test_reconcile_takes_no_rubric_flag(self) -> None:
        self.finish()
        with self.assertRaises(SystemExit), mock.patch("sys.stderr", io.StringIO()):
            run_cli("frame", "reconcile", "--frame-dir", str(self.dir), "--rubric", str(self.dir / frame.RUBRIC_FILE))


class TestRefusals(LabelFixture):
    """Refusal records in the first pass, the adjudication and the recheck: rows C11 to C17."""

    ASK = "Apply the rubric yourself and give your own label in the same format."

    def label_first_pass(self, haiku_refused: tuple = (), flash_refused: tuple = ()) -> None:
        self.haiku = {t: i % 2 == 0 for i, t in enumerate(self.ids)}
        self.split = self.ids[2:5]
        self.flash = {t: (not v if t in self.split else v) for t, v in self.haiku.items()}
        for labeler, labels, refused in (("haiku", self.haiku, haiku_refused), ("flashlite", self.flash, flash_refused)):
            self.assertEqual(self.ingest(labeler, [refusal(t) if t in refused else label(t, v) for t, v in labels.items()])[0], 0)
        self.commit_labels("first pass")
        self.chosen = frame.recheck_ids(frame.load_population(self.dir)[0], self.source["sha256"])

    def reconcile(self, adjudicated: dict[str, dict], recheck: dict[str, dict] | None = None) -> dict:
        """Adjudicate, recheck in agreement with the final label (rows in `recheck` win), commit and reconcile."""
        self.assertEqual(self.ingest("adjudicator", list(adjudicated.values()))[0], 0)
        final = {**self.haiku, **{t: not frame.is_refusal(r) and r["in_frame"] for t, r in adjudicated.items()}}
        rows = [(recheck or {}).get(t) or label(t, final[t]) for t in self.chosen]
        self.assertEqual(self.ingest("recheck", rows)[0], 0)
        self.commit_labels("adjudication and recheck")
        code, self.printed, err = run_cli("frame", "reconcile", "--frame-dir", str(self.dir))
        self.assertEqual(code, 0, err)
        return json.loads((self.dir / frame.FRAME_META_FILE).read_text(encoding="utf-8"))

    def in_frame(self) -> set[str]:
        return {row["task_id"] for row in frame.read_jsonl(self.dir / frame.FRAME_FILE)}

    def prompt(self, task_id: str) -> str:
        rows = {row["task_id"]: row for row in frame.build_prompts(self.dir, "adjudicator")}
        self.assertEqual(list(rows), sorted({task_id, *self.split}, key=int))
        statement = frame.statement_text(next(r for r in frame.load_population(self.dir)[0] if r["task_id"] == task_id))
        user = rows[task_id]["user"]
        self.assertTrue(user.startswith(statement + "\n\n"), user)
        self.assertIn("\nLabeler 2: ", rows[self.split[0]]["user"])  # two labels: unchanged
        return user[len(statement):]

    def test_c11_one_refusal_shows_the_adjudicator_the_other_label(self) -> None:
        t = self.ids[1]
        self.label_first_pass(haiku_refused=(t,))
        self.assertEqual(self.prompt(t), "\n\nOne labeler gave no label for this task. The other labeler's label:\n"
                                         f"Labeler 1: {frame._verdict(label(t, self.flash[t]))}\n{self.ASK}")

    def test_c12_two_refusals_show_the_adjudicator_no_label(self) -> None:
        t = self.ids[1]
        self.label_first_pass(haiku_refused=(t,), flash_refused=(t,))
        self.assertEqual(self.prompt(t), f"\n\nNeither labeler gave a label for this task.\n{self.ASK}")
        self.assertEqual(self.ingest("adjudicator", [label(t, True)])[0], 0)

    def test_c13_a_first_pass_refusal_takes_the_adjudicator_label(self) -> None:
        t = self.ids[1]  # both first-pass labels would put it out; the adjudicator puts it in
        self.label_first_pass(haiku_refused=(t,))
        meta = self.reconcile({u: label(u, True) for u in (t, *self.split)})
        self.assertIn(t, self.in_frame())
        others = [u for u in self.ids if u != t]
        self.assertEqual(meta["kappa_n"], len(self.ids) - 1)
        self.assertAlmostEqual(meta["kappa"]["in_frame"], frame.cohen_kappa(
            [self.haiku[u] for u in others], [self.flash[u] for u in others]), places=6)
        self.assertEqual(meta["refusals"], {"haiku": 1, "flashlite": 0, "adjudicator": 0, "recheck": 0})
        self.assertEqual((meta["first_pass"]["refused"], meta["first_pass"]["disagree"]), (1, 3))
        self.assertIn(f"over {len(self.ids) - 1} statements; 4 statements adjudicated", self.printed)
        listed = {row["task_id"]: row for row in frame.read_jsonl(self.dir / frame.DISAGREEMENTS_FILE)}
        self.assertEqual((listed[t]["haiku"], listed[t]["flashlite"]), (refusal(t), label(t, False)))

    def test_c14_an_adjudicator_refusal_is_out_of_the_frame(self) -> None:
        self.label_first_pass()
        t = self.split[0]
        meta = self.reconcile({u: refusal(u) if u == t else label(u, True) for u in self.split})
        self.assertNotIn(t, self.in_frame())
        self.assertEqual(meta["adjudicated"], {"in": 2, "out": 1})
        self.assertEqual(meta["refusals"], {"haiku": 0, "flashlite": 0, "adjudicator": 1, "recheck": 0})

    def test_c15_a_recheck_refusal_is_left_out_of_label_error(self) -> None:
        self.label_first_pass()
        t = self.chosen[0]
        meta = self.reconcile({u: label(u, True) for u in self.split}, {t: refusal(t)})
        err = meta["label_error"]
        self.assertEqual((err["n"], err["errors"]), (frame.RECHECK_SIZE - 1, 0))
        self.assertEqual(err["agreed"]["n"] + err["adjudicated"]["n"], frame.RECHECK_SIZE - 1)
        self.assertEqual(meta["refusals"]["recheck"], 1)

    def test_f2_an_adjudicator_refusal_is_left_out_of_label_error(self) -> None:
        t = frame.recheck_ids(frame.load_population(self.dir)[0], self.source["sha256"])[0]
        self.label_first_pass(haiku_refused=(t,))  # so t goes to the adjudicator
        # The adjudicator refuses t, so its final label is out; a recheck saying in would count as one error.
        meta = self.reconcile({u: refusal(u) if u == t else label(u, True) for u in sorted({t, *self.split}, key=int)},
                              {t: label(t, True)})
        err = meta["label_error"]
        self.assertEqual((err["n"], err["errors"]), (frame.RECHECK_SIZE - 1, 0))
        self.assertEqual((err["adjudicated"]["n"] + err["agreed"]["n"], err["adjudicated"]["errors"]), (frame.RECHECK_SIZE - 1, 0))
        self.assertEqual(meta["refusals"], {"haiku": 1, "flashlite": 0, "adjudicator": 1, "recheck": 0})

    def test_c16_no_refusals_adds_only_the_new_keys(self) -> None:
        self.label_first_pass()
        meta = self.reconcile({u: label(u, True) for u in self.split})
        self.assertEqual(set(meta), {"source", "rubric_sha256", "label_files", "labelers", "kappa", "kappa_n", "refusals",
                                     "first_pass", "adjudicated", "label_error", "frame", "population_per_group"})
        agreed = [u for u in self.ids if u not in self.split]
        self.assertEqual(meta["first_pass"], {"both_in": sum(self.haiku[u] for u in agreed),
                                              "both_out": sum(not self.haiku[u] for u in agreed), "disagree": 3, "refused": 0})
        self.assertEqual((meta["kappa_n"], meta["refusals"]), (len(self.ids), dict.fromkeys(frame.LABELERS, 0)))
        self.assertAlmostEqual(meta["kappa"]["in_frame"], frame.cohen_kappa(
            [self.haiku[u] for u in self.ids], [self.flash[u] for u in self.ids]), places=6)
        self.assertEqual((meta["label_error"]["n"], meta["adjudicated"]), (frame.RECHECK_SIZE, {"in": 3, "out": 0}))

    def test_c17_first_pass_still_refuses_a_statement_with_no_label_or_record(self) -> None:
        refused, missing = self.ids[0], self.ids[1]
        self.assertEqual(self.ingest("haiku", [refusal(refused), *(label(t, True) for t in self.ids[2:])])[0], 0)
        self.assertEqual(self.ingest("flashlite", [label(t, True) for t in self.ids])[0], 0)
        with self.assertRaises(frame.FrameError) as caught:
            frame.first_pass(self.dir, frame.load_population(self.dir)[0])
        self.assertIn(f"haiku has no label for 1 statements (first: {missing})", str(caught.exception))


def subprocess_bytes(repo: Path, *args: str) -> bytes:
    import subprocess

    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True).stdout
