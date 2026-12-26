---
name: n92-cloud-sec-01
description: Route K8s RBAC, MySQL, KMS, HSTS, JWKS, mTLS, LDAP, Kerberos, VEX, Helm, GraphQL, MTA-STS, firewall, IOC & HIPAA log memos to 1 of 20 deterministic workflows and extract exact flat typed fields into JSON.
---

# N92 Cloud Sec 01

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Kubernetes ClusterRole YAML to escalation-verb & wildcard audit | `sec-k8s-rbac-clusterrole-audit` |
| Kubernetes Pod & ServiceAccount YAML to token automount audit | `sec-k8s-serviceaccount-token` |
| MySQL SHOW GRANTS dump to wildcard-host & admin grant report | `sec-mysql-user-priv-audit` |
| Cloud KMS key inventory JSON to disabled/pending-delete audit | `sec-kms-alias-key-usage` |
| Domain HSTS header & subdomain DNS to preload eligibility JSON | `sec-hsts-preload-eligibility` |
| SealedSecret & ExternalSecret YAML to scope & leak audit | `sec-k8s-sealed-secret-lint` |
| OIDC JWKS endpoint JSON to key-ID, alg & strength audit | `sec-jwks-key-rotation-audit` |
| Nginx/Envoy mTLS config to client-CA & SAN enforcement audit | `sec-mtls-client-ca-audit` |
| LDAP/AD client config to plaintext ldap:// & bind audit | `sec-ldap-ldaps-bind-audit` |
| Linux /etc/krb5.conf INI to weak-enctype & rdns audit | `sec-kerberos-krb5-conf-lint` |
| Grype CVE JSON + OpenVEX doc to unwaived critical queue | `sec-grype-vex-suppression` |
| Kubernetes Workload YAML to PSS Restricted profile diff | `sec-k8s-pss-restricted` |
| Helm Chart.yaml + provenance metadata to sig & API audit | `sec-helm-chart-provenance` |
| GraphQL server config + SDL to introspection & auth audit | `sec-graphql-introspect-audit` |
| MTA-STS DNS TXT + policy file to enforce & MX match audit | `sec-mta-sts-policy-audit` |
| Linux iptables-save dump to default policy & open-port audit | `sec-iptables-default-drop` |
| Linux /etc/nftables.conf to chain hook, bogon & state audit | `sec-nftables-ruleset-lint` |
| Incident report & proxy dump to defanged canonical IOC JSON | `sec-incident-ioc-extract` |
| Application HTTP/JSON logs to leaked PHI & MRN detection | `sec-hipaa-phi-log-scan` |
| Nginx server config to tokens, body-size & header inheritance | `sec-nginx-sec-directives` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> JSON string `"a:1|b:2"` with NO inner backslash quotes (NEVER `""a:1|b:2""`, never wrap in `[...]`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
