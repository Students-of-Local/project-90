# Project 90 Security & Trust Architecture

Project 90 is an **open monorepo** where every skill (`skills/<skill-id>/`) lives inside `Students-of-Local/project-90` and gets improved over time through pull requests. Because a single malicious skill or obfuscated `check.py` script could harm users or maintainers, **deep security and virus scanning ALWAYS runs FIRST — before any skill script is ever executed for P vs NP evaluation.**

---

## Two-Stage Gate Order (Strictly Enforced)

### Stage 1: Zero-Execution Security & Virus Scan (Runs FIRST, Before Any Code Executes)

Every PR touching `skills/` or `skill/` must pass **Stage 1** in CI before any test or evaluation script is allowed to run:

1. **Hardened Static & AST Security Scanner (`p90 scan --strict`):**
   Built specifically so hostile inputs **cannot hurt the scanner** and hidden payloads **cannot evade it**:
   - **Zero execution:** Never imports, `eval`s, `exec`s, or spawns scanned code.
   - **Zero symlink traversal:** Any symlink inside a skill folder is an immediate `CRITICAL` failure.
   - **Hard resource caps:** Caps per-file size (`512 KB`), total skill directory size (`2 MB`), file count (`64`), and iterative AST depth (`120`) to defeat zip bombs and parser stack-overflow bombs.
   - **ReDoS-proof:** Linear-time patterns only (zero catastrophic backtracking).
   - **Pure-text skill contract:** Rejects compiled binaries (ELF, Mach-O, PE/MZ, WASM), archives (ZIP, GZIP, XZ, BZIP2), PDFs, `.pyc`, NUL bytes, non-UTF-8 files, and disallowed executable extensions (`.sh`, `.exe`, `.so`, `.dylib`, `.dll`, `.bat`, `.ps1`).
   - **Invisible Unicode & Trojan Source defense:** Catches zero-width smuggling (`U+200B..U+200F`, `U+2060`), bidirectional override attacks (`U+202A..U+202E`, `U+2066..U+2069`), Unicode Tag-block smuggling (`U+E0000..U+E007F`), variation-selector payloads, and non-ASCII homoglyph Python identifiers.
   - **Deep Python AST analysis (`ast.parse` only):**
     - Enforces a strict **pure-stdlib allowlist** for skill scripts (`check.py` / `render.py`).
     - Blocks ALL network libraries (`urllib`, `http`, `socket`, `requests`, `httpx`, `aiohttp`, `paramiko`, `websocket`), shell/process execution (`os`, `subprocess`, `pty`, `ctypes`, `cffi`, `importlib`, `runpy`, `pickle`, `marshal`), dynamic calls (`eval`, `exec`, `compile`, `__import__`, `getattr`/`setattr`/`globals`/`locals`), dunder escape chains (`__builtins__`, `__subclasses__`, `__globals__`, `__mro__`), filesystem writes/deletes (`write_text`, `unlink`, `open(..., 'w')`), obfuscation decoders (`base64`, `zlib`, `codecs`, `fromhex`, `chr()`-join chains), and high-entropy encoded blobs.
   - **Prompt injection & exfiltration scan:** Flags instruction overrides, hidden HTML comment directives, `curl | sh`, credential paths (`~/.ssh`, `~/.aws`, `.env.pass`, Keychain), persistence targets (`LaunchAgents`, `~/.zshrc`, `.git/hooks`), and exfil webhooks/tunnels across `SKILL.md`, `manifest.json`, and `evals/*.jsonl`.
2. **Independent Virus & Malware Scan (ClamAV in CI):**
   GitHub Actions runs `clamscan --recursive --infected` over `skills/` and `skill/` before Stage 2 starts.
3. **Human Maintainer Code Review:**
   Every PR entering the monorepo is reviewed by maintainers (no blind auto-merge).

### Stage 2: Independent P vs NP Verification (Runs ONLY After Stage 1 Passes)

Once a skill clears Stage 1 completely:

1. Maintainers and trusted verifiers independently run the blind held-out A/B evaluation (`p90 eval <skill> --mode both --split heldout --seeds 3`) on `<= 3B` hardware (reference: `LFM3-1.7B` Q4_K_M, `1.1 GB`).
2. `p90 certify <skill>` verifies **all** gates together: Stage 1 security scan pass + `<= 3B` model + **0 failures across `>= 30` blind held-out trials** + matching bare baseline + disjoint dev/heldout sets + `SKILL.md <= 250` lines.
3. Once merged into the monorepo, the skill automatically links to every canonical task it fulfills in `registry/tasks.json` and publishes to **`dbaney.com/p90`**.

---

## Certification vs. Safety Boundary (Official Monorepo vs. External Badge)

- **Monorepo skills in `Students-of-Local/project-90` (listed on `dbaney.com/p90`):** Passed **Stage 1 (deep security + ClamAV virus scan + human review)** AND **Stage 2 (0-failure `<= 3B` P vs NP verification)**.
- **Third-party skills hosted outside this repo displaying a `P90 Certified` badge:** Self-verified for the `<= 3B` zero-failure capability bar ONLY — **not** scanned, vetted, or endorsed for security/safety by Students of Local, and **not** linked in `registry/tasks.json` until submitted to the monorepo and cleared through Stage 1 + Stage 2.

## Running the Security Scanner Locally

```sh
# Strict scan on every skill in the monorepo (exit 0 only on zero CRITICAL/HIGH/MEDIUM findings)
PYTHONPATH=src python3 -m p90 scan --strict skills/
PYTHONPATH=src python3 -m p90 scan --strict skill/

# Scan a single candidate skill before running any code
PYTHONPATH=src python3 -m p90 scan --strict skills/<candidate-id>
```
