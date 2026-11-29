#!/usr/bin/env python3
"""Deterministic seeded adversarial eval generator for the branch-name-gen Project 90 skill.

Generates:
  - skills/branch-name-gen/evals/dev.jsonl     (seed=1001, 12 cases across 3 tiers)
  - skills/branch-name-gen/evals/heldout.jsonl (seed=9001, 12 strictly disjoint cases across 3 tiers)
"""
from __future__ import annotations

import argparse
import json
import random
import re
import unicodedata
from pathlib import Path
from typing import Any

MAX_BRANCH_LEN = 64

TYPE_ALIASES: dict[str, str] = {
    "feat": "feat",
    "feature": "feat",
    "enhancement": "feat",
    "story": "feat",
    "fix": "fix",
    "bug": "fix",
    "bugfix": "fix",
    "defect": "fix",
    "hotfix": "hotfix",
    "docs": "docs",
    "documentation": "docs",
    "refactor": "refactor",
    "refactoring": "refactor",
    "test": "test",
    "tests": "test",
    "qa": "test",
    "chore": "chore",
    "deps": "chore",
    "maintenance": "chore",
}

UNICODE_TRANSLIT: dict[str, str] = {
    "ß": "ss",
    "ẞ": "ss",
    "ø": "o",
    "Ø": "o",
    "æ": "ae",
    "Æ": "ae",
    "œ": "oe",
    "Œ": "oe",
    "ł": "l",
    "Ł": "l",
    "đ": "d",
    "Đ": "d",
    "ð": "d",
    "Ð": "d",
    "þ": "th",
    "Þ": "th",
}

SKILL_MD_RESERVED_TOKENS = {
    "alp",
    "zeb",
    "319",
    "104",
    "91",
    "62",
    "77",
    "jordan",
    "patel",
    "morgan",
    "chen",
    "webhook",
    "signature",
    "verification",
    "middleware",
    "sidebar",
    "collapse",
    "facade",
    "menu",
    "freeze",
    "cafe",
    "locale",
    "precedence",
    "profile",
}

DEV_POOL: dict[str, Any] = {
    "prefixes": ("ENG", "PAY", "CORE", "WEB", "API", "OPS", "AUTH", "BILL", "SYNC", "DATA"),
    "names": ("Alex Rivera", "Priya Nair", "Samira Haddad", "Hannah Kim", "Noah Carter", "Maya Lin"),
    "orgs": ("Acme Logistics", "Northwind Freight"),
    "domains": ("acme-logistics.example", "freight.example.com"),
    "channels": ("#eng-triage", "#payments-oncall"),
    "paths": ("src/billing/ledger.py", "apps/checkout/cart.tsx"),
    "distractors": ("CORE-105", "PAY-112", "AUTH-119", "AUTH-126", "DATA-133"),
    "tier3_specs": (
        {
            "id": "dev-t3-comp-01",
            "ticket_id": "BILL-164",
            "raw_id_forms": ("BILL-164", "BILL_164", "[BILL-164]"),
            "type": "fix",
            "raw_type_forms": ("Bug", "Defect", "bugfix", "fix"),
            "title": "Resolve negative balance rounding error",
            "subsystem": "ledger-calc",
            "override": None,
        },
        {
            "id": "dev-t3-comp-02",
            "ticket_id": "SYNC-293",
            "raw_id_forms": ("SYNC-293", "SYNC_293", "[SYNC-293]"),
            "type": "feat",
            "raw_type_forms": ("Feature", "Enhancement", "Story", "feat"),
            "title": "Stream incremental warehouse cursor updates",
            "subsystem": "ingest-pipe",
            "override": None,
        },
        {
            "id": "dev-t3-comp-03",
            "ticket_id": "DATA-382",
            "raw_id_forms": ("DATA-133", "DATA_133"),
            "type": "refactor",
            "raw_type_forms": ("Chore", "Maintenance"),
            "title": "Clean old CSV parsers",
            "subsystem": "csv-loader",
            "override": {
                "ticket_id": "DATA-382",
                "type": "refactor",
                "type_phrase": "refactor",
                "title": "Consolidate CSV schema validation helpers",
            },
        },
        {
            "id": "dev-t3-comp-04",
            "ticket_id": "AUTH-449",
            "raw_id_forms": ("AUTH-449", "AUTH_449", "[AUTH-449]"),
            "type": "test",
            "raw_type_forms": ("Test", "QA", "Tests", "test"),
            "title": "Verify SAML assertion replay protection",
            "subsystem": "sso-guard",
            "override": None,
        },
    ),
}

