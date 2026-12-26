---
name: n93-health-adm-04
description: Route wet-lab, genomics, bioinformatics, ACMG variant, and CDISC ODM/SDTM memos to 1 of 20 deterministic workflows and extract exact flat typed fields into JSON.
---

# N93 Health Admin 04 (TapeStation, Beer-Lambert, FASTA, BED, ACMG & CDISC)

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Bioanalyzer / TapeStation fragment-size & RIN/DIN CSV to library nM calc | `med-tapestation-fragment-library-qc` |
| BCA/Bradford protein assay 96-well OD562 CSV to ug/uL & gel-load table | `med-bca-bradford-std-curve-norm` |
| Dose-response assay %-inhibition CSV to 4PL IC50/EC50 & Hill slope JSON | `med-mic-ic50-ec50-hill-curve-fit` |
| UV-Vis absorbance CSV + pathlength + extinction coeff to molar conc | `med-lab-spectrometer-beer-lambert` |
| Amplicon-seq CRISPResso2 / TIDE allele-table TSV to NHEJ/HDR % summary | `med-lab-crispr-editing-indel-summary` |
| USP <711> tablet dissolution timepoint % CSV to f1/f2 similarity factor | `med-lab-dissolution-usp-711-f2` |
| Multi-FASTA DNA/RNA/Protein file to IUPAC alphabet, duplicate-ID & GC% | `med-fasta-iupac-gc-wrap-lint` |
| BED3/BED6/BED12 genomic intervals to 0-based bounds & chromosome size check | `med-bed-0based-halfopen-lint` |
| Sanger trace quality CSV + FASTA reads to Mott Q20 trim & vector clip | `med-sanger-ab1-trim-primer-align` |
| RNA-seq gene count matrix TSV + sample colData to bijection & lib-size QC | `med-rnaseq-count-matrix-design-tie` |
| Kraken2/Bracken/MetaPhlAn taxonomic report to rank-sum 100% & tree check | `med-kraken2-metagenomics-sum-check` |
| Clinical genomics variant table ACMG evidence codes to Bayesian point tier | `med-acmg-variant-points-tier-calc` |
| Targeted NGS panel per-exon depth BED table to % bases >= 20x/100x/250x | `med-bam-bedcov-target-panel-qc` |
| Pre/post-trimming FASTQ QC JSON comparison to read/base retention bounds | `med-fastp-adapter-trim-retention` |
| Gene-set enrichment GMT/GMX library files to deduplicated set & size lint | `med-bioconductor-gsea-gmt-parse` |
| nf-core RNA-seq/DNA-seq pipeline samplesheet CSV to FASTQ path & MD5 check | `med-bio-nextflow-nfcore-samplesheet` |
| CDISC ODM v1.3.2 XML StudyEvent/Form/ItemGroup/ItemDef OID ref audit | `med-cdisc-odm-xml-oid-ref-audit` |
| CDISC SDTM domain CSVs (DM/AE/CM/LB/VS/EX) --DY study-day & ISO8601 check | `med-cdisc-sdtm-dm-ae-dy-calc` |
| CDISC Define-XML v2.1 ItemGroupDef/ItemDef vs submission dataset headers | `med-cdisc-definexml-v21-xpt-parity` |
| REDCap / EDC Data Dictionary CSV branching logic & min/max check compiler | `med-edc-redcap-datadict-branch-lint` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> JSON string `"a:1|b:2"` with NO inner backslash quotes (NEVER `"\"a:1|b:2\""`, never wrap in `[...]`, never replace `|` with `,`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
