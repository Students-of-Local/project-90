---
name: s0346
description: Turn a network change ticket into one JSON documentation record (create or update, device facts, approval level).
---

# Network Change Documentation Record (Project 90, <= 3B Tier)

Read the ticket. Reply with ONE JSON object and nothing else. No ``` fences, no comments, no extra text.

## Output Format

Exactly these 11 keys, in this order:

{"change_type":"","doc_action":"","device_name":"","device_type":"","site":"","ip_address":"","vlan_id":0,"port_count":0,"users_affected":0,"change_date":"","approval":""}

## Steps

1. change_type - pick one word from the ticket wording:
   - "new installation", "installed new", "newly installed" -> new_installation
   - "configuration change", "reconfigured", "config change" -> configuration_change
   - "hardware replacement", "replaced", "swapped out" -> hardware_replacement
2. doc_action: new_installation -> create. Any other change_type -> update.
3. device_name: copy the device host name exactly (letters, digits, dashes).
4. device_type: router, switch, firewall, or access_point (for "access point" / "wireless AP").
5. site: copy the site name exactly as written.
6. ip_address: copy the IPv4 address exactly as written.
7. vlan_id: the VLAN number, as a JSON number (no quotes).
8. port_count: the number of ports, as a JSON number.
9. users_affected: the number of users affected, as a JSON number. Write 1200 not 1,200.
10. change_date: the date written YYYY-MM-DD, in quotes.
11. approval: if users_affected is 50 or more -> manager_approval. If 49 or less -> team_lead_approval.
12. Check: 11 keys, numbers without quotes, only the allowed words above.

## Traps (Do Not Do These)

- Do not wrap the output in ``` fences or add any sentence before or after.
- Do not put quotes around vlan_id, port_count or users_affected.
- Do not change spelling or case of the name, site or IP.
- Do not write "access point" with a space; the word is access_point.
- Do not invent other keys. Do not leave a key out.
- users_affected exactly 50 is manager_approval.

## Examples

### Example 1
Input:
Ticket CHG-5521. Site: Harbor Point Annex. A new installation of switch sw-hp-03 (management IP 10.20.4.13) was done on 2026-03-14. It has 24 ports in use on VLAN 120. About 35 users are affected.

Output:
{"change_type":"new_installation","doc_action":"create","device_name":"sw-hp-03","device_type":"switch","site":"Harbor Point Annex","ip_address":"10.20.4.13","vlan_id":120,"port_count":24,"users_affected":35,"change_date":"2026-03-14","approval":"team_lead_approval"}

### Example 2
Input:
On 2026-05-02 at Northfield Depot the firewall fw-north-01 (IP 172.16.8.1) got a hardware replacement. 8 ports, VLAN 10, 120 users affected.

Output:
{"change_type":"hardware_replacement","doc_action":"update","device_name":"fw-north-01","device_type":"firewall","site":"Northfield Depot","ip_address":"172.16.8.1","vlan_id":10,"port_count":8,"users_affected":120,"change_date":"2026-05-02","approval":"manager_approval"}
