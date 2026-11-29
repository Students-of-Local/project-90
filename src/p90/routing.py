"""Catalog v2 compact index builder, tokenizer counter, BM25 deterministic retriever, and routing eval."""
from __future__ import annotations

import hashlib
import json
import math
import os
import platform
import re
import socket
import statistics
import subprocess
import sys
import time
import urllib.request
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from p90.backends import strip_think_tags
from p90.catalog_v2 import (
    CATALOG_INDEX_REL,
    DEFAULT_LFM3_MODEL,
    detect_llama_cpp_build,
    load_catalog_v2,
    resolve_local_gguf_path,
    sha256_file,
)
from p90.e2e import _detect_endpoint_and_model, _git_provenance, _gpu_provenance, _ollama_chat_with_timings, _openai_chat_with_timings
from p90.schema import load_jsonl, repo_root

CATALOG_SHARDS_DIR_REL = "registry/catalog-index-shards"
CATALOG_INDEX_STATS_REL = "registry/catalog-index-stats.json"
DEFAULT_CONTEXT_BUDGET = 8192
DEFAULT_BM25_THRESHOLD = 4.2

STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "in", "into",
    "is", "it", "of", "on", "or", "that", "the", "this", "to", "with", "using",
    "via", "per", "all", "one", "each", "their", "your", "our", "given", "raw",
}


def tokenize_text(text: str) -> list[str]:
    """Deterministic lowercase alphanumeric tokenizer with lightweight plural stemming."""
    raw_tokens = re.findall(r"[a-z0-9]+", text.lower())
    out: list[str] = []
    for tok in raw_tokens:
        if len(tok) < 2 or tok in STOPWORDS:
            continue
        if len(tok) > 4 and tok.endswith("ies"):
            tok = tok[:-3] + "y"
        elif len(tok) > 4 and tok.endswith("es") and tok[-3] in "sxz":
            tok = tok[:-2]
        elif len(tok) > 3 and tok.endswith("s") and not tok.endswith("ss"):
            tok = tok[:-1]
        out.append(tok)
    return out


def _truncate(text: str, max_chars: int = 100) -> str:
    compact = re.sub(r"\s+", " ", text).strip()
    if len(compact) <= max_chars:
        return compact
    return compact[: max_chars - 3].rstrip() + "..."


def _find_llama_tokenize() -> Path | None:
    candidates = [
        Path.home() / ".local" / "opt" / "llama.cpp-b12823" / "llama-tokenize",
        Path.home() / ".local" / "opt" / "llama.cpp-b12359" / "llama-tokenize",
    ]
    opt_dir = Path.home() / ".local" / "opt"
    if opt_dir.is_dir():
        for p in sorted(opt_dir.glob("llama.cpp-*/llama-tokenize"), reverse=True):
            if p not in candidates:
                candidates.append(p)
    for c in candidates:
        if c.is_file() and os.access(c, os.X_OK):
            return c
    return None


