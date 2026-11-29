#!/usr/bin/env bash
# Cold-machine end-to-end verification script for Project 90.
# Creates a fresh venv in a temp dir, pip-installs the repo, resolves & SHA-256-verifies the
# pinned LFM3-1.7B GGUF (reusing a local cache ONLY if SHA-256 matches, and logging it),
# starts a one-shot llama-server on a private port (trap-killed on exit), runs `p90 run`
# and `p90 e2e --n 10`, and writes a provenance JSON to results/cold-machine/.
set -euo pipefail

PROFILE="${1:-cpu-only}"
if [ "$PROFILE" = "--profile" ]; then
  PROFILE="${2:-cpu-only}"
fi
ENTRY_ID="${ENTRY_ID:-conventional-commit}"
N_TRIALS="${N_TRIALS:-10}"
PORT="${PORT:-18091}"
REPO_DIR="$(cd "$(dirname "$0")/.." && pwd)"

EXPECTED_SHA="3793e1e6e2266919d6e015287221b41100175a98eddaba92e111aed3b05c93c4"
HF_URL="https://huggingface.co/LiquidAI/LFM3-1.7B-GGUF/resolve/main/LFM3-1.7B-Q4_K_M.gguf"

TMPDIR_WORK="$(mktemp -d -t p90-cold-XXXXXX)"
SRV_PID=""
cleanup() {
  if [ -n "$SRV_PID" ]; then
    kill "$SRV_PID" 2>/dev/null || true
    wait "$SRV_PID" 2>/dev/null || true
    SRV_PID=""
  fi
  rm -rf "$TMPDIR_WORK"
}
trap cleanup EXIT

echo "=== 1. Fresh venv + pip install repo ($TMPDIR_WORK/venv) ==="
if command -v uv >/dev/null 2>&1; then
  uv venv "$TMPDIR_WORK/venv" >/dev/null
  uv pip install --python "$TMPDIR_WORK/venv/bin/python" --no-build-isolation "$REPO_DIR" >/dev/null 2>&1 || \
    uv pip install --python "$TMPDIR_WORK/venv/bin/python" -e "$REPO_DIR" >/dev/null
else
  python3 -m venv "$TMPDIR_WORK/venv"
  "$TMPDIR_WORK/venv/bin/pip" install --quiet "$REPO_DIR"
fi
P90_BIN="$TMPDIR_WORK/venv/bin/p90"
test -x "$P90_BIN"

echo "=== 2. Resolve & SHA-256 verify GGUF ==="
LOCAL_CACHE="$HOME/.ollama/models/blobs/sha256-$EXPECTED_SHA"
GGUF_PATH=""
CACHE_REUSED="false"
if [ -f "$LOCAL_CACHE" ]; then
  ACTUAL_SHA="$(sha256sum "$LOCAL_CACHE" | awk '{print $1}')"
  if [ "$ACTUAL_SHA" = "$EXPECTED_SHA" ]; then
    GGUF_PATH="$LOCAL_CACHE"
    CACHE_REUSED="true"
    echo "Reused verified local GGUF cache ($GGUF_PATH, sha256=$ACTUAL_SHA)"
  fi
fi

if [ -z "$GGUF_PATH" ]; then
  GGUF_PATH="$TMPDIR_WORK/LFM3-1.7B-Q4_K_M.gguf"
  echo "Downloading GGUF from $HF_URL ..."
  curl -fsSL -o "$GGUF_PATH" "$HF_URL"
  ACTUAL_SHA="$(sha256sum "$GGUF_PATH" | awk '{print $1}')"
  if [ "$ACTUAL_SHA" != "$EXPECTED_SHA" ]; then
    echo "ERROR: Downloaded GGUF SHA-256 mismatch: expected $EXPECTED_SHA got $ACTUAL_SHA" >&2
    exit 1
  fi
fi

echo "=== 3. Locate llama-server ==="
LLAMA_SRV="$(command -v llama-server || true)"
if [ -z "$LLAMA_SRV" ] && [ -x "$HOME/.local/opt/llama.cpp-b12823/llama-server" ]; then
  LLAMA_SRV="$HOME/.local/opt/llama.cpp-b12823/llama-server"
fi
if [ -z "$LLAMA_SRV" ]; then
  echo "ERROR: llama-server not found on PATH or ~/.local/opt/llama.cpp-*" >&2
  exit 1
fi
echo "Using llama-server: $LLAMA_SRV (profile=$PROFILE, port=$PORT)"

if [ "$PROFILE" = "consumer-gpu-8gb" ]; then
  CUDA_VISIBLE_DEVICES="${CUDA_VISIBLE_DEVICES:-0}" "$LLAMA_SRV" \
    -m "$GGUF_PATH" --host 127.0.0.1 --port "$PORT" \
    -ngl 99 -fa on -ctk q8_0 -ctv q8_0 -c 8192 -np 1 --jinja \
    >"$TMPDIR_WORK/server.log" 2>&1 &
