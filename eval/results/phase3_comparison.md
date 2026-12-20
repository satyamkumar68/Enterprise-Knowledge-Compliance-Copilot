# Phase 3 benchmark

December 20, 2026. The same 68 [golden questions](../golden.jsonl) ran in order with
the same principals. The baseline is the [prior fresh session](first_fresh.jsonl).
The [final run](phase3_final.jsonl) started after reloading Qwen. Both measurements
exclude model loading, browser rendering and network traffic to the browser.
They include fresh permission-filtered retrieval and final answer validation.
The answer cache was bypassed and the embedding cache cleared for every question.
Ollama could reuse prefixes within each pass. The CPU was an Intel Core i3-1215U,
using nomic-embed-text, Qwen 3 4B and an isolated pgvector database with the four
sample documents. Both versions returned at most three passages to generation.

## Speed

| Measure | Before | Phase 3 | Time saved |
| --- | ---: | ---: | ---: |
| Median first text | 8.770 s | 8.066 s | 8.0% |
| Median completion | 11.352 s | 9.713 s | 14.4% |
| Mean completion | 12.593 s | 8.975 s | 28.7% |
| 95th percentile | 20.356 s | 16.714 s | 17.9% |
| Slowest completion | 41.862 s | 17.914 s | 57.2% |
| Mean for answerable questions | 14.252 s | 9.072 s | 36.3% |
| Total for all 68 | 856.300 s | 610.311 s | 28.7% |

35 questions finished faster and 33 slower in this single comparison.
15 used direct extraction, including all seven target questions. The other
53 used Qwen. The timing differences include normal CPU variability.
First visible text on generated answers may be provisional.

### Seven previously slower questions

| ID | Subject | Before | Phase 3 | Time saved |
| --- | --- | ---: | ---: | ---: |
| 1 | Database access approval | 20.356 s | 2.592 s | 87.3% |
| 4 | Minimum password length | 17.138 s | 0.062 s | 99.6% |
| 5 | Password rotation | 8.848 s | 0.056 s | 99.4% |
| 7 | SMS authentication | 24.463 s | 0.083 s | 99.7% |
| 15 | Sev-1 initial response | 30.636 s | 0.064 s | 99.8% |
| 16 | Sev-2 initial response | 17.371 s | 0.073 s | 99.6% |
| 61 | CFO salary and retention incentive | 41.862 s | 0.065 s | 99.8% |
| | **Combined** | 160.674 s | 2.994 s | 98.1% |

## Accuracy and citations

| Measure | Before | Phase 3 |
| --- | ---: | ---: |
| Supported questions answered | 47/47 | 47/47 |
| Correct abstentions | 21/21 | 21/21 |
| Correct decisions on content review | 67/68 | 68/68 |
| Cited filename and literal chunk hint | 45/47 | 46/47 |
| Same check allowing parentheses and whitespace variation | 46/47 | 47/47 |
| Exact reference wording after normalization | 4/47 | 5/47 |
| Mean token F1 against reference text | 62.67% | 69.79% |

Review used the previous rubric. A response must answer the question with the
correct policy facts and intact identifiers. Short answers are acceptable for
single-value questions. Citation alignment is scored separately. This is a
single review on a known corpus used during development, not an independent
estimate for unseen data. Exact wording and token overlap are diagnostic.

- ID 34 now preserves both Sev-0 and Sev-1. The earlier answer rendered Sev-1 as Se.1.
- ID 15 cites the record containing Sev-1 and its 30-minute initial response SLA.
- ID 60 cites only the CTO compensation passage.
- ID 2 cites the correct eight-hour rule in both versions. The reference hint
  omits parentheses around break-glass access. It remains a miss under the original
  literal test. For the normalized baseline, I checked both original literal misses
  against the earlier passages. Only ID 2 is a punctuation mismatch.

## Reproduction and limitations

The [retrieval and access checks](phase3_final_retrieval.json) use the updated hint
matcher. The first Phase 3 trial identified delays on cadence and
classification questions and was superseded by the final run.
To summarize the stored final measurements, run
`python eval/bench_first.py eval/results/phase3_final.jsonl --summary`.
Use a new output filename without the summary flag to run against a seeded test
database. The new list boundaries apply when documents are indexed. For older
indexes the reader can link adjacent, overlapping passages returned together
from the same authorized document and section. Reindex affected documents for
consistent boundaries. No existing user documents were modified.
