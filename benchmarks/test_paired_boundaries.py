"""Offline boundary checks for Daniel's optional report, without Memora."""
from pathlib import Path
import tempfile
import unittest
import memora_paired_report as report


class Boundaries(unittest.TestCase):
    def test_existing_output(self):
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder) / "before.jsonl"
            p.write_text("sentinel")
            with self.assertRaises(FileExistsError):
                report.dump(p, [])
            self.assertEqual(p.read_text(), "sentinel")

    def test_numeric_source(self):
        row = {"id": "q", "expected": ["1"], "methods": {"m": {"retrieved": [1]}}}
        with self.assertRaises(ValueError):
            report.inputs({"rows": [row]}, "m")

    def test_unsafe_label(self):
        row = {"id": "x|y", "expected": [], "methods": {"m": {"retrieved": []}}}
        with self.assertRaises(ValueError):
            report.inputs({"rows": [row]}, "m")

    def test_duplicate_key(self):
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder) / "input"
            p.write_text('{"rows":[],"rows":[]}')
            with self.assertRaisesRegex(ValueError, "duplicate JSON key"):
                report.read_snapshot(p)

    def test_linked_destination(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)
            (path / "target").mkdir()
            (path / "link").symlink_to(path / "target")
            with self.assertRaises(OSError):
                report.export(path / "link", [], [])
            self.assertFalse(list((path / "target").iterdir()))

    def test_unranked(self):
        with self.assertRaisesRegex(ValueError, "unranked"):
            report.inputs({"rows": []}, "full_corpus")

    def test_unknown_method_names_the_ranked_choices(self):
        methods = {"b": {"retrieved": []}, "a": {"retrieved": []}, "full_corpus": {}, "x|y": {}}
        row = {"id": "q", "expected": [], "methods": methods}
        with self.assertRaisesRegex(ValueError, "^unknown method z; available: a, b$"):
            report.inputs({"rows": [row]}, "z")
