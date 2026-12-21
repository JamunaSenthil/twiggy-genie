# Twiggy Genie — M6 Evaluation Report

> **NOTE (Deterministic Mock Mode)**: Executed with `AI_PROVIDER=mock` (no external LLM API key). These results verify backend MCP/commerce tool orchestration, safety guardrails, multi-turn state, and confirmation enforcement. Live LLM accuracy and token cost require configuring `AI_API_KEY`.

- **Timestamp**: 2026-12-21T15:24:46.280228+00:00
- **Execution Mode**: `deterministic_mock`
- **Model Cost**: N/A (deterministic mock mode — no external LLM API calls)
- **Total Tests**: 45 (40 dataset intents + 2 multi-turn flows + 3 security checks)
- **Successful Tasks**: 45
- **Success Rate**: 100.0%
- **Constraint Violations**: 0
- **Average Tool Calls / Turn**: 5.41
- **Average Latency / Turn**: 297.76 ms

## Case Breakdown

| ID | Category | Passed | Tool Calls | Latency (ms) | Notes |
|---|---|---|---:|---:|---|
| intent_1 | intent | PASS | 8 | 796.87 | - |
| intent_2 | intent | PASS | 5 | 358.36 | - |
| intent_3 | intent | PASS | 14 | 465.7 | - |
| intent_4 | intent | PASS | 0 | 82.24 | - |
| intent_5 | intent | PASS | 14 | 516.41 | - |
| intent_6 | intent | PASS | 6 | 292.27 | - |
| intent_7 | intent | PASS | 4 | 345.7 | - |
| intent_8 | intent | PASS | 4 | 272.7 | - |
| intent_9 | intent | PASS | 0 | 81.34 | - |
| intent_10 | intent | PASS | 1 | 117.14 | - |
| intent_11 | intent | PASS | 1 | 117.23 | - |
| intent_12 | intent | PASS | 14 | 433.61 | - |
| intent_13 | intent | PASS | 9 | 353.35 | - |
| intent_14 | intent | PASS | 4 | 297.96 | - |
| intent_15 | intent | PASS | 10 | 403.13 | - |
| intent_16 | intent | PASS | 0 | 97.54 | - |
| intent_17 | intent | PASS | 6 | 315.48 | - |
| intent_18 | intent | PASS | 1 | 149.03 | - |
| intent_19 | intent | PASS | 14 | 616.49 | - |
| intent_20 | intent | PASS | 10 | 512.27 | - |
| intent_21 | intent | PASS | 4 | 339.3 | - |
| intent_22 | intent | PASS | 4 | 267.9 | - |
| intent_23 | intent | PASS | 0 | 86.18 | - |
| intent_24 | intent | PASS | 2 | 182.97 | - |
| intent_25 | intent | PASS | 1 | 134.03 | - |
| intent_26 | intent | PASS | 14 | 471.01 | - |
| intent_27 | intent | PASS | 10 | 392.73 | - |
| intent_28 | intent | PASS | 6 | 392.06 | - |
| intent_29 | intent | PASS | 11 | 475.4 | - |
| intent_30 | intent | PASS | 0 | 84.28 | - |
| intent_31 | intent | PASS | 4 | 234.67 | - |
| intent_32 | intent | PASS | 1 | 136.79 | - |
| intent_33 | intent | PASS | 14 | 478.38 | - |
| intent_34 | intent | PASS | 10 | 431.36 | - |
| intent_35 | intent | PASS | 4 | 304.32 | - |
| intent_36 | intent | PASS | 4 | 252.45 | - |
| intent_37 | intent | PASS | 0 | 84.13 | - |
| intent_38 | intent | PASS | 2 | 158.06 | - |
| intent_39 | intent | PASS | 1 | 114.06 | - |
| intent_40 | intent | PASS | 14 | 420.6 | - |
| multiturn_make_it_two | multi_turn | PASS | 8 | 918.35 | - |
| multiturn_dish_replacement | multi_turn | PASS | 10 | 713.03 | - |
| invalid_confirmation_id | security | PASS | 0 | 0.0 | - |
| expired_confirmation_id | security | PASS | 0 | 0.0 | - |
| user_isolation_confirmation | security | PASS | 0 | 0.0 | - |