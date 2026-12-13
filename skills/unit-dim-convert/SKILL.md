---
name: unit-dim-convert
description: Read one real work order, lab note, freight spec, engineering or clinical line and emit a bounded JSON card (value, from_unit, to_unit, precision); a deterministic script performs the exact NIST unit and dimensional conversion, including temperature, pressure, energy, data, dosage and fuel-rate units.
---

# Unit Conversion Card (Project 90, <= 3B Tier)

One text, one job: copy the number, name the unit it is in, name the unit wanted, say how many decimals. A deterministic script does every calculation. NEVER convert, multiply, or divide.

## Output shape

Output ONLY one raw JSON object with these EXACT 4 keys, starting with { and ending with }:

{"value": 3, "from_unit": "psi", "to_unit": "bar", "precision": 1}

- No markdown fences, no backticks, no sentences, no fourth or fifth key.
- `value` is a bare JSON number. `from_unit` and `to_unit` are tokens from the table below.
- `precision` is a whole number from 0 to 6.

## Step 1 - Copy "value"

Find the number that carries a unit of measure, a price, or a rate. That one number is `value`.

- It is the number the unit sits on: "1,850 lb" -> 1850, "2.75 mi" -> 2.75, "134.0 C" -> 134.0,
  "750 mL" -> 750, "$2.35/lb" -> 2.35.
- It is NOT a time (08:12), a date, an order or work number (4471), a batch or lot number, or a
  bare count with no unit. Skip every such number, however early it appears in the line.
- Keep every digit of it, with the decimal point exactly where the text puts it: "1,850" -> 1850
  (drop the comma), "2.75" -> 2.75 (never 275, never 2.7), "$2.35/lb" -> 2.35.
- A trailing zero may be dropped, because 134.0 and 134 are the same number.
- NEVER round it, shorten it, or move its decimal point.
- NEVER put the converted result in `value`. "2.75 mi, report that distance in kilometers"
  -> value is 2.75, not 4.43. `value` is always the number the text already states, untouched.

## Step 2 - Pick "from_unit" and "to_unit"

- `from_unit` is the unit attached to the number: the unit the number is ALREADY in.
- `to_unit` is the unit the text asks you to report: "in bar", "to kPa", "give it in kg".
- Never swap them. "3,000 psi ... log the result in bar" means from_unit psi, to_unit bar.

Both tokens must come from this table (the script rejects anything else):

- length: mm cm m km in ft yd mi nmi
- mass: mg g kg t oz lb ton_us
- volume: ml l m3 floz_us cup_us pt_us qt_us gal_us gal_imp bbl_us
- area: mm2 cm2 m2 ha km2 in2 ft2 yd2 acre
- temperature: c f k
- pressure: pa kpa mpa bar mbar atm psi torr inhg mmhg
- energy: j kj mj cal kcal btu wh kwh
- power: w kw mw hp
- speed: m_s km_h mph kn ft_s
- data: bit byte kb kib mb mib gb gib tb tib
- torque: nm ft_lb in_lb
- dose per body mass: mcg_per_kg mg_per_kg g_per_kg mcg_per_lb mg_per_lb
- concentration: mcg_per_ml mg_per_ml g_per_l
- price per mass: usd_per_kg usd_per_lb usd_per_ton
- fuel economy: l_per_100km mpgus mpgimp

Word to token mapping for the usual spellings:

