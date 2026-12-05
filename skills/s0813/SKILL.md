---
name: s0813
description: Extract the facts of an orthoptic exam note into JSON; render.py computes the classification.
---

# Orthoptic exam note: extract the facts

You do NOT classify anything. You only copy facts from the note. `render.py` does all the arithmetic and gives the final answer.

## Output shape

One JSON object, no ``` fences, no extra text, exactly these keys:

{"patient_ref":"...","onset":"...","va_right_logmar":0.00,"va_left_logmar":0.00,"distance_pd":0,"distance_direction":"...","near_pd":0,"near_direction":"...","control":"...","npc_cm":0,"stereo_arcsec":0}

Do not add any other key (no acuity, alignment, pattern, npc, stereo or plan).

## How to fill each key

- `patient_ref`: copy the chart reference character for character, with the word `Chart` and its capital letters, e.g. `Chart OR-20417`. Do not change case or drop the prefix.
- `onset`: `long_standing` if the note says long-standing or present since childhood. `recent` if it says recent onset or noticed within the last weeks.
- `va_right_logmar`, `va_left_logmar`: best corrected logMAR number. Right eye = right eye / OD / R. Left eye = left eye / OS / L. Number only, as written (0.10).
- `distance_pd`, `distance_direction`: from the 6 m (distance) cover test sentence only.
- `near_pd`, `near_direction`: from the 33 cm (near) cover test sentence only.
- `control`: see the control rule below.
- `npc_cm`: the near point of convergence BREAK distance in cm (number only; ignore the recovery).
- `stereo_arcsec`: stereoacuity in seconds of arc / arcsec, number only. Remove thousands commas keeping every digit: `3,000` becomes `3000`, `233,000` becomes `233000`.

The note may be a table, a sentence paragraph or sections in any order; the lines may be in any order. Ignore age, clinic names and the referrer.

## Cover test: size (PD) - read this carefully

Step 1: find the words `PD` or `prism dioptres` in the cover test sentence.
Step 2: the size is the number written IMMEDIATELY BEFORE those words.
Step 3: the `6 m` and the `33 cm` are only the test distance. They are NEVER the size. 33 is never a PD size. A real size is a small number (normally under 30).

- "At 33 cm it measured 3 PD (exo at near)" -> near_pd 3 (not 33), near_direction exo.
- "At 33 cm it measured 1 prism dioptres (divergent at 33 cm)" -> near_pd 1 (not 33), near_direction exo.
- "On cover testing at 6 m the deviation measured 2 prism dioptres (exo at distance)" -> distance_pd 2 (not 6).
- The near point of convergence number (cm) is also never a PD size.

If there is no deviation / straight, the PD is 0.

## Cover test: direction (word table)

Read the direction word in the brackets / on that same sentence and map it:

| word in the note | value |
|---|---|
| eso, convergent, converging (eye turns in) | `eso` |
| exo, divergent, diverging (eye turns out) | `exo` |
| straight, no deviation | `none` |

Careful: `convergent` is `eso` (NOT exo). `divergent` is `exo` (NOT none, NOT eso). Use `none` only when the note says straight / no deviation. The distance and the near measurements can have different directions or sizes; decide each on its own words.

## Control rule

- `manifest` if the note says "manifest deviation" or "tropia" (e.g. "tropia on cover test").
- `latent` if the note says "latent deviation" or "phoria".
- Ignore "alternate cover used": it is only the method and says nothing about control.

## Example 1 (sentence style)

Input:
Chart OR-20417, age 6, present since childhood. BCVA R 0.00 logMAR, L 0.30 logMAR. Cover test: exo at distance 6 pd, exo at near 18 pd, latent deviation. NPC break 12 cm. Titmus 100 arcsec.

Output:
{"patient_ref":"Chart OR-20417","onset":"long_standing","va_right_logmar":0.00,"va_left_logmar":0.30,"distance_pd":6,"distance_direction":"exo","near_pd":18,"near_direction":"exo","control":"latent","npc_cm":12,"stereo_arcsec":100}

## Example 2 (straight, tropia, comma number)

Input: Chart EC-83723 ... tropia on cover test; Cover test 6 m 0 PD; straight at 6 m; Cover test 33 cm 0 PD; no deviation at near; long-standing; VA right eye 0.10 logMAR, left eye 0.30 logMAR; NPC break 4 cm; Stereo 3,000 arcsec.
Output:
{"patient_ref":"Chart EC-83723","onset":"long_standing","va_right_logmar":0.10,"va_left_logmar":0.30,"distance_pd":0,"distance_direction":"none","near_pd":0,"near_direction":"none","control":"manifest","npc_cm":4,"stereo_arcsec":3000}

## Example 3 (table, convergent at near)

Input:
Chart HB-11204 | age 9 | Harbor Eye Unit
Cover test 33 cm | 16 prism dioptres; convergent at 33 cm
Cover test 6 m | 4 prism dioptres; eso at distance
Cover test type | tropia on cover test; alternate cover used
History | eye turn recent onset
VA | OD 0.00 logMAR; OS 0.10 logMAR; best corrected
Near point of convergence | break at 9 cm, recovery slightly later
Stereo (Titmus) | 40 seconds of arc

Output:
{"patient_ref":"Chart HB-11204","onset":"recent","va_right_logmar":0.00,"va_left_logmar":0.10,"distance_pd":4,"distance_direction":"eso","near_pd":16,"near_direction":"eso","control":"manifest","npc_cm":9,"stereo_arcsec":40}

## Example 4 (sentences, small sizes, 33 cm is not the size)

Input: Seen at Tern Valley Eye Clinic on 20 January: the patient, Chart VS-59606, aged 12, was sent by Dr Okafor. Near point of convergence broke at 15 cm. Best corrected acuity was 0.10 logMAR in the right eye and 0.12 logMAR in the left eye. At 33 cm it measured 3 PD (exo at near). Per the history the eye turn is noticed within the last weeks. Overall this was a latent deviation. On cover testing at 6 m the deviation measured 3 PD (exo at distance). Stereoacuity was 70 seconds of arc.

Output:
{"patient_ref":"Chart VS-59606","onset":"recent","va_right_logmar":0.10,"va_left_logmar":0.12,"distance_pd":3,"distance_direction":"exo","near_pd":3,"near_direction":"exo","control":"latent","npc_cm":15,"stereo_arcsec":70}

## Example 5 (divergent at near)

Input: Chart PD-70012, aged 30. At 33 cm it measured 9 PD (divergent at 33 cm). On cover testing at 6 m the deviation measured 2 PD (exo at distance). Overall this was a latent deviation. The eye turn is noticed within the last weeks. Best corrected acuity 0.10 logMAR in the right eye and 0.10 logMAR in the left eye. Near point of convergence broke at 7 cm. Stereoacuity was 50 seconds of arc.

Output:
{"patient_ref":"Chart PD-70012","onset":"recent","va_right_logmar":0.10,"va_left_logmar":0.10,"distance_pd":2,"distance_direction":"exo","near_pd":9,"near_direction":"exo","control":"latent","npc_cm":7,"stereo_arcsec":50}

If the tool replies with a line starting `FIX:`, correct your reply as it says and answer again.
