#!/usr/bin/env python3
"""Run unittest discovery in parallel across worker subprocesses.

Discovers every test under ``tests/`` with the same loader semantics as
``python3 -m unittest discover -s tests -t .``, distributes test IDs
round-robin across worker processes, and exits non-zero on any failure,
error, crashed worker, or mismatched test count.

Standard library only.
"""
from __future__ import annotations

import argparse
import io
import json
import os
import subprocess
import sys
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Iterable

ROOT = Path(__file__).resolve().parent.parent
RESULT_PREFIX = "__P90_PARALLEL_RESULT__:"


def _iter_test_ids(suite: unittest.TestSuite) -> Iterable[str]:
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from _iter_test_ids(item)
        else:
            if item.id().startswith("unittest.loader._FailedTest."):
                raise RuntimeError(f"Failed to import test module: {item.id()}")
            yield item.id()


def discover_test_ids(start_dir: str = "tests", top_level_dir: str = ".", pattern: str = "test_*.py") -> list[str]:
    loader = unittest.TestLoader()
    suite = loader.discover(start_dir=start_dir, pattern=pattern, top_level_dir=top_level_dir)
    return list(_iter_test_ids(suite))


def partition_tests(
    test_ids: list[str],
    workers: int,
    excludes: list[str] | None = None,
    *,
    shard_index: int = 0,
    shard_count: int = 1,
) -> tuple[list[list[str]], list[str]]:
    patterns = [p for p in (excludes or []) if p]
    excluded: list[str] = []
    kept: list[str] = []
    for tid in test_ids:
        if any(p in tid for p in patterns):
            excluded.append(tid)
        else:
            kept.append(tid)
    if shard_count > 1:
        kept = sorted(kept)[shard_index::shard_count]
    n_workers = max(1, min(workers, len(kept))) if kept else 1
    buckets: list[list[str]] = [[] for _ in range(n_workers)]
    for idx, tid in enumerate(kept):
        buckets[idx % n_workers].append(tid)
    return [b for b in buckets if b], excluded


def _run_worker(start_dir: str, top_level_dir: str) -> int:
    top_abs = str(Path(top_level_dir).resolve())
    start_abs = str(Path(start_dir).resolve())
    for p in (top_abs, start_abs):
        if p not in sys.path:
            sys.path.insert(0, p)

    raw = sys.stdin.read()
    test_ids = [line.strip() for line in raw.splitlines() if line.strip()]
    loader = unittest.TestLoader()
    suite = loader.loadTestsFromNames(test_ids)
    buf = io.StringIO()
    runner = unittest.TextTestRunner(stream=buf, verbosity=1)
    t0 = time.monotonic()
    res = runner.run(suite)
    elapsed = time.monotonic() - t0
    payload = {
        "assigned": len(test_ids),
        "ran": res.testsRun,
        "failures": len(res.failures),
        "errors": len(res.errors),
        "skipped": len(res.skipped),
        "ok": res.wasSuccessful() and res.testsRun == len(test_ids),
        "elapsed": round(elapsed, 3),
        "output": buf.getvalue() if not res.wasSuccessful() else "",
    }
    print(f"\n{RESULT_PREFIX}{json.dumps(payload)}", flush=True)
    return 0 if payload["ok"] else 1


def _spawn_worker(
    worker_id: int,
    test_ids: list[str],
    start_dir: str,
    top_level_dir: str,
) -> dict:
    cmd = [
        sys.executable,
        str(Path(__file__).resolve()),
        "--worker",
        "--start-dir",
        start_dir,
        "--top-level-dir",
        top_level_dir,
    ]
    proc = subprocess.run(
        cmd,
        input="\n".join(test_ids) + "\n",
        capture_output=True,
        text=True,
        cwd=str(Path(top_level_dir).resolve()),
    )
    payload = None
    for line in proc.stdout.splitlines():
        if line.startswith(RESULT_PREFIX):
            payload = json.loads(line[len(RESULT_PREFIX):])
            break
    if payload is None:
        return {
            "worker": worker_id,
            "assigned": len(test_ids),
            "ran": 0,
            "failures": 0,
            "errors": 1,
            "skipped": 0,
            "ok": False,
            "elapsed": 0.0,
            "output": f"Worker {worker_id} crashed (rc={proc.returncode}):\n{proc.stdout}\n{proc.stderr}",
        }
    payload["worker"] = worker_id
    if proc.returncode != 0:
        payload["ok"] = False
        if not payload["output"]:
            payload["output"] = proc.stderr or proc.stdout
    return payload


