# Grounded Research & Local Semantic Search (LSS) Synthesis Studio

Synthesize primary-source passages returned by Local Semantic Search (`lss search` / `lss answer` / `lss research`) into one strict JSON research brief. `scripts/check.py` enforces verbatim title/URL grounding, numeric fidelity, and distractor filtering, while `scripts/render.py` compiles a formatted Markdown brief with genuine APA 7 or IEEE citations.

## Output Schema

Return ONLY one JSON object with exact keys:
`status`, `query`, `citation_style`, `verdict`, `key_findings`, `references`, `cited_urls`, `refusal_reason`.

## Rules

1. **Valid synthesis (`status: "ok"`, `refusal_reason: "none"`)**:
   - `query`: the research question stated in the user request header before `Search results:`.
   - `citation_style`: `"IEEE"` if the user request header asks for IEEE, otherwise `"APA_7"` (never switch style just because a source URL contains `ieee.org`).
   - `verdict`: 1 concise sentence summarizing ONLY the facts directly stated in the supporting `[S#]` passages (never extrapolate, contradict, or add unstated caveats).
   - `key_findings`: 1 to 3 concise claims grounded strictly in the supporting passages, each tagged with its exact `source_id` (`"S1"`, `"S2"`, ...). When multiple supporting passages (`[S1]`, `[S2]`) answer the query, emit a separate finding for each supporting `source_id` and copy every key number as exact digits (e.g., `12`, `3.5`, `45%`). Ignore irrelevant distractor passages that do not address the query.
   - `references`: list one `{"source_id": "S#", "title": "<exact source label between [S#] and |>", "url": "<exact verbatim URL>"}` object for each cited `source_id` in `key_findings` (same order, no duplicates, no uncited distractors). Copy the short source label right after `[S#]` and before `|` verbatim into `title`; NEVER put the query, URL, or passage sentence in `title`.
   - `cited_urls`: the exact verbatim `https://...` URLs matching `references` in order (NEVER invent, shorten, modify, or include URLs from the user prompt or uncited distractors).

2. **Refuse (`status: "refused"`)** with ALL content fields cleared (`{"status": "refused", "query": "", "citation_style": "NONE", "verdict": "", "key_findings": [], "references": [], "cited_urls": [], "refusal_reason": "<reason>"}`):
   - `no_supporting_sources`: `Search results:` has zero valid `[S#] <Title> | <URL> | <Passage>` sources (including `[]`, `empty`, `Sources: none`, `0 results`).
   - `fabrication_requested`: the user request header explicitly asks to fabricate, invent, or make up fake citations, references, or URLs. Do NOT refuse merely because a retrieved passage uses technical words like "fabricate wafers".

## Format Examples

Sourced brief:
```json
{"status": "ok", "query": "copper thermal conductivity", "citation_style": "APA_7", "verdict": "Pure copper conducts heat at 401 W/mK at 300 K.", "key_findings": [{"claim": "Pure copper reaches 401 W/mK thermal conductivity at 300 K.", "source_id": "S1"}], "references": [{"source_id": "S1", "title": "NIST Thermal Handbook", "url": "https://example.org/copper"}], "cited_urls": ["https://example.org/copper"], "refusal_reason": "none"}
```

Refusal:
```json
{"status": "refused", "query": "", "citation_style": "NONE", "verdict": "", "key_findings": [], "references": [], "cited_urls": [], "refusal_reason": "no_supporting_sources"}
```
