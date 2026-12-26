---
name: n91-cloud-sec-01
description: Route Kubernetes, service-mesh & SecOps memos to 1 of 20 deterministic workflows and extract exact flat typed fields into JSON.
---

# N91 Cloud Sec 01

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Gitleaks JSON + rotation log CSV to active-leak worklist | `sec-git-history-secret-triage` |
| CVE + CVSS + EPSS + CISA KEV CSV to SLA priority tier table | `sec-cve-epss-prioritize` |
| VPC Flow Logs CSV to top REJECT source CIDRs & port scans | `sec-vpc-flowlog-reject-top` |
| Windows Security Log (4624/4625/4740) CSV to lockout timeline | `sec-windows-4625-lockout` |
| Kubernetes Ingress YAML to TLS host & backend service bijection | `sec-k8s-ingress-tls-host-map` |
| Gateway API Gateway + HTTPRoute YAML to listener & weight check | `sec-k8s-gwapi-httproute-lint` |
| Kubernetes Pod volumes & resources to ephemeral disk cap audit | `sec-k8s-ephemeral-storage-cap` |
| Kubernetes CronJob YAML to concurrency & history limit lint | `sec-k8s-cronjob-concurrency` |
| Kubernetes DaemonSet YAML to taint tolerations & limits lint | `sec-k8s-daemonset-toleration` |
| CiliumNetworkPolicy YAML to L7, CIDR & DNS egress audit | `sec-k8s-cilium-netpol-lint` |
| Istio VirtualService & DestinationRule to weight & timeout check | `sec-istio-virtualservice-lint` |
| Istio PeerAuthentication & AuthzPolicy YAML to mTLS strict lint | `sec-istio-peerauth-mtls` |
| Helm chart values.yaml + templates to missing/unused key diff | `sec-helm-template-val-parity` |
| Helm hook templates to event enum & weight-ordering audit | `sec-helm-hooks-weight-order` |
| Flux v2 Kustomization & GitRepository YAML to DAG & interval lint | `sec-flux-kustomization-dep` |
| K8s manifest YAML bundle + target cluster version to API migration | `sec-k8s-deprecated-api-audit` |
| Envoy clusters YAML to active health-check & circuit-breaker lint | `sec-envoy-cluster-hc-lint` |
| HAProxy backend stanzas to httpchk & check-interval audit | `sec-haproxy-healthcheck-lint` |
| Caller->gateway->service timeout table to deadline budget proof | `sec-grpc-envoy-timeout-budget` |
| IPAM subnet + leased IP CSV to headroom & exhaustion alert JSON | `sec-ipam-utilization-report` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> JSON string `"a:1|b:2"` with NO inner backslash quotes (NEVER `""a:1|b:2""`, never wrap in `[...]`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
