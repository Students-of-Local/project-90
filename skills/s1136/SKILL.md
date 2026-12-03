---
name: s1136
description: Turn a prepress intake sheet of source files into a per-file conversion plan (target format, ppi, color step, status) for print or web.
---

# File Conversion Plan for Print or Web (Project 90, <= 3B Tier)

A desktop publisher gets a sheet listing source files, each with a color mode, a resolution and a destination (print or web). You decide how each file is converted. Follow the steps literally.

## Output Format

Reply with ONE JSON object and nothing else. No ``` fences, no explanation.

{"files":[{"file_name":"...","target_format":"...","resolution_ppi":300,"color_step":"...","status":"..."}]}

- One object per file, in the same order as the input sheet. Never skip or add a file.
- Keys in exactly this order. `resolution_ppi` is a bare integer.

## Steps (do them for every file, in order)

1. `file_name`: copy it character for character, with its capitals, spaces and extension (`Harbor Supply Co Flyer.indd` stays exactly that).
2. Find the source type from the extension or the program name:
   - indd = .indd or InDesign
   - ai = .ai or Illustrator
   - docx = .docx or Word
   - psd = .psd or Photoshop
   - tiff = .tif or .tiff
   - jpg = .jpg or .jpeg
   - png = .png
   - bmp = .bmp
3. Read the color mode (RGB or CMYK), the ppi number and the destination.
   - print = press, print shop, commercial printing, for printing
   - web = website, online, Internet, web
4. `target_format` from this table:

| source | print | web |
|--------|-------|-----|
| indd   | pdf   | pdf |
| ai     | pdf   | svg |
| docx   | pdf   | pdf |
| psd    | tiff  | jpg |
| tiff   | tiff  | jpg |
| jpg    | tiff  | jpg |
| png    | tiff  | png |
| bmp    | tiff  | png |

5. `resolution_ppi`: print = 300, web = 72. Always, for every file type.
6. `color_step`: the target color is CMYK for print and RGB for web.
   - source color already equals the target color: `keep`
   - print and source is RGB: `to_cmyk`
   - web and source is CMYK: `to_rgb`
7. `status` (only raster sources psd, tiff, jpg, png, bmp can be anything but ok):
   - `low_res`: destination is print and the source ppi is LESS than 300 (300 exactly is ok).
   - `resample_down`: destination is web and the source ppi is MORE than 72 (72 exactly is ok).
   - `ok`: everything else. Always `ok` for indd, ai and docx, whatever their ppi says.
   - Note: `low_res` does not mean the file is converted badly; it only flags that the source is below 300 ppi.

## Traps (Do Not Do These)

- Do not wrap the output in ``` fences or add prose.
- Do not change the case of a file name or drop its extension.
- Do not reorder files. Do not write ppi as text ("300"); write 300.
- Do not use the source ppi as `resolution_ppi`. Only 300 or 72.
- Do not mark indd, ai or docx files `low_res` or `resample_down`.
- Use only these words: target_format pdf, tiff, jpg, png, svg; color_step keep, to_cmyk, to_rgb; status ok, low_res, resample_down.

## Example 1

Input:
Job 4471 - Harbor Supply Co spring mailer. Intake sheet
File | Mode | Res | Goes to
Harbor Supply Co Flyer.indd | CMYK | 300 ppi | press
logo_mark.ai | RGB | 72 ppi | website
shop_photo.tif | RGB | 150 ppi | print shop
banner_hero.psd | RGB | 300 ppi | online

Work:
- Flyer: indd, print -> pdf, 300, CMYK already -> keep, ok.
- logo_mark: ai, web -> svg, 72, RGB already -> keep, ok.
- shop_photo: tiff, print -> tiff, 300, RGB -> to_cmyk, 150 < 300 -> low_res.
- banner_hero: psd, web -> jpg, 72, RGB -> keep, 300 > 72 -> resample_down.

Output:
{"files":[{"file_name":"Harbor Supply Co Flyer.indd","target_format":"pdf","resolution_ppi":300,"color_step":"keep","status":"ok"},{"file_name":"logo_mark.ai","target_format":"svg","resolution_ppi":72,"color_step":"keep","status":"ok"},{"file_name":"shop_photo.tif","target_format":"tiff","resolution_ppi":300,"color_step":"to_cmyk","status":"low_res"},{"file_name":"banner_hero.psd","target_format":"jpg","resolution_ppi":72,"color_step":"keep","status":"resample_down"}]}

## Example 2

Input:
Prepress queue for Quillon Depot newsletter
1. Quillon Depot Notes.docx - Word, RGB, 96 ppi, to the website
2. cover_art.PNG - RGB, 300 ppi, for printing
3. scan_07.bmp - CMYK, 72 ppi, Internet

Work:
- Notes: docx, web -> pdf, 72, RGB -> keep, docx so ok.
- cover_art: png, print -> tiff, 300, RGB -> to_cmyk, 300 not below 300 -> ok.
- scan_07: bmp, web -> png, 72, CMYK -> to_rgb, 72 not above 72 -> ok.

Output:
{"files":[{"file_name":"Quillon Depot Notes.docx","target_format":"pdf","resolution_ppi":72,"color_step":"keep","status":"ok"},{"file_name":"cover_art.PNG","target_format":"tiff","resolution_ppi":300,"color_step":"to_cmyk","status":"ok"},{"file_name":"scan_07.bmp","target_format":"png","resolution_ppi":72,"color_step":"to_rgb","status":"ok"}]}
