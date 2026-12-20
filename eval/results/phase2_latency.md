# Phase 2 streaming measurements

December 20, 2026. Local Ollama qwen3:4b, nomic-embed-text and PostgreSQL with pgvector.
Each version ran in a fresh Python process against a separate temporary database
seeded from the same four evaluation documents. The models were warmed before timing.
Ollama remained running between experiments, so its internal prompt cache was uncontrolled.
These are backend times from starting stream_answer through the validated done event,
including authorized retrieval, excluding browser and network overhead.

## Total seconds per golden question

| ID and topic | Phase 1 first | Phase 2 first | Phase 1 repeat | Phase 2 repeat | Phase 2 warm bypass |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 Database approval | 7.136 | 21.841 | 6.599 | 0.009 | 8.457 |
| 15 Sev-1 response | 23.361 | 22.374 | 6.455 | 0.007 | 6.015 |
| 29 Paper disposal | 20.736 | 15.891 | 7.097 | 0.007 | 5.527 |
| 5 Password rotation | 19.008 | 19.366 | 5.383 | 0.009 | 5.837 |
| **Median of four answerable cases** | **19.872** | **20.604** | **6.527** | **0.008** | **5.926** |
| 50 Ubuntu version (abstained) | 14.997 | 14.356 | 5.092 | 5.303 | 5.654 |

The median times to first answer text for the four answerable cases were
14.958, 14.578, 1.187, 0.008 and 1.200 seconds respectively.
The first database approval query had been used in earlier Phase 1 testing.
Its unusually fast baseline may reflect Ollama prompt reuse. This small sample
does not establish a general improvement on new questions.

## Method and correctness

Run IDs 1, 15, 29, 5 and 50 in order twice with their golden principals,
standard profile and top_k=3. For Phase 2 run a third pass with use_cache=False.
The warm bypass still benefits from the embedding cache and Ollama model state.
Compare the text and cited chunk to the sample policies. All four Phase 2 answers
matched the expected facts and cited the same chunks on all passes. Both versions
abstained on ID 50. The Phase 1 repeat of ID 29 added an unsupported 30-day
deadline from a neighboring rule. Phase 2 did not reproduce that error in these runs.

Only validated non-abstentions enter the in-memory answer cache. It holds at most
128 responses per process for five minutes. Each request repeats authorized
retrieval and validation. Changes to principal, question, resolved model,
ordered chunk identity, filename or evidence text prevent reuse.
