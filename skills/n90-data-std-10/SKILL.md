---
name: n90-data-std-10
description: Route financial, logistics, privacy & bio-standards memos to 1 of 20 deterministic workflows and extract exact flat typed fields into JSON.
---

# Data Standards Suite 10

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Differential privacy (eps, delta) query ledger & sensitivity verifier | `std-pii-differential-noise-budget` |
| Patient/event dates shifted per entity preserving exact day intervals | `std-pii-date-shift-preserve-diff` |
| Baseline vs target dataset drift via PSI, KL divergence & KS statistic | `std-data-drift-psi-ks-calc` |
| Monthly revenue series to centered 12-month seasonal indices & SAAR | `std-saar-seasonal-index-calc` |
| Multi-touch channel paths to first, last, linear & Shapley credit | `std-attribution-shapley-markov` |
| N named ID sets to exact Venn partition counts & Jaccard matrix | `std-set-overlap-venn-reconcile` |
| Incident outage intervals to monthly uptime %, nines & error budget | `std-sla-uptime-downtime-budget` |
| SWIFT MT103 wire transfer message (:20/:32A/:50K/:59) to JSON | `std-swift-mt103-wire-extract` |
| FIX 4.2/4.4 tag=value execution reports to checksum-verified JSONL | `std-fix-protocol-exec-extract` |
| Schedule K-1 (1065/1120-S) text to capital-account roll-forward JSON | `std-k1-partnership-extract` |
| SEC Form 4 XML insider filings to share-delta & post-trade JSON | `std-sec-form4-insider-extract` |
| Vendor quote & PO requisition email text to line-item & tax JSON | `std-purchase-requisition-extract` |
| Commercial/multifamily rent roll text to sqft & monthly-rent JSON | `std-lease-abstract-rentroll-extract` |
| Payment processor payout & fee statement text to net-deposit JSON | `std-stripe-payout-reconcile-extract` |
| IATA Air Waybill (AWB) text to Mod-7 serial & chargeable-kg JSON | `std-freight-air-waybill-extract` |
| Ocean Bill of Lading text to ISO 6346 containers, seals & TEU JSON | `std-maritime-bl-container-extract` |
| HL7 v2 ACK/NAK response (MSH/MSA/ERR) control-ID & status extractor | `std-hl7v2-ack-nak-validate` |
| GFF3 / GTF / BED genomic features to 0-based half-open interval JSON | `std-gff3-bed-interval-extract` |
| PDB / mmCIF protein structure text to chains, resolution & bbox JSON | `std-pdb-mmcif-chain-extract` |
| NFPA 704 chemical placard specs to Health/Fire/Instability JSON | `std-nfpa704-diamond-placard-extract` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields`; output `{}` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> JSON string `"a:1|b:2"` with NO inner backslash quotes (NEVER `""a:1|b:2""`, never wrap in `[...]`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