def _default_workers() -> int:
    raw = os.environ.get("TENTMAKER_JOBS", "").strip()
    if raw.isdigit() and int(raw) >= 1:
        return int(raw)
    return os.cpu_count() or 4


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run unittest discovery in parallel.")
    parser.add_argument("--start-dir", default="tests")
    parser.add_argument("--top-level-dir", default=".")
    parser.add_argument("--pattern", default="test_*.py")
    parser.add_argument("--workers", type=int, default=_default_workers())
    parser.add_argument("--exclude", action="append", default=[], help="Exclude test IDs containing this substring")
    parser.add_argument("--shard-index", type=int, default=0, help="Zero-based shard index")
    parser.add_argument("--shard-count", type=int, default=1, help="Number of shards")
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args(argv)

    if args.shard_count < 1 or not 0 <= args.shard_index < args.shard_count:
        parser.error("require --shard-count >= 1 and 0 <= --shard-index < --shard-count")

    if args.worker:
        return _run_worker(args.start_dir, args.top_level_dir)

    t0 = time.monotonic()
    test_ids = discover_test_ids(args.start_dir, args.top_level_dir, args.pattern)
    if not test_ids:
        print("No tests discovered.", file=sys.stderr)
        return 1

    ci_event = os.environ.get("P90_CI_EVENT", "").strip()
    ci_base_ref = os.environ.get("P90_CI_BASE_REF", "").strip()
    if ci_event == "pull_request" and ci_base_ref:
        try:
            sys.path.insert(0, str(Path(__file__).resolve().parent))
            import ci_scope  # type: ignore[import-not-found]
            top_root = Path(args.top_level_dir).resolve()
            changed = ci_scope.git_changed_paths(top_root, ci_base_ref)
            if changed is not None:
                res = ci_scope.classify_paths(changed, top_root)
                if res["scope"] == "skills" and res["tests"]:
                    prefixes = tuple(
                        t[:-3].replace("/", ".") + "."
                        for t in res["tests"]
                        if isinstance(t, str) and t.endswith(".py")
                    )
                    scoped = [tid for tid in test_ids if tid.startswith(prefixes)]
                    if scoped:
                        print(f"Skill-only PR scope ({res['reason']}): {len(scoped)}/{len(test_ids)} tests targeted.", flush=True)
                        test_ids = scoped
        except Exception as exc:
            print(f"CI scope narrowing failed ({exc}); failing closed to full suite.", flush=True)
    buckets, excluded = partition_tests(
        test_ids, args.workers, args.exclude, shard_index=args.shard_index, shard_count=args.shard_count
    )
    expected = sum(len(b) for b in buckets)
    if expected == 0:
        if len(excluded) < len(test_ids):
            print(f"No tests assigned to shard {args.shard_index}/{args.shard_count}.")
            return 0
        print("All discovered tests were excluded.", file=sys.stderr)
        return 1

    print(
        f"Running {expected} tests across {len(buckets)} workers"
        + (f" ({len(excluded)} excluded)" if excluded else ""),
        flush=True,
    )
    with ThreadPoolExecutor(max_workers=len(buckets)) as pool:
        futs = [
            pool.submit(_spawn_worker, idx, bucket, args.start_dir, args.top_level_dir)
            for idx, bucket in enumerate(buckets)
        ]
        results = [f.result() for f in futs]

    elapsed = time.monotonic() - t0
    total_ran = sum(r["ran"] for r in results)
    total_fail = sum(r["failures"] for r in results)
    total_err = sum(r["errors"] for r in results)
    total_skip = sum(r["skipped"] for r in results)
    all_ok = all(r["ok"] for r in results) and total_ran == expected

    for r in results:
        if r["output"]:
            print(f"--- worker {r['worker']} ---", file=sys.stderr)
            print(r["output"], file=sys.stderr)

    status = "OK" if all_ok else "FAILED"
    print(
        f"Ran {total_ran} tests across {len(buckets)} workers in {elapsed:.2f}s "
        f"({status}: failures={total_fail}, errors={total_err}, skipped={total_skip})",
        flush=True,
    )
    if total_ran != expected:
        print(f"Test count mismatch: expected {expected}, ran {total_ran}", file=sys.stderr)
        return 1
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
