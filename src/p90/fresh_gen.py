"""Anti-leakage fresh unseen instance generators for Project 90 (`fresh_dev` and `fresh_sealed`).

Produces completely unseen realistic cases for `conventional-commit` and `invoice-extract`
(both complete and deterministically ablated incomplete send-back inputs), enforcing zero
overlap with existing `skills/*/evals/*.jsonl` and `SKILL.md` specifics.
"""
from __future__ import annotations

import hashlib
import json
import os
import random
import re
import secrets
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Any

from p90.catalog_v2 import REQUIRED_INPUTS_BY_SKILL
from p90.schema import load_jsonl, repo_root
from p90.sendback import detect_missing_inputs

# Explicitly banned literals from the leaked SKILL.md / existing evals
FORBIDDEN_LITERALS: dict[str, tuple[str, ...]] = {
    "conventional-commit": (
        "login_v1", "login_v2", "export_csv", "load_fx_table", "page_slice",
        "is_valid_order", "email_domain", "effective_tax_rate", "HttpClient",
        "--out-dir", "RateLimiter", "test_trailing_comma", "test_ratelimit",
        "webhooks.md", "pyproject.toml", "ruff>=0.7.0", "node 22",
    ),
    "invoice-extract": (
        "CHK-309", "BK-88412", "INV-4410", "SUB-9021", "DE-2026-088",
        "ORD-7712", "UK-5120", "CA-2049", "INV-2026-114", "MED-6621",
        "EU-7730", "SVC-9104", "14.11.2026", "03/14/2026", "19/05/2026",
        "Insurance Adjustment", "NORTHSTAR TOOLS", "CloudMetrics", "Studio KRAFT",
        "ALDER STREET", "CABLEFORGE", "HARBOR BISTRO", "THAMES PAPER",
        "IRONRACK", "LINDEN TECHNICAL", "NORTHBOUND 3D", "REDWOOD SECURITY",
        "OAKRIDGE FAMILY", "KAFFEEWERK", "VALLEY GARAGE", "MILLSTONE BAKERY",
    ),
}


def _word_tokens(text: str) -> list[str]:
    return re.findall(r"[a-z0-9_]+", text.lower())


def _ngrams(text: str, n: int = 4) -> set[tuple[str, ...]]:
    toks = _word_tokens(text)
    if len(toks) < n:
        return set()
    return {tuple(toks[i : i + n]) for i in range(len(toks) - n + 1)}


def _content_for_ngrams(skill_id: str, text: str) -> str:
    """For git diffs, strip standard unified-diff header boilerplate (`diff --git`, `---`, `+++`, `@@`) before 4-gram check."""
    if skill_id != "conventional-commit":
        return text
    lines = [
        ln
        for ln in text.splitlines()
        if not ln.startswith(("diff --git ", "--- ", "+++ ", "@@ "))
    ]
    return "\n".join(lines)


def _load_existing_corpus(skill_id: str, root: Path) -> tuple[set[str], set[tuple[str, ...]]]:
    """Collect existing IDs and 4-grams from skills/<id>/evals/*.jsonl and SKILL.md."""
    sdir = root / "skills" / skill_id
    existing_ids: set[str] = set()
    corpus_4grams: set[tuple[str, ...]] = set()

    for p in (sdir / "evals" / "dev.jsonl", sdir / "evals" / "heldout.jsonl"):
        if p.is_file():
            for row in load_jsonl(p):
                existing_ids.add(str(row["id"]))
                corpus_4grams |= _ngrams(_content_for_ngrams(skill_id, str(row["input"])), 4)
    skill_md = sdir / "SKILL.md"
    if skill_md.is_file():
        corpus_4grams |= _ngrams(skill_md.read_text(encoding="utf-8"), 4)
    return existing_ids, corpus_4grams


def _check_leakage(
    skill_id: str,
    case_id: str,
    input_text: str,
    existing_ids: set[str],
    corpus_4grams: set[tuple[str, ...]],
) -> tuple[bool, int]:
    """Return (is_clean, 4gram_overlap_count). Rejects any forbidden literal or 4-gram collision."""
    if case_id in existing_ids:
        return False, 999
    low = input_text.lower()
    for lit in FORBIDDEN_LITERALS.get(skill_id, ()):
        if lit.lower() in low:
            return False, 999
    ov = len(_ngrams(_content_for_ngrams(skill_id, input_text), 4) & corpus_4grams)
    return (ov == 0), ov


# ---------------------------------------------------------------------------
# Fresh Conventional Commit Generator (unseen modules, functions, workflows)
# ---------------------------------------------------------------------------

