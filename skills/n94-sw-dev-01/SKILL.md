---
name: n94-sw-dev-01
description: Route awk, PATH dedupe, fd, GPG, curl/HAR, journalctl, OpenSSL CSR, qpdf, ripgrep, rsync, PS1, borg/restic, bwrap, mTLS, dig, dotenv, envrc, Docker, and DoH/DoT memos to 1 of 20 deterministic workflows.
---

# N94 Sw Dev 01

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` | Keys |
| --- | --- | --- |
| Tabular text examples to verified pure-awk one-liner | `awk-transform-synth` | `sep, col` |
| Raw $PATH / shell rc dump to deduplicated, order-preserving PATH export | `env-path-dedupe-plan` | `paths` |
| File-search criteria (age/size/ext/depth) to safe find/fd argv | `find-fd-query-argv` | `ext, max_depth` |
| gpg --list-keys --with-colons output to expiring/weak-key audit JSON | `gpg-key-expiry-audit` | `bits, days_left` |
| Single HAR request entry to clean sanitized curl/httpie command | `httpie-curl-har-replay` | `method, url` |
| Service incident window to exact journalctl unit/priority/time argv | `journalctl-query-argv` | `unit, prio` |
| Domain SAN list + org metadata to valid OpenSSL req .cnf | `openssl-csr-san-conf` | `cn, sans` |
| PDF merge/split/rotate/linearize spec to verified qpdf argv | `qpdf-pdf-ops-argv` | `op, pages` |
| Code-search intent to exact rg flags, globs & PCRE pattern | `ripgrep-glob-cmd` | `glob, pat` |
| Backup/mirror intent to dry-run rsync argv & exclude-file | `rsync-safe-sync-plan` | `dry_run, excludes` |
| Bash/Zsh PS1 prompt with ANSI codes to wrap-safe escape fix | `sec-bash-prompt-ps1-escape` | `has_wrap, ansi_n` |
| Archive file recovery spec to read-only restic/borg restore | `sec-borg-restic-mount-argv` | `tool, read_only` |
| Untrusted binary isolation spec to bubblewrap bwrap argv | `sec-bwrap-sandbox-argv` | `unshare_net, ro_binds` |
| mTLS endpoint test spec to curl --cert/--key/--cacert command | `sec-caddy-curl-mtls-test` | `has_cert, has_key, has_ca` |
| DNS propagation/record question to exact dig query flags | `sec-dig-dns-diag-argv` | `name, rtype` |
| Mixed .env files to dotenv syntax & unquoted-value lint | `sec-direnv-dotenv-validate` | `lines` |
| Project .envrc script to direnv safety & layout lint | `sec-direnv-envrc-lint` | `has_export, uses_sudo` |
| docker inspect JSON array to mounts, ports & OOMKilled summary | `sec-docker-inspect-mount-map` | `mounts_n, oom` |
| DoH / DoT endpoint test spec to kdig +tls & curl RFC 8484 cmd | `sec-doh-dot-kdig-test` | `proto, host` |
| ffprobe JSON + trim/crop/loudnorm spec to safe ffmpeg -n argv | `sec-ffmpeg-probe-crop-argv` | `dur_s, no_clobber` |

## Extraction Rules

1. Match the FULL memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` word-for-word to its row above and copy that EXACT `workflow` slug.
   - Check the row's `Keys` column to confirm you picked the right row (never guess a neighbor row).
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. Output `fields: {}` when zero bullets appear below the Subject.
4. Exact JSON types: bare integers (`18`, `12`, `-5`) have NO quotes; `true`/`false` are booleans; quoted strings (`"a|b"` or `"abc-xyz"`) stay plain JSON strings with NO inner backslash quotes and NO `[...]`.
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
6. Copy short protocol tokens and duplicate pipe-separated items (e.g. `"x|y|x"`) verbatim; never swap to a different token from the title or deduplicate.
