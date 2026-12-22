"""Independent v0.6 audit cases; all filesystem tests use synthetic temporary data."""
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from ergon_context import Index, InputError, Record, bytesize, canonical, load_jsonl, __version__
from ergon_context.budget import fit_token_budget

HERE = Path(__file__).resolve().parents[1]


class StableReadTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.path = self.root / "corpus.jsonl"
        self.path.write_text('{"id":"a","text":"first"}', encoding="utf-8")

    def test_hardlink_is_refused(self):
        link = self.root / "linked.jsonl"
        os.link(self.path, link)
        for path in (link, self.path):
            with self.assertRaises(InputError):
                load_jsonl(path)
        with self.assertRaises(InputError):
            load_jsonl("linked.jsonl", root=self.root)

    def test_change_in_place_during_open(self):
        real_open = os.open
        def changed(*a, **kw):
            self.path.write_text('{"id":"a","text":"later"}', encoding="utf-8")
            # Force a timestamp change independent of filesystem clock granularity.
            ns = self.path.stat().st_mtime_ns
            os.utime(self.path, ns=(ns, ns + 2_000_000_000))
            return real_open(*a, **kw)
        with patch("os.open", side_effect=changed):
            with self.assertRaisesRegex(InputError, "^corpus changed during open$"):
                load_jsonl(self.path)

    def test_change_in_place_during_read(self):
        real_fdopen = os.fdopen
        path = self.path
        class Wrapper:
            def __init__(self, *args, **kwargs):
                self.handle = real_fdopen(*args, **kwargs)
            def __enter__(self):
                return self
            def __exit__(self, *args):
                self.handle.close()
            def fileno(self):
                return self.handle.fileno()
            def read(self, size):
                path.write_text('{"id":"a","text":"later"}', encoding="utf-8")
                ns = path.stat().st_mtime_ns
                os.utime(path, ns=(ns, ns + 2_000_000_000))
                return self.handle.read(size)
        with patch("os.fdopen", side_effect=Wrapper):
            with self.assertRaisesRegex(InputError, "^corpus changed during read$"):
                load_jsonl(self.path)

    def test_rooted_resolution(self):
        nested = self.root / "nested"
        nested.mkdir()
        corpus = nested / "corpus.jsonl"
        corpus.write_bytes(self.path.read_bytes())
        self.assertEqual(load_jsonl("nested/corpus.jsonl", root=self.root).size, 1)
        symlink = self.root / "alias"
        symlink.symlink_to(nested, target_is_directory=True)
        for path in ("alias/corpus.jsonl", "../corpus.jsonl", "./corpus.jsonl",
                     str(corpus), "nested//corpus.jsonl", "nested\\corpus.jsonl"):
            with self.subTest(path=path), self.assertRaises(InputError):
                load_jsonl(path, root=self.root)
        final = self.root / "symlink.jsonl"
        final.symlink_to(corpus)
        with self.assertRaises(InputError):
            load_jsonl("symlink.jsonl", root=self.root)

    def test_rooted_cli(self):
        result = subprocess.run([sys.executable, "-B", "-m", "ergon_context",
            "corpus.jsonl", "--root", str(self.root), "--id", "a"], cwd=HERE,
            capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_file_flags_required(self):
        # Simulate a platform lacking a required secure-opening capability.
        actual_hasattr = hasattr
        def flag_missing(obj, name):
            return False if obj is os and name == "O_NOFOLLOW" else actual_hasattr(obj, name)
        with patch("builtins.hasattr", side_effect=flag_missing):
            with self.assertRaisesRegex(InputError, "secure file open unsupported"):
                load_jsonl(self.path)


class EnvelopeTests(unittest.TestCase):
    def setUp(self):
        self.index = Index([Record("a", "approval required"), Record("b", "sqlite rollback"),
                            Record("c", "sqlite guide")])
        self.count = lambda text: len(text.encode("utf-8"))

    def test_bundle_omission_is_rejected_even_with_fixed_bytes(self):
        source = self.index.select_ids(["a", "b"])
        source["records"].pop()
        source["context_bytes"] = bytesize(source["records"])
        with self.assertRaises(InputError):
            fit_token_budget(source, 4096, self.count)

    def test_independent_expected_ids_reject_rewritten_metadata(self):
        source = self.index.select_ids(["a", "b"])
        source["records"].pop()
        source["required_ids"] = ["a"]
        source["context_bytes"] = bytesize(source["records"])
        # This internally consistent replacement is NOT authenticated automatically.
        self.assertFalse(fit_token_budget(source, 4096, self.count)["expected_required_ids_checked"])
        with self.assertRaises(InputError):
            fit_token_budget(source, 4096, self.count, expected_required_ids=["a", "b"])

    def test_legacy_bundle_migrates_with_explicit_expectation(self):
        source = self.index.select_ids(["a", "b"])
        source.pop("required_ids")
        with self.assertRaises(InputError):
            fit_token_budget(source, 4096, self.count)
        outcome = fit_token_budget(source, 4096, self.count, expected_required_ids=("a", "b"))
        self.assertTrue(outcome["expected_required_ids_checked"])
        self.assertEqual(outcome["required_ids"], ["a", "b"])

    def test_exact_metadata_and_failure_preserve_expected_id(self):
        for key, expected in (("a", "selected"), ("missing", "source-incomplete")):
            source = self.index.select(record_id=key)
            self.assertEqual(source["required_ids"], [key])
            result = fit_token_budget(source, 4096, self.count, expected_required_ids=[key])
            self.assertEqual(result["status"], expected)
            self.assertEqual(result["required_ids"], [key])
            self.assertEqual(result["required_count"], 1)
            self.assertEqual(result["retained_required_count"], int(key == "a"))

    def test_invalid_source_bytes_refused(self):
        for field, value in (("context_bytes", 2), ("max_context_bytes", 2),
                             ("context_bytes", True), ("max_context_bytes", 10_000_001)):
            source = self.index.select("sqlite")
            source[field] = value
            with self.subTest(field=field, value=value), self.assertRaises(InputError):
                fit_token_budget(source, 4096, self.count)

    def test_invalid_required_failure_metadata_refused(self):
        source = self.index.select_with_required("sqlite", ["missing"])
        source["required_status"] = "unrecognized"
        with self.assertRaises(InputError):
            fit_token_budget(source, 4096, self.count)
        source = self.index.select_with_required("sqlite", ["missing"])
        source["required_ids"] = ["../not-a-valid-id"]
        with self.assertRaises(InputError):
            fit_token_budget(source, 4096, self.count)

    def test_no_optional_match_survives_adapter(self):
        source = self.index.select_with_required("absent", ["a"])
        result = fit_token_budget(source, 4096, self.count, expected_required_ids=["a"],
                                  tokenizer_id="byte-surrogate-v1")
        self.assertEqual(result["source_optional_status"], "no-match")
        self.assertEqual(result["tokenizer_id"], "byte-surrogate-v1")
        self.assertEqual(result["context_bytes"], bytesize(result["records"]))
        self.assertEqual(result["source_context_bytes"], source["context_bytes"])

    def test_aggregate_limit_rejects_before_callback(self):
        source = self.index.select("sqlite")
        with patch("ergon_context.budget.MAX_CORPUS_BYTES", 10):
            def never(_):
                self.fail("invalid aggregate called tokenizer")
            with self.assertRaisesRegex(InputError, "selected record array exceeds byte limit"):
                fit_token_budget(source, 4096, never)

    def test_tokenizer_callback_mutation_does_not_change_snapshot(self):
        source = self.index.select_ids(["a", "b"])
        expected = [row.copy() for row in source["records"]]
        def mutate(text):
            source["records"].clear()
            source["required_ids"][:] = ["other"]
            source["context_bytes"] = 3
            return self.count(text)
        result = fit_token_budget(source, 4096, mutate)
        self.assertEqual(result["records"], expected)
        self.assertEqual(result["required_ids"], ["a", "b"])

    def test_work_budget_bounds_real_callback_bytes(self):
        source = self.index.select_with_required("sqlite", ["a"])
        required_count = bytesize(source["records"][:1])
        calls = []
        def count(text):
            calls.append(len(text.encode("utf-8")))
            return len(text)
        result = fit_token_budget(source, 4096, count, max_counted_bytes=2+required_count)
        self.assertEqual(result["status"], "tokenizer-work-budget-exceeded")
        self.assertEqual([row["id"] for row in result["records"]], ["a"])
        self.assertEqual(result["counted_bytes"], sum(calls))
        self.assertLessEqual(sum(calls), result["max_counted_bytes"])

    def test_work_budget_required_atomicity(self):
        source = self.index.select_ids(["a", "b"])
        result = fit_token_budget(source, 4096, self.count, max_counted_bytes=2)
        self.assertEqual(result["status"], "tokenizer-work-budget-exceeded")
        self.assertEqual(result["records"], [])

    def test_nonmonotonic_tokenizer_stops_first_failure(self):
        source = self.index.select("sqlite", top_k=2)
        calls = []
        def count(text):
            calls.append(text)
            return 1 if text == "[]" or text == canonical(source["records"]) else 100
        result = fit_token_budget(source, 10, count)
        self.assertEqual(result["status"], "token-budget-exceeded")
        self.assertEqual(len(calls), 2)
        self.assertEqual(result["records"], [])

    def test_inconsistent_optional_metadata_is_invalid(self):
        source = self.index.select_with_required("sqlite", ["a"])
        source["optional_selected"] = 0
        with self.assertRaises(InputError):
            fit_token_budget(source, 4096, self.count)


class LimitsAndVersionTests(unittest.TestCase):
    def test_distinct_term_bound(self):
        with patch("ergon_context.MAX_POSTING_TERMS", 2):
            with self.assertRaisesRegex(InputError, "distinct-term limit exceeded"):
                Index([Record("a", "one two three")])

    def test_total_posting_bound(self):
        with patch("ergon_context.MAX_POSTING_ENTRIES", 2):
            with self.assertRaisesRegex(InputError, "posting-entry limit exceeded"):
                Index([Record("a", "one two"), Record("b", "one")])

    def test_version_metadata_and_cli(self):
        metadata = (HERE / "pyproject.toml").read_text(encoding="utf-8")
        match = re.search(r'^version\s*=\s*"([^"]+)"\s*$', metadata, re.MULTILINE)
        self.assertEqual(match.group(1), __version__)
        self.assertIn("## " + __version__ + " ", (HERE / "CHANGELOG.md").read_text(encoding="utf-8"))
        self.assertIn("Public standalone project v" + __version__,
                      (HERE / "README.md").read_text(encoding="utf-8"))
        result = subprocess.run([sys.executable, "-B", "-m", "ergon_context", "--version"],
                                cwd=HERE, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout.strip(), __version__)
        github_ref = os.environ.get("GITHUB_REF", "")
        if github_ref.startswith("refs/tags/"):
            self.assertEqual(github_ref, "refs/tags/v" + __version__)


if __name__ == "__main__":
    unittest.main()
