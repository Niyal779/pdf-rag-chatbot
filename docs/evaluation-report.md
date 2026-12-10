# Retrieval evaluation report

Generated: 2026-12-10

## Summary

- Indexed chunks: 138
- Retrieval hit@5: 6/6
- Unsupported-query refusal checks: 2/2
- Overall: PASS

## Retrieval cases

| Question | Expected page(s) | Retrieved page(s) | Result |
| --- | --- | --- | --- |
| How does cross-validation work? | 25 | 25, 22, 20, 3 | PASS |
| What is the difference between regression and classification? | 16, 21 | 16, 21, 2, 34, 20 | PASS |
| How does gradient descent work? | 13 | 13, 22, 20, 12 | PASS |
| What is overfitting? | 17 | 5, 17, 46, 16, 27 | PASS |
| How does a decision tree split examples? | 33 | 33, 22, 29, 44 | PASS |
| How are classifiers evaluated with ROC curves? | 27 | 27, 39, 12, 22, 45 | PASS |

## Refusal checks

| Unsupported question | Refused |
| --- | --- |
| What is the capital of France? | PASS |
| Who wrote Hamlet? | PASS |

## Scope and limitations

This is a small curated BM25 retrieval spot-check against expected PDF pages. It checks whether at least one expected page appears in the top results and whether two unrelated questions are rejected by the topical-evidence gate. It does not evaluate Gemini answer accuracy, citation correctness inside generated prose, calculation reasoning based on book formulas, or broad question coverage.
