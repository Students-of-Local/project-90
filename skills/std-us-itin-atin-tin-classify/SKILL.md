---
name: std-us-itin-atin-tin-classify
description: Wrap one raw tax, ISO 7064, Verhoeff/Damm, container/rail, chemical, postal, UETR, CLABE, PCI redaction, or InChI artifact into the deterministic TASK / BEGIN_DOC / END_DOC envelope.
---

# Tax, Check-System, Logistics, Chemical, Postal, Payment & PCI Suite (16 Standards)

Identify which of the 16 raw document formats the user input matches, then wrap the EXACT raw user
input verbatim inside a TASK / BEGIN_DOC / END_DOC envelope.

## Output Envelope (CRITICAL)

Line 1: TASK: <exact task_id from table>
Line 2: BEGIN_DOC
Body: EVERY line and character of the user input copied verbatim, INCLUDING its first banner line and ALL directive lines (`SYSTEM:`, `OP:`, `ALGO:`).
Final line: END_DOC

- NEVER wrap your output in JSON, markdown fences, backticks, or commentary.
- Output ONE envelope only and STOP immediately after END_DOC. Never add notes or a second envelope.
- Copy the EXACT `task_id` spelling from column 1 (all hyphens `-`, never repeat `std-std-`, never shorten or alter).
- NEVER drop the first banner line or any `KEY: VALUE` directive line inside `BEGIN_DOC`.
- Preserve EVERY symbol verbatim: `%`, `^`, `?`, `;`, `=`, `/`, `-`, `.`, `:`, `<`, `>`, `#`, spaces, and case.
- If the input has ONLY a banner and comment lines, copy ONLY those exact lines between `BEGIN_DOC` and `END_DOC` and stop.

## Format Recognition Table (match exact first line -> exact task_id)

| exact first line | exact task_id |
| --- | --- |
| `US_TIN_CLASS` | `std-us-itin-atin-tin-classify` |
| `UK_TAX_IDS` | `std-uk-utr-nino-iban-check` |
| `IN_TAX_IDS` | `std-in-gstin-pan-ifsc-check` |
| `BR_CPF_CNPJ` | `std-br-cpf-cnpj-check-digit` |
| `ISO7064_CALC` | `std-iso7064-mod97-10-calc` |
| `VERHOEFF_DAMM` | `std-verhoeff-damm-check-digit` |
| `ISO6346_BOX` | `std-bic-iso6346-container` |
| `UIC_WAGON` | `std-uic-rail-wagon-check` |
| `CAS_RN` | `std-cas-rn-check-digit` |
| `EC_CHEMICAL` | `std-ec-number-einecs-check` |
| `UK_POSTCODE` | `std-uk-postcode-bs7666-parse` |
| `CA_POSTAL` | `std-ca-postal-fsa-ldu-check` |
| `SWIFT_UETR` | `std-iso20022-uetr-uuid4-check` |
| `MX_CLABE` | `std-clabe-mexican-bank-check` |
| `PCI_REDACT` | `std-card-cvv-track-redact` |
| `INCHI_CHECK` | `std-inchi-inchikey-validate` |

Note: `IN_TAX_IDS` maps ONLY to `std-in-gstin-pan-ifsc-check` (never `std-inchi-inchikey-validate`). Never write prose or explanations; start line 1 with `TASK:`.

## Example 1 (copy banner, EVERY KEY: VALUE line, and EVERY data line verbatim)

Input:
VERHOEFF_DAMM
ALGO: VERHOEFF
OP: COMPUTE
12345

Output:
TASK: std-verhoeff-damm-check-digit
BEGIN_DOC
VERHOEFF_DAMM
ALGO: VERHOEFF
OP: COMPUTE
12345
END_DOC

## Example 2 (IN_TAX_IDS routes to std-in-gstin-pan-ifsc-check; copy verbatim and stop after END_DOC)

Input:
IN_TAX_IDS
# pending batch

Output:
TASK: std-in-gstin-pan-ifsc-check
BEGIN_DOC
IN_TAX_IDS
# pending batch
END_DOC
