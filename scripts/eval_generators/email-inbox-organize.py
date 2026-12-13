#!/usr/bin/env python3
"""Deterministic heldout generator for the email-inbox-organize Project 90 skill.

Each case is a source record: sender, subject, headers, and body. The generator renders the
raw message text from that record and projects the record onto the 11-field inbox card with
its own copy of the published rules. It never imports the skill, its checker, or dev.jsonl.

Usage:
    python3 scripts/eval_generators/email-inbox-organize.py [--out PATH]
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

DEFAULT_OUT = (
    Path(__file__).resolve().parents[2]
    / "skills"
    / "email-inbox-organize"
    / "evals"
    / "heldout.jsonl"
)

SPAM_AUTH_RE = re.compile(r"\b(?:dmarc|spf)=fail\b", re.I)
SPAM_BODY_MARKERS = (
    "verify your account",
    "confirm your password",
    "you have won",
    "claim your prize",
    "gift card code",
)
ASK_RE = re.compile(
    r"\b(?:please|could you|can you|would you|kindly|need you to|we need you to)\b",
    re.I,
)
SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")
LEADING_ASK_WORD_RE = re.compile(r"^(?:please|kindly)\s+", re.I)
REPLY_RE = re.compile(
    r"\b(?:confirm\w*|reply|respond\w*|let us know|let me know|advise|approv\w*|sign|"
    r"rsvp|call me|call us|send us|send the|send back|share|schedule)\b",
    re.I,
)
URGENT_RE = re.compile(
    r"\b(?:urgent|asap|past due|final notice|escalat\w*|outage|sev1|overdue|immediately|p1)\b",
    re.I,
)
LOW_RE = re.compile(
    r"\b(?:fyi|for your information|no action needed|low priority)\b", re.I
)
CUSTOMER_RE = re.compile(
    r"\b(?:customer|escalat\w*|complaint|ticket|refund|double charged|our order)\b",
    re.I,
)
BILLING_RE = re.compile(
    r"\b(?:invoice|statement|amount due|balance due|payment|receipt|renewal|subscription|"
    r"autopay|remittance)\b",
    re.I,
)
VENDOR_RE = re.compile(
    r"\b(?:vendor|supplier|quote|purchase order|lead time|delivery window|backorder|freight|"
    r"dispatch|restock|sow)\b",
    re.I,
)
ISO_DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")
LONG_DATE_RE = re.compile(
    r"(January|February|March|April|May|June|July|August|September|October|November|December)"
    r"\s+(\d{1,2}),\s+(\d{4})",
    re.I,
)
DATE_TOKEN = (
    r"(?:\d{4}-\d{2}-\d{2}|(?:January|February|March|April|May|June|July|August|September|"
    r"October|November|December)\s+\d{1,2},\s+\d{4})"
)
DEADLINE_RE = re.compile(
    r"(?i)\b(?:by|due|before|no later than|deadline(?:\s+is|\s+on)?)\s+"
    r"(?:(?:the|on)\s+)?(" + DATE_TOKEN + r")"
)
MONTHS = {
    "january": 1,
    "february": 2,
    "march": 3,
    "april": 4,
    "may": 5,
    "june": 6,
    "july": 7,
    "august": 8,
    "september": 9,
    "october": 10,
    "november": 11,
    "december": 12,
}


def _iso(token: str) -> str:
    if ISO_DATE_RE.fullmatch(token):
        return token
    match = LONG_DATE_RE.fullmatch(token)
    if not match:
        raise ValueError(f"unparseable date token {token!r}")
    month = MONTHS[match.group(1).lower()]
    return f"{int(match.group(3)):04d}-{month:02d}-{int(match.group(2)):02d}"


def _ask_sentence(body: str) -> str:
    for line in body.splitlines():
        for part in SENTENCE_SPLIT_RE.split(line.strip()):
            part = part.strip()
            if part and ASK_RE.search(part):
                return part
    return ""


def _action(text: str) -> str:
    stripped = LEADING_ASK_WORD_RE.sub("", text.strip()).rstrip()
    return stripped[:-1].rstrip() if stripped.endswith(".") else stripped


def card(record: dict[str, str]) -> dict:
    """The 11-field inbox card for one source record, derived from the record alone."""
    subject = record["subject"]
    body = record["body"]
    search_text = f"{subject}\n{body}"

    spam = bool(SPAM_AUTH_RE.search(record.get("auth", ""))) or any(
        marker in body.casefold() for marker in SPAM_BODY_MARKERS
    )
    newsletter = (not spam) and (
        bool(record.get("list_unsubscribe")) or "unsubscribe" in body.casefold()
    )
    muted = spam or newsletter

    ask = "" if muted else _ask_sentence(body)
    action_item = _action(ask) if ask else ""
    actionable = bool(action_item)
    needs_reply = actionable and REPLY_RE.search(action_item) is not None

    deadline_match = None if muted else DEADLINE_RE.search(body)
    deadline = _iso(deadline_match.group(1)) if deadline_match else ""

    if muted:
        priority = "low"
    elif URGENT_RE.search(search_text):
        priority = "urgent"
    elif LOW_RE.search(search_text):
        priority = "low"
    else:
        priority = "normal"

    if spam:
        folder = "spam"
    elif newsletter:
        folder = "newsletters"
    elif CUSTOMER_RE.search(search_text):
        folder = "customers"
    elif BILLING_RE.search(search_text):
        folder = "billing"
    elif VENDOR_RE.search(search_text):
        folder = "vendors"
    else:
        folder = "inbox"

    return {
        "sender": record["from_addr"].lower(),
        "subject": subject,
        "folder": folder,
        "priority": priority,
        "is_spam": spam,
        "is_newsletter": newsletter,
        "is_actionable": actionable,
        "needs_reply": needs_reply,
        "has_deadline": bool(deadline),
        "deadline": deadline,
        "action_item": action_item,
    }


def render(record: dict[str, str]) -> str:
    lines = [
        f"From: {record['from_name']} <{record['from_addr']}>",
        f"To: {record['to']}",
        f"Subject: {record['subject']}",
        f"Date: {record['date']}",
    ]
    for name in ("message_id", "reply_to", "list_unsubscribe", "auth"):
        value = record.get(name, "")
        if value:
            header = {
                "message_id": "Message-ID",
                "reply_to": "Reply-To",
                "list_unsubscribe": "List-Unsubscribe",
                "auth": "Authentication-Results",
            }[name]
            lines.append(f"{header}: {value}")
    return "\n".join(lines) + "\n\n" + record["body"]


RECORDS: list[dict[str, str]] = [
    {
        "kind": "billing-invoice-normal",
        "from_name": "Ines Cardoso",
        "from_addr": "ines.cardoso@ledgerline.example",
        "to": "ap@northstartools.example",
        "subject": "Invoice INV-7742 for December storage",
        "date": "Mon, 14 Dec 2026 09:10:00 -0800",
        "message_id": "<INV-7742.11ab@ledgerline.example>",
        "body": (
            "Hi Accounts Payable,\n\n"
            "Please pay invoice INV-7742 for 2840.00 USD by 2027-01-05.\n\n"
            "Regards,\nInes Cardoso"
        ),
    },
    {
        "kind": "billing-invoice-overdue",
        "from_name": "Ledgerline Collections",
        "from_addr": "collections@ledgerline.example",
        "to": "finance@northstartools.example",
        "subject": "Second notice: invoice INV-7710 is past due",
        "date": "Tue, 15 Dec 2026 07:45:00 -0800",
        "message_id": "<INV-7710.4cd2@ledgerline.example>",
        "body": (
            "This is a second notice for invoice INV-7710 for 640.00 USD.\n\n"
            "Please remit payment by January 2, 2027.\n\n"
            "Collections, Ledgerline"
        ),
    },
    {
        "kind": "billing-renewal-approval",
        "from_name": "Verity Cloud Billing",
        "from_addr": "billing@veritycloud.example",
        "to": "it@northstartools.example",
        "subject": "Seat renewal for Verity Cloud workspace",
        "date": "Wed, 16 Dec 2026 12:30:00 -0800",
        "message_id": "<REN-9021.7ade@veritycloud.example>",
        "body": (
            "Your annual subscription renews for 4200.00 USD.\n\n"
            "Please approve the renewal by 2027-01-15 so the workspace keeps 40 seats.\n\n"
            "Verity Cloud Billing"
        ),
    },
    {
        "kind": "customer-outage-escalation",
        "from_name": "Marta Salas",
        "from_addr": "marta.salas@oakridge.example",
        "to": "support@northstartools.example",
        "subject": "Escalation: refrigeration telemetry outage at plant 2",
        "date": "Thu, 17 Dec 2026 05:20:00 -0800",
        "message_id": "<ESC-7712.9b10@oakridge.example>",
        "body": (
            "Our plant 2 refrigeration telemetry has been dark since 23:00.\n\n"
            "Please send an engineer before December 21, 2026, and confirm the visit window.\n\n"
            "Marta Salas\nOakridge Cold Storage"
        ),
    },
    {
        "kind": "customer-refund-complaint",
        "from_name": "Owen Castillo",
        "from_addr": "owen.castillo@bluewatermarine.example",
        "to": "orders@northstartools.example",
        "subject": "Complaint: our order arrived with two cracked housings",
        "date": "Fri, 18 Dec 2026 10:05:00 -0800",
        "message_id": "<CMP-3341.5f02@bluewatermarine.example>",
        "body": (
            "Our order 55120 arrived with two cracked housings.\n\n"
            "Please reply with a refund plan before December 23, 2026.\n\n"
            "Owen Castillo"
        ),
    },
    {
        "kind": "customer-ticket-evidence",
        "from_name": "Hana Barros",
        "from_addr": "hana.barros@summitrail.example",
        "to": "support@northstartools.example",
        "subject": "Ticket 9104: scanner drops frames after upgrade",
        "date": "Sat, 19 Dec 2026 14:12:00 -0800",
        "message_id": "<TKT-9104.62c8@summitrail.example>",
        "body": (
            "The bay scanner drops frames every few minutes since the upgrade.\n\n"
            "Please send us the frame logs from gateway GW-2 by 2026-12-29.\n\n"
            "Hana Barros"
        ),
    },
    {
        "kind": "newsletter-list-header",
        "from_name": "Ironclad Foundry News",
        "from_addr": "news@ironclad.example",
        "to": "ops@northstartools.example",
        "subject": "Ironclad quarterly: new castings and a plant tour",
        "date": "Sun, 20 Dec 2026 08:00:00 -0800",
        "list_unsubscribe": "<https://ironclad.example/leave>, <mailto:leave@ironclad.example>",
        "body": (
            "This quarter we added two casting lines and opened the plant tour schedule.\n\n"
            "Please reply if you want a tour slot in March 2027.\n\n"
            "Unsubscribe at any time."
        ),
    },
    {
        "kind": "newsletter-unsubscribe-word",
        "from_name": "Verdant Packaging Digest",
        "from_addr": "digest@verdantpackaging.example",
        "to": "purchasing@northstartools.example",
        "subject": "Verdant monthly: recycled tray pricing",
        "date": "Mon, 21 Dec 2026 09:30:00 -0800",
        "body": (
            "Recycled tray pricing held flat this month.\n\n"
            "Reply to this note for a sample pack.\n\n"
            "Unsubscribe from this list."
        ),
    },
    {
        "kind": "phishing-dmarc-fail",
        "from_name": "Northstar Payroll",
        "from_addr": "payroll@northstartools-pay.example",
        "to": "hr@northstartools.example",
        "subject": "Action required: confirm your password before payroll closes",
        "date": "Tue, 22 Dec 2026 01:40:00 -0800",
        "reply_to": "harvest@mail-drop-desk.example",
        "auth": "mx.northstartools.example; spf=pass dkim=none dmarc=fail",
        "body": (
            "Payroll closes in 12 hours and your direct deposit is on hold.\n\n"
            "Please click the portal link and confirm your password."
        ),
    },
    {
        "kind": "phishing-spf-fail",
        "from_name": "DocuSign Delivery",
        "from_addr": "no-reply@docusign-secure.example",
        "to": "legal@northstartools.example",
        "subject": "You have won a compliance review slot",
        "date": "Wed, 23 Dec 2026 03:05:00 -0800",
        "auth": "mx.northstartools.example; spf=fail dkim=none dmarc=none",
        "body": (
            "You have won a free compliance review. Claim your prize today.\n\n"
            "Please open the attachment to continue."
        ),
    },
    {
        "kind": "vendor-quote-approval",
        "from_name": "Ravi Menon",
        "from_addr": "ravi.menon@harborline.example",
        "to": "procurement@northstartools.example",
        "subject": "Quote QT-9180 for servo retrofit kits",
        "date": "Thu, 24 Dec 2026 11:15:00 -0800",
        "message_id": "<QT-9180.3a77@harborline.example>",
        "body": (
            "Attached is quote QT-9180 for twelve servo retrofit kits.\n\n"
            "Please reply with your approval before January 8, 2027 so we can hold the lead time.\n\n"
            "Ravi Menon"
        ),
    },
    {
        "kind": "vendor-po-ship",
        "from_name": "Sofia Duarte",
        "from_addr": "sofia.duarte@verdantpackaging.example",
        "to": "receiving@northstartools.example",
        "subject": "Purchase order PO-7033 confirmed",
        "date": "Fri, 25 Dec 2026 07:50:00 -0800",
        "message_id": "<PO-7033.55b1@verdantpackaging.example>",
        "body": (
            "Purchase order PO-7033 for 1800 trays is confirmed.\n\n"
            "Please ship the pallets to the Stone Quarry dock by 2027-01-12.\n\n"
            "Sofia Duarte"
        ),
    },
    {
        "kind": "vendor-backorder-window",
        "from_name": "Devon Mercer",
        "from_addr": "devon.mercer@lumenforge.example",
        "to": "purchasing@northstartools.example",
        "subject": "Backorder update on optical housings",
        "date": "Sat, 26 Dec 2026 13:00:00 -0800",
        "message_id": "<BO-2210.7c31@lumenforge.example>",
        "body": (
            "The optical housings are on backorder and the delivery window moved.\n\n"
            "Please confirm the revised delivery window by December 30, 2026.\n\n"
            "Devon Mercer"
        ),
    },
    {
        "kind": "vendor-signed-bol",
        "from_name": "Alicia Ferrer",
        "from_addr": "alicia.ferrer@crestline.example",
        "to": "logistics@northstartools.example",
        "subject": "Freight claim 88-441 needs a signed bill of lading",
        "date": "Sun, 27 Dec 2026 15:25:00 -0800",
        "message_id": "<FR-8844.1dd0@crestline.example>",
        "body": (
            "Freight claim 88-441 is open on our side.\n\n"
            "Please send back the signed bill of lading by 2027-01-06.\n\n"
            "Alicia Ferrer"
        ),
    },
    {
        "kind": "internal-meeting-invite",
        "from_name": "Miles Barrett",
        "from_addr": "miles.barrett@northstartools.example",
        "to": "dana.mercer@northstartools.example",
        "subject": "Invite: monthly safety walk on Friday",
        "date": "Mon, 28 Dec 2026 09:00:00 -0800",
        "body": (
            "Hi Dana,\n\n"
            "Please confirm you can join the monthly safety walk on Friday at 09:00.\n\n"
            "Thanks,\nMiles"
        ),
    },
    {
        "kind": "internal-fyi-notice",
        "from_name": "Keiko Yoo",
        "from_addr": "keiko.yoo@northstartools.example",
        "to": "all-staff@northstartools.example",
        "subject": "FYI: badge reader firmware push tonight",
        "date": "Tue, 29 Dec 2026 16:40:00 -0800",
        "body": (
            "The badge readers take a firmware push tonight between 22:00 and 23:00.\n\n"
            "No action needed. Badges keep working during the push."
        ),
    },
    {
        "kind": "internal-policy-review",
        "from_name": "Nadia Osei",
        "from_addr": "nadia.osei@northstartools.example",
        "to": "managers@northstartools.example",
        "subject": "Travel policy revision for review",
        "date": "Wed, 30 Dec 2026 10:10:00 -0800",
        "body": (
            "The travel policy revision is ready and it changes the hotel cap.\n\n"
            "Please review the attached revision and reply by 2027-01-09.\n\n"
            "Nadia Osei"
        ),
    },
    {
        "kind": "customer-double-charge",
        "from_name": "Tobias Kessler",
        "from_addr": "tobias.kessler@redwoodlabs.example",
        "to": "billing@northstartools.example",
        "subject": "Urgent: we were double charged on our order 55901",
        "date": "Thu, 31 Dec 2026 08:35:00 -0800",
        "message_id": "<DCH-5590.9e12@redwoodlabs.example>",
        "body": (
            "We were double charged on our order 55901 and finance flagged it.\n\n"
            "Please reply with the refund confirmation by January 5, 2027.\n\n"
            "Tobias Kessler"
        ),
    },
    {
        "kind": "billing-statement-ready",
        "from_name": "Harborline Statements",
        "from_addr": "statements@harborline.example",
        "to": "ap@northstartools.example",
        "subject": "Your December statement is ready",
        "date": "Fri, 01 Jan 2027 06:00:00 -0800",
        "message_id": "<STM-1201.4af6@harborline.example>",
        "body": (
            "Your December statement is ready. Your balance due is 1420.00 USD.\n\n"
            "Autopay runs on 2027-01-20 and no payment action is needed from you."
        ),
    },
    {
        "kind": "lease-renewal-deadline-no-ask",
        "from_name": "Greta Lindqvist",
        "from_addr": "greta.lindqvist@summitrail.example",
        "to": "facilities@northstartools.example",
        "subject": "Warehouse lease notice from Summit Rail",
        "date": "Sat, 02 Jan 2027 09:20:00 -0800",
        "message_id": "<LSE-6620.2b80@summitrail.example>",
        "body": (
            "The warehouse lease for bay 4 runs to June 2027.\n\n"
            "Notice of renewal is due before 2027-02-01 under the current terms."
        ),
    },
]


def build() -> list[dict]:
    rows = []
    for index, record in enumerate(RECORDS, start=1):
        rows.append(
            {
                "id": f"heldout-{index:02d}-{record['kind']}",
                "input": render(record),
                "expected": card(record),
            }
        )
    return rows


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    args = parser.parse_args()

    rows = build()
    if len(rows) < 15:
        raise SystemExit(f"need at least 15 heldout cases, built {len(rows)}")
    target = Path(args.out)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"wrote {len(rows)} cases to {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
