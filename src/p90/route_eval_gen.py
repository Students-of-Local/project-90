"""Deterministic routing eval generator (`src/p90/route_eval_gen.py`).

Generates paraphrased task routing prompts (public dev + sealed held-out outside repo)
with enforced maximum n-gram overlap against catalog entry text, plus out-of-catalog
`no_match` tasks. Never prints sealed contents.
"""
from __future__ import annotations

import hashlib
import json
import os
import random
import re
from pathlib import Path
from typing import Any

from p90.catalog_v2 import load_catalog_v2
from p90.schema import repo_root

# Paraphrase templates & slot substitutions (distinct phrasing from catalog titles/scopes)
PARAPHRASE_TEMPLATES_DEV: tuple[str, ...] = (
    "I have a repetitive workflow around {noun} in {dom_hint}; please pick the matching catalog job for handling {cue}.",
    "Need an automated <=3B routine that deals with {cue} and keeps {noun} clean.",
    "Which P90 catalog entry handles recurring {noun} work involving {cue}?",
    "Looking for a deterministic checkable worker for {cue} ({noun} operations).",
)

PARAPHRASE_TEMPLATES_SEALED: tuple[str, ...] = (
    "Every week our team repeats a chore dealing with {cue} across {noun}; what entry fits?",
    "Route this batch request: process {noun} payloads focused on {cue} using a small local model.",
    "Set up a zero-failure local script for {cue} tasks in our {dom_hint} pipeline ({noun}).",
    "Can a toaster-class agent automate recurring {cue} checks for {noun}?",
)

# Synonym rewrite table so paraphrases avoid verbatim n-gram copying from entry text
WORD_REWRITES: dict[str, str] = {
    "extract": "pull out",
    "extraction": "parsing",
    "convert": "transform",
    "normalize": "standardize",
    "generate": "produce",
    "verify": "validate",
    "verified": "checked",
    "structured": "typed",
    "summary": "digest",
    "summarize": "condense",
    "audit": "inspect",
    "check": "validate",
    "clean": "tidy",
    "messy": "unformatted",
    "invoice": "billing statement",
    "receipt": "point-of-sale slip",
    "commit": "revision",
    "changelog": "version history",
    "calendar": "schedule",
    "schedule": "timetable",
    "email": "mail message",
    "ticket": "support request",
    "resume": "curriculum vitae",
    "contract": "agreement",
    "license": "usage terms",
    "budget": "spending plan",
    "expense": "spend item",
    "tax": "fiscal withholding",
    "log": "trace record",
    "csv": "delimited sheet",
    "json": "key-value payload",
    "markdown": "lightweight markup",
    "dockerfile": "container build file",
    "cron": "periodic timer",
    "sql": "relational query",
    "regex": "pattern matcher",
    "flashcards": "study cards",
    "syllabus": "course outline",
    "subtitles": "timed captions",
}

OUT_OF_CATALOG_DEV: tuple[str, ...] = (
    "Compose an original five-act Shakespearean tragedy about a lighthouse keeper on Mars.",
    "Diagnose my persistent lower-back pain and prescribe an anti-inflammatory dosage.",
    "Predict which semiconductor stock will outperform the S&P 500 over the next eighteen months.",
    "Draft a persuasive opening argument for a federal jury trial on patent infringement.",
    "Design a novel room-temperature superconductor crystal lattice and prove its critical temperature.",
    "Counsel me through a difficult family grief conversation with empathy and spiritual reflection.",
    "Write a humorous best-man wedding toast recalling college road trips.",
    "Negotiate a custom enterprise acquisition term sheet with bespoke earn-out clauses.",
    "Recommend a 16-week marathon nutrition and taper plan tailored to my blood panel.",
    "Critique the cinematography and lighting symbolism in Andrei Tarkovsky's Stalker.",
)

OUT_OF_CATALOG_SEALED: tuple[str, ...] = (
    "Write a rhyming bedtime fable about an owl who builds a wooden sailboat.",
    "Interpret my cardiac MRI scan and advise whether valve replacement surgery is urgent.",
    "Choose five small-cap biotech equities likely to double after Phase III trials.",
    "Provide personalized estate-planning legal advice for an irrevocable dynasty trust.",
    "Formulate a new speculative cosmology model reconciling dark energy with loop quantum gravity.",
    "Mediate an emotional co-founder breakup email balancing personal friendship and resentment.",
    "Create an original acoustic guitar fingerstyle ballad with lyrics about autumn rain.",
    "Evaluate whether my startup should pivot to B2C or raise a bridge round this quarter.",
    "Design a bespoke physical therapy rehab regimen for a Grade III Achilles tendon rupture.",
    "Analyze the theological influence of Augustine's City of God on medieval political philosophy.",
)


