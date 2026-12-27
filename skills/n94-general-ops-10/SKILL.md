---
name: n94-general-ops-10
description: Route Bluebook citations, FRAP/FRCP/SOL deadlines, IOLTA, judgment interest, LEDES, Slack threads, library cataloging, BIBFRAME, BibTeX, CITATION.cff, Dublin Core, and EndNote memos to 1 of 20 workflows.
---

# N94 General Ops 10

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Constitutional, Restatement & UCC references to Bluebook T1/R11/R12 | `leg-bluebook-const-ucc-format` |
| Congressional bill, report & Fed. Reg. metadata to Bluebook citations | `leg-bluebook-legis-history-fmt` |
| Legal brief text to broken Id., supra & hereinafter anchor audit JSON | `leg-bluebook-shortcite-id-lint` |
| Treaty, UN resolution & ICJ/ECtHR metadata to Bluebook Rule 21 format | `leg-bluebook-treaty-icj-format` |
| Statute & regulation strings to Bluebook U.S.C., C.F.R. & Pub. L. JSON | `leg-bluebook-usc-cfr-format` |
| Judgment entry + Rule 50/59 tolling order dates to FRAP 4 appeal .ics | `leg-frap-appeal-clock-calc` |
| Witness home/work lat-lon + courthouse coords to FRCP 45 100-mile test | `leg-frcp45-100mile-subpoena` |
| Law-firm IOLTA bank statement, book ledger & client ledgers to 3-way tie | `leg-iolta-3way-reconcile` |
| Principal judgment cents + statutory rates to daily/compound interest | `leg-judgment-interest-calc` |
| Judgment entry & abstract recording CSV to state dormancy renewal .ics | `leg-judgment-lien-renewal-ics` |
| LEDES XML 2.0 e-billing file + approved rate card to line-item parity | `leg-ledes-xml2-rate-card-qa` |
| Slack/Teams JSON channel export to chronological thread transcript JSON | `leg-slack-teams-thread-render` |
| Claim accrual date, state SOL years & tolling periods to final bar date | `leg-sol-accrual-tolling-calc` |
| Code, classify, and catalog books, publications, films, audio-visual aids, and other library materials | `onet-22416-code-classify-catalog-books-publications` |
| Maintain inventory of audio-visual equipment | `onet-22434-maintain-inventory-audio-visual-equipment` |
| MARC21/MARCXML mapped to LoC BIBFRAME 2.0 Work/Instance JSON-LD | `std-bibframe2-rdf-mapping` |
| BibTeX library normalized to ASCII AuthorYearWord keys & brace lint | `std-bibtex-key-diacritic-canon` |
| GitHub CITATION.cff v1.2.0 YAML validator & BibTeX/CSL converter | `std-cff-citation-file-validate` |
| OAI-PMH oai_dc & Qualified Dublin Core dcterms XML validator | `std-dublin-core-oai-dc-lint` |
| EndNote XML <records> export converted to validated BibTeX entries | `std-endnote-xml-to-bibtex` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> JSON string `"a:1|b:2"` with NO inner backslash quotes (NEVER `"\"a:1|b:2\""`, never wrap in `[...]`, never replace `|` with `,`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