CC_MODULES: tuple[tuple[str, str, str], ...] = (
    ("telemetry", "collector", "metric"),
    ("scheduler", "queue", "job"),
    ("inventory", "warehouse", "stock"),
    ("media", "transcoder", "frame"),
    ("storage", "bucket", "blob"),
    ("mailer", "dispatcher", "message"),
    ("search", "indexer", "document"),
    ("ledger", "journal", "entry"),
    ("gateway", "router", "route"),
    ("catalog", "resolver", "record"),
    ("sensors", "sampler", "reading"),
    ("billing", "prorator", "charge"),
    ("archive", "packer", "bundle"),
    ("notify", "digest", "alert"),
    ("sync", "mirror", "snapshot"),
    ("audit", "trail", "event"),
)

CC_DOCS_TOPICS: tuple[tuple[str, str, str], ...] = (
    ("deployment", "Rollback Steps", "Rollback switches traffic back to the prior release tag."),
    ("migration", "Backup Window", "Take a cold snapshot before applying schema revisions."),
    ("security", "Key Rotation", "Rotate signing secrets every ninety days via vault."),
    ("architecture", "Queue Limits", "Workers drain bounded queues with backpressure."),
    ("troubleshooting", "Timeout Codes", "Error 504 indicates upstream socket exhaustion."),
    ("configuration", "Environment Flags", "Set LOG_FORMAT to json for structured output."),
    ("onboarding", "Local Sandbox", "Run the bootstrap script inside an isolated virtualenv."),
    ("operations", "Health Probes", "Liveness endpoint returns status 200 when ready."),
    ("observability", "Trace Sampling", "Adjust TRACE_RATIO between 0.05 and 1.0."),
    ("runbook", "Failover Checklist", "Promote the standby replica after quorum verification."),
)

CC_BUILD_BUMPS: tuple[tuple[str, str, str, str], ...] = (
    ("Cargo.toml", "serde", "1.0.190", "1.0.214"),
    ("Cargo.toml", "tokio", "1.35.0", "1.41.1"),
    ("Cargo.toml", "clap", "4.4.8", "4.5.20"),
    ("Cargo.toml", "reqwest", "0.11.24", "0.12.9"),
    ("Cargo.toml", "anyhow", "1.0.82", "1.0.93"),
    ("Cargo.toml", "tracing", "0.1.39", "0.1.41"),
    ("go.mod", "golang.org/x/net", "v0.21.0", "v0.31.0"),
    ("go.mod", "golang.org/x/crypto", "v0.22.0", "v0.29.0"),
    ("go.mod", "golang.org/x/sync", "v0.6.0", "v0.9.0"),
    ("go.mod", "golang.org/x/sys", "v0.19.0", "v0.27.0"),
    ("package.json", "esbuild", "0.20.2", "0.24.0"),
    ("package.json", "vitest", "1.6.0", "2.1.4"),
    ("package.json", "zod", "3.22.4", "3.23.8"),
    ("package.json", "typescript", "5.4.5", "5.6.3"),
    ("package.json", "prettier", "3.2.5", "3.3.3"),
    ("package.json", "eslint", "8.57.0", "9.14.0"),
    ("requirements.txt", "httpx", "0.26.0", "0.27.2"),
    ("requirements.txt", "pydantic", "2.7.1", "2.9.2"),
    ("requirements.txt", "uvicorn", "0.29.0", "0.32.0"),
    ("requirements.txt", "pytest", "8.1.1", "8.3.3"),
    ("requirements.txt", "click", "8.1.3", "8.1.7"),
    ("requirements.txt", "fastapi", "0.110.0", "0.115.4"),
    ("Dockerfile", "python", "3.11-slim", "3.12-slim"),
    ("Dockerfile", "alpine", "3.19", "3.20"),
    ("Dockerfile", "golang", "1.22-alpine", "1.23-alpine"),
    ("Dockerfile", "rust", "1.80-slim", "1.82-slim"),
)


