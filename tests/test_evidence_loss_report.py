"""Offline checks for the informational evidence-loss report."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "benchmarks/evidence_loss_report.py"
CASES = ROOT / "benchmarks/paired-evidence-cases.json"
SNAPSHOT = ROOT / "benchmarks/challenge-bytes.json"


class EvidenceLossReport(unittest.TestCase):
    def report(self, *args):
        return subprocess.run([sys.executable, "-B", str(SCRIPT), *map(str, args)],
                              capture_output=True, text=True)

    def report_rows(self, rows, **extra):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "rows.json"
            path.write_text(json.dumps({"schema": "ergon-context-comparison/1", "top_k": 3, "rows": [
                {"id": i, "expected": e, "methods": {"before": {"retrieved": b}, "after": {"retrieved": a}}}
                for i, e, b, a in rows], **extra}))
            return self.report(path, "before", "after")

    def test_four_cases(self):
        r = self.report(CASES, "before", "after", "--before-commit", "b23ea33",
                        "--after-commit", "d6f7109", "--threshold", "0.5")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("commits: b23ea33 -> d6f7109\n", r.stdout)
        self.assertIn("k: 3; threshold: 0.5\n", r.stdout)
        self.assertIn("answerable queries: 4; with lost sources: 2; rank-only: 1; empty after: 1\n", r.stdout)
        self.assertEqual(r.stdout.splitlines()[-3:], [
            "| rank-only | - | a: 1 -> 2 | no |",
            "| partial-loss | b | b: 2 -> - | no |",
            "| empty-answerable | a | a: 1 -> - | yes |"])
        self.assertNotIn("| unchanged", r.stdout)

    def test_published_snapshot(self):
        r = self.report(SNAPSHOT)
        self.assertEqual(r.returncode, 0, r.stderr)
        table = [line.split(" | ") for line in r.stdout.splitlines() if line.startswith("| q")]
        self.assertEqual([c[0][2:] for c in table if c[1] != "-"], ["q14", "q23", "q24", "q25", "q26"])
        self.assertEqual([c[0][2:] for c in table if c[3].startswith("yes")], ["q23", "q26"])
        self.assertIn("commits: not recorded -> not recorded", r.stdout)
        self.assertIn("negative queries not assessed here: 6", r.stdout)

    def test_rank_beyond_k_gain_and_already_empty(self):
        r = self.report_rows([("past-k", ["a"], ["a", "x", "y"], ["x", "y", "z", "a"]),
                              ("gain", ["a"], ["x"], ["a"]),
                              ("still-empty", ["a"], [], []),
                              ("negative", [], ["x"], [])])
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.splitlines()[-3:], [
            "| past-k | a | a: 1 -> 4 | no |",
            "| gain | - | a: - -> 1 | no |",
            "| still-empty | - | - | yes, already empty |"])
        self.assertIn("rank-only: 0;", r.stdout)

    def test_no_change(self):
        r = self.report_rows([("same", ["a"], ["a"], ["a"])])
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("No expected source was lost", r.stdout)

    def test_invalid_input_exits_2(self):
        row = ("dup", ["a"], ["a"], ["a"])
        for r in (self.report_rows([row, row]), self.report_rows([row], fixture_sha256="x\n| y"),
                  self.report(CASES, "before", "missing"),
                  self.report(CASES, "before", "after", "--threshold", "2"),
                  self.report(CASES, "before", "after", "--before-commit", "main")):
            self.assertEqual(r.returncode, 2)
            self.assertEqual(r.stdout, "")


if __name__ == "__main__":
    unittest.main()
