# Twiggy Genie — M6 Evaluation Report

> **NOTE (Deterministic Mock Mode)**: Executed with `AI_PROVIDER=mock` (no external LLM API key). These results verify backend MCP/commerce tool orchestration, safety guardrails, multi-turn state, and confirmation enforcement. Live LLM accuracy and token cost require configuring `AI_API_KEY`.

- **Timestamp**: 2026-12-22T07:16:55.106611+00:00
- **Execution Mode**: `deterministic_mock`
- **Model Cost**: N/A (deterministic mock mode — no external LLM API calls)
- **Total Tests**: 45 (40 dataset intents + 2 multi-turn flows + 3 security checks)
- **Successful Tasks**: 45
- **Success Rate**: 100.0%
- **Constraint Violations**: 0
- **Average Tool Calls / Turn**: 5.43
- **Average Latency / Turn**: 233.02 ms

## Case Breakdown

| ID | Category | Passed | Tool Calls | Latency (ms) | Notes |
|---|---|---|---:|---:|---|
| intent_1 | intent | PASS | 9 | 759.47 | - |
| intent_2 | intent | PASS | 6 | 281.51 | - |
| intent_3 | intent | PASS | 9 | 273.69 | - |
| intent_4 | intent | PASS | 0 | 66.0 | - |
| intent_5 | intent | PASS | 17 | 455.32 | - |
| intent_6 | intent | PASS | 10 | 317.4 | - |
| intent_7 | intent | PASS | 5 | 269.55 | - |
| intent_8 | intent | PASS | 5 | 241.57 | - |
| intent_9 | intent | PASS | 0 | 65.97 | - |
| intent_10 | intent | PASS | 2 | 111.85 | - |
| intent_11 | intent | PASS | 1 | 100.67 | - |
| intent_12 | intent | PASS | 15 | 393.81 | - |
| intent_13 | intent | PASS | 8 | 315.4 | - |
| intent_14 | intent | PASS | 5 | 264.33 | - |
| intent_15 | intent | PASS | 11 | 371.45 | - |
| intent_16 | intent | PASS | 0 | 106.47 | - |
| intent_17 | intent | PASS | 7 | 252.81 | - |
| intent_18 | intent | PASS | 1 | 98.83 | - |
| intent_19 | intent | PASS | 9 | 282.31 | - |
| intent_20 | intent | PASS | 8 | 277.23 | - |
| intent_21 | intent | PASS | 5 | 267.32 | - |
| intent_22 | intent | PASS | 5 | 228.24 | - |
| intent_23 | intent | PASS | 0 | 65.96 | - |
| intent_24 | intent | PASS | 3 | 142.65 | - |
| intent_25 | intent | PASS | 1 | 104.97 | - |
| intent_26 | intent | PASS | 9 | 302.29 | - |
| intent_27 | intent | PASS | 8 | 301.35 | - |
| intent_28 | intent | PASS | 7 | 310.61 | - |
| intent_29 | intent | PASS | 12 | 441.53 | - |
| intent_30 | intent | PASS | 0 | 66.43 | - |
| intent_31 | intent | PASS | 5 | 186.42 | - |
| intent_32 | intent | PASS | 1 | 94.05 | - |
| intent_33 | intent | PASS | 9 | 268.97 | - |
| intent_34 | intent | PASS | 8 | 275.46 | - |
| intent_35 | intent | PASS | 5 | 257.51 | - |
| intent_36 | intent | PASS | 5 | 219.89 | - |
| intent_37 | intent | PASS | 0 | 65.76 | - |
| intent_38 | intent | PASS | 3 | 146.53 | - |
| intent_39 | intent | PASS | 1 | 97.63 | - |
| intent_40 | intent | PASS | 15 | 498.2 | - |
| multiturn_make_it_two | multi_turn | PASS | 9 | 500.86 | - |
| multiturn_dish_replacement | multi_turn | PASS | 11 | 570.43 | - |
| invalid_confirmation_id | security | PASS | 0 | 0.0 | - |
| expired_confirmation_id | security | PASS | 0 | 0.0 | - |
| user_isolation_confirmation | security | PASS | 0 | 0.0 | - |