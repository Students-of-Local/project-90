---
name: ssh-config-entry
description: Extract SSH host alias, hostname, user, port, and identity file into a bounded JSON card rendered as a valid OpenSSH client config stanza.
---

# SSH Config Entry Extraction (Project 90, <= 3B Tier)

Output ONLY one raw JSON object starting with { and ending with }, with these EXACT 5 keys in order:
host, hostname, user, port, identity_file

A deterministic script normalizes casing, brackets, quotes, schemes, and OpenSSH formatting. Focus solely on extracting the latest active values accurately.

## Extraction Rules

1. Read Every Line Top to Bottom (Latest Update Wins): scan all the way to the end of the message before choosing values. Whenever a later sentence, follow-up note, correction, or override (such as "Correction...", "Update...", "Actually...", "change X to Y", "set X to Y", "replace X with Y", or "use Y instead") modifies any field from an earlier draft, extract the updated value for every changed field and keep all unchanged fields from that target draft.
2. Active Target Host Only: extract values solely for the requested target host. When an earlier note describes a retired, deprecated, or separate server, skip it and read from the active target section.
3. SSH Command Lines: from any ssh command (flags in any order, such as ssh -i KEY -p PORT USER@HOST or ssh -l USER HOST) with requested alias ALIAS, extract host=ALIAS, hostname=HOST (after @), user=USER (before @ or after -l), port=PORT (after -p), and identity_file=KEY (after -i).
4. host: exact target SSH Host alias requested for this entry.
5. hostname: latest active DNS hostname, FQDN, IPv4, or IPv6 address after any correction or update (or after @ in USER@HOST).
6. user: latest active SSH username (from User, Account, Login, -l USER, or USER before @ in USER@HOST) after any correction or update, or null when omitted or marked none.
7. port: latest active explicit integer TCP port (1 to 65535) after any correction or update, or null when omitted, marked none, or described as standard default.
8. identity_file: latest active SSH private key path copied verbatim (preserving ~/, ~user/, %d/, and internal spaces) after any correction or update, or null when omitted, marked none, or marked unneeded.

## Examples

Example 1 Input:
Hey ops, turn this command into an SSH config entry with alias "demo-api":
ssh -i /opt/demo/keys/api_ed25519 -p 2240 demoops@api.demo-core.example

Example 1 Output:
{"host": "demo-api", "hostname": "api.demo-core.example", "user": "demoops", "port": 2240, "identity_file": "/opt/demo/keys/api_ed25519"}

Example 2 Input:
Draft config for demo-jump:
Host alias: demo-jump
HostName: 198.51.100.55
Account: jumpuser
Port: 2200
IdentityFile: %d/.ssh/demo_draft_rsa

Correction from Sam Patel: actually change HostName to jump.demo-core.example, change Port to 2244, and change IdentityFile to ~jumpuser/.ssh/jump_ecdsa.

Example 2 Output:
{"host": "demo-jump", "hostname": "jump.demo-core.example", "user": "jumpuser", "port": 2244, "identity_file": "~jumpuser/.ssh/jump_ecdsa"}

Example 3 Input:
Server note: old host 198.51.100.10 was retired.
Target entry: Alias: demo-cache | HostName: [2001:DB8:99::5] | User: none | Port: omitted | IdentityFile: none

Example 3 Output:
{"host": "demo-cache", "hostname": "2001:db8:99::5", "user": null, "port": null, "identity_file": null}
