# Audit Findings Report Preparation (s0221)

Prepare structured audit findings reports by calculating dollar variances and assigning deficiency severity.

## Output Format
Output a single valid JSON object. Do not wrap in markdown fences (```). Do not include extra prose.

```json
{
  "audit_id": "AUD-2026-001",
  "engagement_name": "Procure-to-Pay Internal Controls",
  "finding_date": "2026-03-15",
  "recorded_amount": 150000.0,
  "audited_amount": 132000.0,
  "variance_amount": 18000.0,
  "abs_variance_amount": 18000.0,
  "control_deficiency_type": "operating_ineffectiveness",
  "severity_classification": "medium",
  "remediation_window": "immediate_30_days"
}
```

## Computation Rules

1. `variance_amount` = `round(recorded_amount - audited_amount, 2)`
2. `abs_variance_amount` = `round(abs(variance_amount), 2)`
3. `severity_classification`:
   - `"low"`: if `abs_variance_amount < 10000.00`
   - `"medium"`: if `10000.00 <= abs_variance_amount <= 50000.00`
   - `"high"`: if `abs_variance_amount > 50000.00`
4. Copy `audit_id`, `engagement_name`, `finding_date`, `recorded_amount`, `audited_amount`, `control_deficiency_type`, and `remediation_window` exactly from facts/input.

## Traps (Do Not Do These)

- Do not wrap in ```json or markdown fences.
- Do not change text case or spelling of audit_id or engagement_name.
- Ensure variance_amount preserves sign (recorded minus audited).
- Ensure numeric amounts are rounded to 2 decimal places.

## Example

Input facts:
- audit_id: "AUD-2026-088"
- engagement_name: "Inventory Valuation Review"
- finding_date: "2026-04-10"
- recorded_amount: 520000.0
- audited_amount: 445000.0
- control_deficiency_type: "design_deficiency"
- remediation_window: "immediate_30_days"

Calculation:
- variance_amount: 520000.0 - 445000.0 = 75000.0
- abs_variance_amount: 75000.0
- severity: > 50000.00 -> "high"

Output:
{"audit_id": "AUD-2026-088", "engagement_name": "Inventory Valuation Review", "finding_date": "2026-04-10", "recorded_amount": 520000.0, "audited_amount": 445000.0, "variance_amount": 75000.0, "abs_variance_amount": 75000.0, "control_deficiency_type": "design_deficiency", "severity_classification": "high", "remediation_window": "immediate_30_days"}
