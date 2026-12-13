#!/usr/bin/env python3
"""High-speed batch search and filter over realistic records with Liquid d1-2B.

Reads a JSONL batch of records (emails, tickets, call transcripts, image captions, local files,
legal or finance documents), asks the decision model at POST <base>/v1/systemone one bounded
relevance question per record, then ranks the matches by the calibrated probability and drops
every non-match BEFORE any hit is handed to a larger model such as LFM3-1.7B.

Usage:
  python3 scripts/d1_search_filter.py --query "wire transfer" --batch items.jsonl
  python3 scripts/d1_search_filter.py --query "refund" --batch items.jsonl --threshold 0.8 --json
  python3 scripts/d1_search_filter.py --query "refund" --batch items.jsonl \
      --handoff-url http://127.0.0.1:11434 --handoff-model hf.co/LiquidAI/LFM3-1.7B-GGUF:Q4_K_M

The decision backend is p90.decision.DecisionBackend, so P90_DECISION_BASE_URL works too.
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "src"))

from p90.decision import DecisionBackend, DecisionError, decision_url  # noqa: E402

DEFAULT_BASE_URL = "http://127.0.0.1:8095"
DEFAULT_THRESHOLD = 0.5
DEFAULT_HANDOFF_MODEL = "hf.co/LiquidAI/LFM3-1.7B-GGUF:Q4_K_M"

# The record keys rendered into one state, in the order the skill's Rule 2 reads them.
RENDER_KEYS = (
    "kind",
    "source",
    "filename",
    "subject",
    "title",
    "body",
    "transcript",
    "caption",
    "description",
    "tags",
)

RELEVANT_QUESTION = {
    "relevant": {
        "type": "noul",
        "instructions": (
            "relevant: true when the QUERY term, without its quotes, appears in the record subject, "
            "title, body, transcript, caption, description, filename, or tags, ignoring case; a "
            "multi-word query must appear as that whole phrase in a row, and a single word still "
            "matches inside a longer word such as invoice inside invoices. False when the query term "
            "is not in the record text."
        ),
    }
}


@dataclass
class Hit:
    """One record the decision model ranked, with its calibrated relevance probability."""

    id: str
    probability: float
    latency_ms: float
    state: str
    item: dict[str, Any] = field(default_factory=dict)
    handoff: dict[str, Any] | None = None


def item_state(query: str, item: dict[str, Any]) -> str:
    """The QUERY line plus the RECORD lines the decision model reads for one batch item."""
    lines = [f'QUERY: "{query}"', "RECORD:"]
    body = item.get("text")
    if isinstance(body, str) and body.strip() and "body" not in item:
        lines.append(f"body: {' '.join(body.split())}")
    for key in RENDER_KEYS:
        value = item.get(key)
        if isinstance(value, str) and value.strip():
            lines.append(f"{key}: {' '.join(value.split())}")
    return "\n".join(lines) + "\n"


def read_batch(path: Path) -> list[dict[str, Any]]:
    """One JSON object per line; a list-valued file is also accepted."""
    text = path.read_text(encoding="utf-8").strip()
    if not text:
        return []
    if text.startswith("["):
        data = json.loads(text)
        if not isinstance(data, list):
            raise ValueError("batch file must be JSONL or a JSON array")
        items = data
    else:
        items = [json.loads(line) for line in text.splitlines() if line.strip()]
    out: list[dict[str, Any]] = []
    for index, item in enumerate(items, start=1):
        if not isinstance(item, dict):
            raise ValueError(f"batch item {index} is not a JSON object")
        item = dict(item)
        item.setdefault("id", f"item-{index}")
        out.append(item)
    return out


def score_batch(
    backend: DecisionBackend, query: str, items: list[dict[str, Any]]
) -> list[Hit]:
    """Ask the relevance question once per item and return one Hit per item, in input order."""
    hits: list[Hit] = []
    for item in items:
        state = item_state(query, item)
        answers = backend.decide(state, RELEVANT_QUESTION)
        probability = float(answers["relevant"]["noul"])
        hits.append(
            Hit(
                id=str(item.get("id")),
                probability=probability,
                latency_ms=backend.last_latency_ms,
                state=state,
                item=item,
            )
        )
    return hits


def rank(hits: list[Hit], threshold: float) -> tuple[list[Hit], list[Hit]]:
    """Split into (matches above the threshold, dropped), matches ranked by probability desc."""
    matches = [hit for hit in hits if hit.probability >= threshold]
    dropped = [hit for hit in hits if hit.probability < threshold]
    matches.sort(key=lambda hit: hit.probability, reverse=True)
    return matches, dropped


def handoff_prompt(query: str, hit: Hit) -> str:
    return (
        "A batch filter already matched this record to the search query "
        f"with probability {hit.probability:.2f}. Query: {query}\n\n"
        f"Record {hit.id}:\n{hit.state}\n"
        "Write one short line that answers the query from this record."
    )


def ask_lfm(url: str, model: str, prompt: str, timeout: float = 60.0) -> str:
    """One non-streaming Ollama chat completion, the LFM3-1.7B handoff."""
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "stream": False,
        "options": {"temperature": 0.1},
    }
    data = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        f"{url.rstrip('/')}/api/chat",
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise DecisionError(f"handoff HTTP {exc.code} from {url}") from exc
    except (urllib.error.URLError, OSError, ValueError) as exc:
        raise DecisionError(
            f"handoff failed for {url}: {getattr(exc, 'reason', exc)}"
        ) from exc
    message = body.get("message") if isinstance(body, dict) else None
    content = (
        message.get("content") if isinstance(message, dict) else body.get("response")
    )
    if not isinstance(content, str):
        raise DecisionError(f"handoff reply from {url} has no message content")
    return content.strip()


def run_handoff(
    query: str, hits: list[Hit], url: str, model: str, timeout: float
) -> None:
    """Send ONLY the ranked matches to the larger model; dropped records never leave this process."""
    for hit in hits:
        content = ask_lfm(url, model, handoff_prompt(query, hit), timeout)
        hit.handoff = {"model": model, "content": content}


def summarize(
    hits: list[Hit],
    matches: list[Hit],
    dropped: list[Hit],
    threshold: float,
    elapsed_ms: float,
) -> dict[str, Any]:
    latencies = [hit.latency_ms for hit in hits]
    return {
        "threshold": threshold,
        "items": len(hits),
        "matched": len(matches),
        "dropped": len(dropped),
        "elapsed_ms": round(elapsed_ms, 1),
        "latency_ms": {
            "median": round(statistics.median(latencies), 1) if latencies else 0.0,
            "max": round(max(latencies), 1) if latencies else 0.0,
        },
        "matches": [
            {
                "rank": index,
                "id": hit.id,
                "probability": round(hit.probability, 6),
                "latency_ms": hit.latency_ms,
                "handoff": hit.handoff,
            }
            for index, hit in enumerate(matches, start=1)
        ],
        "dropped_ids": [hit.id for hit in dropped],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Batch search and filter records with Liquid d1-2B."
    )
    parser.add_argument(
        "--query", required=True, help="the search phrase, matched as written"
    )
    parser.add_argument(
        "--batch", required=True, type=Path, help="JSONL or JSON array of records"
    )
    parser.add_argument(
        "--threshold",
        type=float,
        default=DEFAULT_THRESHOLD,
        help=f"minimum calibrated probability to keep (default {DEFAULT_THRESHOLD})",
    )
    parser.add_argument(
        "--base-url",
        default=decision_url() or DEFAULT_BASE_URL,
        help=f"decision model base URL (default {DEFAULT_BASE_URL})",
    )
    parser.add_argument("--timeout", type=float, default=60.0)
    parser.add_argument(
        "--json", action="store_true", help="print the machine JSON summary"
    )
    parser.add_argument(
        "--handoff-url",
        default=None,
        help="Ollama base URL; ONLY matched records are sent to it",
    )
    parser.add_argument("--handoff-model", default=DEFAULT_HANDOFF_MODEL)
    args = parser.parse_args(argv)

    if not 0.0 <= args.threshold <= 1.0:
        print("error: --threshold must be between 0 and 1", file=sys.stderr)
        return 2
    try:
        items = read_batch(args.batch)
    except (OSError, ValueError) as exc:
        print(f"error: cannot read batch: {exc}", file=sys.stderr)
        return 2
    if not items:
        print("error: batch has no records", file=sys.stderr)
        return 2

    backend = DecisionBackend(args.base_url, timeout=args.timeout)
    started = time.perf_counter()
    try:
        hits = score_batch(backend, args.query, items)
        matches, dropped = rank(hits, args.threshold)
        if args.handoff_url:
            run_handoff(
                args.query, matches, args.handoff_url, args.handoff_model, args.timeout
            )
    except DecisionError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    elapsed_ms = (time.perf_counter() - started) * 1000.0

    report = summarize(hits, matches, dropped, args.threshold, elapsed_ms)
    if args.json:
        print(json.dumps(report, indent=2))
        return 0
    print(
        f"query: {args.query!r}  items: {report['items']}  matched: {report['matched']}"
        f"  dropped: {report['dropped']}  median {report['latency_ms']['median']}ms per item"
    )
    for row in report["matches"]:
        print(f"  {row['rank']:2d}. {row['probability']:.3f}  {row['id']}")
        if row["handoff"]:
            print(f"      {row['handoff']['content'][:200]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
