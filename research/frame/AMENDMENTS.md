# Post-Freeze Protocol Amendments

`research/frame/RUBRIC.md` is frozen once the first sampling-frame label exists: `p90 frame ingest` pins the SHA-256 of its committed blob and `p90 frame reconcile` refuses any post-label commit touching `RUBRIC.md`. Operational amendments made after sampling-frame labeling are recorded here so neither `RUBRIC.md` nor `COVERAGE.md` changes.

## 2026-12-05: Item 9b coverage-checker cutover after retiring paid credit lanes

On 2026-12-05, the owner removed the paid `claude-2` and `gemini-1` credit lanes from the factory. For item 9b blind coverage checks going forward:

- The checker model comes from a different family than the model that wrote the skill: `baidu/ernie-5.5-flash-preview:free` when any xAI model wrote skill text, else `grok-4.7-medium`.
- It runs at temperature 0 (when the lane exposes temperature) with the committed prompt in `research/frame/COVERAGE.md` (between its `coverage:begin` and `coverage:end` markers), seeing only the task statement and held-out cases.
- Prior skills checked under the earlier `gemini-3.8-flash` / `claude-sonnet-5-5` pair before the 2026-12-05 removal of Claude and Gemini credit lanes remain valid (`accepted_coverage_models()` in `src/p90/factory/grade.py`).