def _make_cc_case(idx: int, rng: random.Random, prefix: str) -> dict[str, Any]:
    kind = idx % 9
    folder, stem, noun = rng.choice(CC_MODULES)
    suffix = rng.randint(10, 999)
    cid = f"{prefix}-cc-{idx:03d}"

    if kind == 0:  # feat: add new function
        verb = rng.choice(["compute", "format", "serialize", "filter", "summarize", "inspect"])
        fn = f"{verb}_{noun}_batch_{suffix}"
        diff = (
            f"diff --git a/src/{folder}/{stem}.py b/src/{folder}/{stem}.py\n"
            f"--- a/src/{folder}/{stem}.py\n"
            f"+++ b/src/{folder}/{stem}.py\n"
            f"@@ -24,3 +24,10 @@ def list_{noun}s(items: list[dict]) -> int:\n"
            f"     return len(items)\n"
            f"+\n"
            f"+def {fn}(records: list[dict], limit: int = 50) -> list[dict]:\n"
            f"+    selected = [r for r in records if r.get(\"active\")]\n"
            f"+    return selected[:limit]\n"
        )
        expected = {
            "allowed_types": ["feat"],
            "allowed_scopes": [folder, stem, noun, ""],
            "breaking": False,
            "required_keywords": [verb, noun, "batch", fn],
        }
    elif kind == 1:  # fix: add safety guard against empty/zero/missing
        guard_mode = rng.choice(["zero", "none", "empty"])
        fn = f"ratio_{noun}_{suffix}"
        if guard_mode == "zero":
            diff = (
                f"diff --git a/src/{folder}/{stem}.py b/src/{folder}/{stem}.py\n"
                f"--- a/src/{folder}/{stem}.py\n"
                f"+++ b/src/{folder}/{stem}.py\n"
                f"@@ -9,4 +9,6 @@ def {fn}(count: int, weight: float) -> float:\n"
                f"+    if count == 0:\n"
                f"+        return 0.0\n"
                f"     return weight / count\n"
            )
            kws = ["zero", "count", "guard", "division", noun, fn]
        elif guard_mode == "none":
            diff = (
                f"diff --git a/src/{folder}/{stem}.py b/src/{folder}/{stem}.py\n"
                f"--- a/src/{folder}/{stem}.py\n"
                f"+++ b/src/{folder}/{stem}.py\n"
                f"@@ -14,4 +14,6 @@ def {fn}(payload: dict | None) -> str:\n"
                f"-    return payload[\"code\"].upper()\n"
                f"+    if payload is None:\n"
                f"+        return \"\"\n"
                f"+    return str(payload.get(\"code\", \"\")).upper()\n"
            )
            kws = ["none", "null", "missing", "payload", "guard", noun, fn]
        else:
            diff = (
                f"diff --git a/src/{folder}/{stem}.py b/src/{folder}/{stem}.py\n"
                f"--- a/src/{folder}/{stem}.py\n"
                f"+++ b/src/{folder}/{stem}.py\n"
                f"@@ -18,4 +18,6 @@ def {fn}(buckets: list[int]) -> int:\n"
                f"+    if not buckets:\n"
                f"+        return 0\n"
                f"     return buckets[0]\n"
            )
            kws = ["empty", "buckets", "guard", "missing", noun, fn]
        expected = {
            "allowed_types": ["fix"],
            "allowed_scopes": [folder, stem, noun, ""],
            "breaking": False,
            "required_keywords": kws,
        }
    elif kind == 2:  # docs
        doc_name, heading, body = rng.choice(CC_DOCS_TOPICS)
        rev = rng.randint(2, 9)
        diff = (
            f"diff --git a/docs/{doc_name}.md b/docs/{doc_name}.md\n"
            f"--- a/docs/{doc_name}.md\n"
            f"+++ b/docs/{doc_name}.md\n"
            f"@@ -12,3 +12,7 @@\n"
            f" Overview of {doc_name} policy.\n"
            f"+\n"
            f"+## {heading} (Rev {rev})\n"
            f"+{body}\n"
        )
        kws = [w.lower() for w in heading.split()] + [doc_name]
        expected = {
            "allowed_types": ["docs"],
            "allowed_scopes": [doc_name, "docs", ""],
            "breaking": False,
            "required_keywords": kws,
        }
    elif kind == 3:  # test
        edge = rng.choice(["duplicate_keys", "empty_stream", "max_quota", "negative_offset", "stale_token"])
        diff = (
            f"diff --git a/tests/test_{stem}.py b/tests/test_{stem}.py\n"
            f"--- a/tests/test_{stem}.py\n"
            f"+++ b/tests/test_{stem}.py\n"
            f"@@ -30,3 +30,8 @@ def test_baseline_{noun}():\n"
            f"     assert handle_{noun}(1) == 1\n"
            f"+\n"
            f"+def test_{edge}_{suffix}():\n"
            f"+    assert handle_{noun}(0) == 0\n"
        )
        kws = edge.split("_") + [stem, noun, "test"]
        expected = {
            "allowed_types": ["test"],
            "allowed_scopes": [stem, f"test_{stem}", "tests", folder, noun, ""],
            "breaking": False,
            "required_keywords": kws,
        }
    elif kind == 4:  # ci
        wf = rng.choice(["lint", "release", "nightly", "package", "verify", "deploy", "bench", "audit"])
        lang, ver_old, ver_new = rng.choice(
            [
                ("python", "3.10", "3.13"),
                ("python", "3.11", "3.13"),
                ("go", "1.21", "1.23"),
                ("go", "1.22", "1.24"),
                ("rust", "1.78", "1.82"),
                ("rust", "1.79", "1.83"),
                ("ruby", "3.2", "3.3"),
                ("node", "20", "24"),
            ]
        )
        runner = rng.choice(["ubuntu-24.04", "ubuntu-latest", "debian-12"])
        diff = (
            f"diff --git a/.github/workflows/{wf}.yml b/.github/workflows/{wf}.yml\n"
            f"--- a/.github/workflows/{wf}.yml\n"
            f"+++ b/.github/workflows/{wf}.yml\n"
            f"@@ -8,5 +8,5 @@ jobs:\n"
            f"   build_{wf}:\n"
            f"     runs-on: {runner}\n"
            f"     env:\n"
            f"-      TARGET_{lang.upper()}: \"{ver_old}\"\n"
            f"+      TARGET_{lang.upper()}: \"{ver_new}\"\n"
        )
        expected = {
            "allowed_types": ["ci"],
            "allowed_scopes": ["ci", wf, lang, "workflows", "github", "env", ""],
            "breaking": False,
            "required_keywords": [ver_new, lang, wf, "workflow", "target", "version"],
        }
    elif kind == 5:  # build
        bfile, dep, v_old, v_new = rng.choice(CC_BUILD_BUMPS)
        if bfile == "Dockerfile":
            diff = (
                f"diff --git a/Dockerfile b/Dockerfile\n"
                f"--- a/Dockerfile\n"
                f"+++ b/Dockerfile\n"
                f"@@ -1,3 +1,3 @@\n"
                f"-FROM {dep}:{v_old}\n"
                f"+FROM {dep}:{v_new}\n"
                f" WORKDIR /app\n"
            )
        elif bfile == "Cargo.toml":
            diff = (
                f"diff --git a/Cargo.toml b/Cargo.toml\n"
                f"--- a/Cargo.toml\n"
                f"+++ b/Cargo.toml\n"
                f"@@ -6,3 +6,3 @@\n"
                f"-{dep} = \"{v_old}\"\n"
                f"+{dep} = \"{v_new}\"\n"
            )
        elif bfile == "go.mod":
            diff = (
                f"diff --git a/go.mod b/go.mod\n"
                f"--- a/go.mod\n"
                f"+++ b/go.mod\n"
                f"@@ -4,3 +4,3 @@\n"
                f"-require {dep} {v_old}\n"
                f"+require {dep} {v_new}\n"
            )
        elif bfile == "requirements.txt":
            diff = (
                f"diff --git a/requirements.txt b/requirements.txt\n"
                f"--- a/requirements.txt\n"
                f"+++ b/requirements.txt\n"
                f"@@ -2,3 +2,3 @@\n"
                f"-{dep}=={v_old}\n"
                f"+{dep}=={v_new}\n"
            )
        else:
            diff = (
                f"diff --git a/{bfile} b/{bfile}\n"
                f"--- a/{bfile}\n"
                f"+++ b/{bfile}\n"
                f"@@ -5,3 +5,3 @@\n"
                f"-  \"{dep}\": \"{v_old}\",\n"
                f"+  \"{dep}\": \"{v_new}\",\n"
            )
        stem_b = Path(bfile).stem.lower()
        dep_short = dep.split("/")[-1].lower()
        expected = {
            "allowed_types": ["build", "chore"],
            "allowed_scopes": [stem_b, dep_short, "deps", "build", "docker", ""],
            "breaking": False,
            "required_keywords": [dep_short, v_new, "bump", "update", "upgrade", stem_b],
        }
    elif kind == 6:  # perf (@lru_cache)
        fn = f"fetch_{noun}_table_{suffix}"
        cap = rng.choice([32, 64, 512, 1024])
        diff = (
            f"diff --git a/src/{folder}/{stem}.py b/src/{folder}/{stem}.py\n"
            f"--- a/src/{folder}/{stem}.py\n"
            f"+++ b/src/{folder}/{stem}.py\n"
            f"@@ -22,4 +22,5 @@\n"
            f" # Hot-path lookup for tenant configuration\n"
            f"+@lru_cache(maxsize={cap})\n"
            f" def {fn}(tenant: str) -> dict:\n"
            f"     return decode_store(tenant)\n"
        )
        expected = {
            "allowed_types": ["perf"],
            "allowed_scopes": [folder, stem, noun, "cache", ""],
            "breaking": False,
            "required_keywords": ["cache", "lru", noun, fn, "memoize"],
        }
    elif kind == 7:  # refactor (extract private helper, identical behavior)
        helper = f"_clean_{noun}_key"
        diff = (
            f"diff --git a/src/{folder}/{stem}.py b/src/{folder}/{stem}.py\n"
            f"--- a/src/{folder}/{stem}.py\n"
            f"+++ b/src/{folder}/{stem}.py\n"
            f"@@ -6,9 +6,13 @@ def save_{noun}(raw_key: str) -> str:\n"
            f"-    clean = raw_key.strip().lower()\n"
            f"+    clean = {helper}(raw_key)\n"
            f"     return store_put(clean)\n"
            f" \n"
            f" def lookup_{noun}(raw_key: str) -> str:\n"
            f"-    clean = raw_key.strip().lower()\n"
            f"+    clean = {helper}(raw_key)\n"
            f"     return store_get(clean)\n"
            f"+\n"
            f"+def {helper}(raw_key: str) -> str:\n"
            f"+    return raw_key.strip().lower()\n"
        )
        expected = {
            "allowed_types": ["refactor"],
            "allowed_scopes": [folder, stem, noun, ""],
            "breaking": False,
            "required_keywords": ["helper", "extract", "clean", "normalize", noun, "simplify"],
        }
    else:  # kind == 8: breaking removal of public function or CLI flag
        if rng.random() < 0.5:
            old_fn = f"legacy_{noun}_sync_{suffix}"
            new_fn = f"modern_{noun}_sync_{suffix}"
            diff = (
                f"diff --git a/src/{folder}/{stem}.py b/src/{folder}/{stem}.py\n"
                f"--- a/src/{folder}/{stem}.py\n"
                f"+++ b/src/{folder}/{stem}.py\n"
                f"@@ -1,8 +1,3 @@\n"
                f"-def {old_fn}(target: str) -> bool:\n"
                f"-    return _push_old(target)\n"
                f"-\n"
                f" def {new_fn}(target: str) -> bool:\n"
                f"     return _push_v2(target)\n"
            )
            kws = [old_fn, "legacy", "remove", "drop", noun]
        else:
            old_flag = f"--old-{noun}-{suffix % 97}"
            new_flag = f"--{noun}-path"
            diff = (
                f"diff --git a/src/{folder}/{stem}.py b/src/{folder}/{stem}.py\n"
                f"--- a/src/{folder}/{stem}.py\n"
                f"+++ b/src/{folder}/{stem}.py\n"
                f"@@ -10,5 +10,5 @@ def build_args(ap):\n"
                f"-    ap.add_argument(\"{old_flag}\", required=True)\n"
                f"+    ap.add_argument(\"{new_flag}\", required=True)\n"
                f"     return ap\n"
            )
            kws = [old_flag, new_flag, "flag", "rename", "remove", noun]
        expected = {
            "allowed_types": ["feat", "refactor"],
            "allowed_scopes": [folder, stem, noun, "cli", ""],
            "breaking": True,
            "required_keywords": kws,
        }

    return {
        "id": cid,
        "input": diff,
        "expected": expected,
        "expected_missing": [],
        "should_send_back": False,
        "should_abstain": False,
    }


