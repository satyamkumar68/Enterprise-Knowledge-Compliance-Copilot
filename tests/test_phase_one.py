import json
from unittest.mock import patch

import pytest

from app.generation import answer
from app.retrieval import retriever
from eval import run_eval

CHUNK = {
    "document_id": 1, "chunk_index": 0, "metadata": {"source": "access.md"},
    "content": "Manager approval is required within 30 days.", "distance": 0.1,
}


def run_stream(lines):
    with patch.object(answer, "retrieve_chunks", return_value=[CHUNK]), \
            patch.object(answer, "stream_ollama") as stream:
        stream.return_value.__enter__.return_value.iter_lines.return_value = lines
        return list(answer.stream_answer("When?", "employee", use_cache=False))


@pytest.mark.parametrize("ids, text, abstain", [
    ([], "Manager approval is required.", True),
    ([0], "Manager approval is required.", True),
    ([1, 9], "Manager approval is required.", True),
    ([1], "Manager approval within 60 days.", True),
    ([1], "Cats like milk.", True),
    ([1, 1], "Manager approval within 30 days.", False),
])
def test_stream_and_sync_share_validation(ids, text, abstain):
    content = json.dumps({"answer": text, "abstained": False, "source_ids": ids})
    message = {"message": {"content": content}, "done": True}
    with patch.object(answer, "retrieve_chunks", return_value=[CHUNK]), \
            patch.object(answer, "post_ollama") as post:
        post.return_value.json.return_value = message
        sync = answer.generate_answer("When?", "employee", top_k=3, use_cache=False)
    assert sync["abstained"] is abstain
    assert run_stream([json.dumps(message)])[-1] == {"event": "done", **sync}


@pytest.mark.parametrize("tail", [
    [], ["broken"], ['{"error":"inference failed"}'],
    ['{"done":true,"done_reason":"length"}'], ['{"done":true}'],
])
def test_stream_fails_closed_after_partial_output(tail):
    prefix = json.dumps({"message": {"content": '{"answer":"Partial'}})
    events = run_stream([prefix, *tail])
    assert [event["event"] for event in events] == ["start", "token", "error"]


@pytest.mark.parametrize("mode", ["hybrid", "keyword_only"])
def test_filter_precedes_final_limit(mode):
    with patch.object(retriever, "get_connection") as connect, \
            patch.object(retriever, "create_embedding", return_value=[0.1]), \
            patch.object(retriever, "_schedule_audit"):
        cursor = connect.return_value.__enter__.return_value.cursor.return_value.__enter__.return_value
        retriever.retrieve_chunks("manager", "employee", top_k=3, search_mode=mode,
                                  max_distance=0.42, rewrite=False, rerank=False)
        sql, params = cursor.execute.call_args.args
        assert sql.count("%s") == len(params)
        assert 0 < sql.rfind("<= %s") < sql.rfind("LIMIT %s")
        assert params[-2:] == (0.42, 3)


def test_eval_counts_incomplete_answer_wrong_source_and_abstention():
    row = {"question": "Who?", "expected_answer": "Manager and Security",
           "source_doc": "access.md", "source_chunk_hint": "Manager"}
    responses = [
        {"clean_answer": "Manager", "sources": [{**CHUNK, "metadata": {"source": "wrong.md"}}]},
        {"abstained": True},
        {"clean_answer": "Manager and Security.", "sources": [CHUNK]},
    ]
    with patch.object(run_eval, "evaluate_stream", side_effect=responses):
        result = run_eval.evaluate_generation_and_abstention([], [row] * 3)
    assert result["reference_exact_match_pct"] == 33.33
    assert result["reference_token_f1_pct"] == 50
    assert result["citation_evidence_hit_pct"] == 33.33
