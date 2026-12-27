---
name: n94-sw-dev-03
description: Route software docs, manuals, workflow diagrams, systems analysis, code review, verification commands, evals, Go AST (context, defer, embed, errors, fieldalignment, go.work), and Java Optional/rawtype memos to 1 of 20 workflows.
---

# N94 SW Dev 03

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` | Bullet Keys |
| --- | --- | --- |
| Compile and write documentation of program development and subsequent revisions | `onet-1269-compile-write-documentation-program-development` | `module`, `rev_n` |
| Write or contribute to instructions or manuals to guide end users | `onet-1274-write-contribute-instructions-manuals-guide` | `guide`, `steps_n` |
| Prepare detailed workflow charts and diagrams that describe input, output, and logical operation | `onet-1276-prepare-detailed-workflow-charts-diagrams` | `nodes_n`, `edges_n` |
| Perform systems analysis and programming tasks | `onet-1277-perform-analysis-programming-tasks-maintain` | `system`, `issues_n` |
| Assign, coordinate, and review work and activities of programming personnel | `onet-1279-assign-coordinate-review-programming-personnel` | `devs_n`, `prs_n` |
| Enter commands and observe system functioning to verify correct operations and detect errors | `onet-1283-enter-commands-observe-functioning-verify` | `cmd`, `exit_code` |
| Prepare evaluations of software or hardware, and recommend improvements or upgrades | `onet-1292-prepare-evaluations-software-hardware-recommend` | `score`, `min_pass` |
| Read trade magazines and technical manuals | `onet-1293-read-trade-magazines-technical-manuals` | `pages_n`, `notes_n` |
| Analyze problems to develop solutions involving computer hardware and software | `onet-14623-analyze-problems-develop-solutions-involving` | `severity`, `has_repro` |
| Assign or schedule tasks to meet work priorities and goals | `onet-14624-assign-schedule-tasks-meet-priorities` | `tasks_n`, `cap_hr` |
| Design computers and the software that runs them | `onet-14633-design-computers-software-runs-them` | `cores_n`, `ram_gb` |
| Document design specifications, installation instructions, and other system-related information | `onet-14668-document-design-specifications-installation-instr` | `spec_id`, `has_install` |
| Determine supplementary virtual features, such as currency, item catalog, menu design, and audio direction | `onet-16210-supplementary-virtual-features-currency-item` | `currencies`, `items_n` |
| Go package AST functions to context.Context placement & leak audit | `sw-go-context-param-audit` | `ctx_idx`, `stored_in_struct` |
| Go AST defer Close() statements to unchecked-close & loop-defer report | `sw-go-defer-close-err-check` | `in_loop`, `err_checked` |
| Go //go:embed directives + repo file tree to missing-asset build check | `sw-go-embed-glob-verify` | `patterns`, `files` |
| Legacy Go == err & type-assertion checks to errors.Is / errors.As patch | `sw-go-errors-is-as-refactor` | `eq_err_n`, `assert_n` |
| Go struct field sizes & alignments to minimal-padding field layout | `sw-go-struct-fieldalignment` | `sizes` |
| go.work + member go.mod files to toolchain & module-replace drift JSON | `sw-go-work-mod-consistency` | `work_ver`, `mod_vers` |
| Java source AST to unsafe Optional.get() & raw generic type report | `sw-java-optional-rawtype-audit` | `opt_unguarded`, `raw_types` |

## Extraction Rules

1. Match the ENTIRE memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that exact `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. Output empty `fields` (`{}`) only when zero bullets appear below the Subject.
4. Keep EXACT JSON types and characters:
   - Unquoted integers (`4096`, `0`, `-5`) -> bare JSON numbers with NO quotes; `true`/`false` -> booleans.
   - Quoted strings (`"a|b|b"`, `"1.22|1.22"`) -> plain JSON string with NO inner backslash quotes, NO `[...]`, NO splitting on `|`, keeping ALL repeated/duplicate tokens verbatim in exact order and exact case.
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
