import json
import unittest
from pathlib import Path

from toolraceledger import audit


class V02(unittest.TestCase):
    def test_hotspots(self):
        r = audit(json.loads(Path("examples/broken.json").read_text(encoding="utf-8")))
        self.assertEqual(r["hotspots"][0]["conflicts"], 3)
        self.assertEqual(len(r["affected_operations"]), 3)

    def test_count_not_truncated(self):
        ops = [{"id": str(i), "start": 0, "end": 1, "writes": ["x"]} for i in range(20)]
        r = audit({"operations": ops})
        self.assertEqual(r["conflict_count"], 190)
        self.assertEqual(len(r["conflicts"]), 100)
        self.assertEqual(r["hotspots"][0]["conflicts"], 190)

    def test_boundary(self):
        r = audit(
            {
                "operations": [
                    {"id": "a", "start": 0, "end": 1, "writes": ["x"]},
                    {"id": "b", "start": 1, "end": 2, "reads": ["x"]},
                ]
            }
        )
        self.assertEqual(r["hotspots"][0]["conflicts"], 0)
