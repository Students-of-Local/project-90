# Verification Audit — 2026-12-13

This audit asked one question of every P90 certificate: is the proof **actual**, or does the gate accept a
**vacuous** file? Six independent DeepSeek lanes audited the evidence, the checkers, and the gate; Main then
re-ran four skills on `LFM3-1.7B Q4_K_M` and replayed every recorded trial through the real checker.

## Result in one paragraph

The committed gate at `db7193c9` never read `trials`. A JSON file with no trial records and a `30/30` summary
certified, and so did one with every trial marked failed. `p90 verify` exited `0` while silently dropping a
skill that failed, and `build-site` republished totals with that skill removed. Provenance hashes were recorded
but never compared: two certificates had no provenance block at all, and two were bound to a manifest that a
later commit had changed. Gate 5 ("un-foolable checker") was not enforced by `certify`, and three checkers
accepted wrong answers.

The gate now recomputes every number from the trials, binds the evidence to the skill hashes it certifies,
compares the A/B settings and case set, and fails `p90 verify` when a committed certificate no longer verifies.
All 19 skills were re-checked; every recorded `grade_passed` flag replays through the real checker with **0
mismatches over 1,212 trials**; **615/615** reference answers pass and **0/615** empty or cross-case answers
pass. Four stale certificates were re-run blind: three reproduced `0` failures; `ssh-config-entry` did not
(`34/36`, two adversarial identity-file cases) and its certificate is withdrawn. A fifth skill (`chmod-symbolic-calc`)
was re-run after its checker was tightened and kept `36/36`.

## What was run

```sh
# Re-run the four unbound/stale certificates on the same model, split, and seeds
PYTHONPATH=src python3 -m p90 eval <skill> --mode both --split heldout --seeds 3 --save
PYTHONPATH=src python3 -m p90 certify <skill> --write-cert

# Replay every committed trial through the skill's real checker
PYTHONPATH=src python3 -m unittest tests.test_evidence_replay

# Gate negative controls (15 mutations of otherwise certifying evidence, plus the honest baseline)
PYTHONPATH=src python3 -m unittest tests.test_cert_evidence
```

| Re-run | Bare | Distilled | Result |
| --- | --- | --- | --- |
| `conventional-commit` | 0/30 | 30/30 | bound, certified |
| `invoice-extract` | 12/30 | 30/30 | bound, certified |
| `branch-name-gen` | 0/36 | 36/36 | bound, certified |
| `ssh-config-entry` | 0/36 | **34/36** | **withdrawn** (2 failures, identity file) |
| `chmod-symbolic-calc` (after checker fix) | 0/36 | 36/36 | bound, certified |

## Findings

| # | Severity | Finding | Status |
| --- | --- | --- | --- |
| F1 | critical | `evaluate_certification` trusted `summary` and never read `trials`; summary-only and all-failed trial files certified. | **Fixed**: numbers are recomputed from trials; 16 negative-control tests, one per mutation. |
| F2 | critical | `p90 verify` returned `0` with a decertified skill; `build-site` published totals with it dropped. | **Fixed**: `verify` fails when a committed certificate no longer verifies. |
| F3 | high | Provenance was recorded but never compared. `conventional-commit` and `invoice-extract` had none; `branch-name-gen` and `ssh-config-entry` hashes were stale after `runtime_reads_input` landed. | **Fixed** by re-run; `ssh-config-entry` exposed a real 34/36 regression and is withdrawn. |
| F4 | high | Gate 3 was not checked: bare `temperature`, `max_tokens`, `think`, seeds, and case IDs could differ. | **Fixed**: sampling and case-set parity are enforced. |
| F5 | high | `chmod-symbolic-calc` grade accepted `744 rwxr--r-- done.`, swapped order, and trailing lines (72/72 mutations). | **Fixed**: exact single line required, negative test added, re-run clean. |
| F6 | high | `invoice-extract` grade never compares item descriptions; fabricated items pass. | **Open**: ground truth has only `item_count`, not descriptions. |
| F7 | high | `s1065` declares 10 fields but the case ground truth covers 5; `hourly_rate`, `sheet_hours`, `chart_hours`, `computed_hours`, `computed_rate` are unverified. | **Open**: needs ground-truth expansion and a new attempt. |
| F8 | medium | The "+100 pp" delta is mostly format: bare mode gets no output schema, and `bare_schema` evidence exists for none of the 19 skills (only 3 define the schema). `branch-name-gen` bare output contained the gold line in 31/36 trials. | **Open**: run `bare_schema` for the capability claim. |
| F9 | medium | Gate 5 was not enforced by `certify`; a missing checker test cannot fail a certificate. | **Partially fixed**: `TestEveryCheckerCanFail` covers all 19 in CI; `certify` still does not run tests. |
| F10 | medium | Every certificate asserts a ClamAV pass; `certify` never runs ClamAV and no scan artifact is committed. | **Open**: attestation is not machine-verified. |
| F11 | medium | "20 tasks / 10,968 awaiting" was not reproducible from `registry/tasks.json` (four certified tasks had `fulfilled_by: null`). | **Fixed**: registry links added; headline now derives from the registry. |
| F12 | low | Scoreboard domains came from evidence files, not the registry; README claimed external skills are not linked; the "85–93 tok/s" line was stale for 17/19 skills. | **Fixed** (tok/s claim removed) / **open** (domain label, external-link wording). |

## What remains true

- 18 skills, 570 distilled trials, 570 passes, 0 failures on the committed evidence (`ssh-config-entry` is withdrawn).
- Every certified checker passes its own reference answer and rejects empty and cross-case answers; the mutation
  fuzz found 274 false accepts before fixes, `chmod`'s 72 are closed, and the remaining weaknesses are listed in
  F6 and F7.
- Every recorded verdict replays exactly through the checker that produced it.

## What this audit cannot prove

- That a 1.7B model produces the recorded outputs on another machine. The re-runs were performed on one Apple
  M5 with Ollama; the recorded evidence and the re-run agree, but a third party must run the commands above.
- That the held-out split was never seen during distillation. The repository enforces disjointness and the
  attempt budget for O*NET tasks, but the attempt log also blocks a same-content re-run inside the repo, so
  independent verification has to run outside it.
- That the `s08xx`/`s1xxx` O*NET skills still pass on new content; their evidence is bound and replays, but
  no new blind run was spent on them here.
