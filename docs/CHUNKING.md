# Can a passage contain the right words and still lose the answer?

A policy may give each severity level a different deadline. If a passage contains “Sev-1” but cuts off the deadline below it, a short reference hint can match even though the passage is incomplete.

## Reproduce in a clean checkout

Run both commands from the repository root with Python 3.11 or newer. The check uses the standard library and the project's own chunker. It reads local files only.

```sh
python -m eval.audit_snapshot
python -m unittest discover -s tests -p test_snapshot_audit.py
```

[Experiment code](../eval/audit_snapshot.py) · [Regression checks](../tests/test_snapshot_audit.py) · [Chunker](../app/ingestion/chunking.py) · [Playbook](../eval/corpus/incident_response_playbook.md)

## Method

1. Read the four Markdown documents in the [evaluation corpus](../eval/corpus) as text.
2. Compare a plain character window with the section-aware chunker, passing the filename as the document title. Sizes and overlap targets are in characters. The section-aware splitter respects boundaries and may produce different lengths.
3. Look for each of the 47 answerable questions’ reference hints within a single passage of the expected document. Ignore case, parentheses and whitespace variation.
4. Separately, check whether at least one passage contains each complete severity record, including all its indented fields. A record only counts once even if overlap repeats it.

| Splitter | Target / overlap | Total passages | Hints present | Complete severity records |
| --- | ---: | ---: | ---: | ---: |
| Fixed window | 500 / 75 | 19 | 47/47 | 2/4 |
| Section-aware | 300 / 45 | 45 | 47/47 | 2/4 |
| Section-aware | 500 / 0 | 28 | 47/47 | 4/4 |
| **Section-aware** | **500 / 75** | **28** | **47/47** | **4/4** |
| Section-aware | 800 / 120 | 23 | 47/47 | 4/4 |

**What this changes.** On this fixture, the default splitter kept two additional records intact at the cost of nine extra passages. Removing overlap at 500 characters made no difference to either check. The 800-character variant also kept all four records, so these results alone do not identify an optimal size.

**What remains unknown.** This is a boundary test, before embedding, retrieval or generation. It does not measure Recall@3, hallucinations or latency. A useful follow-up would reindex a held-out corpus for each configuration and compare retrieval, context length and answer quality under the same model settings.

## Check the response snapshot

The same command pairs the [earlier](../eval/results/first_fresh.jsonl) and [later](../eval/results/phase3_final.jsonl) runs by question ID. The mean dropped from 12.593 to 8.975 seconds, while 35 questions got faster and 33 got slower. The final run declined all 21 unsupported questions and none of the 47 answerable ones. The citation test checks the source filename, not whether the text supports each claim.

Read [the comparison](../eval/results/phase3_comparison.md) for hardware, cache conditions and the separate citation alignment checks. To run new model evaluations, follow [the development instructions](../README.md#development-and-tests).
