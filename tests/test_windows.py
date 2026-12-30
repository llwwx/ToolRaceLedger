import unittest
from itertools import combinations
from random import Random

from toolraceledger import audit


def op(i, start, end, write=False):
    return {"id": str(i), "start": start, "end": end, ("writes" if write else "reads"): ["db"]}


class Windows(unittest.TestCase):
    def test_dense_writers_count_all_pairs(self):
        n = 10000
        r = audit({"operations": [op(i, 0, 1, True) for i in range(n)]}, windows=True)
        self.assertEqual(r["conflict_count"], n * (n - 1) // 2)
        self.assertEqual(len(r["affected_operations"]), n)
        self.assertEqual(len(r["conflicts"]), 100)
        self.assertEqual(
            r["conflict_windows"],
            [dict(resource="db", start=0, end=1, peak_active=n, peak_writers=n)],
        )

    def test_touching_windows_merge_but_touching_operations_do_not_conflict(self):
        r = audit(
            {"operations": [op("r", 0, 3), op("a", 0, 1, True), op("b", 1, 2, True)]}, windows=True
        )
        self.assertEqual(r["conflict_count"], 2)
        self.assertEqual(
            r["conflict_windows"],
            [dict(resource="db", start=0, end=2, peak_active=2, peak_writers=1)],
        )

    def test_reads_alone_split_windows(self):
        ops = [
            op("a", -2, 5),
            op("b", -2, 5),
            op("s", -3, -2),
            op("x", -1, 0, True),
            op("y", 1, 2, True),
        ]
        r = audit({"operations": ops}, windows=True)
        self.assertEqual([(w["start"], w["end"]) for w in r["conflict_windows"]], [(-1, 0), (1, 2)])
        self.assertEqual(r["affected_operations"], ["a", "b", "x", "y"])

    def test_zero_and_no_writer(self):
        for ops in ([], [op(i, 0, 1) for i in range(200)]):
            r = audit({"operations": ops}, windows=True)
            self.assertEqual(r["conflict_windows"], [])
            self.assertEqual(r["affected_operations"], [])

    def test_compare_detail_order_and_affected_set_with_brute_force(self):
        rng = Random(88)
        for _ in range(16):
            ops = [
                op(i, t := rng.randrange(9), t + rng.randrange(1, 5), rng.choice([True, False]))
                for i in range(55)
            ]
            ordered = sorted(ops, key=lambda item: (item["start"], item["end"], item["id"]))
            pairs = [
                (a["id"], b["id"])
                for a, b in combinations(ordered, 2)
                if a["end"] > b["start"] and ("writes" in a or "writes" in b)
            ]
            rank = {o["id"]: i for i, o in enumerate(ordered)}
            pairs.sort(key=lambda pair: rank[pair[1]])
            r = audit({"operations": ops})
            self.assertEqual(r["conflict_count"], len(pairs))
            self.assertEqual(
                r["affected_operations"], sorted({opid for pair in pairs for opid in pair})
            )
            self.assertEqual([(x["first"], x["second"]) for x in r["conflicts"]], pairs[:100])
