---
name: s0794
description: Read a radiology procedure log or dictation and write one JSON record documenting how the procedure was performed, interpreted and what the outcome was.
---

# Radiology Procedure Documentation Record (Project 90, <= 3B Tier)

The input is a procedure log / dictation packet for ONE image-guided procedure.
The layout varies (key: value lines, a table, or narrative text). It may contain
extra lines (history, labs, allergies, times, prior studies). Ignore extra lines.

## Output Format

Reply with ONE JSON object and nothing else. No ``` fences, no comments, no extra keys.
Use exactly these 13 keys:

{"accession": "...", "procedure": "...", "operator": "...", "guidance": "...",
 "contrast_total_ml": 0, "fluoro_total_seconds": 0, "specimens_collected": 0,
 "lesion_size_category": "...", "interpretation": "...", "technical_result": "...",
 "complication": "...", "disposition": "...", "notify_referrer": "..."}

The three counts/totals are plain numbers (no quotes, no units, no commas).

## Steps

1. COPY three strings character for character, with the original capitalization,
   hyphens and punctuation: `accession` (like `ACC-204417`), `procedure` (like
   `CT-guided right lower lobe biopsy` or `Ultrasound-guided thyroid fine-needle aspiration`),
   `operator` (with its title, like `Dr. Elena Voss`). Do not add the label word.
2. `guidance` = modality that guided the procedure. Pick one word:
   - `ultrasound` (ultrasound guidance, US-guided)
   - `ct` (CT guidance, CT-guided)
   - `fluoroscopy` (fluoroscopic guidance, fluoroscopy-guided)
   - `mri` (MRI guidance, MR-guided)
3. `contrast_total_ml` = ADD every contrast injection volume in mL.
   - cc means mL. Use the number as written.
   - Count only contrast agent lines (contrast, iohexol, Omnipaque, Isovue, gadolinium...).
   - Do NOT count saline flush, lidocaine, local anesthetic, or sedation volumes.
   - A line saying no contrast counts 0. No contrast line at all gives 0.
4. `fluoro_total_seconds` = ADD every fluoroscopy run time in seconds.
   If only one total fluoroscopy time is given, that is the answer. None given gives 0.
5. `specimens_collected` = COUNT the specimen containers / labelled specimen lines.
   One label = 1. Do not multiply by passes ("core x3" on one label is still 1).
   "No specimen sent" gives 0.
6. `lesion_size_category` from the target lesion's largest size in mm (use mm; 1 cm = 10 mm):
   - `under_10mm` when size is 9 or less
   - `10_to_30mm` when size is 10 up to and including 30 (10 and 30 both belong here)
   - `over_30mm` when size is 31 or more
7. `interpretation` = the category of the final Impression line only (ignore history
   such as "prior biopsy benign"). Match the phrase, ignoring upper/lower case:
   - `benign` <- benign
   - `indeterminate` <- indeterminate
   - `suspicious` <- suspicious for malignancy
   - `malignant` <- positive for malignancy
   - `nondiagnostic` <- nondiagnostic
8. `technical_result` from the outcome line:
   - `successful` <- technically successful
   - `limited` <- technically limited
   - `unsuccessful` <- technically unsuccessful
9. `complication` = the worst one recorded:
   - `major` if "major complication" appears;
   - else `minor` if "minor complication" appears;
   - else `none` ("no immediate complications").
10. `disposition`:
   - `discharged_home` <- discharged home
   - `observation` <- held for observation
   - `admitted` <- admitted to inpatient
11. `notify_referrer` = `yes` if interpretation is `suspicious` or `malignant`,
    or complication is `major`. Otherwise `no`. (`indeterminate` and `nondiagnostic`
    alone give `no`.)
12. Re-read the output: 13 keys, every enum word spelled exactly as above,
    numbers recomputed once more.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences or add any sentence before or after the JSON.
- Do not change the case of copied strings: `Dr. Elena Voss` stays `Dr. Elena Voss`.
- Do not count saline or anesthetic as contrast.
- Do not drop a digit when adding: 40 + 25 = 65, 95 + 120 = 215.
- Do not use the word "malignant" for "suspicious for malignancy"; only "positive for malignancy" is `malignant`.
- Size 10 is `10_to_30mm`, not `under_10mm`. Size 30 is `10_to_30mm`, not `over_30mm`.
- Do not take the impression from the clinical history or the indication line.
- Do not write explanations or extra keys.

## Examples

### Example 1
Input:
IR PROCEDURE LOG   Accession: ACC-204417
Procedure: CT-guided right lower lobe biopsy   Operator: Dr. Elena Voss
Indication: 2.1 cm nodule, prior chest film clear. Allergies: none.
Guidance: CT guidance, 18G coaxial needle.
Contrast: Omnipaque 300, 40 mL pre-scan; Omnipaque 300, 25 mL repeat. Saline flush 20 mL.
CT fluoroscopy runs: run 1 12 s, run 2 9 s.
Specimens: A - core 1; B - core 2; C - core 3
Target lesion: 14 mm spiculated nodule.
Impression: findings suspicious for malignancy.
Outcome: technically successful. Minor complication: small pneumothorax, no drain.
Patient held for observation.
Output:
{"accession": "ACC-204417", "procedure": "CT-guided right lower lobe biopsy", "operator": "Dr. Elena Voss", "guidance": "ct", "contrast_total_ml": 65, "fluoro_total_seconds": 21, "specimens_collected": 3, "lesion_size_category": "10_to_30mm", "interpretation": "suspicious", "technical_result": "successful", "complication": "minor", "disposition": "observation", "notify_referrer": "yes"}

### Example 2
Input:
ACC-310882 | Ultrasound-guided thyroid fine-needle aspiration | Dr. Tomas Reyes
US-guided, 25G needle, right lobe. No contrast given. No fluoroscopy used.
Specimens sent: Slide set 1, Slide set 2.
Nodule 8 mm.
Impression: benign cytology pattern.
Technically successful. No immediate complications. Discharged home.
Output:
{"accession": "ACC-310882", "procedure": "Ultrasound-guided thyroid fine-needle aspiration", "operator": "Dr. Tomas Reyes", "guidance": "ultrasound", "contrast_total_ml": 0, "fluoro_total_seconds": 0, "specimens_collected": 2, "lesion_size_category": "under_10mm", "interpretation": "benign", "technical_result": "successful", "complication": "none", "disposition": "discharged_home", "notify_referrer": "no"}
