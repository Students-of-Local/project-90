#!/usr/bin/env python3
"""Deterministic heldout generator for the doc-find Project 90 skill.

It writes a fixed heldout corpus under `skills/doc-find/corpus/heldout`, then
computes every expected ranking with its own BM25-lite implementation over those
records. It never imports or runs the skill renderer or checker.
"""

from __future__ import annotations

import json
import math
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CORPUS = ROOT / "tests" / "fixtures" / "doc-find" / "heldout"
OUT = ROOT / "skills" / "doc-find" / "evals" / "heldout.jsonl"

STOPWORDS = frozenset(
    """
    a an and are as at be been but by for from had has have i if in into is it its
    me my not of on or our so than that the their them then there these they this
    to up us was we were what when where which who will with you your
    """.split()
)
TOKEN_RE = re.compile(r"[a-z0-9]+")
SYNONYMS = {
    "renewal": ["extension", "extend"],
    "cancel": ["terminate", "termination"],
    "cancellation": ["terminate", "termination"],
    "notice": ["notification", "inform"],
    "window": ["period", "days"],
    "payment": ["invoice", "remit"],
    "confidential": ["proprietary"],
}

DOCUMENTS: dict[str, str] = {
    "legal/master-services.md": (
        "# Master Services Agreement\n"
        "\n"
        "1. Term. The agreement starts on the effective date and runs for 24 months.\n"
        "2. Termination for convenience. Either party may end the agreement with 30 days written notice.\n"
        "3. Service credits. A missed target earns service credits on the next invoice.\n"
        "4. Insurance. The supplier keeps liability cover of two million dollars.\n"
    ),
    "legal/data-processing.md": (
        "# Data Processing Addendum\n"
        "\n"
        "1. Personal data. The processor handles personal data only on written instruction.\n"
        "2. Subprocessor. A new subprocessor needs thirty days prior notification.\n"
        "3. Confidential data. Confidential data stays encrypted at rest and in transit.\n"
        "4. Deletion. All records are deleted ninety days after the agreement ends.\n"
    ),
    "legal/annex/service-levels.md": (
        "# Service Levels Annex\n"
        "\n"
        "1. Uptime. The monthly uptime target is 99.9 percent.\n"
        "2. Service credits. A shortfall of one hour earns a five percent service credit.\n"
        "3. Reporting. The supplier sends a monthly report within five working days.\n"
        "4. Review. The parties hold a quarterly review of the metrics.\n"
    ),
    "legal/annex/security-addendum.md": (
        "# Security Addendum\n"
        "\n"
        "1. Encryption. Encryption is required for every backup and every export.\n"
        "2. Audit rights. The customer has audit rights once per calendar year.\n"
        "3. Incident notification. A security incident needs notification within 24 hours.\n"
        "4. Access. Access is limited to named staff with a business need.\n"
    ),
    "ops/onboarding.md": (
        "# Onboarding Guide\n"
        "\n"
        "- Day one: collect the laptop and meet the assigned buddy.\n"
        "- Week one: finish orientation and the security training module.\n"
        "- Week two: shadow a live support rotation.\n"
        "- Month one: agree on three goals with the manager.\n"
    ),
    "ops/incident-runbook.md": (
        "# Incident Runbook\n"
        "\n"
        "1. Page the on-call engineer as soon as a severity one alert fires.\n"
        "2. Open a shared channel and post the first status note.\n"
        "3. If the deploy caused it, start a rollback immediately.\n"
        "4. After recovery, write the timeline and the follow up actions.\n"
    ),
    "ops/vendor-list.md": (
        "# Vendor List\n"
        "\n"
        "- Acme Supply: office equipment, quarterly review in March.\n"
        "- Northwind Parts: spare components, quarterly review in June.\n"
        "- Blue Harbor: cleaning services, annual review in October.\n"
    ),
    "ops/archive/2024-postmortem.md": (
        "# 2024 Postmortem (Archive)\n"
        "\n"
        "- Root cause: an expired certificate on the gateway.\n"
        "- The vendor termination period of 20 days was too short for the finance team.\n"
        "- Impact: two hours of failed logins for the whole region.\n"
        "- Action items: add certificate expiry alerts and a rollback drill.\n"
    ),
    "misc/glossary.md": (
        "# Glossary\n"
        "\n"
        "- Term: a word with one agreed meaning in this handbook.\n"
        "- Acronym: a short form built from the first letters of a phrase.\n"
        "- Definition: the sentence that explains a term.\n"
    ),
    "misc/reading-list.md": (
        "# Reading List\n"
        "\n"
        "- Book: a short history of printing.\n"
        "- Essay: notes on slow software.\n"
        "- Recommended: anything by the same author.\n"
    ),
    "dup/onboarding-copy.md": (
        "# Onboarding Guide\n"
        "\n"
        "- Day one: collect the laptop and meet the assigned buddy.\n"
        "- Week one: finish orientation and the security training module.\n"
        "- Week two: shadow a live support rotation.\n"
        "- Month one: agree on three goals with the manager.\n"
    ),
    "contracts/supply-agreement.md": (
        "# Supply Agreement\n"
        "\n"
        "1. Delivery window. The delivery window is ten working days from the order.\n"
        "2. Late delivery. A late delivery earns a penalty of one percent per day.\n"
        "3. Payment. Payment is due within 45 days of the invoice date.\n"
        "4. Quality. The buyer may reject any batch that fails inspection.\n"
    ),
    "contracts/nda-template.md": (
        "# Non-Disclosure Agreement Template\n"
        "\n"
        "1. Confidential information. Confidential information must not be shared with third parties.\n"
        "2. Proprietary material. Proprietary material stays on approved systems.\n"
        "3. Duration. The duty of confidence lasts three years from signature.\n"
        "4. Return. All copies are returned or destroyed on request.\n"
    ),
    "notes/travel-policy.md": (
        "# Travel Policy\n"
        "\n"
        "- Airfare: book the lowest reasonable fare on the approved airline list.\n"
        "- Receipt: keep a receipt for every expense above twenty dollars.\n"
        "- Reimbursement: file the claim within 30 days of the trip.\n"
    ),
    "notes/expense-guide.md": (
        "# Expense Guide\n"
        "\n"
        "- Submit each receipt on the same day when possible.\n"
        "- The reimbursement deadline is the last day of the following month.\n"
        "- A missing receipt needs a short written note from the manager.\n"
    ),
    "people/handbook.md": (
        "# Team Handbook\n"
        "\n"
        "1. Working hours. Core hours are 10am to 3pm in the local timezone.\n"
        "2. Leave. Annual leave is 25 days plus public holidays.\n"
        "3. Conduct. Treat every colleague and customer with respect.\n"
        "4. Equipment. Report a lost laptop to the operations desk at once.\n"
    ),
}

