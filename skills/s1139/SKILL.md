---
name: s1139
description: Build the printer transmittal record stating how a publication master is sent to the printer for film and plate production.
---

# Transmit Publication Master to Printer (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, in this order, and nothing else:

{"publication_title": "...", "master_file": "...", "format": "...", "page_count": 0, "color_mode": "...", "delivery_method": "...", "tracking_required": true, "transfer_size_mb": 0.0, "printer_name": "...", "printer_contact": "...", "ship_date": "YYYY-MM-DD", "due_date": "YYYY-MM-DD"}

No markdown fences. No prose before or after the object.

## Steps

1. Read the work order. Find the publication title and edition, the master file name, its format, page count, color mode, the delivery method, the tracking requirement, the transfer size, the printer name and contact email, and the ship and due dates.
2. Copy the publication title, master file name, printer name and printer contact email character for character, with their original capitalization and suffixes. Do not change case.
3. Map the format to one of: PDF/X-1a, PDF/X-4, InDesign package, TIFF set.
4. Map the color mode to one of: CMYK, grayscale, spot. The words `four-color` mean CMYK.
5. Map the delivery method to one of: secure FTP upload, courier drop-off, postal mail on disk, email link.
6. `tracking_required` is the JSON boolean `true` only when the work order says tracking is required. Otherwise it is `false`.
7. Remove thousands separators from numbers. Keep every digit: `1,250` becomes `1250`.
8. `transfer_size_mb` is a JSON number, as written.
9. Write the two dates as YYYY-MM-DD.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not write tracking_required as the string "yes" or "no". Use true or false.
- Do not change the capitalization of the title, file name, printer name or email.
- Do not drop a digit when removing a thousands comma.
- Do not add keys that are not listed.

## Examples

### Example 1
Input: Harbor Quarterly, Spring 2026 Ed. Master harbor_spring26.pdf, PDF/X-1a, 96 pages, CMYK. Send by secure FTP upload, no tracking, 412.5 MB. Printer Northwick Press Co, jobs@northwickpress.example. Ship 2026-03-10, due 2026-03-17.
Output:
{"publication_title": "Harbor Quarterly", "master_file": "harbor_spring26.pdf", "format": "PDF/X-1a", "page_count": 96, "color_mode": "CMYK", "delivery_method": "secure FTP upload", "tracking_required": false, "transfer_size_mb": 412.5, "printer_name": "Northwick Press Co", "printer_contact": "jobs@northwickpress.example", "ship_date": "2026-03-10", "due_date": "2026-03-17"}

### Example 2
Input: Quillon Review, Fall 2025 Ed. Master quillon_fall25.indd package (InDesign package), 1,240 pages, grayscale. Courier drop-off with tracking required, 2300 MB. Printer Brass Lantern Printing, desk@brasslantern.example. Ship 2025-09-02, due 2025-09-22.
Output:
{"publication_title": "Quillon Review", "master_file": "quillon_fall25.indd", "format": "InDesign package", "page_count": 1240, "color_mode": "grayscale", "delivery_method": "courier drop-off", "tracking_required": true, "transfer_size_mb": 2300.0, "printer_name": "Brass Lantern Printing", "printer_contact": "desk@brasslantern.example", "ship_date": "2025-09-02", "due_date": "2025-09-22"}
