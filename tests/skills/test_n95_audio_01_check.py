"""Unit tests for n95-audio-01 render.py and check.py."""
from __future__ import annotations

import importlib.util
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

HERE = pathlib.Path(__file__).resolve()
ROOT = HERE.parents[2]
SKILL_DIR = ROOT / "skills" / "n95-audio-01"
SCRIPTS = SKILL_DIR / "scripts"


def _load(name: str, path: pathlib.Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


_render = _load("n95_audio_01_render", SCRIPTS / "render.py")
_check = _load("n95_audio_01_check", SCRIPTS / "check.py")


class TestN95Audio01(unittest.TestCase):
    def test_all_9_workflows_render_and_pass(self) -> None:
        samples = [
            (
                "Photo caption. Frame 1042, city Austin, date April 12, 2026, caption sunset over bridge.",
                {"task_id": "ops-omni-spoken-photo-caption-iptc", "status": "valid", "frame_id": "IMG_1042", "city": "austin", "date": "2026-04-12", "caption": "sunset over bridge", "iptc_csv": "IMG_1042,austin,2026-04-12,sunset over bridge"},
            ),
            (
                "Retro card. Column went well, speaker Maya, owner Ben, note good demo.",
                {"task_id": "ops-omni-spoken-retro-items", "status": "valid", "column": "went_well", "speaker": "maya", "owner": "ben", "note": "good demo"},
            ),
            (
                "Book highlight. Title Walden, chapter 5, page 84, topic nature, note solitude helps.",
                {"task_id": "voice-book-highlights-note", "status": "valid", "title": "walden", "chapter": 5, "page": 84, "topic": "nature", "note": "solitude helps"},
            ),
            (
                "Expense log. Date May 3, 2026, category meals, amount $24.50, vendor Corner Bakery.",
                {"task_id": "voice-expense-log", "status": "valid", "date": "2026-05-03", "category": "meals", "amount_cents": 2450, "amount_usd": "24.50", "vendor": "corner bakery", "csv_row": "2026-05-03,meals,24.50,corner bakery"},
            ),
            (
                "Invoice draft. Client Northside Dental, hours 4, rate $75, materials $40.",
                {"task_id": "voice-invoice-line-capture", "status": "valid", "client": "northside dental", "hours": 4, "rate_usd": 75, "labor_usd": 300, "materials_usd": 40, "total_usd": 340},
            ),
            (
                "Action item. Owner Sarah, due June 15, 2026, task send contract.",
                {"task_id": "voice-memo-actions", "status": "valid", "owner": "sarah", "due_date": "2026-06-15", "task": "send contract", "ics_summary": "send contract (due 2026-06-15)"},
            ),
            (
                "Mileage trip. Date March 19, 2026, from Austin to Waco, purpose client, start 1200, end 1305.",
                {"task_id": "voice-mileage-trip-log", "status": "valid", "date": "2026-03-19", "origin": "austin", "destination": "waco", "purpose": "client", "start_odo": 1200, "end_odo": 1305, "miles": 105, "csv_row": "2026-03-19,austin,waco,client,105"},
            ),
            (
                "Shipping manifest. Order 4082, boxes three, weight 14 pounds, carrier UPS.",
                {"task_id": "voice-shipping-manifest", "status": "valid", "order_id": 4082, "boxes": 3, "weight": 14, "unit": "lb", "carrier": "UPS", "csv_row": "4082,3,14,lb,UPS"},
            ),
            (
                "Symptom log. Date July 8, 2026, time 9 30, severity 4, note mild headache.",
                {"task_id": "voice-symptom-timeline", "status": "valid", "date": "2026-07-08", "time": "09:30", "severity": 4, "note": "mild headache", "csv_row": "2026-07-08,09:30,4,mild headache"},
            ),
        ]
        for s, expected in samples:
            out = _render.render_from_heard(s, "clear_speech")
            self.assertEqual(out, expected, (s, out))
            self.assertEqual(_check.check_runtime(json.dumps(out)), [], (s, out))

    def test_refusal_cases_render_cleanly(self) -> None:
        for heard, qual, exp_wf in [
            ("", "no_speech_silence", "unknown"),
            ("waterfall", "static_or_noise", "unknown"),
            ("expense log", "static_or_noise", "unknown"),
            ("expense log", "no_speech_silence", "unknown"),
            ("Invoice draft.", "clear_speech", "voice-invoice-line-capture"),
            ("Invoice draft. Client Acme", "cut_off_incomplete", "voice-invoice-line-capture"),
        ]:
            out = _render.render_from_heard(heard, qual)
            self.assertEqual(out, {"task_id": exp_wf, "status": "needs_more_data", "reason": "unintelligible_audio"}, (heard, qual, out))
            self.assertEqual(_check.check_runtime(json.dumps(out)), [], out)

    def test_edge_cases_amounts_routing_time_and_constraints(self) -> None:
        # Thousands-separated dollar amount and cents-only amount
        big = _render.render_from_heard("Expense log. Date May 3, 2026, category travel, amount $1,250.50, vendor Delta.", "clear_speech")
        self.assertEqual(big["status"], "valid", big)
        self.assertEqual(big["amount_cents"], 125050)
        self.assertEqual(big["amount_usd"], "1250.50")
        cents = _render.render_from_heard("Expense log. Date May 3, 2026, category supplies, amount 50 cents, vendor Staples.", "clear_speech")
        self.assertEqual(cents["status"], "valid", cents)
        self.assertEqual(cents["amount_cents"], 50)
        self.assertEqual(cents["amount_usd"], "0.50")
        # Negative and overflow cents must refuse
        self.assertEqual(_render.render_from_heard("Expense log. Date May 3, 2026, category meals, amount -$24.50, vendor Cafe.", "clear_speech")["status"], "needs_more_data")
        self.assertEqual(_render.render_from_heard("Expense log. Date May 3, 2026, category meals, amount 10 dollars and 150 cents, vendor Cafe.", "clear_speech")["status"], "needs_more_data")
        # Zero/empty fields rejected uniformly as needs_more_data
        self.assertEqual(_render.render_from_heard("Retro card. Column action, speaker , owner Ben, note .", "clear_speech")["status"], "needs_more_data")
        self.assertEqual(_render.render_from_heard("Book highlight. Title Walden, chapter 0, page 0, topic nature, note .", "clear_speech")["status"], "needs_more_data")
        self.assertEqual(_render.render_from_heard("Shipping manifest. Order 0, boxes 0, weight 0 pounds, carrier UPS.", "clear_speech")["status"], "needs_more_data")
        # Sequential \b field matching (R2 spec-standards-F1 & F2 & security-blast-F5)
        bk = _render.render_from_heard("Book highlight. Title Note Taking, chapter 5, page 84, topic science, note write clearly.", "clear_speech")
        self.assertEqual(bk, {"task_id": "voice-book-highlights-note", "status": "valid", "title": "note taking", "chapter": 5, "page": 84, "topic": "science", "note": "write clearly"})
        ric = _render.render_from_heard("Action item. Owner Ricardo due 2026-06-15, task send contract.", "clear_speech")
        self.assertEqual(ric, {"task_id": "voice-memo-actions", "status": "valid", "owner": "ricardo", "due_date": "2026-06-15", "task": "send contract", "ics_summary": "send contract (due 2026-06-15)"})
        kn = _render.render_from_heard("Retro card. Column action, speaker Keynote owner Ben, note good demo.", "clear_speech")
        self.assertEqual(kn, {"task_id": "ops-omni-spoken-retro-items", "status": "valid", "column": "action", "speaker": "keynote", "owner": "ben", "note": "good demo"})
        ph_col = _render.render_from_heard("Photo caption. Frame: 1042, city Austin, date April 12, 2026, caption sunset over bridge.", "clear_speech")
        self.assertEqual(ph_col["frame_id"], "IMG_1042")
        self.assertEqual(_render.render_from_heard("Photo caption. Frame ,, city Austin, date April 12, 2026, caption sunset.", "clear_speech")["status"], "needs_more_data")
        # C1 control and Unicode Cf rejection (R2 security-blast-F1)
        self.assertTrue(_check.check_runtime('{"task_id":"voice-memo-actions","status":"valid","owner":"ben","due_date":"2026-06-15","task":"call\\u0085SUMMARY:injected","ics_summary":"call\\u0085SUMMARY:injected (due 2026-06-15)"}'))
        self.assertTrue(_check.check_runtime('{"task_id":"voice-expense-log","status":"valid","date":"2026-05-03","category":"meals","amount_cents":100,"amount_usd":"1.00","vendor":"\\u200b=cmd","csv_row":"2026-05-03,meals,1.00,\\u200b=cmd"}'))
        # Plain CSV formula prefixes rejected directly (R3 spec-standards-F3)
        for pfx in ("=cmd", "+1", "-1", "@sum"):
            self.assertTrue(_check.check_runtime(json.dumps({"task_id": "voice-expense-log", "status": "valid", "date": "2026-05-03", "category": "meals", "amount_cents": 100, "amount_usd": "1.00", "vendor": pfx, "csv_row": f"2026-05-03,meals,1.00,{pfx}"})))
            self.assertEqual(_render.render_from_heard(f"Expense log. Date May 3, 2026, category meals, amount $1.00, vendor {pfx}.", "clear_speech")["status"], "needs_more_data")
        # Root-cause delimiter-bounded fullmatch regression tests (#1872)
        reject_samples = [
            "Invoice draft. Client Acme, hours 2.5, rate $80, materials $20.",
            "Invoice draft. Client Acme, hours 4-6, rate $75-80, materials $40-50.",
            "Mileage trip. Date March 19, 2026, from Austin to Waco, purpose client, start 1200.5, end 1305.9.",
            "Mileage trip. Date March 19, 2026, from Austin to Waco, purpose client-personal, start 1200, end 1305.",
            "Mileage trip. Date March 19, 2026, from Austin to Waco, purpose client, start 1200a, end 1305b.",
            "Symptom log. Date July 8, 2026, time 09:30, severity 4.5, note mild headache.",
            "Symptom log. Date July 8, 2026, time 10:300, severity 4, note mild headache.",
            "Symptom log. Date July 8, 2026, time 12345, severity 4, note mild headache.",
            "Shipping manifest. Order 4082.5, boxes 3, weight 14 pounds, carrier UPS.",
            "Shipping manifest. Order 4082-b, boxes 2-3, weight 14 pounds, carrier UPS.",
            "Shipping manifest. Order 4082, boxes 2.5, weight 14 pounds, carrier UPS.",
            "Shipping manifest. Order 4082, boxes 3, weight 14 pounds, carrier upswing.",
            "Shipping manifest. Order 4082, boxes 3, weight 14 pounds, carrier upscale.",
            "Shipping manifest. Order 4082, boxes 3, weight 14 pounds, carrier fedextra.",
            "Shipping manifest. Order 4082, boxes 3, weight 14 kgx, carrier UPS.",
            "Shipping manifest. Order 4082, boxes 3, weight 14 poundcake, carrier UPS.",
            "Expense log. Date May 3, 2026, category meals-travel, amount $24.50, vendor Cafe.",
            "Expense log. Date May 3, 2026, category meals, amount $1" + ",000" * 1500 + ".00, vendor Cafe.",
            "Book highlight. Title Walden, chapter 5.5, page 84.5, topic nature-study, note clarity.",
            "Book highlight. Title Walden, chapter 5-6, page 84-89, topic nature, note clarity.",
            "Photo caption. Frame 1042.5, city Austin, date April 12, 2026, caption sunset.",
            "Photo caption. Frame 1042-a, city Austin, date April 12, 2026, caption sunset.",
            "Action item. Owner Sarah, due not June 15, 2026 maybe June 16, 2026, task send contract.",
        ]
        for bad in reject_samples:
            self.assertEqual(_render.render_from_heard(bad, "clear_speech")["status"], "needs_more_data", bad)
        # Dotted carrier form still accepted
        ups_dot = _render.render_from_heard("Shipping manifest. Order 4082, boxes 3, weight 14 kg., carrier U.P.S.", "clear_speech")
        self.assertEqual(ups_dot["status"], "valid", ups_dot)
        self.assertEqual(ups_dot["carrier"], "UPS")
        self.assertEqual(ups_dot["unit"], "kg")
        # Final 6 regression tests (#1887): St. Louis, St. Jude, Dr. Sarah, Sam Do, mid-field corrections
        st_l = _render.render_from_heard("Photo caption. Frame 1042, city St. Louis, date April 12, 2026, caption arch at dusk.", "clear_speech")
        self.assertEqual(st_l["city"], "st. louis", st_l)
        st_j = _render.render_from_heard("Invoice draft. Client St. Jude, hours 4, rate $75, materials $40.", "clear_speech")
        self.assertEqual(st_j["client"], "st. jude", st_j)
        dr_s = _render.render_from_heard("Action item. Owner Dr. Sarah, due June 15, 2026, task send contract.", "clear_speech")
        self.assertEqual(dr_s["owner"], "dr. sarah", dr_s)
        sam_do = _render.render_from_heard("Action item. Owner Sam Do, due June 15, 2026, task send contract.", "clear_speech")
        self.assertEqual(sam_do["owner"], "sam do", sam_do)
        self.assertEqual(_render.render_from_heard("Expense log. Date May 3, 2026, category meals, amount $24.50; actually $240.50, vendor Cafe.", "clear_speech")["status"], "needs_more_data")
        self.assertEqual(_render.render_from_heard("Invoice draft. Client Acme, hours 4. Wait, hours 8, rate $75, materials $40.", "clear_speech")["status"], "needs_more_data")
        # Leading decimal preservation (#1903): .50 / .5 must refuse, never truncate to 50 / 5
        for lead_dot in (
            "Expense log. Date May 3, 2026, category meals, amount .50, vendor Cafe.",
            "Invoice draft. Client Acme, hours .5, rate $75, materials $40.",
            "Invoice draft. Client Acme, hours 4, rate $75, materials .5.",
            "Shipping manifest. Order 4082, boxes 3, weight .5 pounds, carrier UPS.",
            "Symptom log. Date July 8, 2026, time 09:30, severity .5, note headache.",
            "Photo caption. Frame .5, city Austin, date April 12, 2026, caption sunset.",
        ):
            self.assertEqual(_render.render_from_heard(lead_dot, "clear_speech")["status"], "needs_more_data", lead_dot)
        # Unrecognized workflow surfaces error in check_runtime
        unk = _render.render_from_heard("hello world", "clear_speech")
        self.assertEqual(unk["status"], "invalid", unk)
        unk_errs = _check.check_runtime(json.dumps(unk))
        self.assertTrue(unk_errs and "unrecognized_workflow" in unk_errs[0], unk_errs)
        # Free-text workflow phrase must not hijack routing
        act = _render.render_from_heard("Action item. Owner Mark, due April 22, 2026, task send photo caption.", "clear_speech")
        self.assertEqual(act["task_id"], "voice-memo-actions", act)
        self.assertEqual(act["status"], "valid", act)
        # Comma inside CSV vendor refused
        self.assertEqual(_render.render_from_heard("Expense log. Date May 3, 2026, category office, amount $10.00, vendor Acme, LLC.", "clear_speech")["status"], "needs_more_data")
        # Separatorless am/pm times & invalid 24h+meridiem
        t_pm = _render.render_from_heard("Symptom log. Date July 8, 2026, time 0930 pm, severity 4, note mild headache.", "clear_speech")
        self.assertEqual(t_pm["time"], "21:30", t_pm)
        t_am = _render.render_from_heard("Symptom log. Date July 8, 2026, time 1230 am, severity 4, note mild headache.", "clear_speech")
        self.assertEqual(t_am["time"], "00:30", t_am)
        self.assertEqual(_render.render_from_heard("Symptom log. Date July 8, 2026, time 13:30 pm, severity 4, note mild headache.", "clear_speech")["status"], "needs_more_data")
        # Huge digit string doesn't raise ValueError
        self.assertEqual(_render.render_from_heard("Shipping manifest. Order " + "1" * 5000 + ", boxes 1, weight 5 pounds, carrier UPS.", "clear_speech")["status"], "needs_more_data")

    def test_checker_rejects_bad_arithmetic_and_schema(self) -> None:
        bad_cases = [
            "not json",
            '{"task_id":"unknown","status":"valid"}',
            '{"task_id":"bogus","status":"needs_more_data","reason":"unintelligible_audio"}',
            '{"task_id":123,"status":"needs_more_data","reason":"unintelligible_audio"}',
            '{"task_id":[],"status":"valid"}',
            '{"task_id":{},"status":"valid"}',
            '{"task_id":"voice-invoice-line-capture","status":"valid","client":"x","hours":4,"rate_usd":75,"labor_usd":300,"materials_usd":40,"total_usd":999}',
            '{"task_id":"voice-invoice-line-capture","status":"valid","client":"x","hours":4,"rate_usd":75,"labor_usd":300.0,"materials_usd":40,"total_usd":340.0}',
            '{"task_id":"voice-mileage-trip-log","status":"valid","date":"2026-03-19","origin":"a","destination":"b","purpose":"client","start_odo":100,"end_odo":90,"miles":-10,"csv_row":"2026-03-19,a,b,client,-10"}',
            '{"task_id":"voice-mileage-trip-log","status":"valid","date":"2026-03-19","origin":"a","destination":"b","purpose":"client","start_odo":100,"end_odo":205,"miles":105.0,"csv_row":"2026-03-19,a,b,client,105.0"}',
            '{"task_id":"voice-symptom-timeline","status":"valid","date":"2026-07-08","time":"09:30","severity":11,"note":"bad","csv_row":"2026-07-08,09:30,11,bad"}',
            '{"task_id":"voice-expense-log","status":"valid","date":"2026-05-03","category":"meals","amount_cents":2450,"amount_usd":"24.00","vendor":"shop","csv_row":"2026-05-03,meals,24.00,shop"}',
            '{"task_id":"voice-expense-log","status":"valid","date":"2026-\\n1-\\n1","category":"meals","amount_cents":100,"amount_usd":"1.00","vendor":"shop","csv_row":"2026-\\n1-\\n1,meals,1.00,shop"}',
            '{"task_id":"voice-memo-actions","status":"valid","owner":"ben","due_date":"2026-06-15","task":"call\\rSUMMARY:injected","ics_summary":"call\\rSUMMARY:injected (due 2026-06-15)"}',
            '{"task_id":"voice-shipping-manifest","status":"valid","order_id":1,"boxes":1,"weight":5,"unit":"lb","carrier":"BOGUS","csv_row":"1,1,5,lb,BOGUS"}',
        ]
        for b in bad_cases:
            self.assertTrue(_check.check_runtime(b), f"should fail: {b}")
        inv_msgs = _check.check_runtime('{"task_id":"ops-omni-spoken-retro-items","status":"invalid","error":"invalid column"}')
        self.assertTrue(inv_msgs)
        self.assertNotIn("unintelligible=true", " ".join(inv_msgs))

    def test_render_cli_validation(self) -> None:
        bad_payloads = [
            "",
            '{"heard":"hi","quality":"clear"}',
            '{"heard":null,"quality":"clear_speech"}',
            '{"heard":"hi","quality":"clear_speech","extra":1}',
            '{"heard":"hi","heard":"dup","quality":"clear_speech"}',
            '{"heard":"hi","quality":"clear_speech","x":NaN}',
        ]
        for p in bad_payloads:
            res = subprocess.run([sys.executable, str(SCRIPTS / "render.py")], input=p, text=True, capture_output=True)
            self.assertNotEqual(res.returncode, 0, p)
            self.assertIn("FIX:", res.stdout, p)
        miss = subprocess.run([sys.executable, str(SCRIPTS / "render.py"), "--input"], text=True, capture_output=True)
        self.assertNotEqual(miss.returncode, 0)
        self.assertIn("FIX:", miss.stdout)
        with tempfile.NamedTemporaryFile("w", suffix=".json", encoding="utf-8") as tf:
            json.dump({"heard": "Shipping manifest. Order 4082, boxes 3, weight 14 pounds, carrier UPS.", "quality": "clear_speech"}, tf)
            tf.flush()
            ok = subprocess.run([sys.executable, str(SCRIPTS / "render.py"), "--input", tf.name], text=True, capture_output=True)
            self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
            self.assertEqual(json.loads(ok.stdout)["status"], "valid")

    def test_dev_audio_assets_exist_and_grade_passes(self) -> None:
        dev_path = SKILL_DIR / "evals" / "dev.jsonl"
        rows = [json.loads(l) for l in dev_path.read_text(encoding="utf-8").splitlines() if l.strip()]
        self.assertEqual(len(rows), 22)
        for row in rows:
            for rel in row["audio"]:
                self.assertTrue((SKILL_DIR / rel).is_file(), f"missing audio {rel}")
            self.assertEqual(_check.check_grade(row, json.dumps(row["expected"])), [])

    def test_heldout_assets_exist_when_present(self) -> None:
        ho_path = SKILL_DIR / "evals" / "heldout.jsonl"
        if not ho_path.is_file():
            self.skipTest("heldout.jsonl not present in stripped public CI")
        rows = [json.loads(l) for l in ho_path.read_text(encoding="utf-8").splitlines() if l.strip()]
        self.assertEqual(len(rows), 22)
        for row in rows:
            for rel in row["audio"]:
                self.assertTrue((SKILL_DIR / rel).is_file(), f"missing audio {rel}")
            self.assertEqual(_check.check_grade(row, json.dumps(row["expected"])), [])


if __name__ == "__main__":
    unittest.main()
