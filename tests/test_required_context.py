"""Regression coverage for cached payloads and required-plus-lexical selection."""
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from ergon_context import Index, InputError, Record, bytesize, load_jsonl, verify_record


class RequiredContextTests(unittest.TestCase):
    def setUp(self):
        self.required = Record("policy", "Authorized approval is mandatory.", "policy-v1")
        self.old = Record("policy-old", "No approval in the historical draft.", "archived")
        self.extra = Record("rollback", "SQLite rollback transaction recovery.", "guide")
        self.index = Index([self.required, self.old, self.extra])

    def test_required_records_precede_lexical_matches(self):
        result = self.index.select_with_required("SQLite rollback", ["policy", "policy-old"], top_k=1)
        self.assertEqual(result["status"], "selected")
        self.assertEqual(result["required_status"], "selected")
        self.assertEqual(result["optional_selected"], 1)
        self.assertEqual([r["id"] for r in result["records"]], ["policy", "policy-old", "rollback"])
        self.assertTrue(all(verify_record(r) for r in result["records"]))
        self.assertEqual(result["context_bytes"], bytesize(result["records"]))

    def test_no_context_if_any_required_record_missing(self):
        result = self.index.select_with_required("SQLite rollback", ["policy", "absent"])
        self.assertEqual(result["status"], "missing-required")
        self.assertEqual(result["optional_status"], "not-attempted")
        self.assertEqual(result["records"], [])

    def test_no_context_if_required_bundle_over_budget(self):
        result = self.index.select_with_required("SQLite", ["policy", "policy-old"],
            max_bytes=bytesize([self.required.as_dict()]))
        self.assertEqual(result["status"], "budget-exceeded")
        self.assertEqual(result["records"], [])

    def test_optional_budget_failure_retains_required(self):
        budget = bytesize([self.required.as_dict()])
        result = self.index.select_with_required("SQLite", ["policy"], max_bytes=budget)
        self.assertEqual(result["status"], "partial-budget")
        self.assertEqual(result["required_status"], "selected")
        self.assertEqual(result["optional_status"], "budget-exceeded")
        self.assertEqual(result["records"], [self.required.as_dict()])
        self.assertEqual(result["context_bytes"], budget)

    def test_optional_no_match_is_explicit(self):
        result = self.index.select_with_required("chemistry", ["policy"])
        self.assertEqual(result["status"], "selected")
        self.assertEqual(result["optional_status"], "no-match")
        self.assertEqual(result["records"], [self.required.as_dict()])

    def test_dedup_required_and_optional(self):
        result = self.index.select_with_required("approval", ["policy"], top_k=2)
        self.assertEqual([r["id"] for r in result["records"]], ["policy", "policy-old"])

    def test_optional_no_silent_lower_rank_substitution(self):
        records = [self.required, Record("a", "distinct keyword " + "x" * 800), Record("b", "keyword")]
        index = Index(records)
        budget = bytesize([self.required.as_dict(), records[2].as_dict()])
        result = index.select_with_required("distinct keyword", ["policy"], max_bytes=budget)
        self.assertEqual(result["records"], [self.required.as_dict()])
        self.assertEqual(result["skipped_for_budget"], ["a"])

    def test_invalid_huge_integer_coverage(self):
        for select in (lambda: self.index.select("SQLite", min_coverage=10**10000),
                       lambda: self.index.select_with_required("SQLite", ["policy"],
                           min_coverage=10**10000)):
            with self.assertRaises(InputError):
                select()

    def test_cached_payloads_are_copies(self):
        original = self.index.select(record_id="policy")["records"][0]
        changed = self.index.all_records()
        changed[0]["text"] = "tampered"
        original["text"] = "tampered"
        self.assertEqual(self.index.select_ids(["policy"])["records"], [self.required.as_dict()])
        self.assertTrue(all(verify_record(r) for r in self.index.all_records()))

    def test_retrieval_does_not_rehash(self):
        with patch("ergon_context.hashlib.sha256", wraps=hashlib.sha256) as digest:
            self.index.select("approval")
            self.index.select_ids(["policy", "policy-old"])
            self.index.select_with_required("SQLite", ["policy"])
            self.index.all_records()
            self.assertEqual(digest.call_count, 0)

    def test_exact_serialized_corpus_boundary(self):
        records = [self.required, self.old]
        budget = bytesize([r.as_dict() for r in records])
        with patch("ergon_context.MAX_CORPUS_BYTES", budget):
            self.assertEqual(Index(records).size, 2)
        with patch("ergon_context.MAX_CORPUS_BYTES", budget - 1):
            with self.assertRaises(InputError):
                Index(records)

    def test_source_separate_limit_and_surrogates(self):
        with self.assertRaises(InputError):
            Record("a", "text", "x" * 4097)
        with self.assertRaises(InputError):
            Record("a", "text", "\ud800")

    def test_modified_file_during_open_rejected(self):
        import os
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "corpus"
            path.write_text('{"id":"a","text":"first"}')
            real_open = os.open
            def swap_and_open(*args, **kwargs):
                # Both files are local synthetic test data; change inode after lstat.
                path.rename(path.with_suffix(".bak"))
                path.write_text('{"id":"b","text":"second"}')
                return real_open(*args, **kwargs)
            with patch("os.open", side_effect=swap_and_open):
                with self.assertRaises(InputError):
                    load_jsonl(path)

    def test_cli_required_and_optional(self):
        p = subprocess.run([sys.executable, "-m", "ergon_context", "examples/records.jsonl",
            "--query", "SQLite rollback", "--require-id", "privacy", "--top-k", "1"],
            capture_output=True, text=True)
        self.assertEqual(p.returncode, 0)
        self.assertEqual([r["id"] for r in json.loads(p.stdout)["records"]], ["privacy", "database"])

    def test_cli_partial_status_is_nonzero_and_preserves_required(self):
        p = subprocess.run([sys.executable, "-m", "ergon_context", "examples/records.jsonl",
            "--query", "SQLite rollback", "--require-id", "privacy", "--max-bytes",
            str(bytesize(load_jsonl("examples/records.jsonl").select_ids(["privacy"])["records"]))],
            capture_output=True, text=True)
        self.assertEqual(p.returncode, 3)
        result = json.loads(p.stdout)
        self.assertEqual(result["status"], "partial-budget")
        self.assertEqual([r["id"] for r in result["records"]], ["privacy"])

    def test_require_id_without_query_is_invalid(self):
        p = subprocess.run([sys.executable, "-m", "ergon_context", "examples/records.jsonl",
            "--id", "backup", "--require-id", "privacy"], capture_output=True, text=True)
        self.assertEqual(p.returncode, 2)
        self.assertEqual(json.loads(p.stderr)["status"], "invalid-input")
