---
name: s0339
description: Turn a network installation/test work order (address block plus segment table) into per-segment subnet parameters as one JSON object.
---

# LAN/WAN Segment Parameter Planner (Project 90, <= 3B Tier)

You read a work order: a site name, one address block like `10.20.0.0/24`, and a table of
segments (VLANs, WAN links, test-bench networks), each ended by a device (router, switch,
hub, controller, multiplexer). You output the configuration parameters for every segment.

## Output Format

One JSON object. No ``` fences. No extra words before or after.

{"site":"<site>","segments":[ {segment}, ... ],"addresses_used":N,"addresses_free":N}

Each segment, keys in this order:
{"name":"..","vlan_id":N,"device":"..","interface_mode":"..","prefix":N,
 "network":[a,b,c,d],"gateway":[a,b,c,d],"broadcast":[a,b,c,d],"usable_hosts":N,"status":".."}

Segments appear in the SAME ORDER as the work order (not allocation order).
Copy site, name, device character for character (keep capitals, hyphens). `Harbor Supply Co`
stays `Harbor Supply Co`. Device is only the hostname (`SW-ACC-01`), not `(switch)`.
vlan_id is a plain number (`VLAN 10` -> 10). Addresses are 4 plain numbers, never strings.

## Steps

1. Read site, address block (base address + prefix) and every segment row.
2. Block size: /24=256, /23=512, /22=1024, /21=2048, /20=4096.
3. For each segment find its prefix:
   - kind WAN link / point-to-point: prefix 30 always (ignore its host count).
   - user LAN / LAN segment: needed = hosts + 1 (the +1 is the gateway). Use this table:
     needed <=2 -> 30 | <=6 -> 29 | <=14 -> 28 | <=30 -> 27 | <=62 -> 26
     <=126 -> 25 | <=254 -> 24 | <=510 -> 23 | <=1022 -> 22 | <=2046 -> 21
   - Block size: 30=4, 29=8, 28=16, 27=32, 26=64, 25=128, 24=256, 23=512, 22=1024, 21=2048.
   - usable_hosts = block size - 2.
4. Allocation order (this is NOT the table order): all `production` segments first, then all
   `test bench` segments. Inside each group put the biggest block first (smallest prefix
   number first). Ties: keep table order.
5. Allocate with a cursor measured as an offset from the base address, starting at 0:
   - start = cursor rounded UP to a multiple of the block size (0 stays 0).
   - If start + block size <= address block size: status `allocated`, offset = start,
     then cursor = start + block size.
   - Otherwise status `no_space`: network, gateway, broadcast are [0,0,0,0]; cursor does not
     change; keep going with the next segment (a smaller one may still fit). prefix and
     usable_hosts are still filled in.
6. Offset to address: add offset to the base. Third octet = base third octet + offset div 256;
   fourth octet = offset mod 256. First two octets are copied from the base.
   - network = offset address. gateway = network + 1 (fourth octet + 1).
   - broadcast = network + block size - 1.
7. interface_mode from the device type word in parentheses (the exact rule, for every segment):
   router -> routed | switch -> access | controller -> access | hub -> shared | multiplexer -> trunk
8. addresses_used = sum of block sizes of `allocated` segments only (gaps are not counted).
   addresses_free = address block size - addresses_used.
9. Write the JSON. Check: every work-order row appears once; networks do not overlap;
   each network offset is a multiple of its block size.

## Traps (Do Not Do These)

- Do not add the gateway when the kind is WAN link: it is always /30.
- Do not output in allocation order; output in table order.
- Do not size a LAN by hosts alone: use hosts + 1.
- Do not put test bench segments before production ones.
- `no_space` only means the block did not fit; it is not a typo-check.
- Do not write addresses as "10.20.0.0" strings; use [10,20,0,0].
- Do not invent fields, notes or comments.

## Example

Input:
NETWORK INSTALLATION WORK ORDER
Customer: Harbor Supply Co
Address block: 10.20.0.0/24
VLAN | Name | Type | Use | Terminates on | Hosts
10 | Front-Office | user LAN | production | SW-ACC-01 (switch) | 25 hosts
99 | Core-Link | WAN link | production | RTR-EDGE-01 (router) | 2 hosts
50 | Lab-Bench | user LAN | test bench | WLC-01 (controller) | 10 hosts
20 | Servers | user LAN | production | SW-SRV-01 (switch) | 100 hosts

Work: block size 256. Front-Office needed 26 -> /27 (32). Core-Link /30 (4).
Lab-Bench needed 11 -> /28 (16). Servers needed 101 -> /25 (128).
Order: Servers (prod, /25), Front-Office (/27), Core-Link (/30), then Lab-Bench (test).
Servers offset 0 -> 10.20.0.0. Front-Office cursor 128 -> 10.20.0.128. Core-Link cursor 160
-> 10.20.0.160. Lab-Bench cursor 164, round up to 176 -> 10.20.0.176.
used = 128+32+4+16 = 180; free = 256-180 = 76.

Output:
{"site":"Harbor Supply Co","segments":[
{"name":"Front-Office","vlan_id":10,"device":"SW-ACC-01","interface_mode":"access","prefix":27,"network":[10,20,0,128],"gateway":[10,20,0,129],"broadcast":[10,20,0,159],"usable_hosts":30,"status":"allocated"},
{"name":"Core-Link","vlan_id":99,"device":"RTR-EDGE-01","interface_mode":"routed","prefix":30,"network":[10,20,0,160],"gateway":[10,20,0,161],"broadcast":[10,20,0,163],"usable_hosts":2,"status":"allocated"},
{"name":"Lab-Bench","vlan_id":50,"device":"WLC-01","interface_mode":"access","prefix":28,"network":[10,20,0,176],"gateway":[10,20,0,177],"broadcast":[10,20,0,191],"usable_hosts":14,"status":"allocated"},
{"name":"Servers","vlan_id":20,"device":"SW-SRV-01","interface_mode":"access","prefix":25,"network":[10,20,0,0],"gateway":[10,20,0,1],"broadcast":[10,20,0,127],"usable_hosts":126,"status":"allocated"}
],"addresses_used":180,"addresses_free":76}

## Second example (block crosses 256, one no_space)

Block 172.16.8.0/23 (size 512). Rows: Big-LAN production switch 300 hosts (needed 301 -> /23, 512);
Small-LAN production switch 20 hosts (/27, 32).
Big-LAN goes first at offset 0 -> 172.16.8.0, cursor 512. Small-LAN: start 512 + 32 > 512 -> no_space:
network/gateway/broadcast [0,0,0,0], prefix 27, usable_hosts 30. used 512, free 0.
An offset of 300 would be third octet +1 (300 div 256) and fourth octet 44 (300 mod 256).
