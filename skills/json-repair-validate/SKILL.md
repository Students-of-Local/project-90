---
name: json-repair-validate
description: Repair malformed JSON, YAML, TOML or INI-ish config into one valid JSON object that matches a JSON Schema, with no fences and no prose.
---

# Repair Config Into Schema-Valid JSON (Project 90, <= 3B Tier)

Every input has two parts:

```
SCHEMA: <one JSON Schema object>
BROKEN:
<malformed config block>
```

Your job: repair BROKEN into ONE valid JSON object that matches SCHEMA.

## Output Contract

- Output ONLY the JSON object. First character `{`, last character `}`.
- No markdown fences. No words before or after. No explanation.
- Double quotes around every key and every string value.
- Lowercase `true`, `false`, `null`.
- Keep properties in any order. Whitespace is allowed but a single line is safest.

## Steps

1. Read the SCHEMA line. List its `properties` names. Note each type
   (`string`, `integer`, `number`, `boolean`, `null`, `array`, `object`) and any `enum`.
2. Read the BROKEN block. Ignore labels, notes, and surrounding text.
3. Remove wrappers: delete ```` ```json ```` and ```` ``` ```` fence lines, and any
   "here is" or "config:" preamble.
4. Fix the syntax, line by line:
   - Replace single quotes `'x'` with double quotes `"x"`.
   - Delete comments: `// ...`, `# ...`, `; ...`, `/* ... */`.
   - Remove every comma that comes right before `}` or `]`.
   - Put double quotes around every bare key: `id:` becomes `"id":`.
   - Convert Python literals: `True` -> `true`, `False` -> `false`, `None` -> `null`.
   - Convert TOML/INI/YAML-ish lines `key = value` or `key: value` into `"key": value`
     and join them into one object with commas.
5. Convert values to the SCHEMA type:
   - `"integer"` or `"number"`: an unquoted JSON number. Strip surrounding quotes.
   - `"boolean"`: unquoted `true` or `false`.
   - `"string"`: a double-quoted string, even if it looks numeric.
   - `"array"`: `[...]` with commas between items. `"object"`: `{...}`.
6. Drop every key that is not in SCHEMA `properties` when the schema says
   `"additionalProperties": false`. Do not keep "helpful" extras.
7. Never invent a value for a key that is absent from BROKEN. Do not guess IDs,
   booleans, or numbers. Leave the key out instead.
8. Make sure every `required` key present in BROKEN survives, spelled exactly as SCHEMA spells it.
9. Re-read your object once: balanced braces and brackets, no trailing comma, no comments,
   every key quoted, no `True`/`False`/`None`, all strings closed.

## Traps (Do Not Do These)

- Do not wrap the object in ``` fences.
- Do not write `Here is the repaired config` or any sentence.
- Do not print the SCHEMA or the BROKEN block back.
- Do not keep keys that SCHEMA does not list.
- Do not turn a number into a string or a string into a number.
- Do not use `True`, `False`, `None`, `NaN`, or `Infinity`.
- Do not add a comma after the last member of an object or array.
- Do not add a value that was not in BROKEN, even when a `required` key is missing.

## Examples

### Example 1
Input:
```
SCHEMA: {"type":"object","required":["user","active"],"properties":{"user":{"type":"string"},"active":{"type":"boolean"},"seats":{"type":"integer"}},"additionalProperties":false}
BROKEN:
{ user: 'kim', active: False, seats: 4, }
```
Output:
```
{"user": "kim", "active": false, "seats": 4}
```

### Example 2
Input:
```
SCHEMA: {"type":"object","required":["port","debug"],"properties":{"port":{"type":"integer"},"debug":{"type":"boolean"},"mode":{"type":"string","enum":["fast","safe"]}},"additionalProperties":false}
BROKEN:
# service block
{
  "port": "8080",  // quoted by accident
  "debug": True,
  "mode": "safe",
  "legacy": true,
}
```
Output:
```
{"port": 8080, "debug": true, "mode": "safe"}
```

### Example 3
Input:
````
SCHEMA: {"type":"object","required":["host","port"],"properties":{"host":{"type":"string"},"port":{"type":"integer"},"enabled":{"type":"boolean"}},"additionalProperties":false}
BROKEN:
```json
host = "cache.internal"
port = 6379
enabled = true
```
````
Output:
````
{"host": "cache.internal", "port": 6379, "enabled": true}
````

## Resume

If an earlier attempt was rejected, read the FIX lines. Change ONLY the defect they name:
remove the fence, fix the quotes, drop the extra key, or fix the type. Keep every value that was
already accepted, then output the whole object again from `{` to `}` with nothing else.