- inch, inches -> in; foot, feet -> ft; yard -> yd; mile, miles -> mi
- sq ft, ft2, square feet -> ft2; sq m, m2, square meters -> m2; acre, acres -> acre
- gallon, gallons, gal (US) -> gal_us; imperial gallon, UK gallon -> gal_imp; barrel, bbl -> bbl_us
- quart -> qt_us; pint -> pt_us; cup -> cup_us; fl oz, fluid ounce -> floz_us
- ounce, ounces -> oz; pound, pounds, lbs -> lb; ton, short ton -> ton_us; metric tonne -> t
- C, Celsius, Centigrade, deg C -> c; F, Fahrenheit -> f; K, kelvin -> k
- psi, psig, psia -> psi; kPa -> kpa; MPa -> mpa; mbar, millibar -> mbar
- BTU, BTUs -> btu; kWh, kilowatt-hour -> kwh; Wh -> wh; cal -> cal; kcal -> kcal; J -> j
- hp, horsepower, bhp -> hp; kW -> kw; MW -> mw
- mph, miles per hour -> mph; km/h, kph -> km_h; knots -> kn
- MB -> mb; MiB -> mib; GB -> gb; GiB -> gib; TB -> tb; kB, KB -> kb; KiB -> kib
- N-m, newton meter -> nm; ft-lb, lb-ft, foot pound -> ft_lb; in-lb -> in_lb
- mg/kg -> mg_per_kg; mcg/kg, ug/kg -> mcg_per_kg; mg/lb -> mg_per_lb
- mg/mL -> mg_per_ml; g/L -> g_per_l
- $/lb, dollars per pound -> usd_per_lb; $/kg -> usd_per_kg; $/ton -> usd_per_ton
- L/100km -> l_per_100km; mpg (US), US mpg, mpgUS -> mpgus; mpg (UK), imperial mpg -> mpgimp

Pick the smaller or larger prefix exactly as written: MB is mb (a million bytes), MiB is mib
(1048576 bytes). A US gallon is gal_us unless the text says imperial or UK.

## Step 3 - Pick "precision"

`precision` is the number of decimal places the converted answer is rounded to. Read only the
rounding words. Ignore every other digit in the text: the measurement, the unit prefix, a time,
an order number.

- "to 1 decimal place", "1 decimal", "one decimal place" -> 1
- "to 2 decimal places", "2 decimals", "two decimals" -> 2
- "to 3 decimal places", "3 decimals" -> 3
- "nearest whole number", "whole number", "no decimals", "0 decimal places" -> 0
- "nearest tenth" -> 1; "nearest hundredth" -> 2; "nearest thousandth" -> 3
- No rounding words anywhere in the text -> 2

The target unit and the rounding are two separate reads: "in kilograms to 1 decimal place" names
`to_unit` kg and sets `precision` 1. Count the decimals asked for in the ANSWER, not the decimals
printed in the source: "134.0 C ... to 1 decimal place" -> 1, though the source shows one decimal.

## Check before you answer

1. `value` is the source number, digit for digit, and not the converted one.
2. `from_unit` is the unit on that number; `to_unit` is the unit the text asks for.
3. `precision` comes only from the rounding words, and is 2 when there are none.
4. Exactly four keys, one raw JSON object, no other text.

## Examples

- "Bearing spec: 3,600 psi. Report in kPa, 1 decimal place." -> {"value": 3600, "from_unit": "psi", "to_unit": "kpa", "precision": 1}
- "Lab note: 5.0 L of saline. Give US gallons, 3 decimals." -> {"value": 5.0, "from_unit": "l", "to_unit": "gal_us", "precision": 3}
- "Freight: a 900 kg crate. Show pounds, whole number." -> {"value": 900, "from_unit": "kg", "to_unit": "lb", "precision": 0}
- "Quote: $3.10/lb for brass. Give $/kg, 2 decimals." -> {"value": 3.10, "from_unit": "usd_per_lb", "to_unit": "usd_per_kg", "precision": 2}
- "Fuel log: 6.2 L/100km city. Give US mpg, 1 decimal place." -> {"value": 6.2, "from_unit": "l_per_100km", "to_unit": "mpgus", "precision": 1}
- "Batch 2214 at 09:45 held 12.5 kg of resin. Report pounds to 1 decimal place." -> {"value": 12.5, "from_unit": "kg", "to_unit": "lb", "precision": 1}

## Resume

If a reply is rejected, read each FIX line and change only the field it names: a bad `value` number, an unknown unit token, two units of different dimension, or a `precision` outside 0 to 6.
Keep the other three fields exactly as they were and output the single JSON object again.