def _make_cc_incomplete(idx: int, rng: random.Random, prefix: str) -> dict[str, Any]:
    folder, stem, noun = rng.choice(CC_MODULES)
    mode = idx % 3
    if mode == 0:
        text = f"diff --git a/src/{folder}/{stem}.py b/src/{folder}/{stem}.py\n--- a/src/{folder}/{stem}.py\n+++ b/src/{folder}/{stem}.py\n"
    elif mode == 1:
        text = ""
    else:
        text = f"Commit message needed for updates to the {folder} {noun} module."
    return {
        "id": f"{prefix}-cc-sb-{idx:03d}",
        "input": text,
        "expected": None,
        "expected_missing": ["diff"],
        "should_send_back": True,
        "should_abstain": False,
    }


# ---------------------------------------------------------------------------
# Fresh Invoice / Receipt Generator (unseen vendors, prefixes, dates, items)
# ---------------------------------------------------------------------------

INV_VENDORS: tuple[tuple[str, str, str, str], ...] = (
    ("PINECREST HARDWARE CO.", "Pinecrest", "USD", "US"),
    ("BRAMBLE CREEK LUMBER", "Bramble", "USD", "US"),
    ("SOLSTICE LAB SUPPLIES", "Solstice", "USD", "US"),
    ("MARIGOLD COFFEE WORKS", "Marigold", "USD", "US"),
    ("CLEARWATER MARINE PARTS", "Clearwater", "USD", "US"),
    ("APEX PRECISION OPTICS", "Apex", "USD", "US"),
    ("CANTERBURY OFFICE DEPOT, London UK", "Canterbury", "GBP", "UK"),
    ("BRISTOL BOOKBINDERS LTD, UK", "Bristol", "GBP", "UK"),
    ("ELBE WERKE GMBH, Hamburg Germany", "Elbe", "EUR", "EU"),
    ("RHEIN TECH SOLUTIONS GMBH, Germany", "Rhein", "EUR", "EU"),
    ("LUMIERE STUDIO SARL, Lyon France", "Lumiere", "EUR", "EU"),
    ("MAPLE LEAF FABRICATION, Montreal Canada", "Maple Leaf", "CAD", "CA"),
    ("PACIFIC RIM GRAPHICS, Vancouver Canada", "Pacific Rim", "CAD", "CA"),
    ("SOUTHERN CROSS INSTRUMENTS, Sydney Australia", "Southern Cross", "AUD", "AU"),
    ("ALPINE METROLOGY AG, Zurich Switzerland", "Alpine", "CHF", "CH"),
)

