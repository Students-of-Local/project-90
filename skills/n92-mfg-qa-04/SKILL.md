---
name: n92-mfg-qa-04
description: Route ASTM E1155, ISO 13567, IBC occupant load, ADA ramp/seating, FAR/WWR, ASCE 7, ACI 318, AISC 360, CLT, and AISI S100 structural memos to 1 of 20 deterministic workflows and extract exact flat typed fields into JSON.
---

# N92 Mfg Qa 04

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Dipstick/laser slab elevation run CSV to ASTM E1155 composite FF/FL numbers | `mfg-concrete-ff-fl-astm-e1155` |
| DWG/DXF layer table CSV to AIA CAD Layer Guidelines / ISO 13567 audit | `mfg-cad-layer-iso13567-lint` |
| Architectural room schedule NSF CSV + circulation % to department GSF tie | `mfg-arch-program-nsf-gsf-tie` |
| Floor plan room sqft & use-group CSV to IBC Table 1004.5 occupant load | `mfg-ibc-ch10-occupant-load` |
| Site parking table + ramp run/rise + turning circles to ADA 2010 compliance | `mfg-ada-parking-ramp-turning-qa` |
| Auditorium/stadium seat counts to ADA Table 221 wheelchair & ALS receiver qty | `mfg-ada-assembly-seating-als` |
| Parcel lot area, setbacks, massing footprint & GFA to FAR & height-plane QA | `mfg-zoning-far-setback-coverage` |
| Building facade & window areas by orientation to IECC <=40% WWR & SRR audit | `mfg-wwr-skylight-daylight-ratio` |
| Project manual MasterFormat TOC vs BIM/schedule material tags to orphan audit | `mfg-spec-to-drawing-tag-sync` |
| Story weights, heights & SDC Ss/S1/R/Ie to ASCE 7 ELF base shear & Fx | `mfg-asce7-seismic-elf-base-shear` |
| Concrete beam b, d, f'c, fy & As rebar to ACI 318 Whitney block phi*Mn check | `mfg-aci318-rc-beam-flexure-mn` |
| Bar size, epoxy/top-bar/lightweight flags & cover to ACI 318 ld & ldh inches | `mfg-aci318-rebar-dev-length-ld` |
| W-shape steel column A, rx/ry, KxLx/KyLy & Fy to AISC 360 Ch.E phi*Pn | `mfg-aisc360-steel-column-pn` |
| W-shape steel beam Lb, Cb, Zx, Sx & Fy to AISC 360 Ch.F LTB phi*Mn & Vn | `mfg-aisc360-beam-ltb-moment-mn` |
| Steel beam-column (Pu, Mux, Muy) + member capacities to AISC H1-1a/1b unity | `mfg-aisc360-h1-biaxial-interact` |
| Steel column loads + concrete f'c & plate dims to AISC Design Guide 1 check | `mfg-aisc-dg1-baseplate-anchor` |
| Eccentric bracket/shear-tab bolt coordinates & load to AISC IC capacity | `mfg-aisc-eccentric-bolt-ic-calc` |
| Cross-Laminated Timber (CLT) layup E/G layers & span to PRG 320 EI_eff & defl | `mfg-clt-glulam-shear-analogy` |
| Steel-joist/beam bay dims, slab thickness & damping to AISC DG11 fn & %g | `mfg-aisc-dg11-floor-vibration` |
| Cold-formed C-stud section properties, brace length & loads to AISI S100 QA | `mfg-aisi-s100-cfs-crippling-qa` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> JSON string `"a:1|b:2"` with NO inner backslash quotes (NEVER `""a:1|b:2""`, never wrap in `[...]`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
