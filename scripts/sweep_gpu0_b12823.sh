#!/usr/bin/env bash
# Exact launch script used for the GPU 0 one-shot llama-server b12823 sweep on 2026-11-28.
# Preserved verbatim for provenance backfill (`server_argv_actual` + SHA-256).
set -euo pipefail

GGUF="${GGUF:-$HOME/.ollama/models/blobs/sha256-3793e1e6e2266919d6e015287221b41100175a98eddaba92e111aed3b05c93c4}"
SRV="${SRV:-$HOME/.local/opt/llama.cpp-b12823/llama-server}"
SRV_PID=""
cleanup() {
  if [ -n "$SRV_PID" ]; then
    kill "$SRV_PID" 2>/dev/null || true
    wait "$SRV_PID" 2>/dev/null || true
    SRV_PID=""
  fi
}
trap cleanup EXIT

# Phase 1: -np 1, -c 8192 (catalog index, 5-arm E2E, sendback, routing eval, np1 replay)
CUDA_VISIBLE_DEVICES=0 "$SRV" -m "$GGUF" --host 127.0.0.1 --port 18090 -c 8192 -np 1 -ngl 99 --jinja >/tmp/p90-srv-np1.log 2>&1 &
SRV_PID=$!
for _ in $(seq 1 40); do
  if curl -sf http://127.0.0.1:18090/health >/dev/null 2>&1; then break; fi
  sleep 0.5
done

PYTHONPATH=src python3 -m p90 catalog index --endpoint http://127.0.0.1:18090

for entry in conventional-commit invoice-extract; do
  for pipe in bare skill code_plus_model tool_augmented; do
    PYTHONPATH=src python3 -m p90 e2e "$entry" --n 100 --pipeline "$pipe" --endpoint http://127.0.0.1:18090 || true
  done
  PYTHONPATH=src python3 -m p90 e2e "$entry" --n 100 --pipeline code_plus_model --include-sendback --endpoint http://127.0.0.1:18090 || true
done

PYTHONPATH=src python3 -m p90 route-eval --endpoint http://127.0.0.1:18090

PYTHONPATH=src python3 -m p90 replicate conventional-commit
PYTHONPATH=src python3 -m p90 replicate invoice-extract
PYTHONPATH=src python3 -m p90 replicate replication/conventional-commit/package.json --replay --endpoint http://127.0.0.1:18090 --concurrency 1 --limit 30 --out results/repeatability/conventional-commit-np1.json || true
PYTHONPATH=src python3 -m p90 replicate replication/invoice-extract/package.json --replay --endpoint http://127.0.0.1:18090 --concurrency 1 --limit 30 --out results/repeatability/invoice-extract-np1.json || true

cleanup

# Phase 2: -np 4, -c 32768 (concurrent repeatability replay)
CUDA_VISIBLE_DEVICES=0 "$SRV" -m "$GGUF" --host 127.0.0.1 --port 18090 -c 32768 -np 4 -ngl 99 --jinja >/tmp/p90-srv-np4.log 2>&1 &
SRV_PID=$!
for _ in $(seq 1 40); do
  if curl -sf http://127.0.0.1:18090/health >/dev/null 2>&1; then break; fi
  sleep 0.5
done

PYTHONPATH=src python3 -m p90 replicate replication/conventional-commit/package.json --replay --endpoint http://127.0.0.1:18090 --concurrency 4 --limit 30 --out results/repeatability/conventional-commit-np4.json || true
PYTHONPATH=src python3 -m p90 replicate replication/invoice-extract/package.json --replay --endpoint http://127.0.0.1:18090 --concurrency 4 --limit 30 --out results/repeatability/invoice-extract-np4.json || true

cleanup
