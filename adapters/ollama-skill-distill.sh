#!/usr/bin/env bash
# Bridge adapter connecting sybil-solutions/skill-distill to a local Ollama <=3B model.
# Follows the skill-distill adapter contract:
#   WORKSPACE, PROMPT_FILE, MODEL, TRACE_DIR, STUDENT_ARGS
set -euo pipefail

: "${WORKSPACE:?WORKSPACE must be set}"
: "${PROMPT_FILE:?PROMPT_FILE must be set}"
: "${MODEL:?MODEL must be set (e.g. hf.co/LiquidAI/LFM3-1.7B-GGUF:Q4_K_M)}"
: "${TRACE_DIR:?TRACE_DIR must be set}"

OLLAMA_URL="${OLLAMA_URL:-http://127.0.0.1:11434}"
mkdir -p "$TRACE_DIR"
cd "$WORKSPACE"

python3 - "$OLLAMA_URL" "$MODEL" "$PROMPT_FILE" "$TRACE_DIR/session.jsonl" <<'PY'
import json
import sys
import time
import urllib.request
from pathlib import Path

ollama_url, model, prompt_file, trace_path = sys.argv[1:5]
prompt = Path(prompt_file).read_text(encoding="utf-8")

payload = {
    "model": model,
    "messages": [{"role": "user", "content": prompt}],
    "stream": False,
    "options": {"temperature": 0.1, "seed": 1},
}
req = urllib.request.Request(
    f"{ollama_url.rstrip('/')}/api/chat",
    data=json.dumps(payload).encode("utf-8"),
    headers={"Content-Type": "application/json"},
)
t0 = time.time()
with urllib.request.urlopen(req, timeout=300) as resp:
    data = json.loads(resp.read().decode("utf-8"))
elapsed = round(time.time() - t0, 2)

msg = data.get("message", {})
content = msg.get("content", "")
print(content)

records = [
    {"role": "user", "content": prompt, "ts": t0},
    {
        "role": "assistant",
        "content": content,
        "thinking": msg.get("thinking", ""),
        "model": model,
        "elapsed_sec": elapsed,
        "eval_count": data.get("eval_count", 0),
    },
]
with Path(trace_path).open("w", encoding="utf-8") as fh:
    for r in records:
        fh.write(json.dumps(r, ensure_ascii=False) + "\n")
PY
