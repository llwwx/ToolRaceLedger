import json
import unittest
from pathlib import Path

from toolraceledger import audit


def f(name):
    return json.loads(Path("examples/" + name + ".json").read_text(encoding="utf-8"))


class Test(unittest.TestCase):
    def test_safe(self):
        self.assertTrue(audit(f("safe"))["pass"])

    def test_broken(self):
        r = audit(f("broken"))
        self.assertEqual(r["conflict_count"], 3)
        self.assertFalse(r["pass"])

    def test_read_read(self):
        b = f("broken")
        b["operations"] = b["operations"][:2]
        for x in b["operations"]:
            x["writes"] = []
            x["reads"] = ["file:A"]
            x["after"] = []
        self.assertTrue(audit(b)["pass"])

    def test_cycle(self):
        b = f("safe")
        b["operations"][0]["after"] = ["b"]
        self.assertIn("cycle", [x["type"] for x in audit(b)["dependency_issues"]])

    def test_no_resources(self):
        b = f("safe")
        b["operations"][0]["writes"] = []
        with self.assertRaises(ValueError):
            audit(b)

    def test_duplicate(self):
        b = f("safe")
        b["operations"].append(b["operations"][0])
        with self.assertRaises(ValueError):
            audit(b)
