---
name: n94-sw-dev-04
description: N94 Sw Dev 04
---

# N94 Sw Dev 04

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` | Keys |
| --- | --- | --- |
| Immutable Java POJO class AST to concise Java 17+ record declaration | `sw-java-pojo-to-record` | `class_name, fields` |
| CommonJS require()/module.exports AST to valid ES Module syntax | `sw-js-cjs-to-esm-refactor` | `imports, has_default` |
| Workspace package.json files to peerDependencies & engines mismatch JSON | `sw-js-monorepo-peer-dep-audit` | `peers, mismatches` |
| Node.js AST calls to deprecated Buffer/url.parse/crypto API replacements | `sw-js-node-deprecated-api-scan` | `apis, fix_avail` |
| JS/TS import statements vs package.json deps to phantom-dependency report | `sw-js-phantom-dep-detector` | `used_pkgs, declared` |
| Python wheel file inventory + RECORD CSV to SHA-256 & byte-size check | `sw-py-wheel-record-verify` | `files_cnt, bad_hash` |
| tsconfig.json paths vs vite/webpack alias config to drift audit JSON | `sw-ts-alias-tsconfig-bundler-sync` | `ts_paths, bnd_paths` |
| TS/JS index.ts barrel export graph to circular re-export & bloat map | `sw-ts-barrel-cycle-audit` | `exports, cycles` |
| TypeScript string/numeric enum AST to as-const object + union type | `sw-ts-enum-to-as-const` | `enum_name, members` |
| Relative TypeScript ESM imports to NodeNext .js specifier rewrite patch | `sw-ts-nodenext-import-ext-fix` | `specifiers, fixed_cnt` |
| React PropTypes + defaultProps AST to strict TypeScript Props interface | `sw-ts-proptypes-to-interface` | `comp_name, prop_cnt` |
| TypeScript source tree to any, !, and @ts-ignore suppression inventory | `sw-ts-suppression-debt-audit` | `any_cnt, ignore_cnt` |
| Generate TypeScript interfaces from JSON sample | `ts-interface-from-json` | `iface_name, keys` |
| TypeScript tsconfig.json + extends chain to effective strictness report | `tsconfig-strict-audit` | `strict, no_impl_any` |
| Add Python type annotations to untyped module | `type-hints-add` | `fn_cnt, typed_cnt` |
| CSS color pairs to WCAG AA/AAA compliant hex overrides | `wcag-contrast-fix` | `ratio_x10, is_large` |
| JSON samples & constraints to strict TypeScript Zod schema | `zod-schema-gen` | `schema_name, req_keys` |
| Game achievements CSV to Steam/iOS/Console ID & char-limit validator | `achievement-schema-lint` | `ach_id, title_len` |
| Crafting recipe JSON to raw-material rollup & infinite-loop exploit check | `game-crafting-dag-check` | `recipes, has_loop` |
| Game dialogue CSV to speaker-ID, textbox char-cap & variable parity | `game-dialogue-l10n-lint` | `line_len, max_len` |

## Extraction Rules

1. Match the FULL memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` word-for-word to its row above and copy that EXACT `workflow` slug.
   - Check the row's `Keys` column to confirm you picked the right row (never guess a neighbor row).
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. Output `fields: {}` when zero bullets appear below the Subject.
4. Exact JSON types: unquoted integers (`18`, `-5`) are bare JSON numbers; unquoted `true`/`false` are booleans; ANY quoted value (`"true"`, `"a|b"`, `"abc-xyz"`) MUST stay a JSON string in quotes (copy inner characters verbatim, NO `[...]`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
