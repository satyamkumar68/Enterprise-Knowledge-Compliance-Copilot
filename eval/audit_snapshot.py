"""Offline check of the published RAG snapshot. Run python -m eval.audit_snapshot."""

import json
import re
from pathlib import Path
from statistics import mean

from app.ingestion.chunking import chunk_text

HERE = Path(__file__).resolve().parent


def read_rows(path):
    records = [json.loads(line) for line in (HERE / path).read_text(encoding="utf-8").splitlines() if line.strip()]
    rows = {row["id"]: row for row in records}
    if len(rows) != len(records):
        raise ValueError(f"Duplicate question IDs in {path}")
    return rows


def normalize(text):
    return " ".join(re.sub(r"[()]", " ", text.casefold()).split())


def boundaries(gold, size=500, overlap=75, fixed=False):
    """Count hints contained in a single passage, before embedding or ranking."""
    docs = {}
    for file in sorted((HERE / "corpus").glob("*.md")):
        text = file.read_text(encoding="utf-8")
        if fixed:
            parts = []
            for pos in range(0, len(text), size - overlap):
                parts.append(text[pos:pos + size])
                if pos + size >= len(text):
                    break
        else:
            parts = chunk_text(text, chunk_size=size, overlap=overlap, document_title=file.name)
        docs[file.name] = [normalize(part) for part in parts]
    missed = []
    for key, row in gold.items():
        if row["answerable"]:
            hint = normalize(row["source_chunk_hint"])
            if not hint:
                raise ValueError(f"Missing hint for {key}")
            if not any(hint in part for part in docs[row["source_doc"]]):
                missed.append(key)
    # Test a stronger requirement than a short hint: does one passage
    # retain the whole severity record, including its timing fields?
    name = "incident_response_playbook.md"
    raw = (HERE / "corpus" / name).read_text(encoding="utf-8")
    records = re.findall(r"(?m)^- \*\*Sev-\d[^\n]*(?:\n[ \t]+-[^\n]*)+", raw)
    if len(records) != 4:
        raise ValueError("Expected four incident severity records")
    intact = sum(any(normalize(record) in part for part in docs[name]) for record in records)
    return sum(map(len, docs.values())), missed, intact


def audit():
    gold = read_rows("golden.jsonl")
    before = read_rows("results/first_fresh.jsonl")
    after = read_rows("results/phase3_final.jsonl")
    if before.keys() != gold.keys() or after.keys() != gold.keys():
        raise ValueError("Mismatched question IDs")
    for key, row in after.items():
        if row["total"] < 0 or not row["answer"].strip():
            raise ValueError(f"Invalid response {key}")
        if not row["abstained"] and not row["citations"]:
            raise ValueError(f"Missing citation {key}")
    old, new = [mean(row["total"] for row in run.values()) for run in (before, after)]
    unknown = [k for k, q in gold.items() if not q["answerable"]]
    n = len(gold) - len(unknown)
    print(f"{len(gold)} paired questions. Mean seconds: {old:.3f} -> {new:.3f} ({(1-new/old)*100:.1f}% lower)")
    print("Faster:", sum(after[k]["total"] < before[k]["total"] for k in gold))
    print("Slower:", sum(after[k]["total"] > before[k]["total"] for k in gold))
    print("Correct abstentions:", sum(after[k]["abstained"] for k in unknown), "/", len(unknown))
    print("Unexpected abstentions:", sum(after[k]["abstained"] for k in gold if k not in unknown))
    for size, overlap, fixed in [(500,75,True), (300,45,False), (500,0,False), (500,75,False), (800,120,False)]:
        count, misses, intact = boundaries(gold, size, overlap, fixed)
        print("fixed" if fixed else "section", size, overlap, count, f"{n-len(misses)}/{n}", f"{intact}/4 intact")


if __name__ == "__main__":
    audit()