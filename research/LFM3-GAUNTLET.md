# LFM3 + Gabu P-vs-NP Task Blueprint (Fast-Language Scripts)

> Grounded in [`professorpalmer/gabu-lfm3`](https://github.com/professorpalmer/gabu-lfm3) (2026-10-28/30 empirical studies on RTX 4070 12 GB & RTX 2060 SUPER 8 GB) and Project 90's measured `LFM3-1.7B` zero-failure runs.

---

## 1. What `gabu-lfm3` Actually Proved (And Why It Validates Project 90)

`gabu-lfm3` tested serving Liquid AI's **six ~2B LFM3 specialist heads** (`LFM3-1.7B` text, `LFM3-VL-2B`, `LFM3-Audio-2B`, `LFM3-Omni-2B`, `d1-2B`, `d1-Omni-2B`) on a single 8–12 GB consumer GPU via upstream `llama.cpp` router mode (`--models-dir --models-max`).

Its empirical verdicts draw the **exact line** between what fails on <= 2B models and what wins decisively:

| Domain in `gabu-lfm3` | Measured Verdict | What It Means for Project 90 |
| --- | --- | --- |
| **Open-ended multi-step agents** (AppWorld, hard Marionette) | `LFM3-1.7B` scored **16–18% TGC** on AppWorld vs 70.8% Bonsai 27B / 88.7% Mirai S; **0/6** on hard Marionette tasks. | **Stay out of the 10%.** Do NOT expect a 1.7B model to improvise open-ended multi-repo debugging or freeform agent loops. |
| **Bounded code & structured synthesis** (HumanEval, P90 evals) | `LFM3-1.7B` hit **153/164 (93.3%)** on HumanEval (only 7 behind 27B at 1/6th size) and **60/60 (100%, 0 failures)** in P90 with bounded JSON + deterministic checker. | **Dead center in the 90%.** When a fast deterministic script owns I/O, formatting, and verification (P vs NP), 1.7B hits 0 failures. |
| **Vision: Charts, OCR, Screenshots** (`LFM3-VL-2B`, 1.30 GB total) | Beat **Gemma 4 12B** (+11.4 ChartQA, +9.0 OCRBench), **Qwen3.5-9B/4B**, and **Bonsai 27B** (+2.5 ChartQA, +5.1 OCRBench) at **3–8x faster** speed! | **Massive P90 multiplier.** Unlocks receipt photos, scanned invoices, PDF forms, chart screenshots, and shipping labels at <= 2B! |
| **Audio / Speech** (`LFM3-Omni-2B`, 1.64 GB total) | Matches `LFM3-Audio-2B` on WER (making Audio redundant) and runs on **CPU in 0.74 s/utterance** (`--no-op-offload`). | Unlocks voice memos, voicemails, meeting audio, and spoken expense/calendar logs without even competing for GPU VRAM! |
| **Typed single-pass decisions** (`d1-2B`, `d1-Omni-2B`, `/v1/systemone`) | Typed structured outputs with **calibrated probabilities in a single pass**. | Ideal for ultra-fast email triage, priority/spam routing, file classification, and duplicate adjudication at thousands of items/minute. |

---

## 2. Why Fast-Language Scripts (Rust / Go / Zig) Matter for P90

Python is great for prototyping checkers, but real **data organization** and **email connection & organization** workloads touch **10,000+ local files, 50,000+ emails, multi-GB Maildir/MBOX archives, and hundreds of PDFs/images**.

The **P90 Fast-Script Split** gives every component the job it is fastest and safest at:

1. **Fast Native Script (Rust, Go, or Zig — audited plain-text source, zero prebuilt binaries in git):**
   - Does **all** bulk I/O, hashing (`BLAKE3`/`SHA-256`), MIME/RFC 5322 email parsing, IMAP/JMAP/Maildir sync, EXIF/PDF text extraction, SQLite/CSV indexing, atomic dry-run/rollback journals, and **sub-millisecond P-vs-NP verification** (`check.rs` / `render.rs`).
   - Runs in **< 2 ms** per verification pass, uses single-digit MB RAM, and never hallucinates a file path, message ID, email address, or byte count.
2. **LFM3 Specialist Head (`<= 2B` — Text, VL, Omni, or d1):**
   - Receives ONLY a tiny, sanitized, bounded context card (metadata + excerpt or cropped image/audio) and outputs **one small typed JSON decision** (`category`, `target_folder`, `priority`, `action`, `fields`).
   - Verified immediately by the fast deterministic checker (bijection check: zero lost files/emails, zero path traversal, exact math/date/schema checks, idempotent dry-run diff) before anything is ever moved or labeled!

---

## 3. High-Leverage P-vs-NP Task Families Built for Gabu LFM3 + Fast Scripts

All 20 new tasks below are registered in [`registry/domains/gabu-lfm3-ops.json`](../registry/domains/gabu-lfm3-ops.json) (automatically merged into the searchable P90 catalog and `dbaney.com/p90/`):

### A. Data Organization (Rust/Go/Zig Engine + `LFM3-1.7B` / `d1-2B` / `LFM3-VL-2B`)

| Task ID | LFM3 Head | Fast Script | P-vs-NP Deterministic Verifier (Why 0 Failures Is Achievable) |
| --- | --- | --- | --- |
| `file-organize-plan` | `d1-2B` / `LFM3-1.7B` | Rust | Bijection proof: every input file mapped once, zero collisions, zero path traversal (`..`), extensions preserved, reversible rollback manifest JSON. |
| `duplicate-file-resolve` | `d1-2B` | Rust | Fast `SHA-256` + perceptual/fuzzy grouping in Rust; model only picks canonical keeper per cluster; verifier proves >= 1 copy preserved per hash group (never deletes all copies!). |
| `photo-doc-filer` | `LFM3-VL-2B` | Rust | Rust reads EXIF + hashes; `VL-2B` classifies document/receipt/ID/photo type & visible date; verifier enforces allowed folder enum, valid ISO date, zero collisions. |
| `vault-note-organize` | `LFM3-1.7B` | Rust | Scans Markdown vault frontmatter + wikilinks in Rust; model assigns canonical tags & folder; verifier checks valid YAML frontmatter, allowed tag taxonomy, zero broken wikilinks. |
| `bookmark-dedupe-sort` | `d1-2B` / `LFM3-1.7B` | Rust / Go | Fast URL canonicalization + UTM stripping + dead-duplicate collapse; model assigns folder taxonomy; verifier checks 100% unique URL retention and allowed folder paths. |
| `dataset-schema-audit` | `LFM3-1.7B` | Rust | Rust profiles CSV/JSONL/Parquet columns in ms; model proposes canonical column rename + type coercion map; verifier dry-runs conversion proving zero silent row drops or NaN corruption. |
| `downloads-inbox-sweep` | `d1-2B` | Rust | Categorizes chaotic `~/Downloads` into `Invoices/`, `Installers/`, `Docs/`, `Media/`, `Archive/` with strict allowlist + atomic journal check. |

### B. Email Connection & Organization (Rust/Go IMAP/JMAP/Maildir Engine + `d1-2B` / `LFM3-1.7B`)

> **Safety invariant:** Email connector scripts run in **read-only / dry-run plan mode** by default; applying labels/moves requires explicit `--apply` with an undo journal. Never auto-delete or auto-send emails from a <= 3B model!

| Task ID | LFM3 Head | Fast Script | P-vs-NP Deterministic Verifier |
| --- | --- | --- | --- |
| `email-connect-sync` | `d1-2B` | Rust / Go | Fast local Maildir/IMAP/JMAP header+snippet fetcher emits an idempotent label/folder move plan; verifier checks every `message_id` exists, allowed mailbox enum only, **zero delete/send actions**. |
| `email-folder-rules` | `LFM3-1.7B` | Rust / Go | Compiles natural-language inbox organization goals into strict Sieve (RFC 5228) / JMAP filter JSON; verifier parses Sieve AST and tests against positive/negative sample emails. |
| `email-newsletter-digest` | `LFM3-1.7B` | Rust | Rust detects `List-Unsubscribe` headers & clusters senders; model writes 1-line grounded summaries + keep/mute recommendations; verifier verifies exact `List-Unsubscribe` URLs & sender coverage. |
| `email-attachment-harvest` | `LFM3-VL-2B` + `LFM3-1.7B` | Rust | Rust extracts MIME attachments (PDF/PNG/CSV) safely without executing them; `VL-2B` + `1.7B` classifies & extracts receipt/invoice/ticket metadata; verifier checks exact cent math & SHA-256 manifest. |
| `email-to-actions` | `LFM3-1.7B` | Rust | Converts raw RFC 5322 email threads into structured action items + `.ics` deadline proposals; verifier checks sender/owner grounding, valid ISO dates, and valid RFC 5545 `.ics`. |
| `email-followup-radar` | `d1-2B` | Rust | Rust builds sent-vs-replied thread graph in ms; `d1-2B` flags threads genuinely awaiting reply (filtering out "thanks!" / auto-replies); verifier checks thread IDs & timestamps strictly match mailbox. |
| `email-header-audit` | `LFM3-1.7B` | Rust | Rust deterministically parses `SPF`, `DKIM`, `DMARC`, `Received` hops, and lookalike Reply-To domains; model renders plain-English risk summary grounded strictly in parsed header facts. |

### C. Multimodal Visual Documents (`LFM3-VL-2B` — Gabu's Proven Giant-Killer)

| Task ID | LFM3 Head | Fast Script | P-vs-NP Deterministic Verifier |
| --- | --- | --- | --- |
| `receipt-photo-extract` | `LFM3-VL-2B` | Rust | Photo of crumpled receipt -> strict JSON checked by the exact same cent-level `sum(items) + tax - discount == total` verifier as `invoice-extract`. |
| `chart-screenshot-csv` | `LFM3-VL-2B` | Rust | Screenshot of bar/line/pie chart -> typed CSV; verifier checks column types, monotonic axis labels, pie percentages summing to ~100%, and finite numeric values. |
| `form-scan-extract` | `LFM3-VL-2B` | Rust | Scanned tax/medical/admin form image -> strict JSON schema with regex validation for dates, ZIP/postal codes, checkboxes, and arithmetic box totals. |
| `label-ocr-inventory` | `LFM3-VL-2B` | Rust | Photo of shipping/hardware/part label -> serial, SKU, model, weight, tracking number verified against carrier check-digits (Luhn/UPC/EAN/UPS/FedEx). |

### D. Audio & Voice Ops (`LFM3-Omni-2B` on CPU `0.74 s/utterance`, `--no-op-offload`)

| Task ID | LFM3 Head | Fast Script | P-vs-NP Deterministic Verifier |
| --- | --- | --- | --- |
| `voice-memo-actions` | `LFM3-Omni-2B` | Rust | Short voice memo WAV -> transcript + structured tasks/reminders JSON + `.ics`; verifier validates JSON schema, ISO dates, and non-empty verbatim quote anchors. |
| `voice-expense-log` | `LFM3-Omni-2B` | Rust | Spoken expense/mileage entry ("Spent 42.50 at Home Depot for PVC pipe") -> validated expense CSV row with exact decimal cents, ISO date, and allowed budget category. |

---

## 4. Recommended Gabu Serve Topology for Project 90

Based directly on `gabu-lfm3`'s measurements and our `ops/lfm3-inference-optimisation/` ceiling math:

- **Toaster Laptop / Apple Silicon (8–16 GB Unified RAM):**
  - Keep **`LFM3-1.7B` Q4_K_M (`1.10 GB`)** warm with `think: false` and prefix caching enabled (reuses `SKILL.md` across thousands of emails/files).
  - Flip to **`LFM3-VL-2B` (`1.30 GB`)** only on image/PDF batches.
  - Run **`LFM3-Omni-2B`** on CPU (`--no-op-offload`, `0.74 s/utterance`) for audio memos.
- **Consumer Desktop GPU (RTX 2060 SUPER 8 GB / RTX 4070 12 GB):**
  - Run upstream `llama-server --models-dir <gabu-dir> --models-max 2` (8 GB) or `--models-max 4` (12 GB) with `-fa on -ctk q8_0 -ctv q8_0 -np 8` so batch data/email organization runs 8 parallel slots at **400+ aggregate tok/s** with ~50 MB KV per 8K slot!
  - Use **`ops/lfm3-inference-optimisation/`** to hill-climb your exact card's decode/prefill/KV ceiling and re-verify `p90 eval` (0 failures) after every tuning step.
