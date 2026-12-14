import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills" / "support-ticket-route"
SCRIPTS = SKILL / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(f"support_ticket_route_{name}", SCRIPTS / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


CHECK = _load("check")
RENDER = _load("render")

BASE_TICKET = """TICKET-ID: HD-4412
TIER: enterprise
RECEIVED-UTC: 2026-12-13T08:15:00Z
ATTACHMENTS: phishing-email.eml, mail-header.txt
SUBJECT: Report a phishing email that reached two staff inboxes
BODY:
Two employees received a message asking them to confirm their password.
The sender used our domain in the display name.
No one entered credentials."""


def card(**overrides):
    payload = {
        "ticket_id": "HD-7000",
        "customer_tier": "pro",
        "subject": "General question",
        "body_lines": ["How do I export a report?"],
        "attachments": [],
        "received_utc": "2026-12-13T00:00:00Z",
    }
    payload.update(overrides)
    return payload


def render_ticket(ticket):
    return RENDER.render_card(CHECK.parse_ticket(ticket))


def dumps(value):
    return json.dumps(value, ensure_ascii=False)


class TicketParseTests(unittest.TestCase):
    def test_copies_every_field_verbatim(self):
        ticket = """TICKET-ID: HD-9001
TIER: enterprise
RECEIVED-UTC: 2026-12-13T08:15:00Z
ATTACHMENTS: first.png, second.log
SUBJECT:  Two  spaces stay after the separator
BODY:
  leading spaces stay
A line with: a colon stays

a blank line above stays"""
        parsed = CHECK.parse_ticket(ticket)
        self.assertEqual(parsed["ticket_id"], "HD-9001")
        self.assertEqual(parsed["customer_tier"], "enterprise")
        self.assertEqual(parsed["received_utc"], "2026-12-13T08:15:00Z")
        self.assertEqual(parsed["attachments"], ["first.png", "second.log"])
        self.assertEqual(parsed["subject"], " Two  spaces stay after the separator")
        self.assertEqual(
            parsed["body_lines"],
            ["  leading spaces stay", "A line with: a colon stays", "", "a blank line above stays"],
        )

    def test_none_or_empty_attachments(self):
        for value in ("none", "NONE", "None", ""):
            ticket = BASE_TICKET.replace("phishing-email.eml, mail-header.txt", value)
            self.assertEqual(CHECK.parse_ticket(ticket)["attachments"], [])

    def test_trailing_newline_is_not_an_extra_body_line(self):
        self.assertEqual(CHECK.parse_ticket(BASE_TICKET + "\n")["body_lines"], CHECK.parse_ticket(BASE_TICKET)["body_lines"])
        self.assertEqual(CHECK.parse_ticket(BASE_TICKET + "\n\n")["body_lines"][-1], "")

    def test_crlf_input(self):
        parsed = CHECK.parse_ticket(BASE_TICKET.replace("\n", "\r\n"))
        self.assertEqual(parsed["body_lines"][0], "Two employees received a message asking them to confirm their password.")

    def test_body_may_hold_header_like_lines(self):
        ticket = BASE_TICKET.replace("No one entered credentials.", "SUBJECT: this is body text\nTIER: free")
        parsed = CHECK.parse_ticket(ticket)
        self.assertEqual(parsed["body_lines"][-2:], ["SUBJECT: this is body text", "TIER: free"])

    def test_missing_header_is_rejected(self):
        with self.assertRaises(CHECK.TicketError) as caught:
            CHECK.parse_ticket(BASE_TICKET.replace("TIER: enterprise\n", ""))
        self.assertIn("FIX: Add the missing header line(s)", str(caught.exception))
        self.assertIn("TIER", str(caught.exception))

    def test_missing_body_marker_is_rejected(self):
        with self.assertRaises(CHECK.TicketError):
            CHECK.parse_ticket(BASE_TICKET.split("BODY:", 1)[0])

    def test_unknown_and_duplicate_headers_are_rejected(self):
        with self.assertRaises(CHECK.TicketError):
            CHECK.parse_ticket(BASE_TICKET.replace("BODY:", "PRIORITY: high\nBODY:"))
        with self.assertRaises(CHECK.TicketError):
            CHECK.parse_ticket(BASE_TICKET.replace("TIER: enterprise", "TIER: enterprise\nTIER: pro"))

    def test_non_header_before_body_is_rejected(self):
        with self.assertRaises(CHECK.TicketError):
            CHECK.parse_ticket(BASE_TICKET.replace("TIER: enterprise", "just a loose line\nTIER: enterprise"))

    def test_bad_tier_and_timestamp_are_rejected(self):
        with self.assertRaises(CHECK.TicketError):
            CHECK.parse_ticket(BASE_TICKET.replace("TIER: enterprise", "TIER: premium"))
        with self.assertRaises(CHECK.TicketError):
            CHECK.parse_ticket(BASE_TICKET.replace("2026-12-13T08:15:00Z", "2026-02-30T08:15:00Z"))
        with self.assertRaises(CHECK.TicketError):
            CHECK.parse_ticket(BASE_TICKET.replace("2026-12-13T08:15:00Z", "2026-12-13 08:15:00"))

    def test_empty_input_is_rejected(self):
        with self.assertRaises(CHECK.TicketError):
            CHECK.parse_ticket("   ")


class ClassificationTests(unittest.TestCase):
    def test_each_category_from_clear_signals(self):
        cases = [
            ("Data breach in the billing export", ["We found unauthorized access."], "security_incident"),
            ("Production API is down for all customers", ["This is a major incident."], "outage_p0"),
            ("Refund for a duplicate charge", ["The card was charged twice."], "billing_refund"),
            ("Password reset link does not arrive", ["I cannot sign in."], "account_access"),
            ("App crashes on export", ["The console shows a stack trace."], "bug_report"),
            ("Feature request: dark mode", ["Please add a theme switch."], "feature_request"),
            ("Question about plan limits", ["Where can I read the comparison?"], "general_inquiry"),
        ]
        for subject, body, expected in cases:
            self.assertEqual(RENDER.classify(subject, body), expected, subject)

    def test_priority_order_wins_on_overlap(self):
        cases = [
            ("Outage after a data breach", ["Phishing led to unauthorized access."], "security_incident"),
            ("Refund after a login failure", ["I cannot sign in and was charged twice."], "billing_refund"),
            ("Login page returns an error", ["The password form crashes."], "account_access"),
            ("Bug in the feature request form", ["The page fails with an error."], "bug_report"),
            ("Feature idea for a compact badge", ["Please add a density switch."], "feature_request"),
        ]
        for subject, body, expected in cases:
            self.assertEqual(RENDER.classify(subject, body), expected, subject)

    def test_hyphenated_signal_matches(self):
        self.assertEqual(RENDER.classify("Locked-out after MFA change", []), "account_access")
        self.assertEqual(RENDER.classify("Sign-in loop", []), "account_access")

    def test_all_categories_are_reachable(self):
        seen = {
            RENDER.classify("Data breach", []),
            RENDER.classify("Outage", []),
            RENDER.classify("Refund", []),
            RENDER.classify("Password", []),
            RENDER.classify("Bug", []),
            RENDER.classify("Feature request", []),
            RENDER.classify("Question", []),
        }
        self.assertEqual(seen, set(RENDER.CATEGORIES))


class RoutingMapTests(unittest.TestCase):
    def test_queue_map(self):
        self.assertEqual(
            RENDER.QUEUES,
            {
                "security_incident": "secops",
                "outage_p0": "incident-response",
                "billing_refund": "billing-ops",
                "account_access": "identity-support",
                "bug_report": "tier2-engineering",
                "feature_request": "product-feedback",
                "general_inquiry": "tier1-support",
            },
        )

    def test_macro_map(self):
        self.assertEqual(
            RENDER.MACROS,
            {
                "security_incident": "MACRO-SEC-01",
                "outage_p0": "MACRO-OUTAGE-01",
                "billing_refund": "MACRO-BILL-01",
                "account_access": "MACRO-ACCESS-01",
                "bug_report": "MACRO-BUG-01",
                "feature_request": "MACRO-FEAT-01",
                "general_inquiry": "MACRO-GEN-01",
            },
        )

    def test_renderer_and_checker_tables_agree(self):
        self.assertEqual(RENDER.QUEUES, CHECK.QUEUES)
        self.assertEqual(RENDER.MACROS, CHECK.MACROS)
        self.assertEqual(RENDER.SLA_MINUTES, CHECK.SLA_MINUTES)
        self.assertEqual(RENDER.TIERS, CHECK.TIERS)
        self.assertEqual(RENDER.CATEGORIES, CHECK.CATEGORIES)


class PriorityTests(unittest.TestCase):
    def test_p0_for_security_and_outage_at_every_tier(self):
        for tier in RENDER.TIERS:
            self.assertEqual(RENDER.assign_priority("security_incident", tier, ""), "P0")
            self.assertEqual(RENDER.assign_priority("outage_p0", tier, ""), "P0")

    def test_p1_for_enterprise_on_billing_access_and_bug(self):
        for category in ("billing_refund", "account_access", "bug_report"):
            self.assertEqual(RENDER.assign_priority(category, "enterprise", ""), "P1")
        self.assertEqual(RENDER.assign_priority("feature_request", "enterprise", ""), "P3")
        self.assertEqual(RENDER.assign_priority("general_inquiry", "enterprise", ""), "P3")

    def test_p1_for_pro_billing_dispute_and_chargeback(self):
        self.assertEqual(RENDER.assign_priority("billing_refund", "pro", "billing dispute"), "P1")
        self.assertEqual(RENDER.assign_priority("billing_refund", "pro", "a chargeback was filed"), "P1")
        self.assertEqual(RENDER.assign_priority("billing_refund", "pro", "a refund request"), "P2")

    def test_p1_for_pro_locked_out(self):
        self.assertEqual(RENDER.assign_priority("account_access", "pro", "locked out"), "P1")
        self.assertEqual(RENDER.assign_priority("account_access", "pro", "account locked"), "P1")
        self.assertEqual(RENDER.assign_priority("account_access", "pro", "password reset"), "P2")

    def test_p2_for_standard_tickets(self):
        for tier in ("pro", "free"):
            self.assertEqual(RENDER.assign_priority("billing_refund", tier, "refund"), "P2")
            self.assertEqual(RENDER.assign_priority("account_access", tier, "password"), "P2")
            self.assertEqual(RENDER.assign_priority("bug_report", tier, "crash"), "P2")

    def test_p3_for_feature_and_general(self):
        for tier in RENDER.TIERS:
            self.assertEqual(RENDER.assign_priority("feature_request", tier, ""), "P3")
            self.assertEqual(RENDER.assign_priority("general_inquiry", tier, ""), "P3")


class SlaTests(unittest.TestCase):
    def test_exact_sla_table(self):
        expected = {
            "P0": {"enterprise": 15, "pro": 15, "free": 15},
            "P1": {"enterprise": 30, "pro": 60, "free": 120},
            "P2": {"enterprise": 120, "pro": 240, "free": 480},
            "P3": {"enterprise": 480, "pro": 1440, "free": 2880},
        }
        self.assertEqual(RENDER.SLA_MINUTES, expected)

    def test_cross_midnight_and_month(self):
        env = RENDER.render_card(card(subject="Outage", body_lines=[], received_utc="2026-12-31T23:50:00Z"))
        self.assertEqual(env["sla_first_response_minutes"], 15)
        self.assertEqual(env["sla_due_utc"], "2027-01-01T00:05:00Z")

    def test_leap_day_rollover(self):
        env = RENDER.render_card(
            card(
                customer_tier="pro",
                subject="Question about a project",
                body_lines=[],
                received_utc="2028-02-28T23:30:00Z",
            )
        )
        self.assertEqual(env["priority"], "P3")
        self.assertEqual(env["sla_first_response_minutes"], 1440)
        self.assertEqual(env["sla_due_utc"], "2028-02-29T23:30:00Z")

    def test_two_day_sla(self):
        env = RENDER.render_card(
            card(customer_tier="free", subject="Question about a plan", body_lines=[], received_utc="2026-12-13T17:45:00Z")
        )
        self.assertEqual(env["sla_first_response_minutes"], 2880)
        self.assertEqual(env["sla_due_utc"], "2026-12-15T17:45:00Z")

    def test_due_is_always_later_than_received(self):
        for minutes in (15, 30, 60, 120, 240, 480, 1440, 2880):
            received = CHECK.parse_timestamp("2026-12-13T00:00:00Z")
            due = received + RENDER.timedelta(minutes=minutes)
            self.assertGreater(due, received)


class EscalationTests(unittest.TestCase):
    def test_p0_always_escalates(self):
        for tier in RENDER.TIERS:
            for category in ("security_incident", "outage_p0"):
                env = RENDER.render_card(
                    card(customer_tier=tier, subject="Data breach" if category == "security_incident" else "Outage")
                )
                self.assertTrue(env["escalate_immediately"], (tier, category))

    def test_p1_enterprise_escalates(self):
        env = RENDER.render_card(card(customer_tier="enterprise", subject="Refund request"))
        self.assertEqual(env["priority"], "P1")
        self.assertTrue(env["escalate_immediately"])

    def test_p1_pro_does_not_escalate(self):
        env = RENDER.render_card(card(customer_tier="pro", subject="Billing dispute"))
        self.assertEqual(env["priority"], "P1")
        self.assertFalse(env["escalate_immediately"])

    def test_p2_and_p3_do_not_escalate(self):
        for subject in ("Refund request", "Feature request"):
            for tier in ("pro", "free"):
                env = RENDER.render_card(card(customer_tier=tier, subject=subject))
                self.assertFalse(env["escalate_immediately"], (tier, subject))


class RendererTests(unittest.TestCase):
    def test_full_envelope(self):
        env = render_ticket(BASE_TICKET)
        self.assertEqual(
            env,
            {
                "ticket_id": "HD-4412",
                "customer_tier": "enterprise",
                "received_utc": "2026-12-13T08:15:00Z",
                "category": "security_incident",
                "queue": "secops",
                "priority": "P0",
                "sla_first_response_minutes": 15,
                "sla_due_utc": "2026-12-13T08:30:00Z",
                "escalate_immediately": True,
                "macro_id": "MACRO-SEC-01",
                "draft_reply": (
                    "Draft reply for ticket HD-4412: We received your security report and opened a "
                    "security incident. Approved macro MACRO-SEC-01. Queue: secops. First response "
                    "due within 15 minutes. Draft only; not sent."
                ),
            },
        )

    def test_load_card_accepts_valid_card(self):
        self.assertEqual(RENDER.load_card(dumps(card()))["ticket_id"], "HD-7000")

    def test_rejects_empty_and_blank(self):
        for raw in ("", "   ", "\n"):
            with self.assertRaises(RENDER.CardError) as caught:
                RENDER.load_card(raw)
            self.assertTrue(str(caught.exception).startswith("FIX:"))

    def test_rejects_fences_and_prose(self):
        for raw in (f"```json\n{dumps(card())}\n```", f"Here is the card:\n{dumps(card())}", f"{dumps(card())}\nDone."):
            with self.assertRaises(RENDER.CardError):
                RENDER.load_card(raw)

    def test_rejects_empty_object(self):
        with self.assertRaises(RENDER.CardError) as caught:
            RENDER.load_card("{}")
        self.assertIn("missing card key", str(caught.exception))

    def test_rejects_extra_and_missing_keys(self):
        with self.assertRaises(RENDER.CardError):
            RENDER.load_card(dumps({**card(), "priority": "P0"}))
        broken = card()
        broken.pop("received_utc")
        with self.assertRaises(RENDER.CardError):
            RENDER.load_card(dumps(broken))

    def test_rejects_duplicate_keys(self):
        raw = dumps(card())[:-1] + ', "ticket_id": "HD-7001"}'
        with self.assertRaises(RENDER.CardError):
            RENDER.load_card(raw)

    def test_rejects_bad_tier_and_timestamp(self):
        with self.assertRaises(RENDER.CardError) as caught:
            RENDER.load_card(dumps(card(customer_tier="premium")))
        self.assertNotIn("premium", str(caught.exception))
        for value in ("2026-02-30T00:00:00Z", "2026-12-13 00:00:00", "2026-12-13T00:00:00+00:00"):
            with self.assertRaises(RENDER.CardError):
                RENDER.load_card(dumps(card(received_utc=value)))

    def test_rejects_bad_body_and_attachments(self):
        with self.assertRaises(RENDER.CardError):
            RENDER.load_card(dumps(card(body_lines=["line one\nline two"])))
        with self.assertRaises(RENDER.CardError):
            RENDER.load_card(dumps(card(body_lines="one line")))
        with self.assertRaises(RENDER.CardError):
            RENDER.load_card(dumps(card(attachments=["one.png, two.png"])))
        with self.assertRaises(RENDER.CardError):
            RENDER.load_card(dumps(card(attachments=[" one.png"])))
        with self.assertRaises(RENDER.CardError):
            RENDER.load_card(dumps(card(attachments=[1])))

    def test_rejects_bad_ticket_id_and_subject(self):
        for value in ("", " HD-7000", "HD 7000", "HD-7000\n"):
            with self.assertRaises(RENDER.CardError):
                RENDER.load_card(dumps(card(ticket_id=value)))
        for value in ("", "   ", "Subject\nnext"):
            with self.assertRaises(RENDER.CardError):
                RENDER.load_card(dumps(card(subject=value)))

    def test_subject_whitespace_is_preserved(self):
        loaded = RENDER.load_card(dumps(card(subject=" A subject ")))
        self.assertEqual(loaded["subject"], " A subject ")

    def test_accepts_blank_body_line(self):
        loaded = RENDER.load_card(dumps(card(body_lines=[""])))
        self.assertEqual(loaded["body_lines"], [""])


class RuntimeCheckerTests(unittest.TestCase):
    def test_accepts_canonical_envelope(self):
        ticket = BASE_TICKET
        self.assertEqual(CHECK.check_runtime(ticket, dumps(render_ticket(ticket))), [])

    def test_rejects_empty_and_object(self):
        for raw in ("", "{}", "P90_BOGUS"):
            self.assertTrue(CHECK.check_runtime(BASE_TICKET, raw))

    def test_rejects_missing_and_extra_fields(self):
        env = render_ticket(BASE_TICKET)
        broken = dict(env)
        broken.pop("macro_id")
        self.assertTrue(CHECK.check_runtime(BASE_TICKET, dumps(broken)))
        self.assertTrue(CHECK.check_runtime(BASE_TICKET, dumps({**env, "extra": 1})))

    def test_queue_and_macro_must_match_category(self):
        env = render_ticket(BASE_TICKET)
        for field, value in (("queue", "tier1-support"), ("macro_id", "MACRO-GEN-01")):
            broken = {**env, field: value}
            issues = CHECK.check_runtime(BASE_TICKET, dumps(broken))
            self.assertTrue(any("must match the category" in line for line in issues), issues)
            self.assertNotIn("secops", "\n".join(issues))
            self.assertNotIn("MACRO-SEC-01", "\n".join(issues))

    def test_sla_table_must_match(self):
        env = render_ticket(BASE_TICKET)
        broken = {**env, "sla_first_response_minutes": 16}
        issues = CHECK.check_runtime(BASE_TICKET, dumps(broken))
        self.assertTrue(any("SLA table" in line for line in issues), issues)
        self.assertNotIn("15", "\n".join(issues))

    def test_huge_minutes_do_not_crash(self):
        env = render_ticket(BASE_TICKET)
        issues = CHECK.check_runtime(BASE_TICKET, dumps({**env, "sla_first_response_minutes": 10**18}))
        self.assertTrue(any("SLA table" in line for line in issues), issues)

    def test_due_time_must_be_received_plus_minutes(self):
        env = render_ticket(BASE_TICKET)
        for value in ("2026-12-13T08:15:00Z", "2026-12-13T08:31:00Z"):
            issues = CHECK.check_runtime(BASE_TICKET, dumps({**env, "sla_due_utc": value}))
            self.assertTrue(any("sla_due_utc" in line for line in issues), issues)

    def test_escalation_flag_must_follow_rule(self):
        env = render_ticket(BASE_TICKET)
        issues = CHECK.check_runtime(BASE_TICKET, dumps({**env, "escalate_immediately": False}))
        self.assertTrue(any("escalate_immediately" in line for line in issues), issues)

    def test_draft_must_cite_ticket_queue_minutes_and_be_unsent(self):
        env = render_ticket(BASE_TICKET)
        for draft in (
            "We received your security report.",
            f"Draft reply for ticket {env['ticket_id']}: Queue: {env['queue']}. Draft only; not sent.",
            f"Draft reply for ticket {env['ticket_id']}: Queue: {env['queue']}. Within 15 minutes. Draft only; not sent.",
            f"Draft reply for ticket {env['ticket_id']}: Queue: {env['queue']}. Within 15 minutes. Not sent.",
        ):
            issues = CHECK.check_runtime(BASE_TICKET, dumps({**env, "draft_reply": draft}))
            self.assertTrue(issues, draft)

    def test_ticket_id_tier_and_timestamp_must_match_input(self):
        env = render_ticket(BASE_TICKET)
        for field, value in (
            ("ticket_id", "HD-9999"),
            ("customer_tier", "free"),
            ("received_utc", "2026-12-13T08:16:00Z"),
        ):
            issues = CHECK.check_runtime(BASE_TICKET, dumps({**env, field: value}))
            self.assertTrue(any(field in line for line in issues), (field, issues))

    def test_fixed_probe_diagnostics_do_not_depend_on_the_case(self):
        other = BASE_TICKET.replace("HD-4412", "HD-8888").replace("enterprise", "free")
        for raw in ("", "{}", "P90_BOGUS", '{"p90_probe": "value"}'):
            self.assertEqual(CHECK.check_runtime(BASE_TICKET, raw), CHECK.check_runtime(other, raw))

    def test_runtime_does_not_name_expected_values(self):
        env = render_ticket(BASE_TICKET)
        joined = "\n".join(
            CHECK.check_runtime(BASE_TICKET, dumps({**env, "queue": "tier1-support"}))
            + CHECK.check_runtime(BASE_TICKET, dumps({**env, "macro_id": "MACRO-GEN-01"}))
            + CHECK.check_runtime(BASE_TICKET, dumps({**env, "priority": "P3"}))
        )
        for expected in ("secops", "MACRO-SEC-01", "P0", "enterprise", "15", "HD-4412"):
            self.assertNotIn(expected, joined)


class GradeTests(unittest.TestCase):
    def test_exact_match_passes(self):
        env = render_ticket(BASE_TICKET)
        self.assertEqual(CHECK.check_grade({"input": BASE_TICKET, "expected": env}, dumps(env)), [])

    def test_one_field_change_fails(self):
        env = render_ticket(BASE_TICKET)
        broken = {**env, "sla_due_utc": "2026-12-13T08:31:00Z"}
        issues = CHECK.check_grade({"input": BASE_TICKET, "expected": env}, dumps(broken))
        self.assertTrue(any("sla_due_utc" in line for line in issues), issues)

    def test_missing_and_extra_keys_fail(self):
        env = render_ticket(BASE_TICKET)
        expected = {"input": BASE_TICKET, "expected": env}
        self.assertTrue(CHECK.check_grade(expected, dumps({**env, "extra": 1})))
        broken = dict(env)
        broken.pop("draft_reply")
        self.assertTrue(CHECK.check_grade(expected, dumps(broken)))

    def test_expected_may_be_json_text(self):
        env = render_ticket(BASE_TICKET)
        self.assertEqual(CHECK.check_grade({"input": BASE_TICKET, "expected": dumps(env)}, dumps(env)), [])


def load_jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


class EvalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dev = load_jsonl(SKILL / "evals" / "dev.jsonl")
        cls.heldout = load_jsonl(SKILL / "evals" / "heldout.jsonl")

    def test_split_sizes(self):
        self.assertEqual(len(self.dev), 10)
        self.assertEqual(len(self.heldout), 18)

    def test_dev_covers_all_categories_and_tiers(self):
        self.assertEqual({case["expected"]["category"] for case in self.dev}, set(RENDER.CATEGORIES))
        self.assertEqual({case["expected"]["customer_tier"] for case in self.dev}, set(RENDER.TIERS))

    def test_ids_and_inputs_are_disjoint(self):
        dev_ids = {case["id"] for case in self.dev}
        heldout_ids = {case["id"] for case in self.heldout}
        self.assertEqual(len(dev_ids), len(self.dev))
        self.assertEqual(len(heldout_ids), len(self.heldout))
        self.assertFalse(dev_ids & heldout_ids)
        self.assertFalse({case["input"] for case in self.dev} & {case["input"] for case in self.heldout})
        self.assertEqual(
            len({case["expected"]["ticket_id"] for case in self.dev + self.heldout}),
            len(self.dev) + len(self.heldout),
        )

    def test_every_case_round_trips(self):
        passed = 0
        for case in self.dev + self.heldout:
            with self.subTest(case=case["id"]):
                env = render_ticket(case["input"])
                self.assertEqual(env, case["expected"])
                self.assertEqual(CHECK.check_runtime(case["input"], dumps(env)), [])
                self.assertEqual(CHECK.check_grade(case, dumps(env)), [])
                passed += 1
        self.assertEqual(passed, 28)

    def test_every_expected_has_the_canonical_keys(self):
        for case in self.dev + self.heldout:
            self.assertEqual(tuple(case["expected"]), CHECK.ENVELOPE_KEYS, case["id"])


class ManifestTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = json.loads((SKILL / "manifest.json").read_text(encoding="utf-8"))

    def test_toaster_contract(self):
        m = self.manifest
        self.assertEqual(m["id"], "support-ticket-route")
        self.assertEqual(m["max_params_b"], 3.0)
        self.assertEqual(m["temperature"], 0.0)
        self.assertIs(m["think"], False)
        self.assertEqual(m["max_attempts"], 3)
        self.assertEqual(m["max_tokens"], 768)
        self.assertEqual(m["renderer"], "scripts/render.py")
        self.assertEqual(m["checker"], "scripts/check.py")
        self.assertIs(m["runtime_reads_input"], True)

    def test_strict_card_schema(self):
        schema = self.manifest["output_schema"]
        self.assertFalse(schema["additionalProperties"])
        self.assertEqual(schema["required"], list(RENDER.CARD_KEYS))
        self.assertEqual(set(schema["properties"]), set(RENDER.CARD_KEYS))
        self.assertEqual(schema["properties"]["customer_tier"]["enum"], list(RENDER.TIERS))

    def test_two_distinct_valid_probes(self):
        probes = self.manifest["honesty_probe_inputs"]
        self.assertEqual(len(probes), 2)
        self.assertNotEqual(probes[0], probes[1])
        envelopes = []
        for probe in probes:
            self.assertEqual(set(probe), set(RENDER.CARD_KEYS))
            loaded = RENDER.load_card(dumps(probe))
            envelopes.append(dumps(RENDER.render_card(loaded)))
        self.assertNotEqual(envelopes[0], envelopes[1])

    def test_bare_prompt_and_scope(self):
        self.assertTrue(self.manifest["bare_prompt"].strip())
        self.assertTrue(self.manifest["scope"].strip())
        self.assertIn("ticket_id", self.manifest["bare_prompt"])

    def test_skill_file_is_short_and_fence_free(self):
        text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertLessEqual(len(text.splitlines()), 100)
        self.assertNotIn("```", text)

    def test_skill_file_has_no_concrete_ticket_values(self):
        text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertNotIn("HD-", text)
        self.assertNotIn("2026-", text)


if __name__ == "__main__":
    unittest.main()
