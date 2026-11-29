---
name: cron-builder
description: Convert a plain-English UTC schedule request into a semantic JSON schedule card that renders into a verified 5-field POSIX cron schedule and next 5 UTC timestamps on <=3B local models.
---

# Cron Builder Semantic Card (Project 90, <= 3B Tier)

Extract the schedule intent as ONE compact single-line raw JSON object with these EXACT 8 keys:
every_n_minutes, every_n_hours, times_utc, hour_range, minutes_in_hour, days_of_month, months, weekdays

## Output Rules

- Output ONLY one single-line raw JSON object matching the 8 keys above.
- Set unused fields to `null` (NEVER output empty arrays `[]`).
- Use 24-hour UTC clock strings `"HH:MM"` inside `times_utc` (`9:00 AM`=`09:00`, `noon`=`12:00`, `5:00 PM`=`17:00`, `6:05 PM`=`18:05`, `midnight`=`00:00`).
- Scan the full message for final overrides and output ONLY the final confirmed schedule. Always extract the schedule clock time from the request body (even if it happens to match the Anchor UTC timestamp).

## How to Fill Each Field

1. `every_n_minutes`: integer `N` for repeating every `N` minutes (`1` for "every single minute", `5`, `10`, `15`, `20`), else `null`. When `every_n_minutes` is set, ALWAYS set `times_utc: null` and `minutes_in_hour: null` (use `hour_range` if restricted to hours like `"00:00 through 04:59"` -> `"0-4"`).
2. `every_n_hours`: integer `N` for repeating every `N` hours (`3`, `4` -> `"0 */3 * * *"`), else `null` (ALWAYS keep `times_utc: null`).
3. `times_utc`: list of fixed daily UTC clock strings `["HH:MM"]` (like `["03:30"]` or `["06:20", "12:20", "18:20"]`), else `null`. Leave `times_utc` as `null` when using `every_n_minutes`, `every_n_hours`, or `minutes_in_hour`.
4. `hour_range`: inclusive UTC hour range string `"start-end"` (for `"9am through 5pm inclusive"` use `"9-17"` with `minutes_in_hour: [0]`; for `"between 08:00 and 11:59"` use `"8-11"`; for `"00:00 through 04:59"` use `"0-4"`), else `null`.
5. `minutes_in_hour`: list of integer minutes within each hour (like `[5, 35]` for `:05` and `:35` past the hour, `[10, 40]` for `:10` and `:40`, or `[0]` for `"top of every hour"`), else `null`.
6. `days_of_month`: `null` for `"once daily"`, `"every day"`, or `"every Sunday"` unless specific day-of-month numbers are named. Use `[1, 15]` for 1st and 15th, or `[1]` ONLY for `"first day of each quarter"` / `"first of month"`.
7. `months`: list of ALL named month integers `1-12` (e.g., `"June, July, and August"` -> `[6, 7, 8]`; Quarterly Jan/Apr/Jul/Oct -> `days_of_month: [1]`, `months: [1, 4, 7, 10]`; never copy month numbers into `days_of_month`), else `null`.
8. `weekdays`: `null` for daily, monthly, quarterly, or annual schedules unless specific weekdays are named. Use `"weekdays"` ONLY for Monday–Friday / business days; use `"weekends"` ONLY for Saturday+Sunday / weekends; for any named day(s) (`"every Sunday"` -> `["sun"]`, `"Monday, Wednesday, and Friday"` -> `["mon", "wed", "fri"]`), ALWAYS use the explicit lowercase array! Only fill BOTH `days_of_month` and `weekdays` when explicitly asked for an OR union (`"10th AND ALSO every Wednesday"`).

## Examples

Example 1 Input:
Anchor UTC: 2026-01-12T05:00:00Z
Ops Slack: please run the search index compaction at :15 past every hour from 07:00 through 10:59 UTC every day. Stay on UTC.
Example 1 Output:
{"every_n_minutes": null, "every_n_hours": null, "times_utc": null, "hour_range": "7-10", "minutes_in_hour": [15], "days_of_month": null, "months": null, "weekdays": null}

Example 2 Input:
Anchor UTC: 2026-02-01T00:10:00Z
Finance #904: run royalty ledger rollup at :12 and :42 past every hour, twice a month on the 3rd and 18th in UTC. Ignore the old note about Fridays.
Example 2 Output:
{"every_n_minutes": null, "every_n_hours": null, "times_utc": null, "hour_range": null, "minutes_in_hour": [12, 42], "days_of_month": [3, 18], "months": null, "weekdays": null}

Example 3 Input:
Anchor UTC: 2026-03-20T12:00:00Z
Archive ticket: need the cold-tier sweep at 5:10 PM UTC on the 5th day of Jan, Apr, Jul, Oct — correction: use 4:25 PM UTC instead of 5:10 PM in UTC.
Example 3 Output:
{"every_n_minutes": null, "every_n_hours": null, "times_utc": ["16:25"], "hour_range": null, "minutes_in_hour": null, "days_of_month": [5], "months": [1, 4, 7, 10], "weekdays": null}

Example 4 Input:
Anchor UTC: 2026-05-01T10:05:00Z
Telemetry team: sample ingestion lag twice an hour at :20 and :50 past every hour, every day, UTC.
Example 4 Output:
{"every_n_minutes": null, "every_n_hours": null, "times_utc": null, "hour_range": null, "minutes_in_hour": [20, 50], "days_of_month": null, "months": null, "weekdays": null}

Example 5 Input:
Anchor UTC: 2026-03-01T00:00:00Z
Metrics collector: sample queue depth every 15 minutes between 01:00 and 05:59 UTC Monday through Friday.
Example 5 Output:
{"every_n_minutes": 15, "every_n_hours": null, "times_utc": null, "hour_range": "1-5", "minutes_in_hour": null, "days_of_month": null, "months": null, "weekdays": "weekdays"}

Example 6 Input:
Anchor UTC: 2026-02-10T06:00:00Z
Finance batch: run settlement report on the 1st and 15th of each month at 06:00 UTC.
Example 6 Output:
{"every_n_minutes": null, "every_n_hours": null, "times_utc": ["06:00"], "hour_range": null, "minutes_in_hour": null, "days_of_month": [1, 15], "months": null, "weekdays": null}

Example 7 Input:
Anchor UTC: 2026-03-14T02:00:00Z
Maintenance bot: compact analytics tables on weekends (Saturday and Sunday) at 04:15 UTC.
Example 7 Output:
{"every_n_minutes": null, "every_n_hours": null, "times_utc": ["04:15"], "hour_range": null, "minutes_in_hour": null, "days_of_month": null, "months": null, "weekdays": "weekends"}

Example 8 Input:
Anchor UTC: 2026-04-05T12:00:00Z
Billing team: send usage digest every Tuesday and Thursday at 7:15 PM UTC during May, June, and July.
Example 8 Output:
{"every_n_minutes": null, "every_n_hours": null, "times_utc": ["19:15"], "hour_range": null, "minutes_in_hour": null, "days_of_month": null, "months": [5, 6, 7], "weekdays": ["tue", "thu"]}
