# P90 Certification Standard

**P90 Certified** is a strict, evidence-backed **Zero-Failure Release Bar** for a **1.1 GB neuro-symbolic local stack**: `<= 3B` local model for routing & extraction, audited deterministic code for exact execution, and zero-failure CI gates before merge.

> **Architecture boundary:** P90 never claims that raw `1.7B` weights perform deterministic arithmetic or regulated legal/tax/medical compliance in freehand prose. The `<= 3B` model performs routing and structured field extraction; audited deterministic scripts (`scripts/render.py` and `scripts/check.py`) perform exact calculations, date rules, and format verification under explicit caller-supplied parameters.

---

## What P90 Certified Means

A skill earns **P90 Certified** status (verified by `p90 certify <skill>`) only when it passes every single release gate below:

| Gate | Requirement |
| --- | --- |
| **1. Toaster Model Ceiling** | Student model is **<= 3.0B parameters** (reference: `LFM3-1.7B` Q4_K_M, `1.1 GB`, CPU-viable). The cap counts parameters active at once: a skill's decision model (for example `d1-2B`) and the student never run on the same request together, each must fit the cap alone, and both together must fit in 2.5 GB. |
| **2. Zero-Failure Release Bar (Held-Out Gates)** | **0 failures on held-out gates (100.0% pass rate)** across **>= 10 unique unseen `heldout.jsonl` cases x >= 3 seeds** (`>= 30` multi-seed gate runs at `temp=0`). Unique held-out cases and multi-seed gate runs are reported separately. Even 1 failure blocks merge. |
| **3. Honest A/B Comparison & Tier Disclosure** | Both `bare` and `distilled` runs are recorded on the **exact same model, sampling settings, and blind held-out split**. Scoreboards split **Tier 1: Unstructured / Messy-Input Extraction Skills** from **Tier 2: Deterministic Routed Tool Suites**, and omit raw `Bare -> Distilled` percentage-point deltas whenever bare lacked access to the output schema or deterministic renderer. |
| **4. Zero Ground-Truth Leakage** | `dev.jsonl` (`>= 5` cases) and `heldout.jsonl` (`>= 10` cases) are strictly disjoint (verified by ID and SHA-256 input hash). Layer 1 (`runtime`) checker inspects **only** `input` and candidate output - never `expected`. |
| **5. Un-foolable Checker** | Deterministic `scripts/check.py` has unit tests proving both valid outputs pass and realistic small-model failure modes fail. |
| **6. Context Discipline** | `SKILL.md` is **<= 250 lines** (`<= 120` lines recommended for `1B-2B` context efficiency). |
| **7. Modality & Input Honesty (New Waves)** | Text-only JSON/CSV auditors must be named and scoped as post-OCR structured audits rather than `*-ocr` / `Multimodal Vl` skills unless evaluated on real image inputs with a real VL model. New waves must evaluate messy/unstructured inputs without top-level `task_id` giveaways and grant bare baselines fair output-schema/contract access (`--mode ablation` / `bare_schema`). |

---

## Evidence Integrity (enforced by `p90 certify`)

A certificate is only as good as its raw evidence, so the gate recomputes every published number from
`results/<skill>/heldout_distilled.json` and `results/<skill>/heldout_bare.json` instead of trusting their
summaries:

- `total` must equal both `len(trials)` and `cases_count x seeds`, and `passed`, `failures`, `pass_rate` and
  `zero_failures` are recomputed from the trials array.
- Every held-out case ID must appear exactly once per seed; seeds are `1..N`; each trial's `mode` and `split`
  must match the file it lives in.
- Each trial must carry a non-empty `final_output`; one identical output repeated across every trial is rejected.
- The bare and distilled runs must share the model, the exact held-out case set, and the sampling settings
  (`temperature`, `max_tokens`, `think`).
- The evidence must carry a `provenance` block, and every SHA-256 (manifest, `SKILL.md`, checker, renderer,
  held-out split, skill bundle) must still match the files it certifies. Editing a skill after its blind run
  decertifies it until the A/B pair is re-run on the new content.
- Every certified skill's checker must pass its own reference answer and reject an empty answer and a different
  case's answer (`tests/test_checkers.py::TestEveryCheckerCanFail`).

## What P90 Certified Does NOT Mean (Safety & Trust Boundary)

> **IMPORTANT:** **P90 Certified is a zero-failure `<= 3B` release bar on held-out gates - it is NOT a security or safety audit for external repos.**

- **Official First-Party Skills (`Students-of-Local/project-90/skills/`):**
  Every skill published inside this repository and marked **Official** on the P90 site is written, reviewed, and maintained by Students of Local. Our official repo skills are safe, zero-dependency, and P90 Certified.
- **Third-Party / Community Skills (External Repos):**
  Anyone may run the P90 skill process and `p90 certify --third-party` to verify that their own skill meets the strenuous **0-failure under 3B** bar and display the **P90 Certified** badge. However, **Students of Local does NOT review, audit, or vouch for the safety or security of third-party skills.** Always inspect external skills and scripts before running them on your machine.

---

## Earning & Checking Certification

```sh
# 1. Verify your skill meets all structural, split, and toaster-cap gates
PYTHONPATH=src python3 -m p90 verify

# 2. Run the blind held-out A/B (3 seeds x >= 10 unseen cases = >= 30 blind trials)
PYTHONPATH=src python3 -m p90 eval <skill-id> --mode both --split heldout --seeds 3 --save

# 3. Run the certification gate (add --third-party if hosted outside Students-of-Local/project-90)
PYTHONPATH=src python3 -m p90 certify <skill-id> --write-cert
```

When all gates pass, `p90 certify` prints the **P90 Certified** badge markdown and writes a reproducible `p90-cert.json` attestation referencing the checked-in `heldout_bare.json` and `heldout_distilled.json` evidence.