HELDOUT_POOL: dict[str, Any] = {
    "prefixes": ("PLAT", "SHIP", "VAULT", "FLUX", "MESH", "LUMEN", "PULSE", "GRID", "CRON", "CART"),
    "names": ("Elena Gomez", "Marcus Vance", "Nadia Kowalski", "Tariq Mansour", "Clara Jensen", "Victor Solis"),
    "orgs": ("Beacon Harbor", "Summit Parcel"),
    "domains": ("beaconharbor.example", "parcel-ops.example.org"),
    "channels": ("#platform-alerts", "#release-ops"),
    "paths": ("services/dispatch/router.go", "packages/ui/modal.svelte"),
    "distractors": ("MESH-504", "SHIP-511", "GRID-522", "GRID-529", "GRID-535"),
    "tier3_specs": (
        {
            "id": "heldout-t3-comp-01",
            "ticket_id": "FLUX-592",
            "raw_id_forms": ("FLUX-592", "FLUX_592", "[FLUX-592]"),
            "type": "feat",
            "raw_type_forms": ("Feature", "Enhancement", "Story", "feat"),
            "title": "Emit Prometheus histogram metrics for backlog lag",
            "subsystem": "telemetry-sink",
            "override": None,
        },
        {
            "id": "heldout-t3-comp-02",
            "ticket_id": "MESH-637",
            "raw_id_forms": ("MESH-637", "MESH_637", "[MESH-637]"),
            "type": "fix",
            "raw_type_forms": ("Bug", "Defect", "bugfix", "fix"),
            "title": "Eliminate deadlock during graceful gRPC drain",
            "subsystem": "rpc-server",
            "override": None,
        },
        {
            "id": "heldout-t3-comp-03",
            "ticket_id": "GRID-788",
            "raw_id_forms": ("GRID-535", "GRID_535"),
            "type": "docs",
            "raw_type_forms": ("Chore", "Maintenance"),
            "title": "Archive legacy cert notes",
            "subsystem": "pki-portal",
            "override": {
                "ticket_id": "GRID-788",
                "type": "docs",
                "type_phrase": "docs",
                "title": "Publish mutual TLS onboarding runbook",
            },
        },
        {
            "id": "heldout-t3-comp-04",
            "ticket_id": "CART-845",
            "raw_id_forms": ("CART-845", "CART_845", "[CART-845]"),
            "type": "hotfix",
            "raw_type_forms": ("Hotfix", "hotfix"),
            "title": "Block invalid promo voucher stacking",
            "subsystem": "promo-engine",
            "override": None,
        },
    ),
}


def _ascii_fold(text: str) -> str:
    for src, dst in UNICODE_TRANSLIT.items():
        text = text.replace(src, dst)
    decomposed = unicodedata.normalize("NFKD", text)
    folded = "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")
    return re.sub(r"['\u2018\u2019\u02bc\u02bb]", "", folded)


def canonical_branch(branch_type: str, ticket_id: str, title: str) -> str:
    norm_type = TYPE_ALIASES[branch_type.strip().lower()]
    tid = ticket_id.strip().lstrip("#").strip()
    tid = re.sub(r"^(?:ticket|issue|id)(?:\s*[:#]\s*|\s+)#?(\d+)$", r"\1", tid, flags=re.I)
    norm_tid = re.sub(r"[^a-z0-9]+", "-", _ascii_fold(tid).lower()).strip("-")

    clean_title = title.strip().strip('"').strip("'").rstrip(".!?;:")
    clean_title = re.sub(r"^\[[^\]]+\]\s*", "", clean_title).strip()
    slug = re.sub(r"[^a-z0-9]+", "-", _ascii_fold(clean_title).lower()).strip("-")

    prefix = f"{norm_type}/{norm_tid}"
    max_slug_len = MAX_BRANCH_LEN - len(prefix) - 1
    if len(slug) > max_slug_len:
        parts = [p for p in slug.split("-") if p]
        kept: list[str] = []
        cur = 0
        for part in parts:
            add = len(part) if not kept else len(part) + 1
            if cur + add <= max_slug_len:
                kept.append(part)
                cur += add
            else:
                break
        slug = "-".join(kept) if kept else parts[0][:max_slug_len].rstrip("-")
    return f"{prefix}-{slug}"


