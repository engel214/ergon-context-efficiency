"""Optional integration tests: python -m unittest discover -s benchmarks -p 'test_memora_paired_report.py'."""
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "benchmarks/memora_paired_report.py"
FIXTURE = ROOT / "benchmarks/challenge-bytes.json"


@unittest.skipUnless(importlib.util.find_spec("memora_checks"), "install optional memora-checks==0.1.10")
class PairedReportTests(unittest.TestCase):
    def run_report(self, *args):
        return subprocess.run([sys.executable, str(SCRIPT), *map(str, args)], capture_output=True, text=True)

    def test_no_negative_queries(self):
        data = json.loads(FIXTURE.read_text())
        data["rows"] = [row for row in data["rows"] if row["expected"]]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "answerable.json"
            path.write_text(json.dumps(data))
            result = self.run_report(path)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("correct abstentions (0 negative queries): N/A", result.stdout)
            self.assertNotIn("0/0", result.stdout)

    def test_published_snapshot_and_cli_exit(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = self.run_report(FIXTURE, "--jsonl-dir", tmp)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("recall@3 (26 answerable queries): 0.9808 -> 0.8654", r.stdout)
            self.assertIn("correct abstentions (6 negative queries): 4/6 -> 6/6", r.stdout)
            for row in ("q14", "q23", "q24", "q25", "q26", "n04", "n06"):
                self.assertIn(f"| {row} |", r.stdout)
            cli = subprocess.run([sys.executable, "-m", "memora_checks", str(Path(tmp)/"before.jsonl"), str(Path(tmp)/"after.jsonl"), "--k", "3"], capture_output=True, text=True)
            self.assertEqual(cli.returncode, 1, cli.stderr)

    def test_duplicate_ids_fail_and_nonempty_output_is_not_overwritten(self):
        data = json.loads(FIXTURE.read_text())
        data["rows"][1]["id"] = data["rows"][0]["id"]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"input.json"
            path.write_text(json.dumps(data))
            r = self.run_report(path)
            self.assertEqual(r.returncode, 2)
            self.assertIn("repeats an id", r.stderr)
            r = self.run_report(FIXTURE, "--jsonl-dir", tmp)
            self.assertEqual(r.returncode, 2)
            self.assertIn("existing empty directory", r.stderr)
            self.assertFalse((Path(tmp)/"before.jsonl").exists())

    def test_only_negative_queries_are_reported_without_mean_recall(self):
        data = json.loads(FIXTURE.read_text())
        data["rows"] = [r for r in data["rows"] if not r["expected"]]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"input.json"
            path.write_text(json.dumps(data))
            r = self.run_report(path)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("(0 answerable queries): None -> None", r.stdout)
            self.assertIn("correct abstentions (6 negative queries): 4/6 -> 6/6", r.stdout)


if __name__ == "__main__":
    unittest.main()
