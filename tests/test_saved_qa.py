"""Offline checks of saved QA selections. No model or tokenizer required."""
import hashlib
import json
from pathlib import Path
import unittest

from ergon_context import Index, Record

QA = Path(__file__).resolve().parents[1] / "benchmarks" / "qa"


class SavedQA(unittest.TestCase):
    def test_selections_and_denominators(self):
        raw = (QA / "qa-fixture.json").read_bytes()
        data = json.loads(raw)
        index = Index(Record(*record) for record in data["records"])
        expected = {}
        for qid, query, gold, required in data["cases"]:
            for mode, ranking in (("full", None), ("coverage_top5", "coverage-first"),
                                  ("bm25_top5", "bm25")):
                rows = index.all_records() if ranking is None else index.select(
                    query, ranking=ranking, top_k=5, max_bytes=100000)["records"]
                expected[qid, mode] = (gold, required, [r["id"] for r in rows])
        self.assertEqual(len(expected), 60)
        for protocol in ("deterministic", "model", "chatml"):
            with self.subTest(protocol=protocol):
                saved = json.loads((QA / f"qa-{protocol}-result.json").read_bytes())
                self.assertEqual(saved["fixture_sha256"], hashlib.sha256(raw).hexdigest())
                actual = {(r["id"], r["mode"]): (r["gold"], r["required_ids"], r["selected_ids"])
                          for r in saved["rows"]}
                self.assertEqual(len(actual), len(saved["rows"]))
                self.assertEqual(actual, expected)
                for mode, summary in saved["summary"].items():
                    rows = [r for r in saved["rows"] if r["mode"] == mode]
                    self.assertEqual(len(rows), 20)
                    self.assertEqual(sum(bool(r["required_ids"]) for r in rows), summary["answerable_count"])
                    for encoding, total in summary["prompt_tokens_total"].items():
                        self.assertEqual(sum(r["prompt_tokens"][encoding] for r in rows), total)