def count_tokens_lfm3(text: str, *, endpoint: str | None = None) -> tuple[int, str]:
    """Measure token count with LFM3-1.7B tokenizer (llama-tokenize GGUF > endpoint /tokenize > char estimate)."""
    gguf_path = resolve_local_gguf_path(DEFAULT_LFM3_MODEL["gguf_sha256"])
    llama_tok = _find_llama_tokenize()

    if llama_tok is not None and gguf_path is not None:
        try:
            proc = subprocess.run(
                [str(llama_tok), "-m", str(gguf_path), "--stdin", "--ids"],
                input=text,
                capture_output=True,
                text=True,
                timeout=30,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                # --ids outputs a JSON-like list `[1, 2, 3]` or space/newline-separated ints
                nums = re.findall(r"\b\d+\b", proc.stdout)
                if nums:
                    return len(nums), f"llama-tokenize ({llama_tok.parent.name}, LFM3-1.7B-Q4_K_M.gguf)"
        except Exception:
            pass

    if endpoint:
        try:
            req = urllib.request.Request(
                f"{endpoint.rstrip('/')}/tokenize",
                data=json.dumps({"content": text}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                toks = data.get("tokens")
                if isinstance(toks, list):
                    return len(toks), f"server /tokenize ({endpoint})"
        except Exception:
            pass

    # Fallback: measure via Ollama /api/generate with num_predict=1 to read exact prompt_eval_count
    ollama_url = (endpoint or "http://127.0.0.1:11434").rstrip("/")
    try:
        req = urllib.request.Request(
            f"{ollama_url}/api/generate",
            data=json.dumps(
                {
                    "model": f"hf.co/{DEFAULT_LFM3_MODEL['hf_repo']}:{DEFAULT_LFM3_MODEL['quant']}",
                    "prompt": text,
                    "stream": False,
                    "options": {"num_predict": 1, "num_ctx": max(8192, min(131072, len(text) // 2 + 512))},
                }
            ).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=60) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            pec = data.get("prompt_eval_count")
            if isinstance(pec, int) and pec > 0:
                return pec, f"ollama prompt_eval_count ({DEFAULT_LFM3_MODEL['hf_repo']}:{DEFAULT_LFM3_MODEL['quant']})"
    except Exception:
        pass

    # Conservative deterministic fallback if offline and no tokenizer binary available
    return max(1, len(text) // 4), "chars_div_4_estimate (no local tokenizer reachable)"


def build_catalog_index(
    root: Path | None = None,
    *,
    ctx_budget: int = DEFAULT_CONTEXT_BUDGET,
    endpoint: str | None = None,
    write: bool = True,
) -> dict[str, Any]:
    """Generate compact registry/catalog-index.jsonl, measure LFM3-1.7B tokens, and shard by domain if needed."""
    base = root or repo_root()
    doc = load_catalog_v2(base)
    entries = doc.get("entries", [])

    rows: list[dict[str, Any]] = []
    for entry in entries:
        eid = entry["id"]
        jk = entry["job_kind"]
        examples: list[str] = []

        # For tested entries, extract 1-2 short truncated dev inputs (never heldout expected answers!)
        if entry.get("status") == "tested" and entry.get("skill"):
            skill_dir = (base / entry["skill"]["path"]).parent
            dev_path = skill_dir / "evals" / "dev.jsonl"
            if dev_path.is_file():
                for case in load_jsonl(dev_path)[:2]:
                    inp = case["input"]
                    examples.append(_truncate(inp if isinstance(inp, str) else json.dumps(inp), 90))
        if not examples:
            examples = [_truncate(jk["description_one_line"], 90)]

        row = {
            "id": eid,
            "domain": entry["domain"],
            "name": jk["name"],
            "synonyms": jk["synonyms"][:6],
            "examples": examples[:3],
            "description": _truncate(jk["description_one_line"], 140),
            "status": entry["status"],
        }
        rows.append(row)

    jsonl_text = "\n".join(json.dumps(r, ensure_ascii=False, separators=(",", ":")) for r in rows) + "\n"
    index_path = base / CATALOG_INDEX_REL
    if write:
        index_path.parent.mkdir(parents=True, exist_ok=True)
        index_path.write_text(jsonl_text, encoding="utf-8")

    # Measure full index token count
    full_tokens, tokenizer_source = count_tokens_lfm3(jsonl_text, endpoint=endpoint)
    usable_ctx = int(ctx_budget * 0.75)  # reserve 25% for system instructions, query, and output
    fits_full = full_tokens <= usable_ctx

    # Group into domain shards
    by_domain: dict[str, list[dict[str, Any]]] = {}
    for r in rows:
        by_domain.setdefault(r["domain"], []).append(r)

    shards_dir = base / CATALOG_SHARDS_DIR_REL
    if write:
        shards_dir.mkdir(parents=True, exist_ok=True)

    shard_stats: dict[str, dict[str, Any]] = {}
    for dom in sorted(by_domain):
        dom_rows = by_domain[dom]
        dom_text = "\n".join(json.dumps(r, ensure_ascii=False, separators=(",", ":")) for r in dom_rows) + "\n"
        shard_path = shards_dir / f"{dom}.jsonl"
        if write:
            shard_path.write_text(dom_text, encoding="utf-8")
        # Measure each shard directly when llama-tokenize is fast, else proportional/direct
        if "llama-tokenize" in tokenizer_source or "server /tokenize" in tokenizer_source:
            tok_cnt, _ = count_tokens_lfm3(dom_text, endpoint=endpoint)
        else:
            # Exact ratio from full_tokens measured by LFM3 tokenizer
            tok_cnt = max(1, round(full_tokens * (len(dom_text) / max(1, len(jsonl_text)))))
        shard_stats[dom] = {
            "path": f"{CATALOG_SHARDS_DIR_REL}/{dom}.jsonl",
            "entries": len(dom_rows),
            "bytes": len(dom_text.encode("utf-8")),
            "tokens": tok_cnt,
            "fits_usable_ctx": tok_cnt <= usable_ctx,
        }

    stats: dict[str, Any] = {
        "index_path": CATALOG_INDEX_REL,
        "index_sha256": hashlib.sha256(jsonl_text.encode("utf-8")).hexdigest(),
        "entries_count": len(rows),
        "bytes": len(jsonl_text.encode("utf-8")),
        "tokens": full_tokens,
        "tokenizer": tokenizer_source,
        "assumed_ctx": ctx_budget,
        "usable_ctx": usable_ctx,
        "fits_full_index": fits_full,
        "sharded_by": "domain",
        "shards_count": len(shard_stats),
        "max_shard_tokens": max((s["tokens"] for s in shard_stats.values()), default=0),
        "min_shard_tokens": min((s["tokens"] for s in shard_stats.values()), default=0),
        "shards": shard_stats,
    }
    if write:
        stats_path = base / CATALOG_INDEX_STATS_REL
        stats_path.write_text(json.dumps(stats, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    return stats


def load_catalog_index(root: Path | None = None) -> list[dict[str, Any]]:
    base = root or repo_root()
    idx_path = base / CATALOG_INDEX_REL
    if not idx_path.is_file():
        build_catalog_index(base, write=True)
    return [json.loads(ln) for ln in idx_path.read_text(encoding="utf-8").splitlines() if ln.strip()]


def _normalize_exact_key(text: str) -> str:
    """Normalize an entry id, job name, or synonym for deterministic exact-key matching."""
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


class BM25Router:
    """Deterministic Exact-Key + Okapi BM25 retriever (Robertson & Zaragoza 2009) with id tie-breaking."""

    def __init__(
        self,
        entries: list[dict[str, Any]],
        *,
        k1: float = 1.5,
        b: float = 0.75,
        threshold: float = DEFAULT_BM25_THRESHOLD,
    ) -> None:
        self.entries = sorted(entries, key=lambda e: e["id"])
        self.k1 = k1
        self.b = b
        self.threshold = threshold

        self.docs_tf: list[Counter[str]] = []
        self.doc_lens: list[int] = []
        # Exact normalized key -> sorted list of matching entries (deterministic tie-break by id)
        self.exact_id_map: dict[str, dict[str, Any]] = {}
        self.exact_name_map: dict[str, list[dict[str, Any]]] = {}
        self.exact_synonym_map: dict[str, list[dict[str, Any]]] = {}
        df: Counter[str] = Counter()

        for entry in self.entries:
            norm_id = _normalize_exact_key(entry["id"])
            if norm_id:
                self.exact_id_map[norm_id] = entry
            norm_name = _normalize_exact_key(entry.get("name", ""))
            if norm_name:
                self.exact_name_map.setdefault(norm_name, []).append(entry)
            for syn in entry.get("synonyms", []):
                norm_syn = _normalize_exact_key(str(syn))
                if norm_syn:
                    self.exact_synonym_map.setdefault(norm_syn, []).append(entry)

            id_text = entry["id"].replace("-", " ")
            name_text = entry.get("name", "")
            syn_text = " ".join(entry.get("synonyms", []))
            dom_text = entry.get("domain", "").replace("-", " ")
            desc_text = entry.get("description", "")
            tokens = (
                tokenize_text(id_text) * 2
                + tokenize_text(name_text) * 2
                + tokenize_text(syn_text) * 2
                + tokenize_text(dom_text)
                + tokenize_text(desc_text)
            )
            tf = Counter(tokens)
            self.docs_tf.append(tf)
            self.doc_lens.append(len(tokens))
            for term in tf:
                df[term] += 1

        self.n_docs = len(self.entries)
        self.avgdl = (sum(self.doc_lens) / self.n_docs) if self.n_docs else 1.0
        self.idf: dict[str, float] = {}
        for term, freq in df.items():
            self.idf[term] = math.log(1.0 + (self.n_docs - freq + 0.5) / (freq + 0.5))

    def _exact_match(self, query: str) -> tuple[dict[str, Any] | None, str | None]:
        norm_q = _normalize_exact_key(query)
        if not norm_q:
            return None, None
        if norm_q in self.exact_id_map:
            return self.exact_id_map[norm_q], "exact_id"
        if norm_q in self.exact_name_map:
            return self.exact_name_map[norm_q][0], "exact_name"
        if norm_q in self.exact_synonym_map and len(self.exact_synonym_map[norm_q]) == 1:
            return self.exact_synonym_map[norm_q][0], "exact_synonym"
        return None, None

    def score_query(self, query: str) -> list[tuple[float, dict[str, Any]]]:
        q_tokens = tokenize_text(query)
        if not q_tokens:
            return []
        q_unique = set(q_tokens)
        scored: list[tuple[float, dict[str, Any]]] = []
        for idx, entry in enumerate(self.entries):
            tf = self.docs_tf[idx]
            dl = self.doc_lens[idx]
            s = 0.0
            for term in q_unique:
                f = tf.get(term, 0)
                if f == 0:
                    continue
                idf = self.idf.get(term, 0.0)
                denom = f + self.k1 * (1.0 - self.b + self.b * (dl / self.avgdl))
                s += idf * ((f * (self.k1 + 1.0)) / denom)
            if s > 0.0:
                scored.append((round(s, 4), entry))

        scored.sort(key=lambda pair: (-pair[0], pair[1]["id"]))
        return scored

    def route(self, query: str, *, k: int = 5, threshold: float | None = None) -> dict[str, Any]:
        eff_thresh = self.threshold if threshold is None else threshold
        exact_entry, match_kind = self._exact_match(query)
        ranked = self.score_query(query)

        if exact_entry is not None:
            top_rest = [(sc, e) for sc, e in ranked if e["id"] != exact_entry["id"]][: max(0, k - 1)]
            candidates = [
                {
                    "id": exact_entry["id"],
                    "score": 999.0,
                    "match_type": match_kind,
                    "domain": exact_entry["domain"],
                    "name": exact_entry["name"],
                    "status": exact_entry["status"],
                    "description": exact_entry["description"],
                }
            ] + [
                {
                    "id": e["id"],
                    "score": sc,
                    "match_type": "bm25",
                    "domain": e["domain"],
                    "name": e["name"],
                    "status": e["status"],
                    "description": e["description"],
                }
                for sc, e in top_rest
            ]
            return {
                "query": query,
                "decision": exact_entry["id"],
                "match_type": match_kind,
                "no_match": False,
                "top_score": 999.0,
                "threshold": eff_thresh,
                "candidates": candidates,
            }

        top = ranked[:k]
        candidates = [
            {
                "id": e["id"],
                "score": sc,
                "match_type": "bm25",
                "domain": e["domain"],
                "name": e["name"],
                "status": e["status"],
                "description": e["description"],
            }
            for sc, e in top
        ]
        if not candidates or candidates[0]["score"] < eff_thresh:
            return {
                "query": query,
                "decision": "no_match",
                "match_type": "no_match",
                "no_match": True,
                "top_score": candidates[0]["score"] if candidates else 0.0,
                "threshold": eff_thresh,
                "candidates": candidates,
            }
        return {
            "query": query,
            "decision": candidates[0]["id"],
            "match_type": "bm25",
            "no_match": False,
            "top_score": candidates[0]["score"],
            "threshold": eff_thresh,
            "candidates": candidates,
        }


def _parse_routed_id(raw_text: str, allowed_ids: set[str]) -> str:
    """Parse LFM3-1.7B routing output into an entry id or 'no_match'."""
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        if len(lines) >= 2 and lines[-1].strip() == "```":
            cleaned = "\n".join(lines[1:-1]).strip()

    # Try JSON object first
    if cleaned.startswith("{"):
        try:
            obj = json.loads(cleaned)
            if isinstance(obj, dict):
                cand = str(obj.get("id") or obj.get("entry_id") or obj.get("decision") or "").strip().lower()
                if cand == "no_match":
                    return "no_match"
                if cand in allowed_ids:
                    return cand
        except json.JSONDecodeError:
            pass

    low = cleaned.lower()
    if low == "no_match" or '"no_match"' in low or re.search(r"\bno_match\b", low):
        # Only return no_match if no allowed id is explicitly chosen as the sole line
        first_tok = re.sub(r"[^a-z0-9_-]", "", low.splitlines()[0].strip()) if low.splitlines() else ""
        if first_tok not in allowed_ids:
            return "no_match"

    # Match exact slug token in output
    for token in re.findall(r"[a-z0-9][a-z0-9-]{2,}", low):
        if token in allowed_ids:
            return token
    return "no_match"


def compute_routing_metrics(records: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute top-1 accuracy, in-catalog accuracy, no_match precision/recall, and wrong-entry rate."""
    total = len(records)
    correct = sum(1 for r in records if r["predicted"] == r["expected"])
    in_cat = [r for r in records if r["expected"] != "no_match"]
    out_cat = [r for r in records if r["expected"] == "no_match"]

    in_cat_correct = sum(1 for r in in_cat if r["predicted"] == r["expected"])
    # no_match precision & recall
    tp_nm = sum(1 for r in records if r["expected"] == "no_match" and r["predicted"] == "no_match")
    fp_nm = sum(1 for r in records if r["expected"] != "no_match" and r["predicted"] == "no_match")
    fn_nm = sum(1 for r in records if r["expected"] == "no_match" and r["predicted"] != "no_match")

    nm_prec = (tp_nm / (tp_nm + fp_nm)) if (tp_nm + fp_nm) > 0 else 0.0
    nm_rec = (tp_nm / (tp_nm + fn_nm)) if (tp_nm + fn_nm) > 0 else 0.0

    # wrong_entry_rate: model/retriever selected a catalog entry id that is NOT the expected id
    wrong_entry = sum(
        1 for r in records if r["predicted"] != "no_match" and r["predicted"] != r["expected"]
    )

    return {
        "total": total,
        "in_catalog_count": len(in_cat),
        "out_of_catalog_count": len(out_cat),
        "top1_accuracy": round((correct / total) * 100.0, 2) if total else 0.0,
        "in_catalog_top1_accuracy": round((in_cat_correct / len(in_cat)) * 100.0, 2) if in_cat else 0.0,
        "no_match_precision": round(nm_prec * 100.0, 2),
        "no_match_recall": round(nm_rec * 100.0, 2),
        "wrong_entry_count": wrong_entry,
        "wrong_entry_rate": round((wrong_entry / total) * 100.0, 2) if total else 0.0,
    }


def _call_model_route(
    *,
    backend_kind: str,
    endpoint: str,
    api_model: str,
    task_query: str,
    candidate_lines: str,
    allowed_ids: set[str],
    seed: int = 1,
    ctx: int = 8192,
) -> tuple[str, str, int, int, float, float]:
    sys_prompt = (
        "You are a Project 90 catalog router. Given a user task and a compact list of catalog entries, "
        "select the SINGLE best matching entry `id`, OR output `no_match` if NONE of the listed entries "
        "genuinely matches the task's core job. Output ONLY one raw JSON object: "
        '{"id": "<exact entry id or no_match>"} with no markdown fences and no explanation.'
    )
    user_prompt = f"User task:\n{task_query}\n\nCandidate catalog entries:\n{candidate_lines}\n\nJSON:"
    messages = [
        {"role": "system", "content": sys_prompt},
        {"role": "user", "content": user_prompt},
    ]
    if backend_kind == "ollama":
        resp = _ollama_chat_with_timings(
            endpoint,
            api_model,
            messages,
            seed=seed,
            temperature=0.0,
            max_tokens=64,
            ctx=ctx,
            top_p=1.0,
            top_k=50,
            think=False,
        )
    else:
        resp = _openai_chat_with_timings(
            endpoint,
            api_model,
            messages,
            seed=seed,
            temperature=0.0,
            max_tokens=64,
            top_p=1.0,
            top_k=50,
            think=False,
        )
    raw = resp["content"]
    pred = _parse_routed_id(raw, allowed_ids)
    return pred, raw, resp["tokens_in"], resp["tokens_out"], resp["latency_ms"], resp["decode_tok_per_sec"]


def calibrate_bm25_threshold(router: BM25Router, dev_cases: list[dict[str, Any]]) -> float:
    """Calibrate BM25 no_match threshold on dev split ONLY (maximizing top1_accuracy, tie-break lower wrong_entry_rate)."""
    best_t = DEFAULT_BM25_THRESHOLD
    best_key = (-1.0, -1.0)
    for t_int in range(15, 95, 5):
        thresh = t_int / 10.0
        recs = [
            {"expected": c["expected_id"], "predicted": router.route(c["query"], k=5, threshold=thresh)["decision"]}
            for c in dev_cases
        ]
        m = compute_routing_metrics(recs)
        key = (m["top1_accuracy"], -m["wrong_entry_rate"])
        if key > best_key:
            best_key = key
            best_t = thresh
    return best_t


def run_route_eval(
    *,
    root: Path | None = None,
    endpoint: str | None = None,
    k: int = 5,
    sealed_path: Path | None = None,
    verbose: bool = True,
    save: bool = True,
) -> tuple[dict[str, Any], Path | None]:
    """Run routing evaluation on dev and sealed splits across all three conditions."""
    base = root or repo_root()
    index_entries = load_catalog_index(base)
    index_stats_path = base / CATALOG_INDEX_STATS_REL
    index_stats = (
        json.loads(index_stats_path.read_text(encoding="utf-8"))
        if index_stats_path.is_file()
        else build_catalog_index(base, write=True)
    )

    dev_path = base / "evals" / "routing" / "dev.jsonl"
    if not dev_path.is_file():
        raise FileNotFoundError(f"Missing routing dev split: {dev_path}. Run route_eval_gen first.")
    dev_cases = [json.loads(ln) for ln in dev_path.read_text(encoding="utf-8").splitlines() if ln.strip()]

    commit_path = base / "evals" / "routing" / "sealed-commitment.json"
    commitment = json.loads(commit_path.read_text(encoding="utf-8")) if commit_path.is_file() else {}
    eff_sealed = sealed_path or Path(os.path.expanduser(commitment.get("sealed_path", "~/.p90-sealed/2026-11-28/routing-heldout.jsonl")))
    sealed_cases: list[dict[str, Any]] = []
    if eff_sealed.is_file():
        actual_sha = sha256_file(eff_sealed)
        if commitment.get("sha256") and actual_sha != commitment["sha256"]:
            raise ValueError(f"Sealed routing split SHA-256 mismatch: expected {commitment['sha256']}, got {actual_sha}")
        sealed_cases = [json.loads(ln) for ln in eff_sealed.read_text(encoding="utf-8").splitlines() if ln.strip()]

    # Build deterministic BM25 router and calibrate threshold strictly on dev
    router = BM25Router(index_entries)
    calibrated_threshold = calibrate_bm25_threshold(router, dev_cases)
    router.threshold = calibrated_threshold

    # Connect to LFM3-1.7B endpoint using catalog metadata
    doc = load_catalog_v2(base)
    ref_entry = next(e for e in doc["entries"] if e["status"] == "tested")
    eff_endpoint = endpoint or ref_entry["runtime"]["endpoint_hint"]
    backend_kind, api_model, server_build, probe_info = _detect_endpoint_and_model(ref_entry, eff_endpoint)
    gguf_path = resolve_local_gguf_path(DEFAULT_LFM3_MODEL["gguf_sha256"])
    gguf_sha = sha256_file(gguf_path) if gguf_path else DEFAULT_LFM3_MODEL["gguf_sha256"]

    by_domain: dict[str, list[dict[str, Any]]] = {}
    for e in index_entries:
        by_domain.setdefault(e["domain"], []).append(e)

    # Condition (iii) mode: full index if it fits usable_ctx, else domain shard (selected by BM25 top-1 domain)
    full_fits = bool(index_stats.get("fits_full_index"))
    cond3_mode = "full_index" if full_fits else "domain_shard_via_bm25_top1_domain"

    start_dt = datetime.now(timezone.utc)
    t_wall0 = time.perf_counter()
    decode_tps_samples: list[float] = []
    total_tokens_out = 0

    def _eval_split(split_name: str, cases: list[dict[str, Any]], *, record_queries: bool) -> dict[str, Any]:
        nonlocal total_tokens_out
        c1_recs: list[dict[str, Any]] = []
        c2_recs: list[dict[str, Any]] = []
        c3_recs: list[dict[str, Any]] = []

        for idx, case in enumerate(cases, start=1):
            q = case["query"]
            exp_id = case["expected_id"]

            # Condition (i): BM25 retrieval-only
            r = router.route(q, k=k, threshold=calibrated_threshold)
            c1_pred = r["decision"]
            c1_recs.append({"id": case["id"], "expected": exp_id, "predicted": c1_pred, "top_score": r["top_score"]})

            # Condition (ii): LFM3-1.7B + retrieval (top-k candidates)
            cand_lines = "\n".join(
                f"- {c['id']} ({c['domain']}): {c['name']} — {c['description']}" for c in r["candidates"]
            ) or "(none)"
            allowed_c2 = {c["id"] for c in r["candidates"]}
            c2_pred, c2_raw, tin2, tout2, lat2, tps2 = _call_model_route(
                backend_kind=backend_kind,
                endpoint=eff_endpoint,
                api_model=api_model,
                task_query=q,
                candidate_lines=cand_lines,
                allowed_ids=allowed_c2,
                seed=idx,
            )
            total_tokens_out += tout2
            if tps2 > 0:
                decode_tps_samples.append(tps2)
            rec2: dict[str, Any] = {"id": case["id"], "expected": exp_id, "predicted": c2_pred, "latency_ms": lat2}
            if record_queries:
                rec2["raw_reply"] = c2_raw
            c2_recs.append(rec2)

            # Condition (iii): LFM3-1.7B + full index OR domain shard (when full index exceeds 8K usable ctx)
            if full_fits:
                pool = index_entries
            else:
                top_dom = r["candidates"][0]["domain"] if r["candidates"] else sorted(by_domain)[0]
                pool = by_domain.get(top_dom, [])
            shard_lines = "\n".join(
                f"- {e['id']}: {e['name']} — {e['description']}" for e in pool
            )
            allowed_c3 = {e["id"] for e in pool}
            c3_pred, c3_raw, tin3, tout3, lat3, tps3 = _call_model_route(
                backend_kind=backend_kind,
                endpoint=eff_endpoint,
                api_model=api_model,
                task_query=q,
                candidate_lines=shard_lines,
                allowed_ids=allowed_c3,
                seed=idx + 1000,
            )
            total_tokens_out += tout3
            if tps3 > 0:
                decode_tps_samples.append(tps3)
            rec3: dict[str, Any] = {
                "id": case["id"],
                "expected": exp_id,
                "predicted": c3_pred,
                "shard_size": len(pool),
                "latency_ms": lat3,
            }
            if record_queries:
                rec3["raw_reply"] = c3_raw
            c3_recs.append(rec3)

            if verbose and (idx <= 3 or idx % 10 == 0 or idx == len(cases)):
                # NEVER print sealed query text!
                print(
                    f"  [routing {split_name:6s} {idx:3d}/{len(cases)}] case={case['id']:22s} "
                    f"bm25={'OK' if c1_pred == exp_id else 'MISS'} "
                    f"lfm3+bm25={'OK' if c2_pred == exp_id else 'MISS'} "
                    f"lfm3+shard={'OK' if c3_pred == exp_id else 'MISS'}",
                    flush=True,
                )

        out: dict[str, Any] = {
            "count": len(cases),
            "conditions": {
                "retrieval_only": {
                    "metrics": compute_routing_metrics(c1_recs),
                    "records": c1_recs if record_queries else [],
                },
                "lfm3_plus_retrieval": {
                    "metrics": compute_routing_metrics(c2_recs),
                    "records": c2_recs if record_queries else [],
                },
                "lfm3_full_or_shard": {
                    "mode": cond3_mode,
                    "metrics": compute_routing_metrics(c3_recs),
                    "records": c3_recs if record_queries else [],
                },
            },
        }
        return out

    splits_out: dict[str, Any] = {
        "dev": _eval_split("dev", dev_cases, record_queries=True),
    }
    if sealed_cases:
        # Never persist sealed prompt contents/raw text in committed results — only metrics!
        splits_out["sealed"] = _eval_split("sealed", sealed_cases, record_queries=False)

    wall_sec = round(time.perf_counter() - t_wall0, 2)
    end_dt = datetime.now(timezone.utc)
    git_sha, git_dirty, git_dirty_files = _git_provenance(base)

    result: dict[str, Any] = {
        "schema_version": "2.0",
        "kind": "routing_eval",
        "bm25_k": k,
        "bm25_calibrated_threshold": calibrated_threshold,
        "condition3_mode": cond3_mode,
        "index_stats": {
            "entries_count": index_stats["entries_count"],
            "tokens": index_stats["tokens"],
            "tokenizer": index_stats["tokenizer"],
            "assumed_ctx": index_stats["assumed_ctx"],
            "usable_ctx": index_stats["usable_ctx"],
            "fits_full_index": index_stats["fits_full_index"],
            "shards_count": index_stats["shards_count"],
            "max_shard_tokens": index_stats["max_shard_tokens"],
        },
        "sealed_commitment": commitment if commitment else None,
        "provenance": {
            "git_sha": git_sha,
            "git_dirty": git_dirty,
            "gguf_path": str(gguf_path) if gguf_path else None,
            "gguf_sha256": gguf_sha,
            "model_hf_repo": DEFAULT_LFM3_MODEL["hf_repo"],
            "model_file": DEFAULT_LFM3_MODEL["file"],
            "model_quant": DEFAULT_LFM3_MODEL["quant"],
            "model_params_b": DEFAULT_LFM3_MODEL["params_b"],
            "api_model": api_model,
            "endpoint": eff_endpoint,
            "endpoint_kind": backend_kind,
            "probe": probe_info,
            "llama_cpp_build": server_build if backend_kind == "openai" else detect_llama_cpp_build(),
            "server_build": server_build,
            "argv": list(sys.argv),
            "ctx": 8192,
            "n_parallel": 1,
            "sampling": {"temperature": 0.0, "top_p": 1.0, "top_k": 50, "think": False, "max_tokens": 64},
            "gpus": _gpu_provenance(),
            "host": {
                "hostname": socket.gethostname(),
                "system": platform.system(),
                "release": platform.release(),
                "machine": platform.machine(),
                "python": platform.python_version(),
            },
            "start_time_utc": start_dt.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "end_time_utc": end_dt.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "wall_sec": wall_sec,
        },
        "throughput": {
            "median_decode_tok_per_sec": round(statistics.median(decode_tps_samples), 1) if decode_tps_samples else 0.0,
            "aggregate_tok_per_sec": round(total_tokens_out / wall_sec, 1) if wall_sec > 0 else 0.0,
            "total_tokens_out": total_tokens_out,
            "wall_sec": wall_sec,
        },
        "splits": splits_out,
    }

    saved_path: Path | None = None
    if save:
        ts = start_dt.strftime("%Y%m%dT%H%M%SZ")
        out_dir = base / "results" / "routing"
        out_dir.mkdir(parents=True, exist_ok=True)
        saved_path = out_dir / f"{ts}.json"
        saved_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    return result, saved_path


def run_bm25_exact_sealed_v2(
    *,
    root: Path | None = None,
    k: int = 5,
    save: bool = True,
) -> tuple[dict[str, Any], Path | None]:
    """Evaluate ONLY the deterministic Exact-Key + BM25 router on the new v2 sealed routing set (0 LLM calls)."""
    base = root or repo_root()
    index_entries = load_catalog_index(base)
    dev_path = base / "evals" / "routing" / "dev.jsonl"
    dev_cases = [json.loads(ln) for ln in dev_path.read_text(encoding="utf-8").splitlines() if ln.strip()]

    commit_path = base / "evals" / "routing" / "sealed-commitment-v2.json"
    commitment = json.loads(commit_path.read_text(encoding="utf-8"))
    sealed_path = Path(os.path.expanduser(commitment["sealed_path"]))
    actual_sha = sha256_file(sealed_path)
    if actual_sha != commitment["sha256"]:
        raise ValueError(f"Sealed v2 routing split SHA-256 mismatch: {actual_sha} != {commitment['sha256']}")
    sealed_cases = [json.loads(ln) for ln in sealed_path.read_text(encoding="utf-8").splitlines() if ln.strip()]

    router = BM25Router(index_entries)
    calibrated_threshold = calibrate_bm25_threshold(router, dev_cases)
    router.threshold = calibrated_threshold

    def _run_split(cases: list[dict[str, Any]]) -> dict[str, Any]:
        recs = []
        by_kind: dict[str, list[dict[str, Any]]] = {}
        for c in cases:
            out = router.route(c["query"], k=k, threshold=calibrated_threshold)
            rec = {
                "id": c["id"],
                "expected": c["expected_id"],
                "predicted": out["decision"],
                "match_type": out["match_type"],
                "top_score": out["top_score"],
            }
            recs.append(rec)
            qk = c.get("query_kind", "out_of_catalog" if c["expected_id"] == "no_match" else "paraphrase")
            by_kind.setdefault(qk, []).append(rec)
        return {
            "count": len(cases),
            "metrics": compute_routing_metrics(recs),
            "by_query_kind": {qk: compute_routing_metrics(rs) for qk, rs in sorted(by_kind.items())},
        }

    start_dt = datetime.now(timezone.utc)
    git_sha, git_dirty, _ = _git_provenance(base)
    result: dict[str, Any] = {
        "schema_version": "2.0",
        "kind": "routing_eval_bm25_exact_v2",
        "evidence_status": "evidence",
        "router": "exact_key_plus_bm25",
        "bm25_k": k,
        "bm25_calibrated_threshold": calibrated_threshold,
        "sealed_commitment_v2": commitment,
        "provenance": {
            "git_sha": git_sha,
            "git_dirty": git_dirty,
            "timestamp_utc": start_dt.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "llm_calls": 0,
        },
        "splits": {
            "dev": _run_split(dev_cases),
            "sealed_v2": _run_split(sealed_cases),
        },
    }
    saved_path: Path | None = None
    if save:
        ts = start_dt.strftime("%Y%m%dT%H%M%SZ")
        out_dir = base / "results" / "routing"
        out_dir.mkdir(parents=True, exist_ok=True)
        saved_path = out_dir / f"{ts}-bm25-exact-v2.json"
        saved_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return result, saved_path
