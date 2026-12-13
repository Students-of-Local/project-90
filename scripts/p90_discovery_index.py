#!/usr/bin/env python3
"""P90 v4 constant-budget discovery engine: four meta-tools over one portable SQLite file.

Why this exists
---------------
Exposing 60 to 1,000 skills to a 1.7B-3B model destroys selection accuracy and burns the
context window. This module exposes exactly four constant meta-tools instead:

    p90_search_skills(query, domain=None, top_k=5)
    p90_pull_skill(skill_id)
    p90_run_skill(skill_id, input_payload, dry_run=True)
    p90_verify_output(skill_id, input_payload, output_payload)

Every tool is a plain function (importable by MCP, OMP, Pi, OpenCode, T3 Code) and a CLI
subcommand, so a harness only has to register four tools once and never again per skill.

Retrieval
---------
One SQLite file holds a Toollery-style Intent Manual index (EMNLP 2026): the skill spec alone
misses user phrasing, so each document also carries natural-language example utterances,
trigger keywords and a bounded slice of the verified procedure. Four lexical recall lists are
fused with Reciprocal Rank Fusion (k=60), the recipe from the v4 master pack:

  * ``skills_fts``         BM25 over title / trigger keywords / utterances / description / spec
                           (porter unicode61, field weights 0/4/3/2.5/1/1) on the exact query.
  * ``skills_fts`` (again) the same BM25 with a small uniform synonym expansion, at lower weight.
  * ``skills_intent_fts``  BM25 over the utterance-only intent manual (porter), user phrasing.
  * ``skills_trigram_fts`` trigram substring matching for morphology, typos and hyphenated
                           tokens that porter stemming misses.

The fused candidate order is then re-ranked by a transparent lexical model: IDF-weighted field
coverage (squared IDF, so a rare term such as "psi", "1099" or "SUMIFS" outranks a verb half the
corpus repeats) plus adjacent-token bigrams, an exact-name bonus, a file-extension constraint,
and the RRF score as a breadth tie-breaker. Every indexed document is scored on that model, not
just the FTS candidates, so a common-word OR query cannot drop the one skill that owns the rare
term. Suggesting a skill that is only a blueprint or registry placeholder stays possible but is
weighted below a real runnable skill.

No embeddings, no daemons, no network: stdlib ``sqlite3`` with FTS5 only. Negative triggers
are stored but NEVER indexed as positive text, exactly as the master pack requires; they are
shown only on the returned candidate cards so the selector can reject a mismatch.

Integrity
---------
Every built skill carries a deterministic bundle digest (``sha256`` over the sorted
``"<relpath>\\0<file sha256>\\n"`` records of the bundle). ``p90_pull_skill`` recomputes that
digest and re-runs the Stage 1 ``p90 scan --strict`` gate before handing back a skill
procedure, and the same digest is published in the Agent Skills Discovery Index v0.2.0 file at
``site/.well-known/agent-skills/index.json``.

CLI
---
    python3 scripts/p90_discovery_index.py --build-index
    python3 scripts/p90_discovery_index.py --build-well-known
    python3 scripts/p90_discovery_index.py search "convert 3000 psi to bar" --top-k 5
    python3 scripts/p90_discovery_index.py pull unit-dim-convert
    python3 scripts/p90_discovery_index.py run unit-dim-convert --input-json '{...}'
    python3 scripts/p90_discovery_index.py verify unit-dim-convert --input-json '{...}' --output-json '{...}'
    python3 scripts/p90_discovery_index.py call p90_search_skills --args '{"query": "..."}'
    python3 scripts/p90_discovery_index.py mcp        # stdio MCP server exposing exactly 4 tools
    python3 scripts/p90_discovery_index.py stats

Environment: ``P90_INDEX_DB`` (index path), ``P90_CACHE_DIR`` (pull cache), ``P90_ROOT``
(checkout override). Stdlib only, Python 3.11+.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib
import json
import math
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Sequence

__all__ = [
    "ENGINE_VERSION",
    "SCHEMA_VERSION",
    "TOOL_SPECS",
    "build_index",
    "build_well_known",
    "bundle_digest",
    "dispatch_tool",
    "estimate_tokens",
    "index_stats",
    "p90_pull_skill",
    "p90_run_skill",
    "p90_search_skills",
    "p90_verify_output",
    "source_fingerprint",
]

ENGINE_VERSION = "4.0.0"
SCHEMA_VERSION = "0.2.0"  # Agent Skills Discovery Index schema this file emits
INDEX_SCHEMA_VERSION = 4
REGISTRY = "Students-of-Local/project-90"
RAW_BASE = f"https://raw.githubusercontent.com/{REGISTRY}/main"
WELL_KNOWN_REL = Path("site/.well-known/agent-skills/index.json")
MASTER_PACK_REL = Path("research/P90-MASTER-PACK-V4.json")

INDEX_ENV = "P90_INDEX_DB"
CACHE_ENV = "P90_CACHE_DIR"
ROOT_ENV = "P90_ROOT"

DEFAULT_TOP_K = 5
MAX_TOP_K = 6
RRF_K = 60
MAX_CARD_TOKENS = 100
SPEC_SLICE_CHARS = 1200
MAX_QUERY_TOKENS = 16
MAX_PREVIEW_CHARS = 1200
MAX_INPUT_BYTES = 64 * 1024
RUN_TIMEOUT_S = 60.0
SKILL_CARD_TOKEN_BUDGET = 1200
MCP_PROTOCOL_VERSION = "2024-11-05"

# Fused-rank weights by tier: an executable skill should beat a blueprint-only placeholder
# when the two are close, because only the built one can actually be pulled and run.
TIER_WEIGHT = {"built": 1.0, "planned": 0.85}

SKILL_ID_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
SKIP_DIR_NAMES = {
    "__pycache__",
    "node_modules",
    ".git",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
}
SKIP_FILE_SUFFIXES = (".pyc", ".pyo")

FTS_COLUMN_WEIGHTS = (
    0.0,
    4.0,
    3.0,
    2.5,
    1.0,
    1.0,
)  # unit_id(UNINDEXED), title, keywords, utterances, description, spec
INTENT_COLUMN_WEIGHTS = (0.0, 1.0)

GENERIC_CONTAINER_TOKENS = frozenset(
    {"file", "files", "document", "documents", "doc", "docs"}
)

STOPWORDS = frozenset(
    """
    a an and are as at be been but by can could do does for from had has have how i if in into is it
    its me my need of on or our please should so that the their then there these this to us was we
    were what when where which who will with would you your make makes made give show get got one
    someone any some like
    """.split()
)

# General, non-query-specific query expansion. Natural phrasing ("clean up a messy csv") rarely
# repeats the vocabulary a skill author used ("normalize"), so a small synonym table is normal IR
# practice and is applied uniformly to every query.
SYNONYMS: dict[str, tuple[str, ...]] = {
    "clean": ("normalize", "cleanup", "repair"),
    "cleanup": ("normalize", "clean"),
    "tidy": ("normalize", "clean"),
    "fix": ("repair", "validate", "normalize"),
    "check": ("validate", "verify", "audit"),
    "verify": ("validate", "check"),
    "pull": ("extract", "parse"),
    "grab": ("extract",),
    "extract": ("parse", "pull"),
    "convert": ("conversion", "transform", "change"),
    "transform": ("convert", "conversion"),
    "translate": ("convert",),
    "calc": ("calculate", "compute", "formula"),
    "calculate": ("compute", "formula", "calc"),
    "compute": ("calculate", "formula"),
    "summary": ("summarize", "brief"),
    "summarize": ("summary", "brief"),
    "email": ("mail", "inbox"),
    "inbox": ("email", "mail"),
    "bug": ("defect", "issue"),
    "log": ("logs", "syslog", "timeline"),
    "logs": ("log", "syslog", "timeline"),
    "resume": ("cv", "candidate"),
    "invoice": ("receipt", "billing"),
    "receipt": ("invoice", "billing"),
    "sheet": ("spreadsheet", "xlsx", "excel"),
    "excel": ("xlsx", "spreadsheet", "workbook"),
    "spreadsheet": ("xlsx", "excel", "workbook"),
    "chart": ("graph", "plot", "svg"),
    "graph": ("chart", "plot"),
    "picture": ("image", "photo"),
    "photo": ("image", "picture"),
    "audio": ("sound", "recording"),
    "date": ("datetime", "timezone"),
    "time": ("datetime", "timestamp"),
    "permissions": ("chmod", "mode", "octal"),
    "branch": ("git", "ref"),
    "commit": ("git", "diff"),
    "diff": ("git", "patch"),
    "dedupe": ("duplicate", "duplicates", "match"),
    "reconcile": ("reconciliation", "match", "ledger"),
    "match": ("reconcile", "matching"),
    "tax": ("1099", "w-2", "irs"),
    "vuln": ("vulnerability", "cve", "security"),
    "cve": ("vulnerability", "security"),
    "cargo": ("freight", "shipping", "load"),
    "freight": ("shipping", "cargo"),
    "order": ("purchase", "shipping"),
    "head": ("seo", "metadata"),
    "seo": ("metadata", "html"),
    "sql": ("query", "duckdb", "database"),
    "query": ("sql", "search"),
    "roster": ("schedule", "calendar"),
    "deadline": ("sla", "due", "date"),
    "payroll": ("wages", "timekeeping"),
    "lead": ("crm", "prospect"),
    "insurance": ("underwriting", "policy"),
    "prescription": ("pharmacy", "rx"),
    "shipment": ("shipping", "tracking"),
    "usable": ("yield", "rejected", "accepted"),
}

EXT_TOKENS: dict[str, tuple[str, ...]] = {
    "csv": ("csv", "tsv"),
    "json": ("json", "jsonl"),
    "xlsx": ("xlsx", "excel", "spreadsheet", "workbook"),
    "pdf": ("pdf",),
    "html": ("html",),
    "md": ("markdown", "md"),
    "yaml": ("yaml", "yml"),
    "toml": ("toml",),
    "ini": ("ini",),
    "sql": ("sql", "duckdb"),
    "ics": ("ics", "ical", "calendar"),
    "vcf": ("vcf", "vcard"),
    "txt": ("txt", "text"),
    "image": ("image", "png", "jpg", "jpeg", "photo"),
    "audio": ("audio", "wav", "mp3", "recording"),
    "video": ("video", "mp4", "movie"),
    "log": ("log", "logs", "syslog"),
    "xml": ("xml",),
    "docx": ("docx", "word"),
}

HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.S)
INVISIBLE_RE = re.compile("[\u200b-\u200f\u202a-\u202e\u2060-\u206f\ufeff\u00ad]")
ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")
FRONTMATTER_RE = re.compile(r"\A---[ \t]*\n(.*?)\n---[ \t]*\n", re.S)
TOKEN_RE = re.compile(r"[a-z0-9][a-z0-9_.+#-]*")
DIAG_RE = re.compile(r"^(?:FIX|FAIL|PASS)\b", re.I)


# ---------------------------------------------------------------------------
# Paths, hashing, text helpers
# ---------------------------------------------------------------------------


def find_repo_root(explicit: str | Path | None = None) -> Path:
    """Locate the checkout from an explicit path, this file, the cwd, or HOME; never guess twice."""
    candidates: list[Path] = []
    for raw in (explicit, os.environ.get(ROOT_ENV)):
        if raw:
            candidates.append(Path(raw).expanduser())
    here = Path(__file__).resolve()
    candidates.extend(here.parents)
    try:
        candidates.extend(Path.cwd().resolve().parents)
    except OSError:
        pass
    candidates.append(Path.home() / "Projects" / "project-90")
    seen: set[Path] = set()
    for candidate in candidates:
        try:
            resolved = candidate.resolve()
        except OSError:
            continue
        if resolved in seen:
            continue
        seen.add(resolved)
        if (resolved / "registry" / "tasks.json").is_file() and (
            resolved / "skills"
        ).is_dir():
            return resolved
    raise FileNotFoundError(
        "Could not locate the project-90 checkout (missing registry/tasks.json)."
    )


def index_path(db: str | Path | None = None) -> Path:
    """One portable SQLite file; override with P90_INDEX_DB or --db."""
    if db:
        return Path(db).expanduser()
    env = os.environ.get(INDEX_ENV)
    if env:
        return Path(env).expanduser()
    return Path.home() / ".cache" / "p90" / "p90_skills_index.db"


def cache_root() -> Path:
    return Path(
        os.environ.get(CACHE_ENV) or (Path.home() / ".cache" / "p90" / "skills")
    ).expanduser()


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def bundle_files(skill_dir: Path) -> list[Path]:
    """Every real bundle file, sorted by POSIX relative path; bytecode and caches excluded."""
    skill_dir = skill_dir.resolve()
    files: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(skill_dir, followlinks=False):
        dirnames[:] = sorted(
            d for d in dirnames if d not in SKIP_DIR_NAMES and not d.startswith(".")
        )
        for name in sorted(filenames):
            if name.startswith(".") or name.endswith(SKIP_FILE_SUFFIXES):
                continue
            path = Path(dirpath) / name
            if path.is_symlink() or not path.is_file():
                continue
            files.append(path)
    return sorted(files, key=lambda p: p.relative_to(skill_dir).as_posix())


def bundle_digest(skill_dir: Path) -> str:
    """Deterministic skill bundle digest: sha256 over sorted "<relpath>\\0<file sha256>\\n"."""
    skill_dir = skill_dir.resolve()
    digest = hashlib.sha256()
    for path in bundle_files(skill_dir):
        rel = path.relative_to(skill_dir).as_posix()
        digest.update(rel.encode("utf-8"))
        digest.update(b"\0")
        digest.update(_sha256_file(path).encode("ascii"))
        digest.update(b"\n")
    return digest.hexdigest()


def source_fingerprint(root: Path | str | None = None) -> str:
    """Cheap staleness fingerprint over every index input (paths, sizes, mtimes, engine version)."""
    base = find_repo_root(root)
    digest = hashlib.sha256()
    digest.update(ENGINE_VERSION.encode("utf-8"))
    digest.update(b"\n")
    entries: list[Path] = []
    skills_dir = base / "skills"
    if skills_dir.is_dir():
        for child in sorted(skills_dir.iterdir()):
            if (
                child.is_dir()
                and not child.name.startswith("_")
                and (child / "manifest.json").is_file()
            ):
                entries.extend(bundle_files(child))
    for extra in (base / "registry" / "tasks.json", base / MASTER_PACK_REL):
        if extra.is_file():
            entries.append(extra)
    for path in entries:
        try:
            stat = path.stat()
        except OSError:
            continue
        rel = path.relative_to(base).as_posix()
        digest.update(f"{rel}\0{stat.st_size}\0{stat.st_mtime_ns}\n".encode("utf-8"))
    return digest.hexdigest()


def _clip(text: Any, limit: int) -> str:
    value = "" if text is None else str(text)
    value = " ".join(value.split())
    if len(value) <= limit:
        return value
    return value[: max(0, limit - 3)].rstrip() + "..."


def estimate_tokens(text: Any) -> int:
    """Conservative 4-chars-per-token estimate used to enforce the constant card budget."""
    return max(1, (len(text if isinstance(text, str) else json.dumps(text)) + 3) // 4)


def _utc_now() -> str:
    return (
        datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
    )


def _load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def parse_frontmatter(text: str) -> dict[str, str]:
    """Minimal YAML frontmatter reader: enough for name/description/license, no third-party YAML."""
    match = FRONTMATTER_RE.match(text)
    if not match:
        return {}
    data: dict[str, str] = {}
    key: str | None = None
    for line in match.group(1).splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if line[:1].isspace() and key:
            data[key] = f"{data[key]} {line.strip()}".strip()
            continue
        if ":" in line:
            raw_key, raw_value = line.split(":", 1)
            key = raw_key.strip()
            data[key] = raw_value.strip().strip("\"'")
    return data


def sanitize_skill_text(text: str) -> str:
    """Strip HTML comments, ANSI escapes and invisible/bidi characters that can hide injection."""
    cleaned = ANSI_RE.sub("", text)
    cleaned = HTML_COMMENT_RE.sub("", cleaned)
    cleaned = INVISIBLE_RE.sub("", cleaned)
    return cleaned


def _dedupe(values: Iterable[Any], *, limit: int) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for value in values:
        text = " ".join(str(value or "").split())
        if not text:
            continue
        key = text.casefold()
        if key in seen:
            continue
        seen.add(key)
        out.append(text)
        if len(out) >= limit:
            break
    return out


def canonical_domain(raw: Any) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", str(raw or "").strip().lower()).strip("-")
    return slug or "uncategorized"


def built_skill_ids(root: Path) -> list[str]:
    skills_dir = root / "skills"
    if not skills_dir.is_dir():
        return []
    return sorted(
        child.name
        for child in skills_dir.iterdir()
        if child.is_dir()
        and not child.name.startswith("_")
        and (child / "manifest.json").is_file()
    )


# ---------------------------------------------------------------------------
# Document collection: built skills + registry tasks + master-pack intent manual
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Document:
    unit_id: str
    domain: str
    domain_raw: str
    title: str
    description: str
    trigger_keywords: list[str]
    example_utterances: list[str]
    negative_triggers: list[str]
    input_types: list[str]
    risk_tier: str
    specialist_model: str
    sha256: str
    source_url: str
    search_doc: str
    spec_doc: str
    intent_doc: str
    trigram_doc: str
    certified: int
    has_renderer: int
    skill_path: str
    tier: str


def _input_types(text: str) -> list[str]:
    """Canonical input file types a skill accepts, inferred from its own title/scope/tags text."""
    lowered = text.casefold()
    found: list[str] = []
    for canonical, tokens in EXT_TOKENS.items():
        if any(
            re.search(rf"(?<![a-z0-9]){re.escape(token)}(?![a-z0-9])", lowered)
            for token in tokens
        ):
            found.append(canonical)
    return found[:6]


def _load_registry(root: Path) -> list[dict[str, Any]]:
    path = root / "registry" / "tasks.json"
    if not path.is_file():
        return []
    data = _load_json(path)
    tasks = data.get("tasks") if isinstance(data, dict) else data
    if not isinstance(tasks, list):
        return []
    return [
        task
        for task in tasks
        if isinstance(task, dict) and isinstance(task.get("id"), str) and task["id"]
    ]


def _load_blueprint(root: Path) -> dict[str, dict[str, Any]]:
    path = root / MASTER_PACK_REL
    if not path.is_file():
        return {}
    data = _load_json(path)
    section = (
        data.get("universal_60_skill_blueprint_catalog")
        if isinstance(data, dict)
        else None
    )
    skills = section.get("skills") if isinstance(section, dict) else None
    if not isinstance(skills, list):
        return {}
    return {
        item["unit_id"]: item
        for item in skills
        if isinstance(item, dict)
        and isinstance(item.get("unit_id"), str)
        and item["unit_id"]
    }


def _registry_links(
    tasks: Sequence[dict[str, Any]],
) -> tuple[dict[str, dict[str, Any]], dict[str, list[dict[str, Any]]]]:
    by_id = {task["id"]: task for task in tasks}
    by_skill: dict[str, list[dict[str, Any]]] = {}
    for task in tasks:
        target = task.get("fulfilled_by")
        if isinstance(target, str) and target.startswith("skills/"):
            by_skill.setdefault(target.split("/", 1)[1], []).append(task)
    return by_id, by_skill


def _is_certified(root: Path, skill_id: str) -> bool:
    path = root / "results" / skill_id / "p90-cert.json"
    if not path.is_file():
        return False
    try:
        data = _load_json(path)
    except (OSError, ValueError):
        return False
    return isinstance(data, dict) and data.get("certified") is True


def _built_document(
    root: Path,
    skill_id: str,
    blueprint: dict[str, Any] | None,
    registry_by_id: dict[str, dict[str, Any]],
    registry_by_skill: dict[str, list[dict[str, Any]]],
) -> Document:
    skill_dir = root / "skills" / skill_id
    manifest = _load_json(skill_dir / "manifest.json")
    if not isinstance(manifest, dict):
        manifest = {}
    skill_md = ""
    skill_file = manifest.get("skill_file") or "SKILL.md"
    try:
        skill_md = (skill_dir / str(skill_file)).read_text(encoding="utf-8")
    except OSError:
        skill_md = ""
    frontmatter = parse_frontmatter(skill_md)
    title = str(manifest.get("title") or frontmatter.get("name") or skill_id)
    description = str(manifest.get("scope") or frontmatter.get("description") or title)
    tags = [str(tag) for tag in manifest.get("tags", []) if str(tag).strip()]

    keywords: list[str] = [*tags, *title.split(), *skill_id.split("-")]
    utterances: list[str] = []
    model_role = ""
    blueprint_item = blueprint if isinstance(blueprint, dict) else {}
    if blueprint_item:
        keywords.extend(
            str(k) for k in blueprint_item.get("trigger_keywords", []) if str(k).strip()
        )
        utterances.extend(
            str(u)
            for u in blueprint_item.get("example_utterances", [])
            if str(u).strip()
        )
        model_role = str(blueprint_item.get("model_role") or "")

    linked_tasks = list(registry_by_skill.get(skill_id, []))
    if skill_id in registry_by_id:
        linked_tasks.append(registry_by_id[skill_id])
    for task in linked_tasks:
        keywords.extend(str(tag) for tag in task.get("tags", []) if str(tag).strip())
        utterances.append(str(task.get("title") or ""))
        utterances.append(_clip(task.get("scope") or "", 160))

    utterances.append(str(frontmatter.get("description") or ""))
    utterances.append(_clip(manifest.get("bare_prompt") or "", 220))
    for raw in manifest.get("fulfills") or []:
        task = registry_by_id.get(str(raw))
        if task:
            keywords.append(str(task.get("title") or ""))
            utterances.append(_clip(task.get("scope") or "", 140))

    keywords = _dedupe(keywords, limit=48)
    utterances = [u for u in _dedupe(utterances, limit=8) if u]
    input_types = _input_types(" ".join([title, description, " ".join(tags)]))
    negative = [
        str(n)
        for n in (blueprint_item.get("negative_triggers") or [])
        if str(n).strip()
    ]
    risk_tier = str(
        manifest.get("risk_tier") or blueprint_item.get("risk_tier") or "read_only"
    )
    specialist = str(
        manifest.get("specialist_model")
        or blueprint_item.get("specialist_model")
        or "none"
    )

    # The Toollery intent manual is utterances + spec: a bounded slice of the verified procedure
    # carries the exact nouns a user types (psi, bar, SUMIFS, --dry-run) that tags often omit.
    spec_slice = _clip(
        sanitize_skill_text(FRONTMATTER_RE.sub("", skill_md)), SPEC_SLICE_CHARS
    )

    search_doc = " ".join(
        part
        for part in (
            title,
            skill_id.replace("-", " "),
            " ".join(keywords),
            " ".join(utterances),
            " ".join(input_types),
            model_role,
            spec_slice,
        )
        if part
    )
    intent_doc = " ".join(utterances) or description
    trigram_doc = " ".join(
        [
            title,
            skill_id.replace("-", " "),
            " ".join(keywords),
            " ".join(utterances),
            spec_slice,
        ]
    )

    return Document(
        unit_id=skill_id,
        domain=canonical_domain(manifest.get("domain")),
        domain_raw=str(manifest.get("domain") or ""),
        title=title,
        description=_clip(description, 600),
        trigger_keywords=keywords,
        example_utterances=utterances,
        negative_triggers=negative,
        input_types=input_types,
        risk_tier=risk_tier,
        specialist_model=specialist,
        sha256=bundle_digest(skill_dir),
        source_url=f"{RAW_BASE}/skills/{skill_id}/SKILL.md",
        search_doc=search_doc,
        spec_doc=spec_slice,
        intent_doc=intent_doc,
        trigram_doc=trigram_doc,
        certified=1 if _is_certified(root, skill_id) else 0,
        has_renderer=1 if manifest.get("renderer") else 0,
        skill_path=f"skills/{skill_id}",
        tier="built",
    )


def _planned_document(
    *, unit_id: str, data: dict[str, Any], domain_raw: str, source: str
) -> Document:
    title = str(data.get("title") or unit_id)
    scope = str(
        data.get("scope") or data.get("model_role") or data.get("description") or title
    )
    tags = [str(tag) for tag in data.get("tags", []) if str(tag).strip()]
    keywords = _dedupe(
        [
            *tags,
            *[str(k) for k in (data.get("trigger_keywords") or [])],
            *title.split(),
        ],
        limit=48,
    )
    utterances = _dedupe(
        [
            *(str(u) for u in data.get("example_utterances", []) or []),
            _clip(scope, 180),
        ],
        limit=8,
    )
    input_types = _input_types(" ".join([title, scope, " ".join(tags)]))
    negative = [str(n) for n in (data.get("negative_triggers") or []) if str(n).strip()]
    risk_tier = str(data.get("risk_tier") or "read_only")
    specialist = str(data.get("specialist_model") or "none")
    search_doc = " ".join(
        part
        for part in (
            title,
            unit_id.replace("-", " "),
            " ".join(keywords),
            " ".join(utterances),
        )
        if part
    )
    return Document(
        unit_id=unit_id,
        domain=canonical_domain(domain_raw),
        domain_raw=str(domain_raw or ""),
        title=title,
        description=_clip(scope, 600),
        trigger_keywords=keywords,
        example_utterances=utterances,
        negative_triggers=negative,
        input_types=input_types,
        risk_tier=risk_tier,
        specialist_model=specialist,
        sha256="",
        source_url="",
        search_doc=search_doc,
        spec_doc=_clip(scope, 600),
        intent_doc=" ".join(utterances) or scope,
        trigram_doc=" ".join(
            [title, unit_id.replace("-", " "), " ".join(keywords), " ".join(utterances)]
        ),
        certified=0,
        has_renderer=0,
        skill_path=f"planned:{source}/{unit_id}",
        tier="planned",
    )


def collect_documents(root: Path | str | None = None) -> list[Document]:
    """Built skills + registry tasks + blueprint intent examples, merged by unit_id."""
    base = find_repo_root(root)
    blueprint = _load_blueprint(base)
    tasks = _load_registry(base)
    by_id, by_skill = _registry_links(tasks)
    built_ids = set(built_skill_ids(base))

    documents: dict[str, Document] = {}
    for skill_id in sorted(built_ids):
        documents[skill_id] = _built_document(
            base, skill_id, blueprint.get(skill_id), by_id, by_skill
        )

    for unit_id, item in sorted(blueprint.items()):
        if unit_id in documents or unit_id in built_ids:
            # Merge blueprint triggers into the built record instead of shadowing it.
            continue
        documents[unit_id] = _planned_document(
            unit_id=unit_id,
            data=item,
            domain_raw=str(item.get("domain") or "blueprint"),
            source="master-pack",
        )

    for task in tasks:
        task_id = str(task["id"])
        if task_id in documents:
            continue
        documents[task_id] = _planned_document(
            unit_id=task_id,
            data={
                "title": task.get("title") or task_id,
                "scope": task.get("scope") or "",
                "tags": task.get("tags") or [],
            },
            domain_raw=str(task.get("domain") or "registry"),
            source="registry",
        )

    return [documents[key] for key in sorted(documents)]


# ---------------------------------------------------------------------------
# Index build
# ---------------------------------------------------------------------------

META_DDL = """
CREATE TABLE skills_meta (
    rowid INTEGER PRIMARY KEY,
    unit_id TEXT UNIQUE NOT NULL,
    domain TEXT NOT NULL,
    domain_raw TEXT NOT NULL DEFAULT '',
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    trigger_keywords TEXT NOT NULL DEFAULT '',
    example_utterances TEXT NOT NULL DEFAULT '',
    risk_tier TEXT NOT NULL DEFAULT 'read_only',
    specialist_model TEXT NOT NULL DEFAULT 'none',
    input_types_json TEXT NOT NULL DEFAULT '[]',
    negative_triggers_json TEXT NOT NULL DEFAULT '[]',
    sha256 TEXT NOT NULL DEFAULT '',
    source_url TEXT NOT NULL DEFAULT '',
    search_doc TEXT NOT NULL,
    spec_doc TEXT NOT NULL DEFAULT '',
    intent_doc TEXT NOT NULL DEFAULT '',
    certified INTEGER NOT NULL DEFAULT 0,
    has_renderer INTEGER NOT NULL DEFAULT 0,
    skill_path TEXT NOT NULL DEFAULT '',
    tier TEXT NOT NULL DEFAULT 'built'
)
"""


def _connect(db: Path) -> sqlite3.Connection:
    connection = sqlite3.connect(str(db))
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys=ON")
    return connection


def _create_schema(connection: sqlite3.Connection) -> str:
    connection.execute(META_DDL)
    connection.execute(
        "CREATE VIRTUAL TABLE skills_fts USING fts5("
        "unit_id UNINDEXED, title, trigger_keywords, example_utterances, description, spec_doc, "
        "content='skills_meta', content_rowid='rowid', tokenize='porter unicode61')"
    )
    connection.execute(
        "CREATE VIRTUAL TABLE skills_intent_fts USING fts5("
        "unit_id UNINDEXED, intent_doc, tokenize='porter unicode61')"
    )
    tokenizer = "trigram"
    try:
        connection.execute(
            "CREATE VIRTUAL TABLE skills_trigram_fts USING fts5("
            f"unit_id UNINDEXED, trigram_doc, tokenize='{tokenizer}')"
        )
    except sqlite3.OperationalError:
        tokenizer = "unicode61"
        connection.execute(
            "CREATE VIRTUAL TABLE skills_trigram_fts USING fts5("
            f"unit_id UNINDEXED, trigram_doc, tokenize='{tokenizer}')"
        )
    connection.execute(
        "CREATE TABLE index_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)"
    )
    connection.execute("CREATE INDEX skills_meta_domain_idx ON skills_meta(domain)")
    connection.execute("CREATE INDEX skills_meta_tier_idx ON skills_meta(tier)")
    return tokenizer


def build_index(
    *,
    root: str | Path | None = None,
    db: str | Path | None = None,
    verbose: bool = False,
) -> dict[str, Any]:
    """Build the single-file FTS5 + Intent Manual index atomically and return its stats."""
    base = find_repo_root(root)
    target = index_path(db)
    target.parent.mkdir(parents=True, exist_ok=True)
    documents = collect_documents(base)

    tmp = target.with_name(f"{target.name}.tmp-{os.getpid()}")
    for stale in (tmp, Path(f"{tmp}-wal"), Path(f"{tmp}-shm")):
        stale.unlink(missing_ok=True)
    for sidecar in (Path(f"{target}-wal"), Path(f"{target}-shm")):
        sidecar.unlink(missing_ok=True)

    connection = sqlite3.connect(str(tmp))
    try:
        connection.execute("PRAGMA journal_mode=DELETE")
        connection.execute("PRAGMA foreign_keys=ON")
        tokenizer = _create_schema(connection)
        rows: list[tuple[Any, ...]] = []
        for position, doc in enumerate(documents, start=1):
            rows.append(
                (
                    position,
                    doc.unit_id,
                    doc.domain,
                    doc.domain_raw,
                    doc.title,
                    doc.description,
                    " | ".join(doc.trigger_keywords),
                    " ".join(doc.example_utterances),
                    doc.risk_tier,
                    doc.specialist_model,
                    json.dumps(doc.input_types),
                    json.dumps(doc.negative_triggers),
                    doc.sha256,
                    doc.source_url,
                    doc.search_doc,
                    doc.spec_doc,
                    doc.intent_doc,
                    doc.certified,
                    doc.has_renderer,
                    doc.skill_path,
                    doc.tier,
                )
            )
        connection.executemany(
            "INSERT INTO skills_meta (rowid, unit_id, domain, domain_raw, title, description,"
            " trigger_keywords, example_utterances, risk_tier, specialist_model, input_types_json,"
            " negative_triggers_json, sha256, source_url, search_doc, spec_doc, intent_doc, certified,"
            " has_renderer, skill_path, tier) VALUES (" + ",".join("?" * 21) + ")",
            rows,
        )
        connection.executemany(
            "INSERT INTO skills_intent_fts (rowid, unit_id, intent_doc) VALUES (?, ?, ?)",
            [
                (index, doc.unit_id, doc.intent_doc)
                for index, doc in enumerate(documents, start=1)
            ],
        )
        connection.executemany(
            "INSERT INTO skills_trigram_fts (rowid, unit_id, trigram_doc) VALUES (?, ?, ?)",
            [
                (index, doc.unit_id, doc.trigram_doc)
                for index, doc in enumerate(documents, start=1)
            ],
        )
        connection.execute("INSERT INTO skills_fts (skills_fts) VALUES ('rebuild')")

        built = [doc for doc in documents if doc.tier == "built"]
        planned = len(documents) - len(built)
        stats = {
            "engine_version": ENGINE_VERSION,
            "index_schema_version": INDEX_SCHEMA_VERSION,
            "discovery_schema_version": SCHEMA_VERSION,
            "built_utc": _utc_now(),
            "documents": len(documents),
            "built_skills": len(built),
            "planned_skills": planned,
            "certified_skills": sum(doc.certified for doc in built),
            "domains": len({doc.domain for doc in documents}),
            "trigram_tokenizer": tokenizer,
            "db_path": str(target),
            "source_fingerprint": source_fingerprint(base),
            "tk_k": RRF_K,
        }
        connection.executemany(
            "INSERT INTO index_meta (key, value) VALUES (?, ?)",
            [(key, json.dumps(value)) for key, value in stats.items()],
        )
        connection.commit()
    finally:
        connection.close()
    os.replace(tmp, target)
    if verbose:
        print(json.dumps(stats, indent=2), file=sys.stderr)
    return stats


def index_stats(
    *, root: str | Path | None = None, db: str | Path | None = None
) -> dict[str, Any]:
    path = index_path(db)
    if not path.is_file():
        return {"db_path": str(path), "exists": False}
    connection = _connect(path)
    try:
        rows = connection.execute("SELECT key, value FROM index_meta").fetchall()
    finally:
        connection.close()
    stats = {row["key"]: json.loads(row["value"]) for row in rows}
    stats["db_path"] = str(path)
    stats["exists"] = True
    return stats


def _ensure_index(base: Path, db: str | Path | None) -> Path:
    """Return a fresh index path, rebuilding when the file is missing or any input changed."""
    path = index_path(db)
    rebuild = not path.is_file()
    if not rebuild:
        try:
            connection = _connect(path)
            try:
                row = connection.execute(
                    "SELECT value FROM index_meta WHERE key='source_fingerprint'"
                ).fetchone()
                schema_row = connection.execute(
                    "SELECT value FROM index_meta WHERE key='engine_version'"
                ).fetchone()
            finally:
                connection.close()
            stored = json.loads(row["value"]) if row else None
            stored_engine = json.loads(schema_row["value"]) if schema_row else None
            rebuild = (
                stored != source_fingerprint(base) or stored_engine != ENGINE_VERSION
            )
        except (sqlite3.DatabaseError, ValueError, TypeError):
            rebuild = True
    if rebuild and os.environ.get("P90_INDEX_AUTOBUILD", "1") != "0":
        build_index(root=base, db=path)
    elif rebuild:
        raise RuntimeError(
            f"FIX: index at {path} is missing or stale and P90_INDEX_AUTOBUILD=0; run --build-index"
        )
    return path


# ---------------------------------------------------------------------------
# Retrieval: BM25 + intent manual + trigram, fused with RRF (k=60)
# ---------------------------------------------------------------------------


def _query_tokens(query: str) -> list[str]:
    """Original query tokens only (no expansion), lowercased, operators stripped, capped."""
    tokens: list[str] = []
    seen: set[str] = set()
    for raw in TOKEN_RE.findall(query.casefold()):
        token = raw.strip("._+#-")
        if len(token) < 2 or token in STOPWORDS or token in seen:
            continue
        seen.add(token)
        tokens.append(token)
        if len(tokens) >= MAX_QUERY_TOKENS:
            break
    # "csv file" is one noun phrase: once the user names a concrete file type, the generic container
    # noun adds no signal and only pulls in file-janitor skills.
    if any(token in EXT_TOKENS for token in tokens):
        specific = [token for token in tokens if token not in GENERIC_CONTAINER_TOKENS]
        if specific:
            tokens = specific
    return tokens


def _expand_tokens(tokens: Sequence[str]) -> list[str]:
    """Uniform synonym expansion, retrieved as its own lower-weighted list (never merged blindly)."""
    expanded: list[str] = list(tokens)
    seen = set(tokens)
    for token in tokens:
        for synonym in SYNONYMS.get(token, ()):
            if (
                len(synonym) >= 2
                and synonym not in seen
                and len(expanded) < MAX_QUERY_TOKENS + 8
            ):
                seen.add(synonym)
                expanded.append(synonym)
    return expanded


def _fts_match(tokens: Sequence[str], *, trigram: bool) -> str:
    """Quote every token (defeating FTS5 operators) as an OR list; prefix match for porter."""
    parts: list[str] = []
    for token in tokens:
        clean = re.sub(r"[^a-z0-9_]", "", token)
        if len(clean) < (3 if trigram else 2):
            continue
        parts.append(f'"{clean}"*')
    return " OR ".join(dict.fromkeys(parts))


def _run_fts(
    connection: sqlite3.Connection,
    table: str,
    weights: Sequence[float],
    match: str,
    domain: str,
    limit: int,
) -> list[str]:
    if not match:
        return []
    where = f"{table} MATCH ?"
    params: list[Any] = [match]
    if domain:
        where += " AND (m.domain LIKE ? OR m.domain_raw LIKE ?)"
        like = f"%{domain}%"
        params.extend([like, like])
    params.append(limit)
    sql = (
        f"SELECT m.unit_id AS unit_id FROM {table} JOIN skills_meta m ON m.rowid = {table}.rowid "
        f"WHERE {where} ORDER BY bm25({table}, {', '.join(str(w) for w in weights)}) ASC LIMIT ?"
    )
    return [row["unit_id"] for row in connection.execute(sql, params).fetchall()]


def _row_to_record(row: sqlite3.Row) -> dict[str, Any]:
    record = dict(row)
    for key in ("input_types_json", "negative_triggers_json"):
        try:
            record[key] = json.loads(record.get(key) or "[]")
        except ValueError:
            record[key] = []
    return record


# Where a query term lands matters: a hit in the skill name or trigger keywords is worth far more
# than the same hit buried in a long procedure slice.
COVERAGE_FIELDS: tuple[tuple[str, float], ...] = (
    ("unit_id", 2.5),
    ("title", 2.2),
    ("trigger_keywords", 2.0),
    ("example_utterances", 1.2),
    ("description", 1.0),
    ("spec_doc", 0.8),
)


def _token_variants(token: str) -> list[str]:
    """Small English inflection set so "converting" in a document still matches "convert"."""
    variants = {token}
    if len(token) >= 3:
        variants.update({f"{token}s", f"{token}ed", f"{token}ing"})
        if token.endswith("e"):
            variants.update({f"{token[:-1]}ing", f"{token[:-1]}ed"})
        if token.endswith("y"):
            variants.update({f"{token[:-1]}ies", f"{token[:-1]}ied"})
        if token.endswith("s"):
            variants.add(token[:-1])
    return sorted(variants, key=len, reverse=True)


def _field_pattern(term: str) -> re.Pattern[str]:
    alternatives = "|".join(re.escape(variant) for variant in _token_variants(term))
    return re.compile(rf"(?<![a-z0-9])(?:{alternatives})(?![a-z0-9])")


def _document_frequencies(
    connection: sqlite3.Connection, tokens: Sequence[str]
) -> dict[str, int]:
    """Corpus document frequency per query term, measured with the same porter FTS index."""
    frequencies: dict[str, int] = {}
    for token in tokens:
        clean = re.sub(r"[^a-z0-9_]", "", token)
        if len(clean) < 2:
            continue
        try:
            row = connection.execute(
                "SELECT count(*) AS n FROM skills_fts WHERE skills_fts MATCH ?",
                (f'"{clean}"',),
            ).fetchone()
        except sqlite3.OperationalError:
            frequencies[clean] = 0
            continue
        frequencies[clean] = int(row["n"] or 0)
    return frequencies


def _query_pairs(tokens: Sequence[str]) -> list[tuple[str, str]]:
    return [
        (tokens[index], tokens[index + 1])
        for index in range(min(6, max(0, len(tokens) - 1)))
    ]


def _pair_frequencies(
    connection: sqlite3.Connection, pairs: Sequence[tuple[str, str]]
) -> dict[str, int]:
    frequencies: dict[str, int] = {}
    for left, right in pairs:
        phrase = f"{re.sub(r'[^a-z0-9_]', '', left)} {re.sub(r'[^a-z0-9_]', '', right)}"
        try:
            row = connection.execute(
                "SELECT count(*) AS n FROM skills_fts WHERE skills_fts MATCH ?",
                (f'"{phrase}"',),
            ).fetchone()
        except sqlite3.OperationalError:
            frequencies[phrase] = 0
            continue
        frequencies[phrase] = int(row["n"] or 0)
    return frequencies


def _coverage_score(
    tokens: Sequence[str],
    record: dict[str, Any],
    frequencies: dict[str, int],
    document_count: int,
    pairs: Sequence[tuple[str, str]] = (),
    pair_frequencies: dict[str, int] | None = None,
) -> float:
    """IDF-weighted field coverage: rare terms (psi, 1099, SUMIFS) dominate common verbs.

    Adjacent-token bigrams are scored as well, because they separate a real phrase
    ("break even") from a morphological collision ("breaking change").
    """
    fields = {
        name: str(record.get(name) or "").casefold() for name, _ in COVERAGE_FIELDS
    }
    total = 0.0
    for token in tokens:
        clean = re.sub(r"[^a-z0-9_]", "", token)
        if len(clean) < 2:
            continue
        df = frequencies.get(clean, 0)
        idf = math.log(1.0 + document_count / (1.0 + df))
        if idf <= 0.0:
            continue
        # Squared IDF: a term that one skill owns ("psi", "1099", "SUMIFS") must outweigh a verb
        # that half the corpus repeats ("convert", "extract"), or field weighting drowns rarity.
        rarity = idf * idf
        pattern = _field_pattern(clean)
        weight = 0.0
        for name, field_weight in COVERAGE_FIELDS:
            if fields[name] and pattern.search(fields[name]):
                weight += field_weight
        if weight:
            total += rarity * min(weight, 4.0)

    for left, right in pairs:
        clean_left = re.sub(r"[^a-z0-9_]", "", left)
        clean_right = re.sub(r"[^a-z0-9_]", "", right)
        if len(clean_left) < 2 or len(clean_right) < 2:
            continue
        # Only discriminative phrases help: a bigram made of corpus-common words ("convert this")
        # adds noise instead of precision.
        left_idf = math.log(
            1.0 + document_count / (1.0 + frequencies.get(clean_left, 0))
        )
        right_idf = math.log(
            1.0 + document_count / (1.0 + frequencies.get(clean_right, 0))
        )
        if min(left_idf, right_idf) < 1.5:
            continue
        df = (pair_frequencies or {}).get(f"{clean_left} {clean_right}", 0)
        idf = math.log(1.0 + document_count / (1.0 + df))
        rarity = idf * idf
        pattern = re.compile(
            rf"(?<![a-z0-9]){re.escape(clean_left)}[ _\-]+"
            rf"{re.escape(clean_right)}[a-z]{{0,3}}(?![a-z0-9])"
        )
        weight = 0.0
        for name, field_weight in COVERAGE_FIELDS:
            if fields[name] and pattern.search(fields[name]):
                weight += field_weight
        if weight:
            total += rarity * min(weight, 4.0)
    return total


def _card(record: dict[str, Any], score: float) -> dict[str, Any]:
    """One compact candidate card, hard-capped at MAX_CARD_TOKENS estimated tokens."""
    negative = [
        _clip(item, 70) for item in record.get("negative_triggers_json", [])[:2]
    ]
    card: dict[str, Any] = {
        "unit_id": record["unit_id"],
        "title": _clip(record["title"], 80),
        "description": _clip(record["description"], 110),
        "domain": record["domain"],
        "risk_tier": record["risk_tier"],
        "certified": bool(record["certified"]),
        "tier": record["tier"],
        "score": round(float(score), 6),
        "sha256": record["sha256"],
    }
    if negative:
        card["negative_triggers"] = negative
    if record.get("input_types_json"):
        card["input_types"] = record["input_types_json"][:3]
    while estimate_tokens(json.dumps(card, separators=(",", ":"))) > MAX_CARD_TOKENS:
        description = card["description"]
        if len(description) > 55:
            card["description"] = (
                description[: max(48, len(description) - 25)].rstrip(" ,.;:") + "..."
            )
            continue
        if len(card.get("negative_triggers", [])) > 1:
            card["negative_triggers"] = card["negative_triggers"][:1]
            continue
        if card.get("input_types"):
            card.pop("input_types")
            continue
        if len(card.get("negative_triggers", [])) > 0:
            card.pop("negative_triggers", None)
            continue
        if len(card["title"]) > 30:
            card["title"] = _clip(card["title"], 30)
            continue
        if len(card["description"]) > 30:
            card["description"] = _clip(card["description"], 30)
            continue
        break
    return card


def p90_search_skills(
    query: str,
    domain: str | None = None,
    top_k: int = DEFAULT_TOP_K,
    *,
    file_exts: Sequence[str] | None = None,
    root: str | Path | None = None,
    db: str | Path | None = None,
) -> dict[str, Any]:
    """Search every indexed skill; return <=top_k compact cards with score, certified, domain, sha256."""
    started = time.perf_counter()
    text = str(query or "").strip()
    if not text:
        return {
            "ok": False,
            "query": "",
            "results": [],
            "error": "FIX: `query` must be a non-empty string.",
        }
    k = max(1, min(MAX_TOP_K, int(top_k if top_k is not None else DEFAULT_TOP_K)))
    domain_filter = canonical_domain(domain) if domain and str(domain).strip() else ""

    base = find_repo_root(root)
    path = _ensure_index(base, db)
    tokens = _query_tokens(text)
    expanded = _expand_tokens(tokens)
    porter_match = _fts_match(tokens, trigram=False)
    expanded_match = _fts_match(expanded, trigram=False)
    trigram_match = _fts_match(tokens, trigram=True)

    connection = _connect(path)
    try:
        trigram_ready = True
        # RRF (k=60) over four ranked lists. Weights encode trust: the exact BM25 list is the
        # precision anchor, the Intent Manual list carries user phrasing, the trigram list absorbs
        # morphology, and the synonym list only adds recall at low weight.
        lists: list[tuple[str, float, list[str]]] = [
            (
                "fts",
                1.0,
                _run_fts(
                    connection,
                    "skills_fts",
                    FTS_COLUMN_WEIGHTS,
                    porter_match,
                    domain_filter,
                    30,
                ),
            ),
            (
                "intent",
                0.7,
                _run_fts(
                    connection,
                    "skills_intent_fts",
                    INTENT_COLUMN_WEIGHTS,
                    porter_match,
                    domain_filter,
                    30,
                ),
            ),
            (
                "fts_expanded",
                0.3,
                _run_fts(
                    connection,
                    "skills_fts",
                    FTS_COLUMN_WEIGHTS,
                    expanded_match,
                    domain_filter,
                    30,
                ),
            ),
        ]
        try:
            lists.append(
                (
                    "trigram",
                    0.5,
                    _run_fts(
                        connection,
                        "skills_trigram_fts",
                        INTENT_COLUMN_WEIGHTS,
                        trigram_match,
                        domain_filter,
                        30,
                    ),
                )
            )
        except sqlite3.OperationalError:
            trigram_ready = False

        scores: dict[str, float] = {}
        for name, weight, ids in lists:
            for rank, unit_id in enumerate(ids, start=1):
                scores[unit_id] = scores.get(unit_id, 0.0) + weight / (RRF_K + rank)

        # Score EVERY indexed document, not just the FTS candidates: an OR query of common words
        # can drop the one skill that matches the rare terms out of the top 30. The index is small
        # and local, so a full transparent pass is cheap and cannot miss a skill.
        where = ""
        params: list[Any] = []
        if domain_filter:
            where = " WHERE domain LIKE ? OR domain_raw LIKE ?"
            params = [f"%{domain_filter}%", f"%{domain_filter}%"]
        records = {
            row["unit_id"]: _row_to_record(row)
            for row in connection.execute(
                f"SELECT * FROM skills_meta{where}", params
            ).fetchall()
        }
        frequencies = _document_frequencies(connection, tokens)
        pairs = _query_pairs(tokens)
        pair_frequencies = _pair_frequencies(connection, pairs)
        document_count = max(1, len(records))
    finally:
        connection.close()

    detected_exts = {token for token in tokens if token in EXT_TOKENS}
    for raw in file_exts or []:
        ext = re.sub(r"[^a-z0-9]", "", str(raw).casefold().lstrip("."))
        if ext in EXT_TOKENS:
            detected_exts.add(ext)
        for canonical, aliases in EXT_TOKENS.items():
            if ext in aliases:
                detected_exts.add(canonical)

    query_fold = f" {text.casefold()} "
    ranked_scores: dict[str, float] = {}
    token_set = set(tokens)
    for unit_id, record in records.items():
        rrf_score = scores.get(unit_id, 0.0)
        # Transparent lexical ordering: IDF-weighted coverage (rare terms dominate) plus the RRF
        # score as a small breadth tie-breaker. Then exact-name, extension and trigger-phrase
        # boosts, which only fire when the user's words literally match the skill.
        coverage = _coverage_score(
            tokens, record, frequencies, document_count, pairs, pair_frequencies
        )
        if coverage <= 0.0 and rrf_score <= 0.0:
            continue
        tier = record.get("tier") or "planned"
        adjusted = coverage + 0.5 * rrf_score
        adjusted *= TIER_WEIGHT.get(tier, 0.85)
        overlap = detected_exts & set(record.get("input_types_json") or [])
        if overlap:
            # The user named a file type this skill consumes ("csv", "pdf", "xlsx"): a strong
            # constraint, not a tie-breaker.
            adjusted *= min(1.8, 1.0 + 0.35 * len(overlap))
        id_words = set(str(unit_id).split("-"))
        if id_words and id_words <= token_set:
            adjusted += 0.6
        phrase_hits = 0
        for keyword in str(record.get("trigger_keywords") or "").split(" | "):
            phrase = keyword.strip().casefold()
            if len(phrase) < 4 or phrase_hits >= 4:
                continue
            if f" {phrase} " in query_fold:
                phrase_hits += 1
        adjusted += min(0.4, 0.1 * phrase_hits)
        ranked_scores[unit_id] = adjusted

    ranked = sorted(
        ranked_scores.items(),
        key=lambda item: (
            -item[1],
            -int(bool(records[item[0]].get("certified"))),
            0 if records[item[0]].get("tier") == "built" else 1,
            item[0],
        ),
    )
    cards = [_card(records[unit_id], score) for unit_id, score in ranked[:k]]
    response: dict[str, Any] = {
        "ok": True,
        "query": text,
        "count": len(cards),
        "results": cards,
        "no_matching_skill": "no_matching_skill: pick a card that fits, or escalate instead of inventing one.",
        "elapsed_ms": round((time.perf_counter() - started) * 1000, 1),
        "trigram": trigram_ready,
    }
    if not cards:
        response["no_matching_skill"] = (
            "no_matching_skill: nothing in the index matched; escalate instead of inventing a skill."
        )
    return response


# ---------------------------------------------------------------------------
# Pull: digest verification + Stage 1 scan + progressive disclosure card
# ---------------------------------------------------------------------------


def _safe_skill_dir(base: Path, skill_id: str) -> Path:
    if not isinstance(skill_id, str) or not SKILL_ID_RE.match(skill_id):
        raise ValueError(f"FIX: skill id must be kebab-case (got {skill_id!r}).")
    skills_root = (base / "skills").resolve()
    candidate = base / "skills" / skill_id
    if candidate.is_symlink():
        raise ValueError(f"FIX: skill directory must not be a symlink: {candidate}")
    resolved = candidate.resolve()
    if not resolved.is_relative_to(skills_root) or resolved == skills_root:
        raise ValueError(f"FIX: skill id escapes skills/ (got {skill_id!r}).")
    if not resolved.is_dir():
        raise FileNotFoundError(f"FIX: no built skill directory for {skill_id!r}.")
    return resolved


def _stage1_scan(base: Path, skill_dir: Path) -> dict[str, Any]:
    """Run the Stage 1 `p90 scan --strict` gate in-process when possible, else via the CLI."""
    src = str(base / "src")
    added = False
    try:
        if src not in sys.path:
            sys.path.insert(0, src)
            added = True
        security = importlib.import_module("p90.security")
        report = security.scan_path(skill_dir, strict=True)
        return {
            "passed": bool(report.passed),
            "engine": "library",
            "files_scanned": report.files_scanned,
            "findings": [
                {
                    "severity": f.severity,
                    "code": f.code,
                    "file": f.file,
                    "message": f.message,
                }
                for f in report.findings[:8]
            ],
        }
    except (ImportError, AttributeError, OSError, ValueError):
        pass
    finally:
        if added and src in sys.path:
            sys.path.remove(src)

    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join(filter(None, [src, env.get("PYTHONPATH", "")]))
    try:
        proc = subprocess.run(
            [sys.executable, "-m", "p90", "scan", "--strict", str(skill_dir), "--json"],
            cwd=str(base),
            env=env,
            capture_output=True,
            text=True,
            timeout=RUN_TIMEOUT_S,
        )
    except (OSError, subprocess.SubprocessError) as exc:  # fail closed
        return {
            "passed": False,
            "engine": "unavailable",
            "findings": [
                {
                    "severity": "CRITICAL",
                    "code": "SCAN-UNAVAILABLE",
                    "file": "",
                    "message": str(exc),
                }
            ],
        }
    try:
        payload = json.loads(proc.stdout)
    except ValueError:
        return {
            "passed": False,
            "engine": "cli",
            "findings": [
                {
                    "severity": "CRITICAL",
                    "code": "SCAN-UNPARSEABLE",
                    "file": "",
                    "message": _clip(proc.stdout or proc.stderr, 400),
                }
            ],
        }
    reports = payload.get("reports") or []
    findings = []
    for report in reports:
        for finding in (report.get("findings") or [])[:8]:
            findings.append(finding)
    return {
        "passed": bool(payload.get("passed")),
        "engine": "cli",
        "findings": findings[:8],
    }


def _verify_verified_skill(
    base: Path,
    skill_id: str,
    db: str | Path | None,
) -> tuple[dict[str, Any] | None, Path | None, dict[str, Any] | None]:
    """Return (record, skill_dir, error). Verifies the index digest and the Stage 1 gate."""
    if not isinstance(skill_id, str) or not SKILL_ID_RE.match(skill_id):
        return (
            None,
            None,
            {
                "ok": False,
                "skill_id": str(skill_id),
                "error": f"FIX: skill_id must be kebab-case (got {skill_id!r}); path escapes are rejected.",
            },
        )
    path = _ensure_index(base, db)
    connection = _connect(path)
    try:
        row = connection.execute(
            "SELECT * FROM skills_meta WHERE unit_id = ?", (skill_id,)
        ).fetchone()
    finally:
        connection.close()
    if row is None:
        return (
            None,
            None,
            {
                "ok": False,
                "skill_id": skill_id,
                "error": "FIX: unknown skill; run p90_search_skills first and rebuild the index if it is stale.",
            },
        )
    record = _row_to_record(row)
    if record.get("tier") != "built":
        return (
            record,
            None,
            {
                "ok": False,
                "skill_id": skill_id,
                "error": "FIX: this skill is a blueprint/registry placeholder with no package yet; choose a built card.",
                "tier": record.get("tier"),
            },
        )
    try:
        skill_dir = _safe_skill_dir(base, skill_id)
    except (ValueError, FileNotFoundError) as exc:
        return record, None, {"ok": False, "skill_id": skill_id, "error": str(exc)}
    actual = bundle_digest(skill_dir)
    if actual != record.get("sha256"):
        return (
            record,
            skill_dir,
            {
                "ok": False,
                "skill_id": skill_id,
                "error": "FIX: bundle sha256 does not match the index; run --build-index, then pull again.",
                "expected_sha256": record.get("sha256"),
                "actual_sha256": actual,
            },
        )
    scan = _stage1_scan(base, skill_dir)
    if not scan.get("passed"):
        codes = (
            ", ".join(
                sorted(
                    {
                        str(f.get("code"))
                        for f in scan.get("findings", [])
                        if f.get("code")
                    }
                )
            )
            or "unknown"
        )
        return (
            record,
            skill_dir,
            {
                "ok": False,
                "skill_id": skill_id,
                "error": f"FIX: Stage 1 `p90 scan --strict` blocked this skill ({codes}).",
                "findings": scan.get("findings", []),
            },
        )
    record["stage1"] = scan
    return record, skill_dir, None


def _skill_card(skill_md: str) -> tuple[str, bool]:
    """Progressive disclosure card: the verified procedure, bounded and injection-stripped."""
    cleaned = sanitize_skill_text(skill_md).strip()
    lines = cleaned.splitlines()
    kept: list[str] = []
    for line in lines:
        candidate = "\n".join([*kept, line])
        if len(kept) >= 90 or estimate_tokens(candidate) > SKILL_CARD_TOKEN_BUDGET:
            return "\n".join(kept).rstrip(), True
        kept.append(line)
    return "\n".join(kept).rstrip(), False


def _cache_bundle(skill_dir: Path, skill_id: str, digest: str) -> str | None:
    target = cache_root() / f"{skill_id}@{digest[:12]}"
    if target.is_dir():
        return str(target)
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(
            skill_dir,
            target,
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo", ".DS_Store"),
            dirs_exist_ok=False,
        )
    except OSError:
        return None
    return str(target)


def p90_pull_skill(
    skill_id: str,
    *,
    root: str | Path | None = None,
    db: str | Path | None = None,
    cache: bool = True,
) -> dict[str, Any]:
    """Verify digest + Stage 1 scan, then return the manifest and the SKILL.md card."""
    base = find_repo_root(root)
    record, skill_dir, error = _verify_verified_skill(base, skill_id, db)
    if error:
        return error
    assert record is not None and skill_dir is not None
    manifest = _load_json(skill_dir / "manifest.json")
    skill_file = str(manifest.get("skill_file") or "SKILL.md")
    try:
        raw_md = (skill_dir / skill_file).read_text(encoding="utf-8")
    except OSError as exc:
        return {
            "ok": False,
            "skill_id": skill_id,
            "error": f"FIX: cannot read {skill_file}: {exc}",
        }
    card, truncated = _skill_card(raw_md)
    cached = _cache_bundle(skill_dir, skill_id, record["sha256"]) if cache else None
    return {
        "ok": True,
        "skill_id": skill_id,
        "verified": True,
        "sha256": record["sha256"],
        "digest_verified": True,
        "stage1_passed": True,
        "certified": bool(record.get("certified")),
        "domain": record.get("domain"),
        "risk_tier": record.get("risk_tier"),
        "title": record.get("title"),
        "card_truncated": truncated,
        "card_tokens": estimate_tokens(card),
        "skill_card": (
            f"<<<SKILL_PROCEDURE skill={skill_id} sha256={record['sha256']} trust=verified-monorepo>>>\n"
            f"{card}\n<<<END_SKILL_PROCEDURE>>>"
        ),
        "manifest": manifest,
        "input_schema_required": list(
            ((manifest.get("output_schema") or {}).get("required")) or []
        ),
        "checker": f"skills/{skill_id}/{manifest.get('checker', 'scripts/check.py')}",
        "renderer": f"skills/{skill_id}/{manifest['renderer']}"
        if manifest.get("renderer")
        else None,
        "negative_triggers": record.get("negative_triggers_json") or [],
        "skill_path": str(skill_dir),
        "cached_path": cached,
    }


# ---------------------------------------------------------------------------
# Run + verify: bounded subprocess execution of the skill renderer/checker
# ---------------------------------------------------------------------------


def _runner_env(workspace: Path) -> dict[str, str]:
    """Minimal environment: no repo PWD, no secrets, no user credentials, no bytecode churn."""
    return {
        "PATH": os.environ.get("PATH", "/usr/bin:/bin:/usr/local/bin"),
        "HOME": str(workspace),
        "TMPDIR": str(workspace),
        "LANG": "C.UTF-8",
        "LC_ALL": "C.UTF-8",
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONIOENCODING": "utf-8",
    }


def _payload_text(payload: Any) -> str:
    if isinstance(payload, str):
        return payload
    return json.dumps(payload, ensure_ascii=False)


def _check_payload_size(payload: Any) -> str | None:
    try:
        raw = _payload_text(payload).encode("utf-8")
    except (TypeError, ValueError) as exc:
        return f"FIX: payload is not JSON-serializable: {exc}"
    if len(raw) > MAX_INPUT_BYTES:
        return (
            f"FIX: payload exceeds the {MAX_INPUT_BYTES // 1024} KiB constant budget."
        )
    return None


def _diagnostics(text: str, *, limit: int = 8) -> list[str]:
    lines = [line.strip() for line in (text or "").splitlines() if line.strip()]
    out: list[str] = []
    for line in lines:
        if DIAG_RE.match(line):
            out.append(_clip(line, 220))
        if len(out) >= limit:
            break
    if not out:
        out = [_clip(line, 220) for line in lines[:limit]]
    return out


def _run_script(
    script: Path,
    argv: Sequence[str],
    *,
    workspace: Path,
    timeout: float = RUN_TIMEOUT_S,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(script), *argv],
        cwd=str(script.parent.parent),
        env=_runner_env(workspace),
        capture_output=True,
        text=True,
        timeout=timeout,
        shell=False,
    )


def _parse_json_or_text(text: str) -> Any:
    stripped = text.strip()
    if not stripped:
        return None
    try:
        return json.loads(stripped)
    except ValueError:
        return None


def p90_run_skill(
    skill_id: str,
    input_payload: Any,
    dry_run: bool = True,
    *,
    root: str | Path | None = None,
    db: str | Path | None = None,
    timeout: float = RUN_TIMEOUT_S,
) -> dict[str, Any]:
    """Run the skill's deterministic renderer (or say plainly that it is model-only)."""
    base = find_repo_root(root)
    invalid = _check_payload_size(input_payload)
    if invalid:
        return {"ok": False, "skill_id": skill_id, "error": invalid}
    record, skill_dir, error = _verify_verified_skill(base, skill_id, db)
    if error:
        return error
    assert record is not None and skill_dir is not None
    manifest = _load_json(skill_dir / "manifest.json")
    renderer_rel = manifest.get("renderer")
    if not renderer_rel:
        return {
            "ok": True,
            "skill_id": skill_id,
            "executed": False,
            "mode": "model_only",
            "dry_run": bool(dry_run),
            "sha256": record["sha256"],
            "reason": "no deterministic renderer: the model writes the SKILL.md card, then p90_verify_output checks it.",
            "checker": f"skills/{skill_id}/{manifest.get('checker', 'scripts/check.py')}",
            "next_tool": "p90_verify_output",
        }
    renderer = skill_dir / str(renderer_rel)
    if not renderer.is_file() or renderer.is_symlink():
        return {
            "ok": False,
            "skill_id": skill_id,
            "error": f"FIX: renderer missing at {renderer_rel}.",
        }

    workspace = Path(tempfile.mkdtemp(prefix=f"p90-run-{skill_id}-"))
    try:
        input_file = workspace / "input.json"
        input_file.write_text(_payload_text(input_payload), encoding="utf-8")
        argv = ["--input", str(input_file)]
        renderer_source = renderer.read_text(encoding="utf-8", errors="replace")
        if dry_run and '"--dry-run"' in renderer_source:
            argv.append("--dry-run")
        try:
            proc = _run_script(renderer, argv, workspace=workspace, timeout=timeout)
        except subprocess.TimeoutExpired:
            return {
                "ok": False,
                "skill_id": skill_id,
                "error": f"FIX: renderer exceeded {timeout:.0f}s.",
            }
        except OSError as exc:
            return {
                "ok": False,
                "skill_id": skill_id,
                "error": f"FIX: renderer could not start: {exc}",
            }
        parsed = _parse_json_or_text(proc.stdout)
        return {
            "ok": proc.returncode == 0,
            "skill_id": skill_id,
            "executed": True,
            "mode": "renderer",
            "dry_run": bool(dry_run),
            "sha256": record["sha256"],
            "exit_code": proc.returncode,
            "output": parsed
            if parsed is not None
            else proc.stdout[:MAX_PREVIEW_CHARS].strip(),
            "stdout_preview": _clip(proc.stdout, MAX_PREVIEW_CHARS),
            "stderr_preview": _clip(proc.stderr, 400),
            "diagnostics": _diagnostics(proc.stdout) if proc.returncode != 0 else [],
            "truncated": len(proc.stdout) > MAX_PREVIEW_CHARS,
        }
    finally:
        shutil.rmtree(workspace, ignore_errors=True)