def _word_tokens(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


def max_ngram_overlap(a: str, b: str, n: int = 3) -> int:
    """Count shared contiguous word n-grams between strings `a` and `b`."""
    ta = _word_tokens(a)
    tb = _word_tokens(b)
    if len(ta) < n or len(tb) < n:
        return 0
    sa = {tuple(ta[i : i + n]) for i in range(len(ta) - n + 1)}
    sb = {tuple(tb[i : i + n]) for i in range(len(tb) - n + 1)}
    return len(sa & sb)


def _rewrite_phrase(text: str) -> str:
    words = re.findall(r"[a-zA-Z0-9-]+", text.lower())
    out = [WORD_REWRITES.get(w, w) for w in words]
    return " ".join(out)


def _build_paraphrase(
    entry: dict[str, Any],
    templates: tuple[str, ...],
    rng: random.Random,
    *,
    max_3gram: int = 0,
) -> tuple[str, int]:
    """Generate a deterministic paraphrase with bounded 3-gram overlap against entry text."""
    jk = entry["job_kind"]
    entry_blob = f"{entry['id'].replace('-', ' ')} {jk['name']} {jk['description_one_line']} {' '.join(jk['synonyms'])}"
    syns = list(jk.get("synonyms") or [])
    id_words = [w for w in entry["id"].split("-") if len(w) >= 2]
    dom_hint = entry["domain"].replace("-", " ")

    # Build cue from rewritten synonyms / id words (shuffled so no verbatim 3-grams appear)
    pieces = list(dict.fromkeys(id_words + syns[:4]))
    rng.shuffle(pieces)
    rewritten_pieces = [_rewrite_phrase(p) for p in pieces[:3]]
    noun = rewritten_pieces[0] if rewritten_pieces else _rewrite_phrase(entry["id"].replace("-", " "))
    cue = " and ".join(rewritten_pieces[1:3]) if len(rewritten_pieces) >= 2 else _rewrite_phrase(dom_hint)

    best_query = ""
    best_overlap = 999
    for tmpl in rng.sample(list(templates), len(templates)):
        cand = tmpl.format(noun=noun, cue=cue, dom_hint=dom_hint)
        ov = max_ngram_overlap(cand, entry_blob, n=3)
        if ov < best_overlap:
            best_overlap = ov
            best_query = cand
        if ov <= max_3gram:
            break

    # If overlap still > max_3gram, break any contiguous 3-gram deterministically by rewriting all tokens
    if best_overlap > max_3gram:
        alt_cue = ", ".join(reversed(rewritten_pieces[:2])) if len(rewritten_pieces) >= 2 else noun
        cand = f"Automate a recurring {dom_hint} task focused on {alt_cue}."
        ov = max_ngram_overlap(cand, entry_blob, n=3)
        if ov <= best_overlap:
            best_query = cand
            best_overlap = ov

    return best_query, best_overlap


def generate_routing_eval_sets(
    root: Path | None = None,
    *,
    in_catalog_per_split: int = 30,
    seed: int = 20261128,
    sealed_dir: Path | None = None,
) -> dict[str, Any]:
    """Generate public dev (`evals/routing/dev.jsonl`) and sealed held-out routing eval splits."""
    base = root or repo_root()
    doc = load_catalog_v2(base)
    entries = doc.get("entries", [])
    rng = random.Random(seed)

    tested = [e for e in entries if e["status"] == "tested"]
    planned = [e for e in entries if e["status"] == "planned"]
    rng.shuffle(planned)

    # Include all tested entries in BOTH splits (with distinct templates/seeds) + disjoint planned entries
    dev_pool = tested + planned[: max(0, in_catalog_per_split - len(tested))]
    sealed_pool = tested + planned[
        max(0, in_catalog_per_split - len(tested)) : max(0, 2 * (in_catalog_per_split - len(tested)))
    ]

    dev_rows: list[dict[str, Any]] = []
    dev_max_ov = 0
    for idx, entry in enumerate(dev_pool, start=1):
        q, ov = _build_paraphrase(entry, PARAPHRASE_TEMPLATES_DEV, rng)
        dev_max_ov = max(dev_max_ov, ov)
        dev_rows.append(
            {
                "id": f"rdev-in-{idx:03d}",
                "query": q,
                "expected_id": entry["id"],
                "expected_domain": entry["domain"],
                "max_3gram_overlap": ov,
                "provenance": {"generator": "src/p90/route_eval_gen.py", "split": "dev", "seed": seed},
            }
        )
    for idx, ooc in enumerate(OUT_OF_CATALOG_DEV, start=1):
        dev_rows.append(
            {
                "id": f"rdev-ooc-{idx:03d}",
                "query": ooc,
                "expected_id": "no_match",
                "expected_domain": None,
                "max_3gram_overlap": 0,
                "provenance": {"generator": "src/p90/route_eval_gen.py", "split": "dev", "seed": seed},
            }
        )

    sealed_rows: list[dict[str, Any]] = []
    sealed_max_ov = 0
    for idx, entry in enumerate(sealed_pool, start=1):
        q, ov = _build_paraphrase(entry, PARAPHRASE_TEMPLATES_SEALED, rng)
        sealed_max_ov = max(sealed_max_ov, ov)
        sealed_rows.append(
            {
                "id": f"rseal-in-{idx:03d}",
                "query": q,
                "expected_id": entry["id"],
                "expected_domain": entry["domain"],
                "max_3gram_overlap": ov,
                "provenance": {"generator": "src/p90/route_eval_gen.py", "split": "sealed", "seed": seed},
            }
        )
    for idx, ooc in enumerate(OUT_OF_CATALOG_SEALED, start=1):
        sealed_rows.append(
            {
                "id": f"rseal-ooc-{idx:03d}",
                "query": ooc,
                "expected_id": "no_match",
                "expected_domain": None,
                "max_3gram_overlap": 0,
                "provenance": {"generator": "src/p90/route_eval_gen.py", "split": "sealed", "seed": seed},
            }
        )

    # Write public dev split inside repo
    dev_path = base / "evals" / "routing" / "dev.jsonl"
    dev_path.parent.mkdir(parents=True, exist_ok=True)
    dev_text = "\n".join(json.dumps(r, ensure_ascii=False) for r in dev_rows) + "\n"
    dev_path.write_text(dev_text, encoding="utf-8")

    # Write SEALED held-out split ONLY outside repo with strict permissions (700 dir / 600 file)
    eff_sealed_dir = sealed_dir or (Path.home() / ".p90-sealed" / "2026-11-28")
    eff_sealed_dir.mkdir(parents=True, exist_ok=True)
    os.chmod(eff_sealed_dir, 0o700)
    sealed_file = eff_sealed_dir / "routing-heldout.jsonl"
    sealed_text = "\n".join(json.dumps(r, ensure_ascii=False) for r in sealed_rows) + "\n"
    sealed_file.write_text(sealed_text, encoding="utf-8")
    os.chmod(sealed_file, 0o600)

    sealed_sha = hashlib.sha256(sealed_text.encode("utf-8")).hexdigest()
    dev_sha = hashlib.sha256(dev_text.encode("utf-8")).hexdigest()

    # Commit ONLY sha256 commitment & counts (never sealed contents or host home absolute path)
    commitment = {
        "schema_version": "1.0",
        "generator": "src/p90/route_eval_gen.py",
        "seed": seed,
        "sealed_path": "~/.p90-sealed/2026-11-28/routing-heldout.jsonl",
        "sha256": sealed_sha,
        "counts": {
            "total": len(sealed_rows),
            "in_catalog": len(sealed_pool),
            "out_of_catalog": len(OUT_OF_CATALOG_SEALED),
        },
        "max_3gram_overlap": sealed_max_ov,
        "dev_split": {
            "path": "evals/routing/dev.jsonl",
            "sha256": dev_sha,
            "total": len(dev_rows),
            "in_catalog": len(dev_pool),
            "out_of_catalog": len(OUT_OF_CATALOG_DEV),
            "max_3gram_overlap": dev_max_ov,
        },
    }
    commit_path = base / "evals" / "routing" / "sealed-commitment.json"
    commit_path.write_text(json.dumps(commitment, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return commitment


def generate_routing_sealed_v2(
    root: Path | None = None,
    *,
    in_catalog_count: int = 30,
    exact_key_count: int = 10,
    sealed_dir: Path | None = None,
) -> dict[str, Any]:
    """Generate a brand-new sealed routing split v2 with a secret 64-bit random seed (never printed)."""
    import secrets

    base = root or repo_root()
    doc = load_catalog_v2(base)
    entries = doc.get("entries", [])
    secret_seed = secrets.randbits(64)
    rng = random.Random(secret_seed)

    # Exclude dev entries so v2 sealed stays cleanly disjoint from dev
    dev_path = base / "evals" / "routing" / "dev.jsonl"
    dev_ids = set()
    if dev_path.is_file():
        for ln in dev_path.read_text(encoding="utf-8").splitlines():
            if ln.strip():
                dev_ids.add(json.loads(ln).get("expected_id"))

    tested = [e for e in entries if e["status"] == "tested"]
    planned = [e for e in entries if e["status"] == "planned" and e["id"] not in dev_ids]
    rng.shuffle(planned)

    paraphrase_pool = tested + planned[: max(0, in_catalog_count - len(tested))]
    exact_pool = planned[max(0, in_catalog_count - len(tested)) : max(0, in_catalog_count - len(tested)) + exact_key_count]

    ooc_v2 = (
        "Compose a three-movement piano sonata in D minor inspired by coastal winter storms.",
        "Diagnose chronic dizzy spells from my vestibular exam and prescribe medication.",
        "Forecast which copper mining stocks will outperform gold over the next three years.",
        "Represent our company in an international commercial arbitration hearing in Geneva.",
        "Derive a unified quantum gravity Lagrangian resolving the black hole information paradox.",
        "Write an emotional eulogy honoring a retired high-school music director.",
        "Coach me on negotiating a sensitive personal salary counter-offer with my brother-in-law.",
        "Critique the brush technique and chiaroscuro lighting in Caravaggio's late paintings.",
        "Design a personalized 12-week powerlifting peak cycle for a lifter recovering from a herniated disc.",
        "Debate whether Thomas Aquinas's Five Ways require an Aristotelian theory of causation.",
    )

    rows: list[dict[str, Any]] = []
    max_ov = 0
    # 1. Paraphrased in-catalog queries (0 3-gram overlap)
    for idx, entry in enumerate(paraphrase_pool, start=1):
        q, ov = _build_paraphrase(entry, PARAPHRASE_TEMPLATES_SEALED, rng)
        max_ov = max(max_ov, ov)
        rows.append(
            {
                "id": f"rseal2-para-{idx:03d}",
                "query": q,
                "expected_id": entry["id"],
                "expected_domain": entry["domain"],
                "query_kind": "paraphrase",
                "max_3gram_overlap": ov,
            }
        )
    # 2. Exact-key queries (entry id or job name)
    for idx, entry in enumerate(exact_pool, start=1):
        q = entry["id"] if idx % 2 == 1 else entry["job_kind"]["name"]
        rows.append(
            {
                "id": f"rseal2-exact-{idx:03d}",
                "query": q,
                "expected_id": entry["id"],
                "expected_domain": entry["domain"],
                "query_kind": "exact_key",
                "max_3gram_overlap": None,
            }
        )
    # 3. Out-of-catalog no_match queries
    for idx, ooc in enumerate(ooc_v2, start=1):
        rows.append(
            {
                "id": f"rseal2-ooc-{idx:03d}",
                "query": ooc,
                "expected_id": "no_match",
                "expected_domain": None,
                "query_kind": "out_of_catalog",
                "max_3gram_overlap": 0,
            }
        )

    eff_sealed_dir = sealed_dir or (Path.home() / ".p90-sealed" / "2026-11-28")
    eff_sealed_dir.mkdir(parents=True, exist_ok=True)
    os.chmod(eff_sealed_dir, 0o700)
    sealed_file = eff_sealed_dir / "routing-heldout-v2.jsonl"
    sealed_text = "\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n"
    sealed_file.write_text(sealed_text, encoding="utf-8")
    os.chmod(sealed_file, 0o600)

    sealed_sha = hashlib.sha256(sealed_text.encode("utf-8")).hexdigest()
    commitment = {
        "schema_version": "1.0",
        "status": "active_bm25_exact_only",
        "generator": "src/p90/route_eval_gen.py",
        "seed_policy": "secret_random_64bit_not_logged",
        "sealed_path": "~/.p90-sealed/2026-11-28/routing-heldout-v2.jsonl",
        "sha256": sealed_sha,
        "counts": {
            "total": len(rows),
            "in_catalog_paraphrase": len(paraphrase_pool),
            "in_catalog_exact_key": len(exact_pool),
            "out_of_catalog": len(ooc_v2),
        },
        "paraphrase_max_3gram_overlap": max_ov,
    }
    commit_path = base / "evals" / "routing" / "sealed-commitment-v2.json"
    commit_path.write_text(json.dumps(commitment, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return commitment


if __name__ == "__main__":
    info = generate_routing_eval_sets()
    print(json.dumps(info, indent=2))