else
  CUDA_VISIBLE_DEVICES="" "$LLAMA_SRV" \
    -m "$GGUF_PATH" --host 127.0.0.1 --port "$PORT" \
    -ngl 0 -c 8192 -np 1 --jinja \
    >"$TMPDIR_WORK/server.log" 2>&1 &
fi
SRV_PID=$!

for _ in $(seq 1 60); do
  if curl -sf "http://127.0.0.1:$PORT/health" >/dev/null 2>&1; then
    break
  fi
  sleep 0.5
done
curl -sf "http://127.0.0.1:$PORT/health" >/dev/null

echo "=== 4. Smoke test one-command \`p90 run\` ==="
SAMPLE_INPUT="$TMPDIR_WORK/sample_input.txt"
"$TMPDIR_WORK/venv/bin/python" -c "
import json, pathlib
fdev = pathlib.Path('$REPO_DIR/instances_fresh/$ENTRY_ID.dev.jsonl')
src = fdev if fdev.is_file() else pathlib.Path('$REPO_DIR/skills/$ENTRY_ID/evals/heldout.jsonl')
row = json.loads(src.read_text().splitlines()[0])
pathlib.Path('$SAMPLE_INPUT').write_text(row['input'], encoding='utf-8')
"
RUN_OUT="$TMPDIR_WORK/p90_run.out"
set +e
(cd "$REPO_DIR" && "$P90_BIN" run "$ENTRY_ID" --input "$SAMPLE_INPUT" --endpoint "http://127.0.0.1:$PORT" --gguf-path "$GGUF_PATH" >"$RUN_OUT" 2>&1)
RUN_RC=$?
set -e
echo "p90 run exit=$RUN_RC | output: $(head -n 1 "$RUN_OUT")"

echo "=== 5. Run \`p90 e2e $ENTRY_ID --n $N_TRIALS\` in fresh venv ==="
TS="$(date -u +%Y%m%dT%H%M%SZ)"
OUT_DIR="$REPO_DIR/results/cold-machine"
mkdir -p "$OUT_DIR"
E2E_LOG="$TMPDIR_WORK/e2e.log"
SPLIT_ARG="fresh_dev"
if [ ! -f "$REPO_DIR/instances_fresh/$ENTRY_ID.dev.jsonl" ]; then
  SPLIT_ARG="public_heldout_leaked"
fi
set +e
(cd "$REPO_DIR" && "$P90_BIN" e2e "$ENTRY_ID" --split "$SPLIT_ARG" --n "$N_TRIALS" --pipeline code_plus_model --endpoint "http://127.0.0.1:$PORT" --gguf-path "$GGUF_PATH" --allow-dirty --no-save >"$E2E_LOG" 2>&1)
E2E_RC=$?
set -e
cat "$E2E_LOG"

"$TMPDIR_WORK/venv/bin/python" -c "
import json, os, pathlib, platform, socket
srv_rel = '$LLAMA_SRV'.replace(os.path.expanduser('~'), '~')
out = {
  'schema_version': '1.0',
  'timestamp_utc': '$TS',
  'profile': '$PROFILE',
  'entry_id': '$ENTRY_ID',
  'split': '$SPLIT_ARG',
  'evidence_status': 'dev_only' if '$SPLIT_ARG' == 'fresh_dev' else 'dev_leaked_not_evidence',
  'n_trials': int('$N_TRIALS'),
  'gguf_sha256_verified': '$EXPECTED_SHA',
  'local_cache_reused': '$CACHE_REUSED' == 'true',
  'llama_server_path': srv_rel,
  'p90_run_exit_code': int('$RUN_RC'),
  'p90_run_output': pathlib.Path('$RUN_OUT').read_text(encoding='utf-8').strip(),
  'p90_e2e_exit_code': int('$E2E_RC'),
  'p90_e2e_log_tail': pathlib.Path('$E2E_LOG').read_text(encoding='utf-8').splitlines()[-5:],
  'host': {'hostname': socket.gethostname(), 'system': platform.system(), 'machine': platform.machine(), 'python': platform.python_version()},
  'passed': int('$RUN_RC') == 0 and int('$E2E_RC') == 0,
}
dest = pathlib.Path('$OUT_DIR') / f'{out[\"timestamp_utc\"]}-{out[\"profile\"]}.json'
dest.write_text(json.dumps(out, indent=2) + '\n', encoding='utf-8')
print('Wrote cold-machine result:', dest)
"
exit $(( RUN_RC == 0 && E2E_RC == 0 ? 0 : 1 ))