def p90_verify_output(
    skill_id: str,
    input_payload: Any,
    output_payload: Any,
    *,
    root: str | Path | None = None,
    db: str | Path | None = None,
    timeout: float = RUN_TIMEOUT_S,
) -> dict[str, Any]:
    """Run `scripts/check.py runtime` and return crisp FIX: diagnostics for a bad card."""
    base = find_repo_root(root)
    for label, payload in (("input", input_payload), ("output", output_payload)):
        invalid = _check_payload_size(payload)
        if invalid:
            return {"ok": False, "skill_id": skill_id, "error": f"{invalid} ({label})"}
    record, skill_dir, error = _verify_verified_skill(base, skill_id, db)
    if error:
        return error
    assert record is not None and skill_dir is not None
    manifest = _load_json(skill_dir / "manifest.json")
    checker = skill_dir / str(manifest.get("checker") or "scripts/check.py")
    if not checker.is_file() or checker.is_symlink():
        return {
            "ok": False,
            "skill_id": skill_id,
            "error": "FIX: checker missing at scripts/check.py.",
        }

    workspace = Path(tempfile.mkdtemp(prefix=f"p90-verify-{skill_id}-"))
    try:
        case_file = workspace / "case.json"
        output_file = workspace / "output.txt"
        case_file.write_text(
            json.dumps({"id": "runtime", "input": input_payload}, ensure_ascii=False),
            encoding="utf-8",
        )
        output_file.write_text(_payload_text(output_payload), encoding="utf-8")
        try:
            proc = _run_script(
                checker,
                ["runtime", "--case", str(case_file), "--output", str(output_file)],
                workspace=workspace,
                timeout=timeout,
            )
        except subprocess.TimeoutExpired:
            return {
                "ok": False,
                "skill_id": skill_id,
                "error": f"FIX: checker exceeded {timeout:.0f}s.",
            }
        except OSError as exc:
            return {
                "ok": False,
                "skill_id": skill_id,
                "error": f"FIX: checker could not start: {exc}",
            }
        passed = proc.returncode == 0
        diagnostics = [] if passed else _diagnostics(proc.stdout or proc.stderr)
        return {
            "ok": passed,
            "skill_id": skill_id,
            "verdict": "PASS" if passed else "FAIL",
            "exit_code": proc.returncode,
            "sha256": record["sha256"],
            "diagnostics": diagnostics,
            "fix": []
            if passed
            else [
                line if line.upper().startswith("FIX") else f"FIX: {line}"
                for line in diagnostics
            ],
            "preview": _clip(proc.stdout, 600),
        }
    finally:
        shutil.rmtree(workspace, ignore_errors=True)


