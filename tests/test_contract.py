"""Exercise the checkout as users do and compare both controls with their reports."""

import io
import json
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr
from itertools import combinations
from pathlib import Path
from random import Random

from toolraceledger import audit, main

ROOT = Path(__file__).resolve().parents[1]


def load(name):
    return json.loads((ROOT / "examples" / (name + ".json")).read_text(encoding="utf8"))


def run_cli(*args):
    return subprocess.run(
        [sys.executable, *args],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=90,
    )


class TestContract(unittest.TestCase):
    def test_direct_and_module_version(self):
        for command in (["toolraceledger.py"], ["-m", "toolraceledger"]):
            p = run_cli(*command, "--version")
            self.assertEqual((p.returncode, p.stdout.strip()), (0, "toolraceledger 0.2.1"))

    def test_cli_and_saved_reports(self):
        cases = [
            (
                ["examples/safe.json"],
                "safe-report",
                0,
                "PASS  operations=3  conflicts=0  dependency_issues=0",
            ),
            (
                ["examples/broken.json"],
                "broken-report",
                1,
                "REVIEW  operations=3  conflicts=3  dependency_issues=1",
            ),
        ]
        for arguments, report_name, code, summary in cases:
            with self.subTest(arguments=arguments):
                obj = run_cli("-m", "toolraceledger", *arguments, "--json")
                self.assertEqual(obj.returncode, code, obj.stderr)
                got, expected = json.loads(obj.stdout), load(report_name)

                self.assertEqual(got, expected)
                report = run_cli("toolraceledger.py", *arguments, "--summary")
                self.assertEqual(report.returncode, code, report.stderr)
                self.assertEqual(report.stdout.strip(), summary)
                for suffix in ("", ".zh-CN"):
                    self.assertIn(
                        summary, (ROOT / f"assets/demo{suffix}.svg").read_text(encoding="utf8")
                    )

    def test_ambiguous_output_mode(self):
        p = run_cli("-m", "toolraceledger", *["examples/safe.json"], "--summary", "--json")
        self.assertEqual(p.returncode, 2)
        self.assertIn("--summary", p.stderr)

    def test_invalid_input_never_looks_like_a_finding(self):
        valid = (ROOT / "examples" / "safe.json").read_text(encoding="utf8").lstrip()
        extra = [
            '"x":1,"x":2',
            '"x":NaN',
            '"x":Infinity',
            '"x":-Infinity',
            '"x":1e999',
            '"x":{"k":1,"k":2}',
        ]
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "bad.json"
            for payload in (
                "{",
                "{}",
                "null",
                "[]",
                "true",
                *("{" + s + "," + valid[1:] for s in extra),
            ):
                with self.subTest(payload=payload[:30]), redirect_stderr(io.StringIO()) as err:
                    path.write_text(payload, encoding="utf8")
                    self.assertEqual(main([str(path)]), 2)
                    self.assertIn("error:", err.getvalue())
            with path.open("wb") as f:
                f.truncate(16_000_001)
            with redirect_stderr(io.StringIO()) as err:
                self.assertEqual(main([str(path)]), 2)
            self.assertIn("16 MB", err.getvalue())
            self.assertEqual(
                run_cli("-m", "toolraceledger", str(path.with_name("absent.json"))).returncode, 2
            )

    def test_determinism_and_input_ownership(self):
        for name in ("safe", "broken"):
            b = load(name)
            first = audit(b)
            self.assertEqual(b, load(name))
            self.assertEqual(audit(b), first)
            self.assertEqual(first, load(name + "-report"))


class TestSweep(unittest.TestCase):
    def test_compare_against_pairwise_reference(self):
        rng = Random(42)
        for n in (0, 1, 5, 27):
            ops = []
            for k in range(n):
                start = rng.randrange(6)
                key = rng.choice(("reads", "writes"))
                ops.append(
                    {
                        "id": str(k),
                        "start": start,
                        "end": start + rng.randrange(1, 4),
                        key: ["a", "b", "a"],
                    }
                )
            expected = sum(
                2
                for a, b in combinations(ops, 2)
                if max(a["start"], b["start"]) < min(a["end"], b["end"])
                and ("writes" in a or "writes" in b)
            )
            r = audit({"operations": ops})
            self.assertEqual(r["conflict_count"], expected)
            self.assertEqual(sum(x["conflicts"] for x in r["hotspots"]), expected)

    def test_predecessor_order_is_deterministic(self):
        b = load("safe")
        b["operations"][1]["after"] = ["c", "a", "a"]
        b["operations"][1]["start"] = 1
        self.assertEqual([x["first"] for x in audit(b)["dependency_issues"]], ["a", "c"])

    def test_invalid_operations_and_limit(self):
        for patch in (
            {"after": ["missing"]},
            {"writes": [1]},
            {"reads": "a"},
            {"start": True},
            {"end": float("inf")},
            {"end": 0},
        ):
            b = load("safe")
            b["operations"][0].update(patch)
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                audit(b)
        ops = [{"id": str(i), "start": i, "end": i + 1, "writes": ["x"]} for i in range(10000)]
        self.assertTrue(audit({"operations": ops})["pass"])
        with self.assertRaises(ValueError):
            audit({"operations": ops + [ops[0]]})

    def test_layered_interfaces(self):
        import io
        from contextlib import redirect_stdout

        from toolraceledger import main

        args = ["examples/safe.json"]
        with redirect_stdout(io.StringIO()) as stream:
            self.assertEqual(main(args), 0)
        self.assertTrue(json.loads(stream.getvalue())["pass"])
        with redirect_stdout(io.StringIO()) as stream:
            self.assertEqual(main([*args, "--summary"]), 0)
        self.assertTrue(stream.getvalue().startswith("PASS  "))

    def test_json_fraction_is_finite(self):
        from toolraceledger import _read_json

        self.assertEqual(_read_json('{"value": 1.25}')["value"], 1.25)
