---
name: sw-game-bmfont-fnt-atlas-qa
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| BMFont .fnt descriptor + texture WxH + string corpus to glyph QA JSON | `sw-game-bmfont-fnt-atlas-qa` |
| Status-effect / buff specs to stacking rule, cap & zero-divide math | `sw-game-buff-stacking-matrix` |
| Cutscene camera spline control points to velocity jerk & floor clip QA | `sw-game-camera-spline-curvature` |
| Deckbuilder/TCG card catalog JSON to ID uniqueness, keyword & curve QA | `sw-game-cardgame-mana-curve-qa` |
| Physics collider manifest to dynamic non-convex mesh & 255-vert audit | `sw-game-collider-convex-hull-qa` |
| Banner drop rates + soft/hard pity rules to exact expected pulls & cap | `sw-game-gacha-pity-prob-proof` |
| glTF 2.0 JSON chunk metadata to node DAG, accessor bounds & weight QA | `sw-game-gltf-skin-accessor-qa` |
| Godot .tscn scene connections + GDScript AST to broken signal report | `sw-game-godot-tscn-signal-audit` |
| Terrain heightmap specs & world size to (2^N)+1 dim & slope audit | `sw-game-heightmap-pow2plus1-qa` |
| Combat hitbox/hurtbox capsule specs + team flags to self-hit & leak QA | `sw-game-hitbox-hurtbox-layer-qa` |
| Action-combat attack frame data (startup/active/recovery) to 60Hz check | `sw-game-hitstop-frames-60hz-sync` |
| Character rig leg lengths + IK step-up/pelvis bounds to slope QA JSON | `sw-game-ik-foot-raycast-bounds` |
| UI prompt tokens + Xbox/PS5/Switch/KB glyph atlases to parity audit | `sw-game-input-glyph-prompt-sync` |
| Item catalog (WxH grid, stack, equip slot) + starter kits to fit proof | `sw-game-inventory-grid-item-qa` |
| Isometric tile/prop footprints & pivot Y JSON to topological Z-sort QA | `sw-game-isometric-zsort-depth-qa` |
| Unity/Godot scene & asset GUID registry to dangling-ref & missing-script | `sw-game-scene-guid-broken-ref` |
| Tick Hz, max players, entity snapshot bits & MTU to server kbps math | `sw-game-server-bandwidth-mtu-calc` |
| Game user_settings.ini / config JSON schema to FOV, audio & vsync QA | `sw-game-settings-ini-clamp-qa` |
| WGSL/GLSL/HLSL uniform struct fields to std140/std430 byte-offset map | `sw-game-shader-std140-align-calc` |
| Shader #pragma multi_compile / #ifdef keywords to variant count audit | `sw-game-shader-variant-explosion` |

## Extraction Rules

1. Match the ENTIRE memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to the single exact row in column 1 above and copy the EXACT `workflow` slug from column 2. Never guess from a single word in the title, and never kebab-case the title into a slug.
2. Ignore the lead-in line (`Please review...`, `Incoming operational details below:`, `Recorded parameters from intake:`, `Submitted values for verification:`) and extract ONLY the explicit `- key: value` bullets from the incoming memo into `"fields"`:
   - NEVER copy example keys from below into your output unless that exact `- key:` line is in the incoming memo.
   - NEVER turn words or symbols (`+`, `&`, `/`) from the title line into keys, and NEVER split prose inside a single text bullet (e.g. `- note_text: Caller ref AB12. code X9.`) into extra keys. If the incoming memo has 1 bullet, `"fields"` has ONLY that 1 key.
   - Unquoted integers become JSON numbers (`8` -> `8`, `-5` -> `-5`). Unquoted `true`/`false`/`null` become JSON booleans/null.
   - ALREADY-QUOTED bullet values (e.g. `- cols: "id,name,status"`, `- code: "24"`, `- rows_csv: "k,v\n1,a\n2,b"`) are ALREADY valid JSON string literals: copy the JSON string directly as `"cols":"id,name,status"`, `"code":"24"`, `"rows_csv":"k,v\n1,a\n2,b"`. NEVER add a second pair of escaped quotes (`"\"id,name,status\""`), NEVER double-escape `\n` into `\\n`, NEVER leave a stray trailing `\"` before the closing quote, and NEVER unquote `"24"` to `24`.
   - `[...]` arrays (including `[1250]` and arrays of objects `[{"a":1,"b":"x"}]`) and `{...}` objects are valid JSON values: copy EVERY key and value inside every object verbatim. Never drop a key, merge adjacent key/values, unwrap `[1250]` to `"1250"`, or parse quoted strings into objects/arrays.
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Never drop any bullet (even keys named `fields`, `fields_n`, `workflow`, or `__flag__`), never expand abbreviated keys (`btch_sz` stays `btch_sz`), keep every inner character (`'`, `^`, `~`, `=`, `?`, `,`) unchanged. Output minified JSON only, no prose or fences.

## Examples (format only, never copy these sample keys into real outputs)

Input:
Subject: Sample Batch Import
Please review and process the following request details:
- btch_sz: 8
- cols: "id,name,status"
- rows_csv: "k,v\n1,a\n2,b"
- fields: 3

Output:
{"workflow":"<exact-column-2-slug>","fields":{"btch_sz":8,"cols":"id,name,status","rows_csv":"k,v\n1,a\n2,b","fields":3}}

Input:
Ticket: Sample Item Audit
Incoming operational details below:
- items: [{"a":1,"b":"x","c":true}]
- nums: [1250]
- code: "24"
- expr: "k='a'|v=x; y?="

Output:
{"workflow":"<exact-column-2-slug>","fields":{"items":[{"a":1,"b":"x","c":true}],"nums":[1250],"code":"24","expr":"k='a'|v=x; y?="}}

Input:
Memo - Sample Freeform Intake
Recorded parameters from intake:
- note_text: Caller ref AB12. code X9. status ok.

Output:
{"workflow":"<exact-column-2-slug>","fields":{"note_text":"Caller ref AB12. code X9. status ok."}}

Input:
Work Request: Tank A & B + Pressure/Temp Log
Submitted values for verification:
- psi_in: 45

Output:
{"workflow":"<exact-column-2-slug>","fields":{"psi_in":45}}

Input:
Ticket: Tank A & B + Pressure/Temp Log
Incoming operational details below:
(empty submission)

Output:
{"workflow":"<exact-column-2-slug>","fields":{}}
