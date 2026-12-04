---
name: s1136
description: Turn a prepress job ticket's file list into a JSON conversion plan (action, tool, target format, colour, resolution) for print or web.
---

# File Conversion Plan for Print or Web (Project 90, <= 3B Tier)

You get a job ticket listing files. Each file has a name, a current format, a content type,
a current colour mode and a destination (print or web). You decide how each file is converted.

## Output Format

Reply with ONE JSON object. No ``` fences, no other text. Keys in this order:

    {"job_number":"JT-20418","files":[{"name":"Harbor Supply Co Flyer","action":"convert","tool":"indesign","target_format":"pdf_x1a","color_mode":"cmyk","resolution":"ppi_300"}],"conversions_needed":1}

One entry in "files" for every file on the ticket, in the same order as the ticket.

## Steps

1. Copy the job number exactly as printed (keep prefix and dash).
2. For each file, copy the name character for character (same capitals, spaces, no extension).
3. Find the file's content type and destination. Look up target_format, color_mode, resolution:

| destination | content type   | target_format | color_mode | resolution |
|-------------|----------------|---------------|------------|------------|
| print | page layout (multi-page document) | pdf_x1a | cmyk | ppi_300 |
| print | photo          | tiff    | cmyk | ppi_300 |
| print | raster graphic | tiff    | cmyk | ppi_300 |
| print | vector logo    | eps     | cmyk | vector  |
| web   | page layout    | pdf_web | rgb  | ppi_72  |
| web   | photo          | jpeg    | rgb  | ppi_72  |
| web   | raster graphic | png     | rgb  | ppi_72  |
| web   | vector logo    | svg     | rgb  | vector  |

4. Decide action. Use "keep" ONLY when BOTH are true:
   - the current format is the same as the target: .tif = tiff, .jpg = jpeg, .png = png, .svg = svg, .eps = eps;
   - the current colour equals the target color_mode (grayscale never equals cmyk or rgb).
   Anything else is "convert". Files in indd, docx, psd, ai or pdf are always "convert".
   Note: "keep" here means the file needs no conversion; it is not about saving it.
5. Decide tool. If action is keep, tool is "none". If convert, use the CURRENT format:
   indd -> indesign; docx -> word; psd, tif, jpg, png -> photoshop; ai, svg, eps -> illustrator; pdf -> acrobat.
6. conversions_needed = how many files have action "convert". Count them; it is a whole number.
7. Re-read the output: valid JSON, every file present, names unchanged.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences or add explanations.
- Do not change a name's capitals or add the extension ("Harbor Supply Co Flyer", not "harbor supply co flyer.indd").
- Do not skip, merge or reorder files.
- Do not mark a file "keep" just because the format matches: a .tif in RGB going to print is "convert".
- Do not pick the tool from the target; pick it from the current format.
- Use only these words: action convert/keep; tool indesign/photoshop/illustrator/acrobat/word/none;
  target_format pdf_x1a/tiff/eps/pdf_web/jpeg/png/svg; color_mode cmyk/rgb; resolution ppi_300/ppi_72/vector.

## Examples

### Example 1
Input:

    PREPRESS TICKET JT-20418
    1. Harbor Supply Co Flyer.indd - InDesign page layout, CMYK, for print (offset press)
    2. Dock Crew.jpg - photo, RGB, for web
    3. Harbor Logo.eps - vector logo, CMYK, for print
    4. Team Photo.tif - photo, RGB, for print

Work: 1 print page layout -> pdf_x1a cmyk ppi_300, indd so convert, indesign.
2 web photo -> jpeg rgb ppi_72, jpg=jpeg and RGB=rgb so keep, none.
3 print vector logo -> eps cmyk vector, eps=eps and CMYK=cmyk so keep, none.
4 print photo -> tiff cmyk ppi_300, tif=tiff but RGB is not cmyk so convert, photoshop. Two converts.

Output:

    {"job_number":"JT-20418","files":[{"name":"Harbor Supply Co Flyer","action":"convert","tool":"indesign","target_format":"pdf_x1a","color_mode":"cmyk","resolution":"ppi_300"},{"name":"Dock Crew","action":"keep","tool":"none","target_format":"jpeg","color_mode":"rgb","resolution":"ppi_72"},{"name":"Harbor Logo","action":"keep","tool":"none","target_format":"eps","color_mode":"cmyk","resolution":"vector"},{"name":"Team Photo","action":"convert","tool":"photoshop","target_format":"tiff","color_mode":"cmyk","resolution":"ppi_300"}],"conversions_needed":2}

### Example 2
Input:

    Intake sheet - ticket JT-7731
    A | Menu Board.psd | Photoshop file | raster graphic | RGB | website
    B | Riverside Logo.svg | vector logo | RGB | web upload
    C | Annual Report.docx | Word document, multi-page document | grayscale | offset press

Output:

    {"job_number":"JT-7731","files":[{"name":"Menu Board","action":"convert","tool":"photoshop","target_format":"png","color_mode":"rgb","resolution":"ppi_72"},{"name":"Riverside Logo","action":"keep","tool":"none","target_format":"svg","color_mode":"rgb","resolution":"vector"},{"name":"Annual Report","action":"convert","tool":"word","target_format":"pdf_x1a","color_mode":"cmyk","resolution":"ppi_300"}],"conversions_needed":2}
