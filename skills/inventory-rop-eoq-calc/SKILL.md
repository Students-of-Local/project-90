---
name: inventory-rop-eoq-calc
description: Read a SKU replenishment brief and emit one flat 9-key JSON card (sku, annual_demand, order_cost, holding_cost_per_unit, lead_time_days, daily_demand_std, service_level_pct, on_hand, on_order) that a deterministic script turns into exact EOQ, safety stock, reorder point, inventory position, and reorder quantity, for <=3B local models.
---

# Inventory EOQ and Reorder Point Card (Project 90, <= 3B Tier)

Read the SKU brief and output ONE raw JSON object with these EXACT 9 keys, in this order:
sku, annual_demand, order_cost, holding_cost_per_unit, lead_time_days, daily_demand_std,
service_level_pct, on_hand, on_order.

A deterministic script owns ALL math: EOQ, orders per year, ordering cost, holding cost,
daily demand, z score, safety stock, reorder point, inventory position, the reorder decision,
and the recommended order quantity. You NEVER compute, guess, or type any of those results.

## Output Rules

- Output only one raw JSON object: opening brace, the 9 keys, closing brace.
- No markdown fences, no backticks, no comments, no prose before or after.
- Write every number as a plain JSON number: no quotes, no currency signs, no percent signs,
  no thousands separators, no unit words. 24,000 -> 24000; $4.25 -> 4.25; 95% -> 95.
- Always emit all 9 keys, even when the brief leaves one out; use the default.
- Keep sku a JSON string copied exactly, including its prefix and hyphens.

## Step 1: sku

Copy the code printed on the "SKU:" line exactly, with letters, digits, and hyphens.
Keep the SKU- prefix. Never shorten it, renumber it, uppercase it differently, or invent a code.

## Step 2: annual_demand

The number on the "Annual demand:" line, as whole units per year.
Drop commas and unit words: "24,000 units" -> 24000. Never divide by 12 or by 365 here.

## Step 3: order_cost

The number on the "Order cost:" line, in currency per order.
Drop the currency sign and words: "$120 per order" -> 120; "$37.50 per order" -> 37.5.

## Step 4: holding_cost_per_unit

The number on the "Holding cost:" line, in currency per unit per year.
Drop the currency sign and words: "$4.25 per unit per year" -> 4.25; "$6" -> 6.

## Step 5: lead_time_days

The number on the "Lead time:" line, in days. Drop the word days: "10 days" -> 10.
Never multiply by 24, by 7, or by anything else.

## Step 6: daily_demand_std

The number on the "Daily demand std dev:" line, in units. Drop the word units.
If the brief has no such line, use 0. Never guess a spread and never leave the key out.

## Step 7: service_level_pct

The number on the "Service level:" line, as a percent without the percent sign: 95% -> 95.
Allowed values are 90, 95, 97.5, 98, and 99. Keep 97.5 as 97.5; never round it to 98.
If the brief has no service level line, use 95. Never convert a service level to a probability.

## Step 8: on_hand

The number on the "On hand:" line, in units. Drop commas and the word units.
"On hand: 1,240 units" -> 1240. Use 0 only when the line is absent, never from "on order".

## Step 9: on_order

The number on the "On order:" line, in units. Drop commas and the word units.
If the brief has no such line, use 0. Never add on_order to on_hand yourself.

## Examples

Shape example only; its numbers are placeholders, never copy them into an answer:
{"sku": "SKU-0000", "annual_demand": 1, "order_cost": 1, "holding_cost_per_unit": 1, "lead_time_days": 1, "daily_demand_std": 0, "service_level_pct": 95, "on_hand": 0, "on_order": 0}

## Traps (Do Not Do These)

- Do not compute EOQ, safety stock, reorder point, costs, or any other result. The card has no such keys.
- Do not add keys, rename keys, reorder the card into prose, or wrap values in sentences.
- Do not put a percent sign, currency sign, comma, or unit word inside any number.
- Do not omit a key that the brief leaves out; emit its default instead (0, 95, or 0).
- Do not read on_order from the on_hand line, or on_hand from the on_order line.
- Do not use today's date, an order quantity, or a reorder point as any input value.
- Do not round 97.5 to 98, and do not turn 95 into 0.95.
- Do not output a markdown fence or a second JSON object.

## Resume

If a retry is requested, read the FIX lines and change ONLY the field each FIX names;
resend the same single JSON object.
