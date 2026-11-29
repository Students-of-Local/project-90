#!/usr/bin/env bash
# Generated from registry/catalog.v2.json for Project 90 entry: conventional-commit
# Profile: cpu-only (-ngl 0, auto threads, estimated RAM: ~1.35 GB)
# Pinned GGUF SHA-256: 3793e1e6e2266919d6e015287221b41100175a98eddaba92e111aed3b05c93c4
set -euo pipefail

MODEL_FILE="${1:-LFM3-1.7B-Q4_K_M.gguf}"
EXPECTED_SHA="3793e1e6e2266919d6e015287221b41100175a98eddaba92e111aed3b05c93c4"
ACTUAL_SHA="$(sha256sum "$MODEL_FILE" | awk '{print $1}')"
if [ "$ACTUAL_SHA" != "$EXPECTED_SHA" ]; then
  echo "ERROR: GGUF SHA-256 mismatch for $MODEL_FILE (expected $EXPECTED_SHA, got $ACTUAL_SHA)" >&2
  exit 1
fi

# Start local OpenAI-compatible server (CPU-only, auto threads):
llama-server \
  -m "$MODEL_FILE" \
  --host 127.0.0.1 --port 8090 \
  -ngl 0 \
  -c 8192 -np 1 \
  --temp 0.1 --top-p 1.0 --top-k 50 --seed 1 \
  --jinja

# One-shot CLI alternative (replace INPUT_FILE with your task file):
# llama-cli -m "$MODEL_FILE" -ngl 0 -c 8192 -n 512 --temp 0.1 --top-p 1.0 --top-k 50 --seed 1 -f INPUT_FILE