# ---------------------------------------------------------------------------
# Agent Skills Discovery Index v0.2.0
# ---------------------------------------------------------------------------


def build_well_known(
    *,
    root: str | Path | None = None,
    db: str | Path | None = None,
    out: str | Path | None = None,
) -> dict[str, Any]:
    """Emit the versioned discovery index with an exact sha256 digest per skill bundle."""
    base = find_repo_root(root)
    path = _ensure_index(base, db)
    connection = _connect(path)
    try:
        rows = connection.execute(
            "SELECT * FROM skills_meta WHERE tier = 'built' ORDER BY unit_id ASC"
        ).fetchall()
    finally:
        connection.close()

    entries: list[dict[str, Any]] = []
    for row in rows:
        record = _row_to_record(row)
        skill_id = record["unit_id"]
        digest = bundle_digest(base / "skills" / skill_id)
        entries.append(
            {
                "name": skill_id,
                "description": _clip(record["description"], 300),
                "type": "agent-skill",
                "domain": record["domain"],
                "url": f"{RAW_BASE}/skills/{skill_id}/SKILL.md",
                "manifest_url": f"{RAW_BASE}/skills/{skill_id}/manifest.json",
                "risk_tier": record["risk_tier"],
                "certified": bool(record["certified"]),
                "sha256": f"sha256:{digest}",
                "digest_algorithm": "sha256",
                "digest_scope": "skill-bundle",
            }
        )

    document = {
        "schema_version": SCHEMA_VERSION,
        "registry": REGISTRY,
        "generated_utc": _utc_now(),
        "skills_count": len(entries),
        "bundle_digest_recipe": 'sha256 over sorted "<relpath>\\0<file sha256>\\n" records; __pycache__/*.pyc excluded',
        "index_url": f"{RAW_BASE}/site/.well-known/agent-skills/index.json",
        "skills": entries,
    }
    destination = Path(out).expanduser() if out else base / WELL_KNOWN_REL
    destination.parent.mkdir(parents=True, exist_ok=True)
    tmp = destination.with_name(f"{destination.name}.tmp-{os.getpid()}")
    tmp.write_text(
        json.dumps(document, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    os.replace(tmp, destination)
    return document


# ---------------------------------------------------------------------------
# The four constant meta-tools as harness-neutral JSON tool specs
# ---------------------------------------------------------------------------

TOOL_SPECS: list[dict[str, Any]] = [
    {
        "name": "p90_search_skills",
        "description": (
            "Search all Project 90 skills by task intent. Returns <=5 compact candidate cards "
            "(unit_id, title, description, negative_triggers, risk_tier, score, certified, domain, sha256). "
            "Call this before doing any repetitive task yourself."
        ),
        "inputSchema": {
            "type": "object",
            "required": ["query"],
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Short task intent phrase plus key nouns and file types.",
                },
                "file_exts": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Optional detected input extensions, e.g. ['csv', 'pdf'].",
                },
                "domain": {
                    "type": "string",
                    "description": "Optional domain filter slug.",
                },
                "top_k": {"type": "integer", "default": 5, "minimum": 1, "maximum": 6},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "p90_pull_skill",
        "description": (
            "Verify one skill (Stage 1 p90 scan --strict plus the bundle sha256 digest) and return its "
            "manifest and a bounded SKILL.md procedure card."
        ),
        "inputSchema": {
            "type": "object",
            "required": ["skill_id"],
            "properties": {
                "skill_id": {"type": "string", "pattern": "^[a-z0-9]+(-[a-z0-9]+)*$"},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "p90_run_skill",
        "description": (
            "Run one skill's deterministic renderer with a schema-shaped JSON payload and return a bounded "
            "output preview. dry_run defaults to true; a model-only skill reports that plainly."
        ),
        "inputSchema": {
            "type": "object",
            "required": ["skill_id", "input_payload"],
            "properties": {
                "skill_id": {"type": "string"},
                "input_payload": {
                    "type": "object",
                    "description": "Strictly extracted JSON payload.",
                },
                "dry_run": {"type": "boolean", "default": True},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "p90_verify_output",
        "description": (
            "Run one skill's scripts/check.py runtime verifier against an output card and return crisp "
            "FIX: diagnostics when it fails."
        ),
        "inputSchema": {
            "type": "object",
            "required": ["skill_id", "input_payload", "output_payload"],
            "properties": {
                "skill_id": {"type": "string"},
                "input_payload": {"type": "object"},
                "output_payload": {
                    "description": "The model's emitted output card (object or text)."
                },
            },
            "additionalProperties": False,
        },
    },
]


def dispatch_tool(
    name: str,
    arguments: dict[str, Any] | None = None,
    *,
    root: str | Path | None = None,
    db: str | Path | None = None,
) -> dict[str, Any]:
    """Dispatch one of the four meta-tools by name; unknown tools fail closed with a FIX line."""
    args = arguments if isinstance(arguments, dict) else {}
    if name == "p90_search_skills":
        return p90_search_skills(
            str(args.get("query") or ""),
            args.get("domain"),
            args.get("top_k", DEFAULT_TOP_K),
            file_exts=args.get("file_exts"),
            root=root,
            db=db,
        )
    if name == "p90_pull_skill":
        return p90_pull_skill(str(args.get("skill_id") or ""), root=root, db=db)
    if name == "p90_run_skill":
        return p90_run_skill(
            str(args.get("skill_id") or ""),
            args.get("input_payload"),
            bool(args.get("dry_run", True)),
            root=root,
            db=db,
        )
    if name == "p90_verify_output":
        return p90_verify_output(
            str(args.get("skill_id") or ""),
            args.get("input_payload"),
            args.get("output_payload"),
            root=root,
            db=db,
        )
    return {
        "ok": False,
        "error": f"FIX: unknown tool {name!r}; available: {', '.join(s['name'] for s in TOOL_SPECS)}",
    }


# ---------------------------------------------------------------------------
# MCP stdio server (exactly four tools, zero third-party dependencies)
# ---------------------------------------------------------------------------


def handle_mcp_message(
    message: dict[str, Any],
    *,
    root: str | Path | None = None,
    db: str | Path | None = None,
) -> dict[str, Any] | None:
    method = message.get("method")
    request_id = message.get("id")
    if method == "notifications/initialized" or (
        request_id is None and isinstance(method, str)
    ):
        return None
    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": request_id,
            "result": {
                "protocolVersion": MCP_PROTOCOL_VERSION,
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "p90-discovery", "version": ENGINE_VERSION},
            },
        }
    if method == "ping":
        return {"jsonrpc": "2.0", "id": request_id, "result": {}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": request_id, "result": {"tools": TOOL_SPECS}}
    if method == "tools/call":
        params = (
            message.get("params") if isinstance(message.get("params"), dict) else {}
        )
        result = dispatch_tool(
            str(params.get("name") or ""), params.get("arguments"), root=root, db=db
        )
        return {
            "jsonrpc": "2.0",
            "id": request_id,
            "result": {
                "content": [
                    {"type": "text", "text": json.dumps(result, ensure_ascii=False)}
                ],
                "isError": not bool(result.get("ok", False)),
            },
        }
    return {
        "jsonrpc": "2.0",
        "id": request_id,
        "error": {"code": -32601, "message": f"Method not found: {method}"},
    }


def serve_mcp(*, root: str | Path | None = None, db: str | Path | None = None) -> int:
    for line in sys.stdin:
        text = line.strip()
        if not text:
            continue
        try:
            message = json.loads(text)
        except ValueError:
            response: dict[str, Any] | None = {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32700, "message": "Parse error"},
            }
        else:
            if isinstance(message, dict):
                try:
                    response = handle_mcp_message(message, root=root, db=db)
                except (
                    Exception
                ) as exc:  # defensive stdio guard: never kill the server loop
                    response = {
                        "jsonrpc": "2.0",
                        "id": message.get("id"),
                        "error": {"code": -32603, "message": str(exc)},
                    }
            else:
                response = {
                    "jsonrpc": "2.0",
                    "id": None,
                    "error": {"code": -32600, "message": "Invalid Request"},
                }
        if response is not None:
            sys.stdout.write(json.dumps(response, ensure_ascii=False) + "\n")
            sys.stdout.flush()
    return 0


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def _emit(payload: Any, *, pretty: bool) -> None:
    if pretty:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        print(json.dumps(payload, separators=(",", ":"), ensure_ascii=False))


def _cmd_stats(args: argparse.Namespace) -> int:
    _emit(index_stats(root=args.root, db=args.db), pretty=args.pretty)
    return 0


def _cmd_search(args: argparse.Namespace) -> int:
    query = args.query or " ".join(args.words or [])
    result = p90_search_skills(
        query,
        args.domain,
        args.top_k,
        file_exts=args.file_exts,
        root=args.root,
        db=args.db,
    )
    _emit(result, pretty=args.pretty)
    return 0 if result.get("ok") else 1


def _cmd_pull(args: argparse.Namespace) -> int:
    result = p90_pull_skill(
        args.skill_id, root=args.root, db=args.db, cache=not args.no_cache
    )
    _emit(result, pretty=args.pretty)
    return 0 if result.get("ok") else 1


def _cmd_run(args: argparse.Namespace) -> int:
    payload = json.loads(args.input_json) if args.input_json is not None else {}
    result = p90_run_skill(
        args.skill_id, payload, not args.no_dry_run, root=args.root, db=args.db
    )
    _emit(result, pretty=args.pretty)
    return 0 if result.get("ok") else 1


def _cmd_verify(args: argparse.Namespace) -> int:
    input_payload = json.loads(args.input_json) if args.input_json is not None else {}
    output_payload = (
        json.loads(args.output_json) if args.output_json is not None else ""
    )
    result = p90_verify_output(
        args.skill_id, input_payload, output_payload, root=args.root, db=args.db
    )
    _emit(result, pretty=args.pretty)
    return 0 if result.get("ok") else 1


def _cmd_call(args: argparse.Namespace) -> int:
    arguments = json.loads(args.args) if args.args else {}
    result = dispatch_tool(args.tool, arguments, root=args.root, db=args.db)
    _emit(result, pretty=args.pretty)
    return 0 if result.get("ok") else 1


def _cmd_mcp(args: argparse.Namespace) -> int:
    return serve_mcp(root=args.root, db=args.db)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="p90_discovery_index",
        description="Project 90 v4 discovery engine: one FTS5 index, four constant meta-tools.",
    )
    parser.add_argument(
        "--root", help="Project 90 checkout root (default: auto-detected)"
    )
    parser.add_argument(
        "--db",
        help="Index file path (default: $P90_INDEX_DB or ~/.cache/p90/p90_skills_index.db)",
    )
    parser.add_argument("--pretty", action="store_true", help="Indent JSON output")
    parser.add_argument(
        "--build-index",
        action="store_true",
        help="Build the SQLite FTS5 discovery index",
    )
    parser.add_argument(
        "--build-well-known",
        action="store_true",
        help="Emit site/.well-known/agent-skills/index.json",
    )
    parser.add_argument("--out", help="Output path for --build-well-known")

    sub = parser.add_subparsers(dest="command")

    # The same three flags are accepted before or after the subcommand (SUPPRESS keeps the root
    # values when a subcommand does not set them).
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument(
        "--root", default=argparse.SUPPRESS, help="Project 90 checkout root"
    )
    common.add_argument("--db", default=argparse.SUPPRESS, help="Index file path")
    common.add_argument(
        "--pretty",
        action="store_true",
        default=argparse.SUPPRESS,
        help="Indent JSON output",
    )

    p_search = sub.add_parser("search", help="p90_search_skills", parents=[common])
    p_search.add_argument("words", nargs="*", help="Query words")
    p_search.add_argument("--query", help="Query string (overrides positional words)")
    p_search.add_argument("--domain")
    p_search.add_argument("--top-k", type=int, default=DEFAULT_TOP_K)
    p_search.add_argument("--file-ext", dest="file_exts", action="append")
    p_search.set_defaults(func=_cmd_search)

    p_pull = sub.add_parser("pull", help="p90_pull_skill", parents=[common])
    p_pull.add_argument("skill_id")
    p_pull.add_argument("--no-cache", action="store_true")
    p_pull.set_defaults(func=_cmd_pull)

    p_run = sub.add_parser("run", help="p90_run_skill", parents=[common])
    p_run.add_argument("skill_id")
    p_run.add_argument("--input-json", default="{}")
    p_run.add_argument("--no-dry-run", action="store_true")
    p_run.set_defaults(func=_cmd_run)

    p_verify = sub.add_parser("verify", help="p90_verify_output", parents=[common])
    p_verify.add_argument("skill_id")
    p_verify.add_argument("--input-json", default="{}")
    p_verify.add_argument("--output-json", default='""')
    p_verify.set_defaults(func=_cmd_verify)

    p_call = sub.add_parser(
        "call",
        help="Call one meta-tool by name with JSON arguments",
        parents=[common],
    )
    p_call.add_argument("tool")
    p_call.add_argument("--args", default="{}")
    p_call.set_defaults(func=_cmd_call)

    p_mcp = sub.add_parser(
        "mcp", help="Run the four-tool stdio MCP server", parents=[common]
    )
    p_mcp.set_defaults(func=_cmd_mcp)

    p_stats = sub.add_parser("stats", help="Print index statistics", parents=[common])
    p_stats.set_defaults(func=_cmd_stats)

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.build_index:
            stats = build_index(root=args.root, db=args.db, verbose=True)
            _emit(stats, pretty=args.pretty)
            return 0
        if args.build_well_known:
            document = build_well_known(root=args.root, db=args.db, out=args.out)
            _emit(
                {
                    "ok": True,
                    "path": str(
                        Path(args.out).expanduser()
                        if args.out
                        else find_repo_root(args.root) / WELL_KNOWN_REL
                    ),
                    "skills_count": document["skills_count"],
                    "schema_version": document["schema_version"],
                },
                pretty=args.pretty,
            )
            return 0
        if not getattr(args, "func", None):
            build_parser().print_help()
            return 1
        return int(args.func(args))
    except (
        FileNotFoundError,
        RuntimeError,
        ValueError,
        OSError,
        sqlite3.DatabaseError,
    ) as exc:
        _emit(
            {"ok": False, "error": f"FIX: {exc}"}, pretty=getattr(args, "pretty", False)
        )
        return 1


if __name__ == "__main__":
    sys.exit(main())