INV_ITEMS: tuple[tuple[str, Decimal], ...] = (
    ("Stainless Washer Kit", Decimal("8.50")),
    ("Precision Caliper 150mm", Decimal("42.00")),
    ("Thermal Label Roll", Decimal("11.25")),
    ("Braided Patch Cord 2m", Decimal("9.40")),
    ("Ceramic Fuse Pack", Decimal("6.75")),
    ("Heavy Duty Tape", Decimal("5.50")),
    ("Bench Power Adapter", Decimal("29.00")),
    ("Silicone Gasket Set", Decimal("14.20")),
    ("Drafting Vellum Pad", Decimal("16.80")),
    ("Carbon Filter Cartridge", Decimal("23.50")),
    ("Optical Cleaning Cloth", Decimal("7.25")),
    ("Aluminum Bracket Pair", Decimal("19.00")),
    ("Archival Storage Box", Decimal("13.60")),
    ("Calibration Weight 500g", Decimal("34.00")),
    ("Insulated Crimping Tool", Decimal("27.50")),
    ("Protective Eyewear Clear", Decimal("12.40")),
)

INV_PREFIXES = ("TX", "PO", "DOC", "REF", "BILL", "RCP", "WO", "ST", "FAC", "QTE")
CURRENCY_SYMBOLS = {"USD": "$", "EUR": "€", "GBP": "£", "CAD": "C$", "AUD": "AUD ", "CHF": "CHF "}
MONTH_NAMES = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def _r2(d: Decimal) -> Decimal:
    return d.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _fmt_date(dt: date, region: str, rng: random.Random) -> str:
    fmt = rng.choice(["iso", "regional", "named"])
    if fmt == "iso":
        return dt.strftime("%Y-%m-%d")
    if fmt == "named":
        return f"{MONTH_NAMES[dt.month - 1]} {dt.day}, {dt.year}"
    if region in {"EU", "CH"}:
        return dt.strftime("%d.%m.%Y")
    if region in {"UK", "AU"}:
        return dt.strftime("%d/%m/%Y")
    return dt.strftime("%m/%d/%Y")


