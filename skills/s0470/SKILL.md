---
name: s0470
description: Turn a photoplot tape request sheet for a finished PCB layout into the tape job (release, format, stock, per-layer polarity/mirror/order, media and reel counts) as one JSON object.
---

# Photoplot Tape Job (Project 90, <= 3B Tier)

You are a drafter generating the computer tapes of a final layout design, used to make layered photo masks or to photoplot onto film. Read the request sheet and write the tape job.

## Output Format

One JSON object only. No ``` fences, no extra words.

{"board_name":"...","release":"...","tape_format":"...","film_stock":"...","layers":[{"file_name":"...","action":"...","polarity":"...","mirror":"...","plot_order":0}],"media_total":0,"tape_records_total":0,"reels":0}

`layers` has one entry per table row, in the same order as the table. Numbers have no quotes and no commas.

## Steps

1. `board_name`: copy the board name character for character (keep capitals, hyphens, spaces).
2. `release`: `write_tapes` only if layout status is FINAL **and** open DRC violations are 0. Otherwise `hold`. (Still fill in every other field.)
3. `tape_format`: plotter input RS-274X (embedded apertures) -> `rs274x`. RS-274D (separate aperture file) -> `rs274d_with_aperture_file`.
4. `film_stock`: needed width = board width + 2, needed height = board height + 2 (1 inch border each side).
   - Medium film, try in this order, first that fits wins: 12x18, 18x24, 24x36 inches -> `film_12x18`, `film_18x24`, `film_24x36`. It fits if needed width and height are both within the two sides, in either direction (the sheet may be turned).
   - Medium photomask, try in this order: `mask_5x5`, `mask_7x7`, `mask_9x9`. It fits if both needed numbers are at most the plate size.
   - If nothing fits: `oversize`.
5. Each layer (file_name copied exactly):
   - function `drill`: `action` skip, `polarity` none, `mirror` none, `plot_order` 0. Drill files go to the NC drill tape, not the photoplotter.
   - every other function: `action` plot, and:
     - polarity (this is a fixed rule, not the everyday meaning): signal -> positive, silkscreen -> positive, plane -> negative, soldermask -> negative.
     - mirror: if emulsion down: side bottom -> `mirrored`, side top or inner -> `right_reading`. If emulsion up: side bottom -> `right_reading`, side top or inner -> `mirrored`.
     - `plot_order`: list the plotted layers by stack position, smallest first. The smallest gets 1, the next 2, and so on. The table may not be sorted by stack position.
6. `media_total` = number of plotted layers x film sets (sets of film or masks).
7. `tape_records_total` = add the Records of plotted layers only (not drill). Remove commas first: `12,400` becomes 12400, `6,100` becomes 6100. Every comma stands for three more digits; keep them all.
8. `reels` = tape_records_total divided by reel capacity, rounded UP to a whole number (37000 / 40000 -> 1; 50001 / 25000 -> 3). 0 records -> 0 reels.

## Traps (Do Not Do These)

- Do not wrap in ``` fences or add commentary.
- Do not reorder layers; plot_order is a number, the list stays in table order.
- Do not count drill records or drill layers in totals.
- Soldermask is `negative` and plane is `negative`; signal and silkscreen are `positive`.
- Inner layers are treated like top for mirroring.
- Do not lower-case or reformat file names or the board name.

## Example 1

Input:
PHOTOPLOT TAPE REQUEST - Harbor Supply Co
Board: PX-210 Motor Driver
Layout status: FINAL (rev C)    Open DRC violations: 0
Output: photoplot onto film, emulsion down, 2 sets
Plotter input: RS-274X (embedded apertures)
Board outline: 4.5 in x 3.25 in
Tape reel capacity: 40,000 records
File            Function     Side    Stack  Records
PX210_BOT.gbr   signal       bottom  3      12,400
PX210_TOP.gbr   signal       top     1      15,200
PX210_GND.gbr   plane        inner   2      6,100
PX210_SMT.gbr   soldermask   top     4      3,300
PX210_DRL.drl   drill        top     5      2,050

Work: final and 0 DRC -> write_tapes. RS-274X -> rs274x. Needed 6.5 x 5.25 -> film_12x18. Plotted by stack: TOP 1, GND 2, BOT 3, SMT 4. Media 4 x 2 = 8. Records 12400+15200+6100+3300 = 37000. Reels: 37000/40000 rounds up to 1.

Output:
{"board_name":"PX-210 Motor Driver","release":"write_tapes","tape_format":"rs274x","film_stock":"film_12x18","layers":[{"file_name":"PX210_BOT.gbr","action":"plot","polarity":"positive","mirror":"mirrored","plot_order":3},{"file_name":"PX210_TOP.gbr","action":"plot","polarity":"positive","mirror":"right_reading","plot_order":1},{"file_name":"PX210_GND.gbr","action":"plot","polarity":"negative","mirror":"right_reading","plot_order":2},{"file_name":"PX210_SMT.gbr","action":"plot","polarity":"negative","mirror":"right_reading","plot_order":4},{"file_name":"PX210_DRL.drl","action":"skip","polarity":"none","mirror":"none","plot_order":0}],"media_total":8,"tape_records_total":37000,"reels":1}

## Example 2 (decisions only)

Sheet: Lantern Sensor Hub, status DRAFT, 3 open DRC, glass photomask, emulsion up, RS-274D, board 6.2 x 3.1, 1 set, reel 25,000. Layers: LSH_L2_sig.art signal inner stack 2 21,800; LSH_L1_sig.art signal top stack 1 18,900; LSH_SILK.art silkscreen bottom stack 3 4,700.

- release hold (draft). tape_format rs274d_with_aperture_file.
- Needed 8.2 x 5.1 -> too big for mask_5x5 and mask_7x7 -> mask_9x9.
- LSH_L2_sig.art: plot, positive, mirrored (emulsion up, inner), order 2.
- LSH_L1_sig.art: plot, positive, mirrored, order 1.
- LSH_SILK.art: plot, positive, right_reading (emulsion up, bottom), order 3.
- media_total 3, tape_records_total 45400, reels 2 (45400/25000 rounds up).
