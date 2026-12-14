---
name: gov-trv-pov-mileage-vs-rental
description: Copy one travel or event brief into a two-key JSON card; a deterministic renderer routes it to twenty exact travel solvers.
---

# Travel and event brief card engine (Project 90, 3B tier)

Pick task_id from the table below by matching the brief's Task line. Copy every line of the user's input verbatim into lines[] without computing answers.

| task_id | cue |
|---|---|
| gov-trv-pov-mileage-vs-rental | POV mileage vs rental cost |
| gov-trv-private-charter-fet-quote | Charter flight FET quote |
| gov-trv-private-dining-buyout-tie | Dining buyout minimum tie |
| gov-trv-rail-pass-vs-point2point | Rail pass versus fares |
| gov-trv-recipe-ep-yield-foodcost | Recipe yield plate cost |
| gov-trv-reloc-intern-stipend-track | Relocation stipend cap tie |
| gov-trv-rental-car-folio-audit | Rental folio audit |
| gov-trv-resort-pid-compound-tax | Resort compound tax proof |
| gov-trv-resort-spa-golf-comm-tie | Spa golf commission tie |
| gov-trv-restaurant-prime-cost-tie | Prime cost tie out |
| gov-trv-restaurant-tip-pool-split | Tip pool penny split |
| gov-trv-roastery-green-shrink-tie | Roast shrink bag tie |
| gov-trv-rooming-list-pms-parity | Rooming list parity |
| gov-trv-run-of-show-cue-cutoff | Run of show curfew |
| gov-trv-rv-campground-hookup-fit | RV pad hookup fit |
| gov-trv-simultaneous-interp-headset | Interp booth headset count |
| gov-trv-ski-rental-din-lookup-qa | Ski binding DIN lookup |
| gov-trv-speaker-honorarium-w9 | Speaker payout W9 gate |
| gov-trv-split-folio-alcohol-scrub | Folio alcohol split scrub |
| gov-trv-sports-team-roadtrip-budg | Team road trip budget |

NEVER copy words or rows from this table into lines[]; copy only the exact lines from the user's input.

Return JSON with keys task_id and lines.

## Example shape

Input:

Task: POV mileage vs rental cost
Entity: Sample Fleet | Date: 2029-01-15
pov_cost: miles=300; rate_mi=0.67; days=2; rent_day=50.00; fuel=35.00; park=20.00
trip_legs: Out|150; Back|150

Output:

{"task_id":"gov-trv-pov-mileage-vs-rental","lines":["Task: POV mileage vs rental cost","Entity: Sample Fleet | Date: 2029-01-15","pov_cost: miles=300; rate_mi=0.67; days=2; rent_day=50.00; fuel=35.00; park=20.00","trip_legs: Out|150; Back|150"]}
