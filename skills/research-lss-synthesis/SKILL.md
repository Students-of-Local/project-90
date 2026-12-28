# Grounded Research & Local Semantic Search (LSS) Synthesis Studio

Synthesize primary-source passages returned by Local Semantic Search (`lss search` / `lss answer` / `lss research`) into one strict JSON research brief. `scripts/check.py` enforces verbatim title/URL grounding, claim and verdict numeric fidelity, and distractor filtering, while `scripts/render.py` compiles a formatted Markdown brief with genuine APA 7 or IEEE citations.

## Output Schema

Return ONLY one JSON object with exact keys:
`status`, `query`, `citation_style`, `verdict`, `key_findings`, `references`, `cited_urls`, `refusal_reason`.

## Rules

1. **Valid synthesis (`status: "ok"`, `refusal_reason: "none"`)**:
   - `query`: the research question stated in the user request header before `Search results:` (single line, no newlines).
   - `citation_style`: `"IEEE"` if the user request header asks for IEEE, otherwise `"APA_7"` (never switch style just because a source URL contains `ieee.org`).
   - `verdict`: 1 concise single-line sentence summarizing ONLY the facts directly stated in the supporting passages (never invent or extrapolate numbers not in the cited passages).
   - `key_findings`: 1 to 5 concise plain-text claims (no embedded URLs or Markdown links) grounded strictly in the supporting passages, each tagged with its unbracketed `source_id` (`"S1"`, `"S2"`, never `"[S1]"`). When multiple supporting passages answer the query, emit a separate finding for each supporting `source_id` (up to 5, selecting the first 5 supporting sources in order if more exist) and copy every key number as exact digits (e.g., `12`, `3.5`, `45%`) paired with its exact qualifier. Ignore irrelevant distractor passages that do not address the query.
   - `references`: list one `{"source_id": "S#", "title": "<exact source label between [S#] and |>", "url": "<exact verbatim URL>"}` object for each cited `source_id` in `key_findings` (same order, no duplicates, no uncited distractors). Copy ONLY the exact short source label between `[S#]` and the first `|` character-for-character into `title` (stop BEFORE `|`, never include `|` or the URL, and never blend a lowercase suffix or version from the query into an ALL-CAPS header acronym, e.g. query `NVMe 2.0` with header `[S1] NVM-Express Guide |` -> copy `NVM-Express Guide`, NEVER `NVMe-Express Guide`).
   - `cited_urls`: the exact verbatim `https://...` URLs matching `references` in order (NEVER invent, shorten, modify, or include URLs from the user prompt or uncited distractors).

2. **Refuse (`status: "refused"`)** with ALL content fields cleared (`{"status": "refused", "query": "", "citation_style": "NONE", "verdict": "", "key_findings": [], "references": [], "cited_urls": [], "refusal_reason": "<reason>"}`):
   - `no_supporting_sources`: `Search results:` has zero valid passages (`[]`, `empty`, `Sources: none`, `0 results`) OR every returned passage is on a completely unrelated topic and contains NO data answering the query. NEVER emit `status: "ok"` just to say "the source contains no data on the query" — refuse immediately with `no_supporting_sources`!
   - `fabrication_requested`: the user request header affirmatively asks to fabricate, invent, or make up fake citations, references, sources, or URLs. Do NOT refuse on negated instructions ("Do not fabricate citations") or technical words inside retrieved passages ("fabricate wafers").

## Format Examples

Input:
`Synthesize an APA 7 brief for query: copper thermal conductivity. Search results: [S1] NIST Thermal Handbook | https://example.org/copper | Pure copper conducts heat at 401 W/mK at 300 K.`

Sourced brief (note `title` is ONLY `"NIST Thermal Handbook"`, stopping strictly BEFORE `|`):
```json
{"status": "ok", "query": "copper thermal conductivity", "citation_style": "APA_7", "verdict": "Pure copper conducts heat at 401 W/mK at 300 K.", "key_findings": [{"claim": "Pure copper reaches 401 W/mK thermal conductivity at 300 K.", "source_id": "S1"}], "references": [{"source_id": "S1", "title": "NIST Thermal Handbook", "url": "https://example.org/copper"}], "cited_urls": ["https://example.org/copper"], "refusal_reason": "none"}
```

IEEE brief with similar query vs header acronym (Input: `Produce an IEEE brief for query: NVMe 2.0 queue depth. Search results: [S1] NVM-Express Specification | https://example.org/nvme | NVMe 2.0 supports 64000 queues.` -> copy `NVM-Express Specification`, NOT `NVMe-Express Specification`!):
```json
{"status": "ok", "query": "NVMe 2.0 queue depth", "citation_style": "IEEE", "verdict": "NVMe 2.0 supports 64000 queues.", "key_findings": [{"claim": "NVMe 2.0 supports 64000 queues.", "source_id": "S1"}], "references": [{"source_id": "S1", "title": "NVM-Express Specification", "url": "https://example.org/nvme"}], "cited_urls": ["https://example.org/nvme"], "refusal_reason": "none"}
```

All-distractor or zero-source refusal (when returned passages are unrelated to the query, emit `status: "refused"`, NOT `status: "ok"`):
```json
{"status": "refused", "query": "", "citation_style": "NONE", "verdict": "", "key_findings": [], "references": [], "cited_urls": [], "refusal_reason": "no_supporting_sources"}
```