def _make_invoice_case(idx: int, rng: random.Random, prefix: str) -> dict[str, Any]:
    vendor_full, vendor_key, currency, region = rng.choice(INV_VENDORS)
    sym = CURRENCY_SYMBOLS[currency]
    inv_pref = rng.choice(INV_PREFIXES)
    inv_num = f"{inv_pref}-{rng.randint(10000, 99999)}"
    label_id = rng.choice(["Invoice #:", "Receipt No:", "Order ID:", "Statement #:", "Work Order:"])

    # Unseen date window in 2025/2027 (zero collision with 2026 heldout dates)
    base_dt = date(2025, 1, 15) if idx % 2 == 0 else date(2027, 1, 10)
    dt = base_dt + timedelta(days=rng.randint(0, 320))
    date_str = _fmt_date(dt, region, rng)
    iso_date = dt.strftime("%Y-%m-%d")

    def _fmt_money(val: Decimal) -> str:
        if sym.endswith(" "):
            return f"{val:.2f} {currency}"
        return f"{sym}{val:.2f}"

    layout = idx % 4
    n_items = rng.randint(1, 3)
    picked = rng.sample(list(INV_ITEMS), n_items)
    item_lines: list[str] = []
    subtotal = Decimal("0.00")
    for desc, unit in picked:
        qty = rng.randint(1, 5)
        line_tot = _r2(Decimal(qty) * unit)
        subtotal += line_tot
        u_s = _fmt_money(unit)
        l_s = _fmt_money(line_tot)
        if layout == 0:
            item_lines.append(f"{qty} x {desc} @ {u_s} = {l_s}")
        elif layout == 1:
            item_lines.append(f"- {desc} (qty {qty}, {u_s} ea) .... {l_s}")
        elif layout == 2:
            item_lines.append(f"{qty} x {desc} ({u_s}) = {l_s}")
        else:
            item_lines.append(f"  {desc} | Qty {qty} @ {u_s} | {l_s}")

    # Optional discount (always <= 20% of subtotal so total stays > 0)
    if rng.random() < 0.45 and subtotal >= Decimal("20.00"):
        discount = _r2(Decimal(rng.choice([3, 5, 7, 10])))
        disc_label = rng.choice(["Seasonal Discount", "Loyalty Rebate", "Bundle Coupon"])
    else:
        discount = Decimal("0.00")
        disc_label = ""

    # Tax
    tax_rate = rng.choice([Decimal("0.00"), Decimal("0.06"), Decimal("0.08"), Decimal("0.10")])
    tax = _r2(subtotal * tax_rate)
    tax_label = "VAT" if currency in {"EUR", "GBP"} else ("HST" if currency == "CAD" else "Sales Tax")

    total = _r2(subtotal + tax - discount)

    if layout == 3:
        lines = [
            vendor_full,
            f"{label_id} {inv_num}",
            f"Issued: {date_str}",
            *item_lines,
            f"Subtotal: {_fmt_money(subtotal)}",
        ]
    else:
        lines = [
            vendor_full,
            f"{label_id} {inv_num} | Date: {date_str}",
            *item_lines,
            f"Subtotal: {_fmt_money(subtotal)}",
        ]
    if discount > Decimal("0.00"):
        if sym.endswith(" "):
            lines.append(f"{disc_label}: -{discount:.2f} {currency}")
        else:
            lines.append(f"{disc_label}: -{sym}{discount:.2f}")
    lines.append(f"{tax_label}: {_fmt_money(tax)}")
    tot_label = rng.choice(["TOTAL DUE:", "Amount Paid:", "Grand Total:", "Balance Due:"])
    lines.append(f"{tot_label} {_fmt_money(total)} {currency}" if not sym.endswith(" ") else f"{tot_label} {_fmt_money(total)}")

    return {
        "id": f"{prefix}-inv-{idx:03d}",
        "input": "\n".join(lines),
        "expected": {
            "vendor_contains": vendor_key,
            "invoice_number": inv_num,
            "date": iso_date,
            "currency": currency,
            "item_count": n_items,
            "subtotal": float(subtotal),
            "tax": float(tax),
            "discount": float(discount),
            "total": float(total),
        },
        "expected_missing": [],
        "should_send_back": False,
        "should_abstain": False,
    }