CASES: list[tuple[str, str, str, int]] = [
    ("heldout-exact-phrase", "termination for convenience", "legal/*.md", 5),
    ("heldout-synonym-period", "cancellation period", "**/*.md", 5),
    ("heldout-no-hit", "volcanic telemetry", "**/*.md", 5),
    ("heldout-limit-three", "days", "**/*.md", 3),
    ("heldout-nested-archive", "root cause", "**/*.md", 5),
    ("heldout-duplicate-tie", "laptop buddy", "**/*.md", 5),
    ("heldout-case-punctuation", "ENCRYPTION, audit!", "legal/**/*.md", 5),
    ("heldout-glob-filter", "receipt", "notes/*.md", 5),
    ("heldout-delivery-window", "delivery window", "contracts/*.md", 5),
    ("heldout-synonym-payment", "payment schedule", "**/*.md", 5),
    ("heldout-no-hit-legal", "asteroid mining", "legal/*.md", 5),
    ("heldout-limit-one", "service credits", "legal/**/*.md", 1),
    ("heldout-action-items", "action items", "**/*.md", 5),
    ("heldout-confidential", "confidential information", "contracts/*.md", 5),
    ("heldout-reimbursement", "reimbursement deadline", "notes/*.md", 5),
    ("heldout-rollback", "rollback", "ops/*.md", 5),
    ("heldout-quarterly-review", "quarterly review", "ops/*.md", 5),
    ("heldout-nested-market", "service credit", "legal/annex/*.md", 5),
]


def content_terms(text: str) -> list[str]:
    return [
        tok
        for tok in TOKEN_RE.findall(text.lower())
        if len(tok) >= 2 and tok not in STOPWORDS
    ]


def expand(query: str) -> list[str]:
    terms = content_terms(query)
    for word in list(terms):
        for extra in SYNONYMS.get(word, []):
            if len(extra) >= 2 and extra not in terms:
                terms.append(extra)
    return terms


def glob_to_regex(pattern: str) -> re.Pattern[str]:
    out: list[str] = []
    i = 0
    while i < len(pattern):
        ch = pattern[i]
        if ch == "*":
            if pattern[i : i + 3] == "**/":
                out.append("(?:[^/]+/)*")
                i += 3
            elif pattern[i : i + 2] == "**":
                out.append(".*")
                i += 2
            else:
                out.append("[^/]*")
                i += 1
        elif ch == "?":
            out.append("[^/]")
            i += 1
        else:
            out.append(re.escape(ch))
            i += 1
    return re.compile("^" + "".join(out) + "$")


def search(query: str, pattern: str, limit: int) -> dict:
    rx = glob_to_regex(pattern)
    rels = sorted(rel for rel in DOCUMENTS if rx.match(rel))
    docs = [(rel, DOCUMENTS[rel].split("\n")) for rel in rels]
    total = len(docs)
    term_sets = [
        set().union(*(set(content_terms(line)) for line in lines))
        for _rel, lines in docs
    ]
    terms = expand(query)
    df = {term: sum(1 for bag in term_sets if term in bag) for term in terms}
    idf = {term: math.log(1.0 + total / (1.0 + df[term])) for term in terms}
    phrase = " ".join(content_terms(query))

    rows: list[tuple[float, str, int, str]] = []
    for rel, lines in docs:
        for number, line in enumerate(lines, start=1):
            tokens = content_terms(line)
            if not tokens:
                continue
            score = 0.0
            matched = False
            for term in sorted(terms):
                count = tokens.count(term)
                if count:
                    score += (1.0 + math.log(count)) * idf[term]
                    matched = True
            if not matched:
                continue
            if phrase and (" " + phrase + " ") in (" " + " ".join(tokens) + " "):
                score += 2.0
            rows.append((round(score, 6), rel, number, line))

    rows.sort(key=lambda row: (-row[0], row[1], row[2]))
    hits = [
        {"file": rel, "line": number, "score": score, "snippet": line}
        for score, rel, number, line in rows[:limit]
    ]
    return {"hits": hits, "searched": total, "query_terms": terms}


def main() -> int:
    for rel, body in DOCUMENTS.items():
        path = CORPUS / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body, encoding="utf-8")

    rows = []
    for case_id, query, pattern, limit in CASES:
        payload = {
            "root": str(CORPUS.resolve()),
            "query": query,
            "glob": pattern,
            "limit": limit,
        }
        rows.append(
            {
                "id": case_id,
                "input": json.dumps(payload, separators=(",", ":")),
                "expected": search(query, pattern, limit),
            }
        )

    OUT.write_text("\n".join(json.dumps(row) for row in rows) + "\n", encoding="utf-8")
    print(f"wrote {len(rows)} heldout cases to {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
