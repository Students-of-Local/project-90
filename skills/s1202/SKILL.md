---
name: s1202
description: Summarize a receiving/production record packet into quantity, weight, failed-lot count, grade counts, and accepted value.
---

# Receiving Record Documentation (Project 90, <= 3B Tier)

## Output Format

Return ONE JSON object with exactly these keys, no fences, no prose:

{"packet_id": "...", "total_quantity": 0, "total_weight_kg": 0.0, "failed_lots": 0, "grade_counts": {"A": 0, "B": 0, "C": 0, "reject": 0}, "accepted_value": 0.0}

## Steps

1. Copy packet_id character for character, original capitalization kept.
2. Sum quantity over ALL lots. total_quantity is an integer.
3. Convert each lot weight to kilograms. grams / 1000; pounds x 0.45359237. Sum to total_weight_kg.
4. A lot FAILS when its test result is strictly LESS than the packet test threshold. A result equal to the threshold PASSES. Count failed lots.
5. Count lots per grade (A, B, C, reject). Every key must be present, zero if none.
6. accepted_value = sum of quantity x unit_value over lots whose grade is A, B, or C AND that did not fail the test. Rejected-grade lots and failed lots contribute nothing.
7. Remove thousands separators by keeping every digit: 233,000 becomes 233000.

## Traps (Do Not Do These)

- Do not treat a result equal to the threshold as a failure.
- Do not count grade-reject lots in accepted_value.
- Do not drop a lot line because its unit is unusual; convert it.
- Do not change the capitalization of packet_id or any name.
- Do not wrap output in code fences.

## Examples

### Example 1
Input: packet RC-1001, threshold 85. Lot L-01 Copper Wire qty 40, 120.5 kg, grade A, test 91, unit value 12.5. Lot L-02 Steel Strip qty 10, 300 kg, grade B, test 80, unit value 8.
Output:
{"packet_id": "RC-1001", "total_quantity": 50, "total_weight_kg": 420.5, "failed_lots": 1, "grade_counts": {"A": 1, "B": 1, "C": 0, "reject": 0}, "accepted_value": 500.0}

### Example 2
Input: packet RC-2040, threshold 70. Lot M-07 Brass Rod qty 5, 2000 g, grade C, test 70, unit value 30. Lot M-08 Zinc Plate qty 8, 10 lb, grade reject, test 90, unit value 4.
Output:
{"packet_id": "RC-2040", "total_quantity": 13, "total_weight_kg": 6.53592, "failed_lots": 0, "grade_counts": {"A": 0, "B": 0, "C": 1, "reject": 1}, "accepted_value": 150.0}
