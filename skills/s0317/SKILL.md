---
name: s0317
description: Turn a game feature description with its test cases into a structured test specification for QA staff.
---

# Provide Test Specifications to QA Staff (Project 90, <= 3B Tier)

## Output Format

Return one JSON object only. No markdown fences, no prose.

{"feature_name": "<copied>", "priority": "<critical|high|medium|low>", "test_specifications": [{"test_id": "TC-01", "name": "<copied>", "precondition": "<copied>", "action": "<copied>", "expected_result": "<copied>"}]}

## Steps

1. Copy feature_name exactly, keeping original capitalization.
2. Set priority from the priority wording: critical, high, medium or low. Use the cue words exactly: "blocker" or "must ship" means critical; "high priority" means high; "normal" means medium; "nice to have" means low.
3. For each test case in input order, write one test_specifications entry.
4. Assign test_id TC-01, TC-02, TC-03 and so on in order.
5. Copy name, precondition, action and expected_result exactly, keeping every word and capitalization.
6. Do not drop, merge or reorder test cases.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not paraphrase the test wording; copy it.
- Do not add test cases that are not in the input.
- Do not change the priority wording to a synonym outside the four allowed values.

## Examples

### Example 1
Input: Feature "Harbor Trade Route" is high priority. Test 1 named "Route creates on valid ports": precondition "Two owned ports within 5 tiles", action "Select port A then port B", expected "Trade route appears in route list".
Output:
{"feature_name": "Harbor Trade Route", "priority": "high", "test_specifications": [{"test_id": "TC-01", "name": "Route creates on valid ports", "precondition": "Two owned ports within 5 tiles", "action": "Select port A then port B", "expected_result": "Trade route appears in route list"}]}
