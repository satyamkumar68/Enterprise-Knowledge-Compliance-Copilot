# First-time answer benchmark

December 20, 2026. The comparison uses [Phase 2](first_before.jsonl) and
[the final version with a fresh model session](first_fresh.jsonl).
Each JSON line records one question from [the golden set](../golden.jsonl).

| Backend metric | Phase 2 | Optimized |
| --- | ---: | ---: |
| Median first visible text | 11.936 s | 8.770 s |
| Median completion | 16.568 s | 11.352 s |
| Mean completion | 16.463 s | 12.593 s |
| p95 completion | 20.744 s | 20.356 s |
| Slowest completion | 22.750 s | 41.862 s |
| Median completion for 47 answerable questions | 16.894 s | 13.437 s |
| Median completion for 21 unsupported questions | 15.463 s | 8.809 s |
| Sum of 68 response times | 1119.50 s | 856.30 s |
| Answerable questions answered | 47/47 | 47/47 |
| Correct abstentions | 20/21 | 21/21 |
| Cited file and chunk hint hits | 45/47 | 45/47 |
| Normalized exact reference matches | 5/47 | 4/47 |
| Mean reference token F1 | 65.11% | 62.67% |

61 of 68 questions finished faster. IDs 1, 4, 5, 7, 15, 16 and 61 were slower.
The second reading restored answers to questions 7, 15 and 61 that the
first trial missed. That trial also failed the live override
test and was rejected. The final implementation passed the live test. The extra
reading can raise latency substantially. The p95 on answerable questions alone
rose from 21.205 to 24.463 seconds.

## Answer review

I checked the responses against the question asked and the policy text, accepting
short answers when the question only asks for a value. I counted a malformed
incident identifier as an error and evaluated citation matches separately.
On that rubric 46/47 supported answers were correct in both passes, for
66/68 correct decisions before and 67/68 after including abstentions.
This is a single reviewer assessment, not an independent accuracy certification.

- ID 34 rendered Sev-1 as Sev:1 before and Se.1 after. Both described the communications rule correctly.
- ID 45 previously invented a software approval rule. The optimized version abstained.
- ID 2 cites the right eight-hour rule. Parentheses in the document prevent a literal hint match.
- ID 15 answers 30 minutes correctly but the cited chunk lacks the deadline in both runs.
- ID 60 answers 60% correctly but also cites a superfluous chunk in the fresh run.
- Shorter phrasing reduces word overlap. For example ID 23 correctly returns 30 calendar days.

## Method and limits

The same CPU-only Intel i3-1215U ran qwen3:4b with nomic-embed-text, three
authorized chunks and the four sample documents in isolated PostgreSQL databases.
Each pass used all 68 questions in order and their specified principals.
The application bypassed answer caching and cleared the query embedding cache
before every request. Timings include retrieval and final validation. First
visible text is provisional and can change at validation. Browser rendering,
process startup and model loading are excluded.

Ollama stayed resident for Phase 2 and may have retained prompts from earlier
testing. Before the final comparison pass, Qwen was unloaded and reloaded.
Within-pass prefix reuse is intentional. A separate warm run
had an 8.908 s median. It is excluded from the headline improvement because it
followed another run of the same questions. These are single passes on one machine,
not predictions for an unrelated corpus.

To summarize stored results, run
`python eval/bench_first.py eval/results/first_fresh.jsonl --summary`.
For a new run against a seeded evaluation database, supply an unused output
filename without the summary flag.