def _build_tier1_and_tier2(split: str) -> list[dict[str, Any]]:
    if split == "dev":
        return [
            {
                "id": "dev-t1-jira-feat",
                "input": (
                    "[JIRA] Project: Acme Logistics | Key: ENG_204\n"
                    "Type: Enhancement | Priority: High | Assignee: Alex Rivera\n"
                    "Summary:   **Add OAuth2 PKCE token refresh**\n"
                    "Sprint: 2026-W47 | Channel: #eng-triage\n"
                    "Notes: Requested by security review at acme-logistics.example."
                ),
                "card": {"type": "feat", "ticket_id": "ENG_204", "title": "Add OAuth2 PKCE token refresh"},
            },
            {
                "id": "dev-t1-github-fix",
                "input": (
                    "Issue #147 opened by Priya Nair\n"
                    "Labels: bug, backend\n"
                    "Title: [BUG] Handle empty JSON array in invoice parser.\n"
                    "Comment: Reproduces in src/billing/ledger.py when line items are omitted."
                ),
                "card": {"type": "fix", "ticket_id": "147", "title": "Handle empty JSON array in invoice parser"},
            },
            {
                "id": "dev-t1-linear-docs",
                "input": (
                    "Linear Ticket: API-312\n"
                    "Team: Northwind Freight | Kind: Documentation | Estimate: 2 pts\n"
                    'Title: "Document rate limit headers for batch endpoints"\n'
                    "Reporter: Samira Haddad"
                ),
                "card": {"type": "docs", "ticket_id": "API-312", "title": "Document rate limit headers for batch endpoints"},
            },
            {
                "id": "dev-t1-slack-chore",
                "input": (
                    "#eng-triage | Hannah Kim [09:14 AM]:\n"
                    "Ticket: OPS-189\n"
                    "Category: Chore\n"
                    "Subject: Bump PostgreSQL driver to v16.4\n"
                    "Context: Keep freight.example.com container image synced before release."
                ),
                "card": {"type": "chore", "ticket_id": "OPS-189", "title": "Bump PostgreSQL driver to v16.4"},
            },
            {
                "id": "dev-t2-override-all",
                "input": (
                    "Draft Ticket: PAY-112 | Type: Feature\n"
                    "Title: Add batching buffer\n"
                    "Reporter: Noah Carter | Channel: #payments-oncall\n"
                    "Update from Noah Carter: Actually change type to hotfix, move ticket ID to PAY-231, "
                    "and set title to Halt duplicate settlement payout."
                ),
                "card": {"type": "hotfix", "ticket_id": "PAY-231", "title": "Halt duplicate settlement payout"},
            },
            {
                "id": "dev-t2-unicode-apostrophe",
                "input": (
                    "Ticket Key: WEB-415\n"
                    "Type: Feature | Milestone: Q4\n"
                    'Title: "Support naïve résumé & Ångström parser for user\'s upload"\n'
                    "Owner: Maya Lin"
                ),
                "card": {
                    "type": "feat",
                    "ticket_id": "WEB-415",
                    "title": "Support naïve résumé & Ångström parser for user's upload",
                },
            },
            {
                "id": "dev-t2-long-boundary",
                "input": (
                    "Key: CORE-278\n"
                    "Labels: refactor\n"
                    "Milestone: (none) | Parent Epic: — | Sprint: (empty)\n"
                    "Summary: Refactor distributed shard lock acquisition across multi region failover replicas"
                ),
                "card": {
                    "type": "refactor",
                    "ticket_id": "CORE-278",
                    "title": "Refactor distributed shard lock acquisition across multi region failover replicas",
                },
            },
            {
                "id": "dev-t2-distractors-numeric",
                "input": (
                    "Blocks: AUTH-119 | Duplicate of: AUTH-126 | Parent Epic: CORE-105\n"
                    "Active Ticket: #356 | Type: Test\n"
                    "Title: Add JWT expiry boundary unit tests\n"
                    "Reviewer: Maya Lin | File: apps/checkout/cart.tsx"
                ),
                "card": {"type": "test", "ticket_id": "356", "title": "Add JWT expiry boundary unit tests"},
            },
        ]

    return [
        {
            "id": "heldout-t1-jira-feat",
            "input": (
                "[JIRA] Project: Beacon Harbor | Key: PLAT_518\n"
                "Type: Enhancement | Priority: Medium | Assignee: Elena Gomez\n"
                "Summary:   **Enable dynamic bandwidth throttling per tenant**\n"
                "Sprint: 2026-W48 | Channel: #platform-alerts\n"
                "Notes: Requested for multi-tenant isolation on beaconharbor.example."
            ),
            "card": {"type": "feat", "ticket_id": "PLAT_518", "title": "Enable dynamic bandwidth throttling per tenant"},
        },
        {
            "id": "heldout-t1-github-fix",
            "input": (
                "Issue #642 opened by Marcus Vance\n"
                "Labels: defect, routing\n"
                "Title: [Defect] Repair stale cache invalidation on reconnect.\n"
                "Comment: Observed in services/dispatch/router.go during node restart."
            ),
            "card": {"type": "fix", "ticket_id": "642", "title": "Repair stale cache invalidation on reconnect"},
        },
        {
            "id": "heldout-t1-linear-refactor",
            "input": (
                "Linear Ticket: VAULT-705\n"
                "Team: Summit Parcel | Kind: Refactoring | Estimate: 3 pts\n"
                'Title: "Extract key rotation scheduler service"\n'
                "Reporter: Nadia Kowalski"
            ),
            "card": {"type": "refactor", "ticket_id": "VAULT-705", "title": "Extract key rotation scheduler service"},
        },
        {
            "id": "heldout-t1-slack-test",
            "input": (
                "#release-ops | Tariq Mansour [16:40 UTC]:\n"
                "Ticket: CRON-813\n"
                "Category: QA Tests\n"
                "Subject: Cover DST clock transition scheduling cases\n"
                "Context: Run against parcel-ops.example.org timezone matrix."
            ),
            "card": {"type": "test", "ticket_id": "CRON-813", "title": "Cover DST clock transition scheduling cases"},
        },
        {
            "id": "heldout-t2-override-all",
            "input": (
                "Draft Ticket: SHIP-511 | Type: Chore\n"
                "Title: Update carrier table\n"
                "Reporter: Clara Jensen | Channel: #release-ops\n"
                "Correction from Clara Jensen: Actually change type to fix, update ticket ID to SHIP-559, "
                "and set title to Prevent dropped customs declaration fields."
            ),
            "card": {"type": "fix", "ticket_id": "SHIP-559", "title": "Prevent dropped customs declaration fields"},
        },
        {
            "id": "heldout-t2-unicode-apostrophe",
            "input": (
                "Ticket Key: LUMEN-684\n"
                "Type: Documentation | Milestone: Q1\n"
                'Title: "Write Düsseldorf Straße & Søren\'s crème route guide"\n'
                "Owner: Victor Solis"
            ),
            "card": {
                "type": "docs",
                "ticket_id": "LUMEN-684",
                "title": "Write Düsseldorf Straße & Søren's crème route guide",
            },
        },
        {
            "id": "heldout-t2-long-boundary",
            "input": (
                "Key: PULSE-741\n"
                "Labels: hotfix\n"
                "Assignee: (unassigned) | Sprint: none | Blockers: —\n"
                "Summary: Mitigate cascading circuit breaker failure across edge ingress clusters"
            ),
            "card": {
                "type": "hotfix",
                "ticket_id": "PULSE-741",
                "title": "Mitigate cascading circuit breaker failure across edge ingress clusters",
            },
        },
        {
            "id": "heldout-t2-distractors-numeric",
            "input": (
                "Related: GRID-522 | Supersedes: GRID-529 | Parent: MESH-504\n"
                "Active Ticket: #866 | Type: Chore\n"
                "Title: Upgrade Alpine base image in worker Dockerfile\n"
                "Reviewer: Victor Solis | File: packages/ui/modal.svelte"
            ),
            "card": {"type": "chore", "ticket_id": "866", "title": "Upgrade Alpine base image in worker Dockerfile"},
        },
    ]


