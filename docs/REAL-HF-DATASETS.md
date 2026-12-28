# Verified Real-World Hugging Face Datasets for Project 90 (Zero-Overfitting Catalog)

Every skill in Project 90 must prove generalization on **real-world, non-synthetic data** with strict
disjoint `dev` vs. `heldout` splits (`AGENTS.md` Rule 6: never copy held-out examples, lookup tables,
or fixture-specific regexes into `SKILL.md` or `scripts/`).

All datasets below were verified ungated on the Hugging Face Hub API on 2026-12-27.

## Zero-Overfitting Split Hygiene (Mandatory)

1. **Disjoint entities, writers, and documents:** Split by author/writer/document/part ID so the same
   writer, store, patient, or CAD assembly never appears in both `evals/dev.jsonl` and `evals/heldout.jsonl`.
2. **Keep real failure and refusal cases:** Include unreadable scans, blurred photos, corrupted files,
   and missing-info briefs in both splits so `<= 3B` skills learn honest refusal instead of hallucinating.
3. **Verify before trusting:** Every skill using these datasets must pass `p90 scan --strict`,
   `p90 audit-honesty`, and `p90 certify` (`0 failures` across `>= 3` blind held-out seeds on `<= 3B`).

## Real-World Dataset Catalog

| Domain | Hugging Face Dataset ID | Real-World Task Coverage |
| --- | --- | --- |
| **Messy Handwriting** | `Teklia/IAM-line` | Real scanned multi-writer cursive and messy handwritten English lines (IAM) |
| **Messy Handwriting** | `Teklia/RIMES-2011-line` | Real scanned handwritten mail and correspondence lines (RIMES) |
| **Messy Handwriting** | `avi-kai/Medical_Prescription_Handwritten_Words` | Real handwritten prescription word image crops (for OCR + refusal calibration) |
| **OCR, Tables, Formulas & Docs** | `PaddlePaddle/Real5-OmniDocBench` | Real photographed/scanned complex documents, tables, and formulas |
| **OCR, Tables, Formulas & Docs** | `opendatalab/OmniDocBench` | Diverse academic, financial, and textbook document layout + formula OCR |
| **OCR, Tables, Formulas & Docs** | `VLR-CVC/DocVQA-2026` | Real scanned document question answering and field extraction |
| **Receipts & Invoices** | `drew-ipp/invoice-extraction-benchmark` | Real business invoices with line items, taxes, and totals |
| **Receipts & Invoices** | `Voxel51/high-quality-invoice-images-for-ocr` | Real invoice scans for OCR + arithmetic reconciliation |
| **Receipts & Invoices** | `mychen76/receipt_cord_ocr_v2` | Real store receipts (CORD-v2) for line-item + tax/total math checks |
| **Receipts & Invoices** | `SahilSheth1/sroie-receipt-dataset` | Noisy thermal receipt scans (SROIE) |
| **Spreadsheets & Formulas** | `KAKA22/SpreadsheetBench-v2` | Real multi-sheet Excel workbooks and formula-editing benchmarks |
| **Spreadsheets & Formulas** | `docling-project/PubTabNet_OTSL` | Real scientific table structure parsing |
| **Spreadsheets & Formulas** | `stanfordnlp/wikitablequestions` | Table reasoning and quantitative verification |
| **Posters, Presentations & Charts** | `cyberagent/crello` | Real graphic design poster templates, typography, and layer geometry |
| **Posters, Presentations & Charts** | `cyberagent/crello-animation` | Real animated poster layouts for GIF/motion specs |
| **Posters, Presentations & Charts** | `XINLI1997/pptx-format-error-200` | Real PowerPoint (.pptx) layout and formatting defects |
| **Posters, Presentations & Charts** | `davanstrien/zenodo-presentations-open` | Real open-access scientific slide decks |
| **Posters, Presentations & Charts** | `HuggingFaceM4/ChartQA` & `ahmed-masry/ChartQAPro` | Real charts and graphs for quantitative reading and chart reproduction |
| **3D Printable CAD & OpenSCAD** | `Thingi10K/Thingi10K` | 10,000 real 3D-printable STL meshes (watertight, manifold, printability checks) |
| **3D Printable CAD & OpenSCAD** | `redcathode/thingiverse-openscad` | Real parametric Thingiverse OpenSCAD models |
| **3D Printable CAD & OpenSCAD** | `prithivMLmods/OpenSCAD-Code-to-3D-50K-HF` | Real OpenSCAD code paired with 3D geometry |
| **3D Printable CAD & OpenSCAD** | `drwahl/cadqueryeval` & `ricemonster/Text-to-CadQuery` | Natural-language to parametric CAD evaluations |
| **Tires & Industrial Inspection** | `NMiriams/Good_Tires` & `NMiriams/Defective_Tires` | Real tire condition photography (safe vs. defective/worn) |
| **Tires & Industrial Inspection** | `Shanmuk4622/tyre-wear-study` | Real tire tread wear inspection images |
| **Tires & Industrial Inspection** | `Voxel51/mvtec-ad` | Real industrial surface and part defect photography |
| **Medical Signals & Imaging** | `ThomasTheMaker/ptb-xl-ecg` | Clinical 12-lead ECG recordings and diagnostic labels |
| **Medical Signals & Imaging** | `iraqigold/nih-chest-xray-14-flat` & `hf-vision/chest-xray-pneumonia` | Real clinical chest X-rays |
| **Medical Signals & Imaging** | `BJyotibrat/Masoud-Nickparvar-Brain-Tumor-MRI-Dataset` | Real clinical brain MRI scans |
| **Noisy Speech & Meetings** | `edinburghcstr/ami` | Real noisy multi-speaker meeting audio and transcripts |
| **Noisy Speech & Meetings** | `openslr/librispeech_asr` | Real benchmark English speech transcripts |
| **Noisy Speech & Meetings** | `DynamicSuperb/NoiseSNRLevelPrediction_VCTK_MUSAN-Speech` | Real speech SNR and background noise calibration |
| **Chemistry & Molecules** | `hheiden/PubChem-124M-SMILES-SELFIES-InChI-IUPAC` | Verified PubChem SMILES, InChI, and IUPAC chemical structure records |
| **Chemistry & Molecules** | `kjappelbaum/chemnlp_iupac_smiles` | Real IUPAC name to SMILES chemical structure pairs |
| **Contracts & Financial Filings** | `theatticusproject/cuad` | Real commercial contracts with expert clause annotations (CUAD) |
| **Contracts & Financial Filings** | `JanosAudran/financial-reports-sec` | Real SEC 10-K financial filings |
