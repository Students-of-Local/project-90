---
name: s0339
description: Turn a LAN device configuration request (device, purpose, IPv4 address, prefix, hosts needed) into an exact JSON subnet parameter plan.
---

# LAN Device Parameter Plan (Project 90, <= 3B Tier)

The input asks you to configure a network device for installation or testing. It states:
device, purpose, one IPv4 address, a prefix length (like /26) and how many hosts are needed.
You answer with ONE JSON object. No ``` fences, no extra words.

## Output Format

Keys, in this order (all required, no others):

{"device":"router","mode":"installation","mask":[a,b,c,d],"network":[a,b,c,d],"broadcast":[a,b,c,d],"first_host":[a,b,c,d],"last_host":[a,b,c,d],"usable_hosts":N,"fits":"fits"}

- device: one of router, switch, hub, controller, multiplexer (lowercase, as in the input).
- mode: installation or testing.
- the five address keys are lists of 4 whole numbers (0-255), NOT strings.
- usable_hosts is a whole number.
- fits is "fits" or "too_small".

## Steps

1. Read device, mode, the address (4 numbers), the prefix p, and hosts needed H.
2. MASK. Let p be the prefix. Each octet in order: 255 while it is fully covered by p
   (octet 1 covers 8, octet 2 covers 16, octet 3 covers 24). The one partly covered octet
   uses r = p minus the bits already covered: r=1:128, 2:192, 3:224, 4:240, 5:248, 6:252, 7:254.
   All later octets are 0.
   Examples: /24 -> 255,255,255,0 ; /26 -> 255,255,255,192 ; /20 -> 255,255,240,0 ; /16 -> 255,255,0,0.
3. BLOCK. The mask octet that is not 255 and not 0 is the "interesting" octet.
   block = 256 minus that mask octet.
   (If p is 16 or 24 there is no interesting octet: network = copy the first p/8 address octets, rest 0;
   broadcast = copy the first p/8 address octets, rest 255.)
4. NETWORK. Octets before the interesting one: copy from the address. Interesting octet:
   round the address octet DOWN to a multiple of block (divide, drop the remainder, multiply back).
   Octets after it: 0.
5. BROADCAST. Octets before the interesting one: copy. Interesting octet: network value + block - 1.
   Octets after it: 255.
6. first_host = network with the LAST octet plus 1. last_host = broadcast with the LAST octet minus 1.
7. usable_hosts = 2^(32-p) - 2. Lookup:
   30:2  29:6  28:14  27:30  26:62  25:126  24:254  23:510  22:1022  21:2046
   20:4094  19:8190  18:16382  17:32766  16:65534
8. fits = "fits" if usable_hosts >= H, else "too_small".
9. Write the JSON on one line. Re-check: network <= address <= broadcast.

## Traps (Do Not Do These)

- Do not give addresses as strings like "10.0.0.1"; use lists of numbers.
- Do not just copy the address as the network address; round down in the interesting octet.
- Do not use the network address or broadcast as first/last host.
- Do not forget usable_hosts subtracts 2.
- Do not compare H with the block size; compare with usable_hosts.
- Do not add prose, notes, or ``` fences.

## Examples

### Example 1
Input:
Please configure the router for installation. It sits at 10.4.77.130/26 and the segment must hold 50 hosts.

Work: p=26 -> mask 255,255,255,192. Interesting octet is the 4th, block = 64. 130 // 64 = 2, 2*64 = 128.
Network 10.4.77.128. Broadcast 10.4.77.(128+63=191). first 129, last 190. usable 62. 62 >= 50 -> fits.

Output:
{"device":"router","mode":"installation","mask":[255,255,255,192],"network":[10,4,77,128],"broadcast":[10,4,77,191],"first_host":[10,4,77,129],"last_host":[10,4,77,190],"usable_hosts":62,"fits":"fits"}

### Example 2
Input:
Testing plan for the switch: address 172.20.45.9, prefix length 20, needs 5000 hosts.

Work: p=20 -> mask 255,255,240,0. Interesting octet is the 3rd, block = 16. 45 // 16 = 2, 2*16 = 32.
Network 172.20.32.0. Broadcast 172.20.(32+15=47).255. first 172.20.32.1, last 172.20.47.254.
usable 4094. 4094 < 5000 -> too_small.

Output:
{"device":"switch","mode":"testing","mask":[255,255,240,0],"network":[172,20,32,0],"broadcast":[172,20,47,255],"first_host":[172,20,32,1],"last_host":[172,20,47,254],"usable_hosts":4094,"fits":"too_small"}

### Example 3 (prefix 24)
Input:
Install the hub on 192.168.5.200/24; 100 hosts needed.

Output:
{"device":"hub","mode":"installation","mask":[255,255,255,0],"network":[192,168,5,0],"broadcast":[192,168,5,255],"first_host":[192,168,5,1],"last_host":[192,168,5,254],"usable_hosts":254,"fits":"fits"}
