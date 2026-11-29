#!/usr/bin/env bash
# Generated from registry/catalog.v2.json for Project 90 entry: conventional-commit
# Profile: consumer-gpu-8gb (-ngl 99, flash-attn, Q8_0 KV, -np 4, computed VRAM: ~1.45 GB <= 8 GB)
# VRAM math: 1.1 GB weights + 4 slots x 8K ctx x 6,144 B/tok (Q8_0 global KV) (~0.20 GB) + ~0.15 GB scratch
# Pinned GGUF SHA-256: 3793e1e6e2266919d6e015287221b41100175a98eddaba92e111aed3b05c93c4
set -euo pipefail

MODEL_FILE="${1:-LFM3-1.7B-Q4_K_M.gguf}"
EXPECTED_SHA="3793e1e6e2266919d6e015287221b41100175a98eddaba92e111aed3b05c93c4"
ACTUAL_SHA="$(sha256sum "$MODEL_FILE" | awk '{print $1}')"
if [ "$ACTUAL_SHA" != "$EXPECTED_SHA" ]; then
  echo "ERROR: GGUF SHA-256 mismatch for $MODEL_FILE (expected $EXPECTED_SHA, got $ACTUAL_SHA)" >&2
  exit 1
fi

# Start local OpenAI-compatible server (fits any 8 GB consumer GPU):
llama-server \
  -m "$MODEL_FILE" \
  --host 127.0.0.1 --port 8090 \
  -ngl 99 -fa on -ctk q8_0 -ctv q8_0 \
  -c 32768 -np 4 \
  --temp 0.1 --top-p 1.0 --top-k 50 --seed 1 \
  --jinja
