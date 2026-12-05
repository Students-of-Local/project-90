---
name: s0813
description: Classify the results of an orthoptic exam note (acuity, alignment, pattern, convergence, stereo, plan) into a fixed JSON object.
---

# Orthoptic Test Interpretation (Project 90, <= 3B Tier)

## Output Format

One JSON object, no ``` fences, no extra text. Keys in this order:

{"patient_ref":"...","acuity":"...","alignment":"...","pattern":"...","npc":"...","stereo":"...","plan":"..."}

## Steps

First read these from the note (the note may have other lines; ignore them):
- patient_ref: copy the chart reference character for character (`Chart OR-20417`).
- age, onset (recent or long-standing), right and left logMAR acuity.
- distance deviation (size in pd and eso/exo/none), near deviation (same).
- manifest (tropia) or latent (phoria); NPC in cm; stereo in arcsec.

Then apply the rules in order.

1. acuity. Convert each logMAR to hundredths (0.30 = 30). diff = bigger minus smaller.
   - diff >= 20: `interocular_difference`
   - else if both eyes <= 10: `normal`
   - else `reduced_both`
2. D = distance pd, N = near pd. If a direction is none, its size counts as 0.
   Biggest = larger of D and N.
3. alignment.
   - Biggest <= 4: `aligned`.
   - Else dominant direction = direction of the larger one (if D = N, use distance direction).
   - manifest + eso = `esotropia`; manifest + exo = `exotropia`.
   - latent + eso = `esophoria`; latent + exo = `exophoria`.
4. pattern. If aligned: `none`. Otherwise count only sizes that have the dominant direction (the other one counts 0). Call them d and n.
   - exo dominant: n - d >= 10 = `convergence_insufficiency_type`; d - n >= 10 = `divergence_excess_type`.
   - eso dominant: n - d >= 10 = `convergence_excess_type`; d - n >= 10 = `divergence_insufficiency_type`.
   - anything else: `none`.
5. npc (cm): <= 10 `normal`; 11 to 15 `borderline`; > 15 `remote`.
6. stereo (arcsec): <= 60 `normal`; 61 to 200 `reduced`; > 200 `poor`.
7. plan.
   - onset recent AND alignment is esotropia or exotropia: `urgent_referral`.
   - else if acuity, alignment, npc and stereo are ALL normal/aligned: `routine_recall`.
   - else `treatment_review`.
   Note: `borderline` npc and `reduced` stereo count as NOT normal.

## Traps (Do Not Do These)

- `aligned` means biggest deviation is 4 pd or less, not only zero.
- `interocular_difference` is only diff >= 20 hundredths (0.20 logMAR), e.g. 0.00 vs 0.20 counts, 0.00 vs 0.10 does not.
- Do not wrap output in ``` fences. Do not add fields or comments.
- Use only the listed words, with underscores, lowercase.

## Example

Input:
Chart OR-20417, age 6, present since childhood. BCVA R 0.00 logMAR, L 0.30 logMAR. Cover test: exo at distance 6 pd, exo at near 18 pd, latent deviation. NPC break 12 cm. Titmus 100 arcsec.

Work: diff 30 so interocular_difference. D=6, N=18, biggest 18, exo, latent so exophoria. exo: n-d = 12 so convergence_insufficiency_type. NPC 12 borderline. Stereo 100 reduced. Not recent; not all normal so treatment_review.

Output:
{"patient_ref":"Chart OR-20417","acuity":"interocular_difference","alignment":"exophoria","pattern":"convergence_insufficiency_type","npc":"borderline","stereo":"reduced","plan":"treatment_review"}
