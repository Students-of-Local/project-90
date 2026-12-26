---
name: n93-health-adm-03
description: Route DSCSA, step-therapy, lab delta/ASTM, chemistry, eGFR, reflex, antibiogram, sendout, biobank, ISCN, ELISA, qPCR, ddPCR, LC-MS & NanoDrop memos to 1 of 20 deterministic workflows and extract exact flat typed fields into JSON.
---

# N93 Health Adm 03

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| DSCSA EPCIS JSON-LD/XML serialized GTIN+SN+Lot+Exp T3 chain validator | `med-dscsa-epcis-t3-serial-chain` |
| Prior-auth drug request vs 180-day Step-1 paid claim history lookup | `med-formulary-step-therapy-history` |
| Patient consecutive lab results CSV to delta-change & hours-elapsed flag | `med-lab-delta-check-rate-flagger` |
| Clinical analyzer ASTM E1381/E1394 (H|P|O|R|C|L) stream to JSON records | `med-lab-astm-e1394-instrument-parse` |
| Electrolyte/serum CSV to anion gap, calculated osmolality & corrected Ca | `med-lab-chemistry-calculated-fields` |
| Serum creatinine, age & sex CSV to race-free CKD-EPI 2021 eGFR recalculator | `med-lab-egfr-ckdepi-2021-batch-calc` |
| Urinalysis dipstick CSV vs scheduled microscopic reflex order compliance | `med-lab-ua-microscopy-reflex-audit` |
| 12-month microbiology AST isolate CSV to CLSI M39 cumulative antibiogram | `med-micro-cumulative-antibiogram-m39` |
| Monthly blood-culture accession CSV to contamination % & fill-volume QC | `med-micro-blood-culture-contam-rate` |
| LIS chemistry/hematology analyzer results vs autoverification rule table | `med-lab-autoverify-rule-matrix-eval` |
| Reference-lab monthly statement CSV vs LIS send-out order log & contract | `med-lab-reference-sendout-invoice` |
| Biobank parent tube to daughter aliquot splits & freeze-thaw cycle ledger | `med-lab-biobank-aliquot-lineage-vol` |
| Cytogenetics ISCN 2020 karyotype string syntax & modal-count validator | `med-lab-cytogenetics-iscn-syntax` |
| ELISA 96-well OD450 plate + serial standards to 4PL fit & CV% QC table | `med-elisa-4pl-standard-curve-fit` |
| ELISA/assay 96/384-well replicate matrix to edge-effect & Z'-factor QC | `med-elisa-plate-edge-drift-check` |
| Raw qPCR multi-plate Ct export CSV to delta-Ct, ddCt & 2^-ddCt table | `med-qpcr-ct-deltadelta-fold-calc` |
| qPCR serial-dilution Ct CSV to slope, amplification efficiency % & R^2 | `med-qpcr-std-curve-efficiency-qc` |
| Digital PCR (ddPCR) droplet counts CSV to Poisson copies/uL & 95% CI | `med-ddpcr-poisson-copies-qc` |
| LC-MS/MS quantifier/qualifier MRM peak-area CSV to IS ratio & ion-ratio | `med-lcms-mrm-transition-ion-ratio` |
| NanoDrop A260/A280/A230 & Qubit ng/uL nucleic-acid QC normalization CSV | `med-nanodrop-qubit-purity-qc` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> JSON string `"a:1|b:2"` with NO inner backslash quotes (NEVER `""a:1|b:2""`, never wrap in `[...]`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
