import os,unittest
os.environ.setdefault("DATABASE_URL","unused")
from server import deadlines,severities

class TestPolicies(unittest.TestCase):
    def test_comparison(self):
        q="Compare Sev-0 and Sev-1 response deadlines"
        rows=[{"passage":f"**Sev-{n} (Incident)**: Initial Response SLA: {m} minutes."} for n,m in [(1,30),(0,15)]]
        self.assertEqual(severities(q),["0","1"])
        self.assertEqual(deadlines(q,rows),"Initial response deadlines\nSev-0: 15 minutes [2]\nSev-1: 30 minutes [1]")
        self.assertIsNone(deadlines(q,rows[:1]))
        self.assertIsNone(deadlines("Compare Sev-0 response vs update cadence",rows))