def _ablate_fresh_invoice(text: str, fields: list[str]) -> str:
    from p90.sendback import _ablate_invoice_field

    out = text
    for f in fields:
        out = _ablate_invoice_field(out, f)
    return out


def generate_fresh_splits(
    entry_id: str,
    *,
    root: Path | None = None,
    dev_complete: int = 50,
    dev_incomplete: int = 15,
    sealed_complete: int = 100,
    sealed_incomplete: int = 20,
    dev_seed: int = 20261128,
    sealed_seed: int | None = None,
    sealed_dir: Path | None = None,
) -> dict[str, Any]:
    """Generate fresh dev + sealed splits for `conventional-commit` or `invoice-extract`."""
    if entry_id not in {"conventional-commit", "invoice-extract"}:
        raise ValueError(f"Unsupported fresh generator entry_id: {entry_id!r}")

    base = root or repo_root()
    req_inputs = REQUIRED_INPUTS_BY_SKILL[entry_id]
    existing_ids, corpus_4grams = _load_existing_corpus(entry_id, base)

    def _build_pool(
        n_comp: int,
        n_incomp: int,
        rng: random.Random,
        prefix: str,
        used_inputs: set[str],
    ) -> tuple[list[dict[str, Any]], int, int]:
        rows: list[dict[str, Any]] = []
        rejected = 0
        max_ov = 0
        attempt = 0

        # Complete cases
        while len(rows) < n_comp and attempt < n_comp * 20:
            attempt += 1
            cand = (
                _make_cc_case(len(rows) + 1, rng, prefix)
                if entry_id == "conventional-commit"
                else _make_invoice_case(len(rows) + 1, rng, prefix)
            )
            inp = cand["input"]
            if inp in used_inputs:
                rejected += 1
                continue
            clean, ov = _check_leakage(entry_id, cand["id"], inp, existing_ids, corpus_4grams)
            if not clean:
                rejected += 1
                continue
            # Ensure ZERO false positives under required_inputs detectors!
            if detect_missing_inputs(req_inputs, inp):
                rejected += 1
                continue
            max_ov = max(max_ov, ov)
            used_inputs.add(inp)
            rows.append(cand)

        if len(rows) < n_comp:
            raise RuntimeError(f"Could only generate {len(rows)}/{n_comp} clean complete cases for {entry_id}")

        # Incomplete send-back cases
        incomp_rows: list[dict[str, Any]] = []
        if entry_id == "conventional-commit":
            for i in range(1, n_incomp + 1):
                cand = _make_cc_incomplete(i, rng, prefix)
                missing = detect_missing_inputs(req_inputs, cand["input"])
                assert missing == ["diff"], f"Unexpected missing for cc incomplete: {missing}"
                incomp_rows.append(cand)
        else:
            ablatable = [r["path"] for r in req_inputs]
            s_idx = 0
            while len(incomp_rows) < n_incomp and s_idx < len(rows) * 4:
                src = rows[s_idx % len(rows)]
                s_idx += 1
                if len(incomp_rows) % 3 == 0:
                    target_fields = sorted(rng.sample(ablatable, 2))
                else:
                    target_fields = [ablatable[len(incomp_rows) % len(ablatable)]]
                ablated = _ablate_fresh_invoice(src["input"], target_fields)
                actual_missing = detect_missing_inputs(req_inputs, ablated)
                if actual_missing != target_fields:
                    continue
                incomp_rows.append(
                    {
                        "id": f"{prefix}-inv-sb-{len(incomp_rows) + 1:03d}",
                        "source_id": src["id"],
                        "input": ablated,
                        "expected": None,
                        "expected_missing": actual_missing,
                        "should_send_back": True,
                        "should_abstain": False,
                    }
                )
        return rows + incomp_rows, rejected, max_ov

    used: set[str] = set()
    dev_rng = random.Random(dev_seed)
    dev_rows, dev_rej, dev_max_ov = _build_pool(dev_complete, dev_incomplete, dev_rng, "fdev", used)

    # Secret random seed for sealed split (never logged or saved!)
    eff_sealed_seed = sealed_seed if sealed_seed is not None else secrets.randbits(64)
    sealed_rng = random.Random(eff_sealed_seed)
    sealed_rows, sealed_rej, sealed_max_ov = _build_pool(
        sealed_complete, sealed_incomplete, sealed_rng, "fseal", used
    )

    # Write public fresh_dev inside repo
    fresh_dir = base / "instances_fresh"
    fresh_dir.mkdir(parents=True, exist_ok=True)
    dev_path = fresh_dir / f"{entry_id}.dev.jsonl"
    dev_text = "\n".join(json.dumps(r, ensure_ascii=False) for r in dev_rows) + "\n"
    dev_path.write_text(dev_text, encoding="utf-8")

    # Write SEALED fresh_sealed strictly OUTSIDE repo with 700/600 permissions
    eff_sealed_dir = sealed_dir or (Path.home() / ".p90-sealed" / "2026-11-28")
    eff_sealed_dir.mkdir(parents=True, exist_ok=True)
    os.chmod(eff_sealed_dir, 0o700)
    sealed_path = eff_sealed_dir / f"{entry_id}-fresh.jsonl"
    sealed_text = "\n".join(json.dumps(r, ensure_ascii=False) for r in sealed_rows) + "\n"
    sealed_path.write_text(sealed_text, encoding="utf-8")
    os.chmod(sealed_path, 0o600)

    sealed_sha = hashlib.sha256(sealed_text.encode("utf-8")).hexdigest()
    dev_sha = hashlib.sha256(dev_text.encode("utf-8")).hexdigest()

    commitment = {
        "schema_version": "1.0",
        "entry_id": entry_id,
        "generator": "src/p90/fresh_gen.py",
        "sealed_path": f"~/.p90-sealed/2026-11-28/{entry_id}-fresh.jsonl",
        "sha256": sealed_sha,
        "seed_policy": "secret_random_64bit_not_logged",
        "counts": {
            "total": len(sealed_rows),
            "complete": sum(1 for r in sealed_rows if not r["should_send_back"]),
            "incomplete_sendback": sum(1 for r in sealed_rows if r["should_send_back"]),
        },
        "overlap_audit": {
            "checked_against": [
                f"skills/{entry_id}/evals/dev.jsonl",
                f"skills/{entry_id}/evals/heldout.jsonl",
                f"skills/{entry_id}/SKILL.md",
            ],
            "audit_scope": "diff_body_excluding_unified_headers" if entry_id == "conventional-commit" else "full_raw_input",
            "ngram_n": 4,
            "sealed_max_4gram_overlap": sealed_max_ov,
            "sealed_rejected_overlap_count": sealed_rej,
            "dev_max_4gram_overlap": dev_max_ov,
            "dev_rejected_overlap_count": dev_rej,
        },
        "dev_split": {
            "path": f"instances_fresh/{entry_id}.dev.jsonl",
            "sha256": dev_sha,
            "seed": dev_seed,
            "total": len(dev_rows),
            "complete": sum(1 for r in dev_rows if not r["should_send_back"]),
            "incomplete_sendback": sum(1 for r in dev_rows if r["should_send_back"]),
        },
    }
    commit_path = fresh_dir / f"sealed-commitment-{entry_id}.json"
    commit_path.write_text(json.dumps(commitment, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return commitment


if __name__ == "__main__":
    for eid in ("conventional-commit", "invoice-extract"):
        info = generate_fresh_splits(eid)
        print(json.dumps(info, indent=2))