def _build_tier3(split: str, rng: random.Random) -> list[dict[str, Any]]:
    pool = DEV_POOL if split == "dev" else HELDOUT_POOL
    specs = list(pool["tier3_specs"])
    id_labels = ("Ticket Key", "Issue ID", "Tracker Key", "Ticket")
    type_labels = ("Type", "Kind", "Category", "Label")
    title_labels = ("Title", "Summary", "Subject", "Issue Title")
    delimiters = (": ", " = ", " -> ", " | ")
    wrappers = ("email", "slack", "log", "webhook")

    rng.shuffle(specs)
    out: list[dict[str, Any]] = []
    for idx, spec in enumerate(specs):
        raw_id = rng.choice(spec["raw_id_forms"])
        raw_type = rng.choice(spec["raw_type_forms"])
        reporter = rng.choice(pool["names"])
        channel = rng.choice(pool["channels"])
        org = rng.choice(pool["orgs"])
        domain = rng.choice(pool["domains"])
        path = rng.choice(pool["paths"])
        distractor = rng.choice(pool["distractors"])

        lines = [
            f"{rng.choice(id_labels)}{rng.choice(delimiters)}{raw_id}",
            f"{rng.choice(type_labels)}{rng.choice(delimiters)}{raw_type}",
            f"{rng.choice(title_labels)}{rng.choice(delimiters)}{spec['title']}",
            f"Component: {spec['subsystem']} | File: {path}",
            f"Related: {distractor} | Reporter: {reporter}",
        ]
        rng.shuffle(lines)

        wrapper = wrappers[idx % len(wrappers)]
        if wrapper == "email":
            header = f"From: {reporter} <triage@{domain}>\nSubject: [{org}] Triage Intake\n---"
            footer = "---\nEnd of forwarded message"
        elif wrapper == "slack":
            header = f"[{channel}] {reporter} [14:{10 + idx}:05Z]:"
            footer = f"Thread note: track under {org} release board."
        elif wrapper == "log":
            header = f"[2026-11-18T11:2{idx}:00Z] [TRIAGE] org={org} source={domain}"
            footer = "[TRIAGE] awaiting branch creation"
        else:
            header = f">> INTAKE EVENT | org={org} | channel={channel}"
            footer = ">> END EVENT"

        body_parts = [header, *lines, footer]
        ov = spec["override"]
        if ov is not None:
            body_parts.append(
                f"Update from {reporter}: Actually change type to {ov['type_phrase']}, "
                f"move ticket ID to {ov['ticket_id']}, and set title to {ov['title']}."
            )
            final_card = {
                "type": ov["type"],
                "ticket_id": ov["ticket_id"],
                "title": ov["title"],
            }
        else:
            final_card = {
                "type": spec["type"],
                "ticket_id": raw_id,
                "title": spec["title"],
            }

        out.append(
            {
                "id": spec["id"],
                "input": "\n".join(body_parts),
                "card": final_card,
            }
        )
    return out


