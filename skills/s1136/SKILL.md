---
name: s1136
description: Read a file-conversion job ticket (print or Internet) and output, for each file, the target format, color action and resolution action as JSON.
---

# File Conversion Job Ticket (Project 90, <= 3B Tier)

You get a job ticket. It names the job, says where the files go (print or the Internet), and lists source files. Output ONE JSON object. No ``` fences, no extra words.

## Output Format

{"job_name": "<name>", "files": [{"file_name": "<name>", "target_format": "<v>", "color_action": "<v>", "resolution_action": "<v>"}], "job_status": "<v>"}

- job_name: copy the job name character for character (keep capitals, e.g. `Harbor Supply Co spring flyer`). Do not include the ticket number.
- files: one object per listed file, SAME ORDER as the ticket. Never skip or add a file.
- file_name: copy exactly, no extension.

## Steps

1. Find the destination. "for print" / "press-ready" = PRINT. "for the Internet" / "web posting" = WEB.
2. For each file read: type, color mode, ppi (a whole number).
3. Type words: InDesign=indd, Word=docx, Photoshop=psd, TIFF=tif, JPEG=jpg, PNG=png, Illustrator=ai, SVG=svg.
4. Pick target_format from the table for the destination.
5. Pick color_action.
6. Pick resolution_action.
7. Pick job_status.
8. Write the JSON.

## target_format table

PRINT:
- indd, docx, ai, svg -> pdf_x1a
- psd, tif, jpg, png -> tiff

WEB:
- indd, docx -> pdf_web
- psd, tif, jpg -> jpg
- png -> png
- ai, svg -> svg

## color_action

- PRINT: color RGB -> convert_to_cmyk. CMYK or Grayscale -> keep_mode.
- WEB: color CMYK -> convert_to_rgb. RGB or Grayscale -> keep_mode.

## resolution_action

Only raster types are judged: psd, tif, jpg, png. For indd, docx, ai, svg the answer is always not_applicable (ignore their ppi).
- PRINT raster: ppi below 300 -> flag_low_res. ppi 300 or more -> ok.
- WEB raster: ppi above 72 -> downsample_to_72. ppi 72 or less -> ok.
(Note: flag_low_res only happens for print, downsample_to_72 only for web.)

## job_status

- hold_for_new_art if ANY file has flag_low_res.
- Otherwise ready.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not reorder files. Do not change capitalization of names.
- A 300 ppi print file is ok (300 is not below 300). A 72 ppi web file is ok.
- Grayscale never changes color mode.
- Use only the listed words for values (underscores, lowercase).

## Example 1 (print)

Input:
JOB TICKET 4471 - Harbor Supply Co spring flyer
Output: for print (press-ready)
File | Type | Color | Res
cover_art | Photoshop | RGB | 240 ppi
flyer_layout | InDesign | CMYK | 300 ppi
logo | SVG | RGB | 72 ppi

Output:
{"job_name": "Harbor Supply Co spring flyer", "files": [{"file_name": "cover_art", "target_format": "tiff", "color_action": "convert_to_cmyk", "resolution_action": "flag_low_res"}, {"file_name": "flyer_layout", "target_format": "pdf_x1a", "color_action": "keep_mode", "resolution_action": "not_applicable"}, {"file_name": "logo", "target_format": "pdf_x1a", "color_action": "convert_to_cmyk", "resolution_action": "not_applicable"}], "job_status": "hold_for_new_art"}

## Example 2 (web)

Input:
JOB TICKET 5120 - Quillon Depot web update
Destination: for the Internet (web posting)
banner_photo | JPEG | CMYK | 300 ppi
price_list | Word | RGB | 96 ppi
badge | PNG | RGB | 72 ppi

Output:
{"job_name": "Quillon Depot web update", "files": [{"file_name": "banner_photo", "target_format": "jpg", "color_action": "convert_to_rgb", "resolution_action": "downsample_to_72"}, {"file_name": "price_list", "target_format": "pdf_web", "color_action": "keep_mode", "resolution_action": "not_applicable"}, {"file_name": "badge", "target_format": "png", "color_action": "keep_mode", "resolution_action": "ok"}], "job_status": "ready"}
