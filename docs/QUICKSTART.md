# Project 90 Quickstart (macOS, Linux, Windows)

Run a P90 Certified skill locally on a toaster-class ($\le$3B) model in under 5 minutes with SHA-256 weight verification and deterministic P vs NP checking.

## 1. Install `p90`

```bash
# macOS / Linux
git clone https://github.com/Students-of-Local/project-90.git
cd project-90
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[schema]"
```

```powershell
# Windows (PowerShell)
git clone https://github.com/Students-of-Local/project-90.git
cd project-90
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[schema]"
```

## 2. Download the Pinned Student Model & Verify SHA-256

All certified entries below use `LiquidAI/LFM3-1.7B-GGUF` (`LFM3-1.7B-Q4_K_M.gguf`, 1.10 GB, 1.729B parameters):

- **Expected SHA-256:** `3793e1e6e2266919d6e015287221b41100175a98eddaba92e111aed3b05c93c4`
- **Model Card & License:** [LiquidAI/LFM3-1.7B-GGUF](https://huggingface.co/LiquidAI/LFM3-1.7B-GGUF) (`LFM Open License v1.0`)

```bash
# Linux
curl -L -o LFM3-1.7B-Q4_K_M.gguf \
  "https://huggingface.co/LiquidAI/LFM3-1.7B-GGUF/resolve/main/LFM3-1.7B-Q4_K_M.gguf"
echo "3793e1e6e2266919d6e015287221b41100175a98eddaba92e111aed3b05c93c4  LFM3-1.7B-Q4_K_M.gguf" | sha256sum -c -
```

```bash
# macOS
curl -L -o LFM3-1.7B-Q4_K_M.gguf \
  "https://huggingface.co/LiquidAI/LFM3-1.7B-GGUF/resolve/main/LFM3-1.7B-Q4_K_M.gguf"
echo "3793e1e6e2266919d6e015287221b41100175a98eddaba92e111aed3b05c93c4  LFM3-1.7B-Q4_K_M.gguf" | shasum -a 256 -c -
```

```powershell
# Windows (PowerShell)
Invoke-WebRequest -Uri "https://huggingface.co/LiquidAI/LFM3-1.7B-GGUF/resolve/main/LFM3-1.7B-Q4_K_M.gguf" -OutFile "LFM3-1.7B-Q4_K_M.gguf"
(Get-FileHash .\LFM3-1.7B-Q4_K_M.gguf -Algorithm SHA256).Hash.ToLower() -eq "3793e1e6e2266919d6e015287221b41100175a98eddaba92e111aed3b05c93c4"
```

## 3. Start Your Local Model (Choose One Runtime)

Generated runtime configs live in `dist-configs/<entry-id>/` (generated directly from `registry/catalog.v2.json` via `p90 catalog export-configs`):

- **Option A — `llama.cpp` (CPU-only, ~1.35 GB RAM, works on any laptop):**
  ```bash
  bash dist-configs/conventional-commit/llama-cpp-cpu-only.sh ./LFM3-1.7B-Q4_K_M.gguf
  ```
- **Option B — `llama.cpp` (Consumer 8 GB GPU, ~1.45 GB VRAM with `-np 4` & Q8_0 KV):**
  ```bash
  bash dist-configs/conventional-commit/llama-cpp-consumer-gpu-8gb.sh ./LFM3-1.7B-Q4_K_M.gguf
  ```
- **Option C — Ollama:**
  ```bash
  ollama pull hf.co/LiquidAI/LFM3-1.7B-GGUF:Q4_K_M
  # Optional: build a dedicated skill model from the generated Modelfile
  ollama create p90-conventional-commit -f dist-configs/conventional-commit/Modelfile
  ```
- **Option D — LM Studio:**
  Import `dist-configs/conventional-commit/lm-studio-preset.json` after verifying the GGUF SHA-256 above.

## 4. Run a Skill in One Command (Verified P vs NP Style)

```bash
# Generate a verified Conventional Commit message from your staged git diff
git diff --cached > /tmp/staged.diff
p90 run conventional-commit --input /tmp/staged.diff --endpoint http://127.0.0.1:8090 --gguf-path ./LFM3-1.7B-Q4_K_M.gguf

# Extract a cent-reconciled JSON invoice from raw text
p90 run invoice-extract --input ./sample-invoice.txt --endpoint http://127.0.0.1:8090 --gguf-path ./LFM3-1.7B-Q4_K_M.gguf
```

## 5. Run the Cold-Machine End-to-End Verification Script

```bash
bash scripts/cold_machine_e2e.sh --profile cpu-only
# or on an 8 GB consumer GPU:
bash scripts/cold_machine_e2e.sh --profile consumer-gpu-8gb
```