def generate_entries(split: str) -> list[dict[str, Any]]:
    if split not in {"dev", "heldout"}:
        raise ValueError(f"Unsupported split: {split!r}")
    seed = 1001 if split == "dev" else 9001
    rng = random.Random(seed)
    items = _build_tier1_and_tier2(split) + _build_tier3(split, rng)
    entries: list[dict[str, Any]] = []
    for item in items:
        card = item["card"]
        expected = canonical_branch(card["type"], card["ticket_id"], card["title"])
        entries.append(
            {
                "id": item["id"],
                "input": item["input"],
                "expected": expected,
                "card": card,
            }
        )
    return entries


def generate_cases(split: str) -> list[dict[str, Any]]:
    return [
        {"id": e["id"], "input": e["input"], "expected": e["expected"]}
        for e in generate_entries(split)
    ]


def generate_golden_cards(split: str) -> list[dict[str, Any]]:
    return [{"id": e["id"], "card": e["card"]} for e in generate_entries(split)]


def write_splits(repo_root: Path | None = None) -> tuple[Path, Path]:
    root = repo_root or Path(__file__).resolve().parents[2]
    evals_dir = root / "skills" / "branch-name-gen" / "evals"
    evals_dir.mkdir(parents=True, exist_ok=True)
    dev_path = evals_dir / "dev.jsonl"
    heldout_path = evals_dir / "heldout.jsonl"

    dev_lines = [json.dumps(c, ensure_ascii=False) for c in generate_cases("dev")]
    heldout_lines = [json.dumps(c, ensure_ascii=False) for c in generate_cases("heldout")]
    dev_path.write_text("\n".join(dev_lines) + "\n", encoding="utf-8")
    heldout_path.write_text("\n".join(heldout_lines) + "\n", encoding="utf-8")
    return dev_path, heldout_path


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true", help="Write dev.jsonl and heldout.jsonl")
    args = ap.parse_args()
    if args.write:
        dev_path, heldout_path = write_splits()
        print(f"Wrote 12 dev cases -> {dev_path}")
        print(f"Wrote 12 heldout cases -> {heldout_path}")
        return 0
    dev_cases = generate_cases("dev")
    print(f"Generated {len(dev_cases)} dev cases (dry run; pass --write to save)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
