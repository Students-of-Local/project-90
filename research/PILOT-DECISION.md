# Pilot result and the decision to scale

Date: 2026-12-01. Student model: `LFM3-1.7B` Q4_K_M. Factory commit per pilot: cms1500-claim graded on 8a063cd (after the renderer wiring in #107, before the renderer gate in #111 and the parser fix in #112), itemized-invoice graded on 499e610.

## Decision

**Not yet.** The factory does not run over the 1,500 sampled tasks until it adds a validation split and two fresh pilot families pass on blind held-out cases.

Cost is not what blocks it. In the pilots, the factory taught skills that passed every case they practiced on and then failed the blind test. Each sampled task gets 3 held-out attempts under RUBRIC item 10. If the factory scaled now, it would spend those attempts on a known flaw. That would push the measured share down for a reason that has nothing to do with the hypothesis.

## What the pilots showed

| Family | O*NET tasks | Dev cases | Held-out trials | Failures | Bare baseline | Factory spend |
| --- | --- | --- | --- | --- | --- | --- |
| cms1500-claim | 1952, 2058 | passed on Sonnet fix round 3 (Haiku failed 2) | 30 | 9 | 0 of 30 | $0.05 |
| itemized-invoice | 22611, 23240 | passed on Sonnet fix round 3 of retry 2, with a renderer | 30 | 30 | 0 of 30 | $0.35 |

- Neither family is P90 Certified. Both results are final: the factory never retries a family after held-out grading.
- All four task IDs are in the 1,500 sample. Each has now used 1 of its 3 attempts.
- The bare student scored 0 of 30 on both families. The cms1500-claim skill lifted that to 21 of 30, which shows real teaching but is short of the 0-failure bar. The itemized-invoice skill stayed at 0 of 30 on held-out cases after passing every dev case minutes earlier.

## Why the skills passed dev and failed blind

During the pilots the factory had two generators. Generator A writes the dev cases. The author model sees them and fixes the skill until it passes them. Generator B comes from a different model family and writes the blind cases, which the author never sees.

So every fix round tunes the skill to one generator's cases. A skill can learn the quirks of A's case layout and still fail on cases written another way. The two pilots fit that pattern. Both evaluations run the same code (`evaluate_skill`, the same sandbox and the same renderer handling), and generator B's cases pass the same checker gate, so the likeliest cause is the cases, not a scoring path. The validation split below tests that: if skills that pass it still fail blind, this diagnosis is wrong.

This conclusion rests only on the code and the aggregate counts. Nobody looked at a held-out case or output.

## Cost: what scaling would take

| Item | Amount |
| --- | --- |
| Pilot factory spend, both families | $0.40 |
| Highest spend per family (itemized-invoice, 9 Sonnet fix calls; 3 of them were lost to the parser bug fixed in #112) | $0.35 |
| Credit left | Claude-1 about $181, Claude-2 $190, Gemini-1 about $110 |
| 1,500 tasks at 2 tasks per family, itemized-invoice rate, 3 attempts each | about $776 |
| The same at the cms1500-claim rate | about $115 |

Factory spend counts every model call for the family, including the held-out generator.

At the itemized-invoice rate, three full attempts per task would run past the credit left. At the cms1500-claim rate they fit several times over. Two pilots cannot say which rate is typical. The lane mix stays as set: Haiku first, Sonnet only after 2 gate failures.

## What changes before scaling

1. **Validation split.** A third generator writes a validation split the author can see. It comes from a third model family (gpt-oss, Llama or GLM), outside both the author's family and generator B's, and uses its own script and seed. A dev fix round passes only with 0 failures across dev plus validation. The held-out cases stay blind and unchanged. No RUBRIC rule changes. The first plan drew it from generator B's family; review moved it to a third family so a skill cannot pass by fitting B's style. A pass on validation is necessary for the diagnosis, not proof of it.
2. **Two fresh pilot families**, from sampled tasks other than these four, run through the new stage. Scaling starts once both reach a final result and at least one is P90 Certified. If both fail again, the next step is a written diagnosis before any more sampled tasks are spent.

Factory fixes found during the pilots and already merged: Gemini thinking level (#109), the renderer wiring (#107), the renderer gate (#111) and the author reply parser (#112).

## Amendment, 2026-12-01: sampled tasks start before the pilots finish

The project owner asked the factory to start on sampled tasks now. This narrows "Not yet" above to the held-out stage. The pilot rule for blind attempts is unchanged.

1. Sampled families (id `s` plus four or more digits, written by `tools/make_wave.py` in order of the RUBRIC item 8e rank) may run spec, generator and dev_eval. Those stages spend none of a task's 3 held-out attempts (RUBRIC item 10). New families for sampled tasks come only from that tool; the hand-named families that cover sampled tasks are the pilots.
2. The queue held every sampled family at dev_eval, whatever `factory/heldout-only.txt` in the state directory said, and `p90 factory heldout-only --set` refused a sampled id. The held-out floor below replaced this hold.
3. Nobody names a sampled family in that file until both hold: the scaling rule in "What changes before scaling" item 2 is met, and the family's skill was built on the factory commit that met it or a later one. A family built on an earlier factory is rewound to spec and rebuilt first. The queue now checks the second condition itself (the held-out floor below); the first stays with whoever edits the file.
4. Every family in a wave counts. One that stalls or fails before held-out is not done (RUBRIC item 9: "Unattempted, failed and unfinished tasks count as not done"), and any figure reported for a wave uses the wave's size as its denominator.

## Amendment, 2026-12-01: one answer key per family

The two fresh pilot families of item 2 both failed blind: interest-fee-charges with 24 failures of 30 trials and rate-metrics-b with 30 of 30 (aggregate counts from `p90 factory status`). Item 2 then calls for a written diagnosis before any more sampled tasks are spent. `research/PILOT-DIAGNOSIS.md` is that diagnosis.

It finds a cause other than the one "Why the skills passed dev and failed blind" names. Each generator script writes its own `expected`, so each generator picks its own answer conventions (percent or fraction, formula text, tax base). A skill fit to generator A's answer key fails generator B's rows even when the student reads the input correctly. Fresh replies from generator B's model, prompt and gates reproduce the rate-metrics-b blind score without anyone opening a held-out case. The itemized-invoice replies suggest a second fault, expected values that appear nowhere in the input. A validation split the fixer can see cannot catch either, because the fixer absorbs that split's conventions too. cms1500-claim and interest-fee-charges were not probed; their results fit the same mechanism, untested.

1. The factory adopts the six rules in PILOT-DIAGNOSIS "Factory change": the spec owns `scripts/answer.py` and the answer key, every fact must be grounded in the input, compared text fields are closed, each split passes a variety gate, the fixer sees dev rows only, and dev passes twice in a row on one skill version. Its case table becomes the tests.
2. Item 1 of "What changes before scaling" changes under rules 5 and 6: the validation split stays, but the author sees its failures only as counts, never its rows or `FIX:` text, and dev_eval needs two consecutive clean evaluations of the same version.
3. The factory stays paused (paused 2026-12-01 16:40 UTC) until all six rules are merged and deployed, and until every family whose spec, generator or dev_eval ran on an earlier factory has been rewound to spec. The queue has no rewind command and records no factory commit per stage (issue #122), so a `p90 factory rewind` command is built with the rules and run on every such family before the factory is unpaused. Amendment rule 2 above stays in code meanwhile, so no sampled family can start held-out grading. (Both now exist: `p90 factory rewind`, and the held-out floor below, which replaced rule 2.)
4. Item 2 of "What changes before scaling" holds for a new round: two fresh pilot families on the new factory, from sampled tasks other than the eight below, and scaling waits for their result.
5. No RUBRIC rule changes. The eight sampled tasks that have used a held-out attempt keep it counted: 1952 and 2058 (cms1500-claim), 22611 and 23240 (itemized-invoice), 15902 and 20303 (rate-metrics-b), 2497 and 2570 (interest-fee-charges). The diagnosis shows the failures came from generator disagreement, but it could not confirm that on the blind cases, and a counted attempt cannot raise the measured share.

## Amendment, 2026-12-01: the held-out floor replaces the sampled hold

Every stage commit now carries `P90-Factory: <sha>`, the commit of the factory code that made it (`unknown` for a checkout with uncommitted changes under `src/`). The queue uses it for the check that amendment rule 3 asked for, and the unconditional sampled hold of amendment rule 2 is gone.

1. The floor is `HELDOUT_FLOOR` in `src/p90/factory/queue.py`: `5ed62bdc72e42cc471785da3e6f8cb4d7f6e05b3`, the merge of the stage stamp, the first commit that stamps its stages. By then the factory held all six rules and the rule 3 date fix. Raising it is a reviewed change.
2. Any family, sampled or not, starts held-out grading only when every stage commit after its latest `P90-Stage: claimed` commit carries a `P90-Factory` sha that is the floor or a descendant of it. Any other waits at dev_eval with reason `heldout hold: built before factory floor 5ed62bdc72e4; rewind`, spends no blind attempt, and needs `p90 factory rewind`.
3. `factory/heldout-only.txt` still holds every family it does not list, on top of the floor, and `--set` accepts sampled ids again. Amendment rule 3's first condition still governs who is named in it.
4. `p90 factory rewind` and `p90 factory retry` delete the family's kept runs, so a rebuild never restores reports from an older build.

| Case | Expected |
| --- | --- |
| Sampled family at dev_eval, every stage after the claim stamped with the floor | starts held-out |
| The same, stamped with a descendant of the floor | starts held-out |
| One stage stamped with an older commit, `unknown`, an unresolvable sha, or no stamp | waits with the floor reason; no attempt spent, grader not called |
| Old stages before the latest claim, floor stages after it | starts held-out |
| A list exists and does not name a family that passes the floor | waits with `heldout hold: heldout-only.txt` |
| A listed family built before the floor | waits with the floor reason |
| `p90 factory heldout-only --set s0012` | accepted |
| Rewind or retry with `kept-runs/<family>/` present | the folder is gone |

## Amendment, 2026-12-02: the floor rises to the coverage prompt commit

Every family that reached the RUBRIC.md item 9b coverage check before this date failed it: 7 of 7 (rate-metrics, s0012, s0052, s0071, s0116, s0167, s0274). The checker passes a task only when its blind cases ask for the same work as the statement, exercise every action it names, look like real inputs and vary. The author prompts asked for realistic, varied inputs, but never for every action of the statement, and the blind cases can state only facts the spec's schema holds. Commit `6cd348c1782c` (merged as `ad0578b2baa8`) puts the four rules, verbatim from `research/frame/COVERAGE.md`, into the spec prompt, and the "every action" rule into the three case generator prompts.

1. `HELDOUT_FLOOR` is `ad0578b2baa8d25740e93ca04c736ea12781315d`. A family whose stages ran on an earlier factory waits at dev_eval with the floor reason and needs `p90 factory rewind` to be rebuilt on the new prompts. Rules 2 to 4 of the amendment above are unchanged.
2. No held-out row, output or verdict reason was read to make this change. It uses only the count of failed coverage checks the factory status reports and the pre-registered rubric text.
3. The coverage prompt (`COVERAGE.md`) is unchanged, so no verdict is voided.
