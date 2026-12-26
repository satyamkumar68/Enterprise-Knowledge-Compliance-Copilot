"""Regression checks for the published, fixed development corpus."""
from unittest import TestCase

from eval.audit_snapshot import boundaries, read_rows


class SnapshotAuditTests(TestCase):
    def test_default_chunks_keep_all_four_severity_records_intact(self):
        gold = read_rows("golden.jsonl")
        _, missed, intact = boundaries(gold)
        self.assertEqual(missed, [])
        self.assertEqual(intact, 4)

    def test_published_answers_and_abstentions(self):
        gold = read_rows("golden.jsonl")
        rows = read_rows("results/phase3_final.jsonl")
        self.assertEqual(rows.keys(), gold.keys())
        self.assertEqual(len(rows), 68)
        for key, row in rows.items():
            with self.subTest(question=key):
                self.assertEqual(row["abstained"], not gold[key]["answerable"])
                if not row["abstained"]:
                    self.assertTrue(row["citations"])
                    self.assertIn(gold[key]["source_doc"], [c[0] for c in row["citations"]])
