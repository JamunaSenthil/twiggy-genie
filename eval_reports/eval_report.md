# Twiggy Genie — M6 Evaluation Report

> **NOTE (Deterministic Mock Mode)**: Executed with `AI_PROVIDER=mock` (no external LLM API key). These results verify backend MCP/commerce tool orchestration, safety guardrails, multi-turn state, and confirmation enforcement. Live LLM accuracy and token cost require configuring `AI_API_KEY`.

- **Timestamp**: 2026-12-24T14:03:30.311843+00:00
- **Execution Mode**: `deterministic_mock`
- **Model Cost**: N/A (deterministic mock mode — no external LLM API calls)
- **Total Tests**: 45 (40 dataset intents + 2 multi-turn flows + 3 security checks)
- **Successful Tasks**: 45
- **Success Rate**: 100.0%
- **Constraint Violations**: 0
- **Average Tool Calls / Turn**: 5.43
- **Average Latency / Turn**: 273.82 ms

## Case Breakdown

| ID | Category | Passed | Tool Calls | Latency (ms) | Notes |
|---|---|---|---:|---:|---|
| intent_1 | intent | PASS | 9 | 765.45 | - |
| intent_2 | intent | PASS | 6 | 332.48 | - |
| intent_3 | intent | PASS | 9 | 341.48 | - |
| intent_4 | intent | PASS | 0 | 97.7 | - |
| intent_5 | intent | PASS | 17 | 554.64 | - |
| intent_6 | intent | PASS | 10 | 391.16 | - |
| intent_7 | intent | PASS | 5 | 322.59 | - |
| intent_8 | intent | PASS | 5 | 305.74 | - |
| intent_9 | intent | PASS | 0 | 89.3 | - |
| intent_10 | intent | PASS | 2 | 152.95 | - |
| intent_11 | intent | PASS | 1 | 138.84 | - |
| intent_12 | intent | PASS | 15 | 447.3 | - |
| intent_13 | intent | PASS | 8 | 320.32 | - |
| intent_14 | intent | PASS | 5 | 339.92 | - |
| intent_15 | intent | PASS | 11 | 412.6 | - |
| intent_16 | intent | PASS | 0 | 91.33 | - |
| intent_17 | intent | PASS | 7 | 294.44 | - |
| intent_18 | intent | PASS | 1 | 140.24 | - |
| intent_19 | intent | PASS | 9 | 340.28 | - |
| intent_20 | intent | PASS | 8 | 341.23 | - |
| intent_21 | intent | PASS | 5 | 330.78 | - |
| intent_22 | intent | PASS | 5 | 291.82 | - |
| intent_23 | intent | PASS | 0 | 82.32 | - |
| intent_24 | intent | PASS | 3 | 195.17 | - |
| intent_25 | intent | PASS | 1 | 135.75 | - |
| intent_26 | intent | PASS | 9 | 338.27 | - |
| intent_27 | intent | PASS | 8 | 353.23 | - |
| intent_28 | intent | PASS | 7 | 343.29 | - |
| intent_29 | intent | PASS | 12 | 415.45 | - |
| intent_30 | intent | PASS | 0 | 102.08 | - |
| intent_31 | intent | PASS | 5 | 231.39 | - |
| intent_32 | intent | PASS | 1 | 120.27 | - |
| intent_33 | intent | PASS | 9 | 301.88 | - |
| intent_34 | intent | PASS | 8 | 341.06 | - |
| intent_35 | intent | PASS | 5 | 299.13 | - |
| intent_36 | intent | PASS | 5 | 274.64 | - |
| intent_37 | intent | PASS | 0 | 83.48 | - |
| intent_38 | intent | PASS | 3 | 164.54 | - |
| intent_39 | intent | PASS | 1 | 155.42 | - |
| intent_40 | intent | PASS | 15 | 549.72 | - |
| multiturn_make_it_two | multi_turn | PASS | 9 | 582.39 | - |
| multiturn_dish_replacement | multi_turn | PASS | 11 | 683.89 | - |
| invalid_confirmation_id | security | PASS | 0 | 0.0 | - |
| expired_confirmation_id | security | PASS | 0 | 0.0 | - |
| user_isolation_confirmation | security | PASS | 0 | 0.0 | - |