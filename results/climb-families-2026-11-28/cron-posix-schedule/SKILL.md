# cron-posix-schedule

## Output Format
```
field1 field2 field3 field4 field5
```
The document must present a strict 5‑field POSIX crontab line derived from the English schedule and run time. No markdown fences or extra prose are allowed in the output block.

## Rules
1. Parse the English schedule text, extracting the recurrence description, the run‑time expression, and any optional qualifiers (e.g., “every”, “OR”, day numbers, month ranges).  
2. Convert the natural‑language recurrence into the POSIX crontab syntax: minute, hour, day of month, month, day of week, and optional run‑time.  
3. Replace any Vixie‑style shortcuts (e.g., “*”, “1‑12”) with explicit ranges, and ensure the day‑of‑week field uses the 0‑6 ordinal (Sunday = 0).  
4. Validate the resulting line against the POSIX 1.7B specification: exactly five whitespace‑separated fields, no extra characters, and correct ordering.  
5. If any required input field is missing, null, or empty, output `{"status":"needs_more_data","missing":["run_time","schedule_text"]}` without further text.  

## Rules
- The input must contain `schedule_text` and `run_time`.  
- The output must be a single line with five fields; do not add explanatory text.  

## Send-Back Rule
When required fields are absent, output `{"status":"needs_more_data","missing":["run_time","schedule_text"]}`; otherwise never send back a complete instance.

## Traps
- Do not wrap output in triple‑backticks.  
- Do not invent fields not present in the input.  
- Ensure the day‑of‑week field is numeric (0‑6) and not a textual name.  

## Examples
### Example 1
Input: `{"context":"Job A","schedule_text":"day 6 monthly","run_time":"04:45"}`
Output: `45 4 6 * *`

### Example 2
Input: `{"context":"Job B","schedule_text":"day 21 OR every Monday","run_time":"07:50"}`
Output: `50 7 21 * 1`

### Example 3
Input: `{"context":"Job C","schedule_text":"Monday through Friday","run_time":"04:50"}`
Output: `50 4 * * 1-5`
