"""Run one uncached pass over the complete golden set against a seeded DB."""
import json
from statistics import median, mean
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from eval.run_eval import load_golden_dataset, matches_evidence, reference_scores
from app.generation.answer import stream_answer
from app.ingestion.embeddings import clear_embedding_cache


def measure(row):
    clear_embedding_cache()
    start = time.perf_counter()
    first = None
    retrieval = None
    for event in stream_answer(row["question"], row["role_required"], top_k=3,
                               model_profile="standard", use_cache=False):
        elapsed = time.perf_counter() - start
        if event["event"] == "start":
            retrieval = elapsed
        elif event["event"] == "token" and first is None:
            first = elapsed
        elif event["event"] == "error":
            raise RuntimeError(event["error"])
        elif event["event"] == "done":
            answer = event["clean_answer"]
            result = dict(id=row["id"], model=event["model"], answer=answer,
                          abstained=event["abstained"], retrieval=round(retrieval, 4),
                          first=round(first, 4), total=round(elapsed, 4),
                          citations=[[s["filename"], s["chunk_index"]] for s in event["sources"]])
            if row["answerable"]:
                exact, f1 = reference_scores(answer if not event["abstained"] else "", row["expected_answer"])
                # Retain the original literal metric for historical comparisons.
                hit = any(matches_evidence(s, row["source_doc"], row["source_chunk_hint"], literal=True)
                          for s in event["sources"])
                result["normalized_evidence"] = any(
                    matches_evidence(s, row["source_doc"], row["source_chunk_hint"])
                    for s in event["sources"]
                )
                result.update(exact=exact, f1=round(f1, 5), evidence=hit)
            return result
    raise RuntimeError("Missing done event")


def summarize(results):
    rows = load_golden_dataset()
    if [r["id"] for r in results] != [r["id"] for r in rows]:
        raise ValueError("Expected a complete pass in golden set order")
    supported = [r for r, row in zip(results, rows) if row["answerable"]]
    unsupported = [r for r, row in zip(results, rows) if not row["answerable"]]
    for label, subset in [("all", results), ("answerable", supported), ("unanswerable", unsupported)]:
        print(label, "count", len(subset), "abstentions", sum(r["abstained"] for r in subset))
        for metric in ["first", "total"]:
            values = sorted(r[metric] for r in subset)
            print(metric, "median", round(median(values), 3), "mean", round(mean(values), 3),
                  "p95", values[int(len(values) * .95)])
    print("Reference exact hits", sum(r["exact"] for r in supported),
          "token F1", round(mean(r["f1"] for r in supported), 4),
          "evidence hits", sum(r["evidence"] for r in supported))


if __name__ == "__main__":
    rows = load_golden_dataset()
    out = Path(sys.argv[1])
    if len(sys.argv) == 3 and sys.argv[2] == "--summary":
        summarize([json.loads(line) for line in out.read_text(encoding="utf8").splitlines()])
        sys.exit()
    results = []
    with out.open("x", encoding="utf8") as f:
        for row in rows:
            result = measure(row)
            results.append(result)
            print(json.dumps(result), file=f, flush=True)
            print(result["id"], result["total"], flush=True)
    summarize(results)
