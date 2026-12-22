import json
import unittest
from ergon_context import Index, InputError, Record, canonical
from ergon_context.budget import fit_token_budget

class TokenBudgetTests(unittest.TestCase):
    def setUp(self):
        self.index = Index([Record("policy", "Approval required."),
                            Record("guide", "SQLite rollback guide."),
                            Record("extra", "SQLite rollback secondary.")])
        self.count = lambda text: len(text.encode("utf-8")) # exact test surrogate, not a real tokenizer

    def test_required_bundle_never_truncated(self):
        s = self.index.select_ids(["guide", "policy"])
        budget = self.count(canonical(s["records"][:1]))
        r = fit_token_budget(s, budget, self.count)
        self.assertEqual(r["status"], "required-token-budget-exceeded")
        self.assertEqual(r["records"], [])

    def test_optional_budget_preserves_required(self):
        s = self.index.select_with_required("SQLite rollback", ["policy"], top_k=2)
        budget = self.count(canonical(s["records"][:1]))
        r = fit_token_budget(s, budget, self.count)
        self.assertEqual(r["status"], "partial-token-budget")
        self.assertEqual([x["id"] for x in r["records"]], ["policy"])
        self.assertEqual(r["retained_required_count"], 1)
        self.assertEqual(r["context_tokens"], budget)

    def test_exact_fit(self):
        s = self.index.select("SQLite rollback", top_k=2)
        budget = self.count(canonical(s["records"]))
        r = fit_token_budget(s, budget, self.count)
        self.assertEqual(r["status"], "selected")
        self.assertEqual(r["records"], s["records"])
        self.assertEqual(r["context_tokens"], budget)

    def test_empty_array_can_exceed_budget(self):
        r = fit_token_budget(self.index.select("SQLite"), 1, lambda _: 2)
        self.assertEqual(r["status"], "budget-too-small")
        self.assertEqual(r["records"], [])

    def test_source_missing_remains_incomplete(self):
        s = self.index.select_ids(["missing"])
        r = fit_token_budget(s, 10, self.count)
        self.assertEqual(r["status"], "source-incomplete")
        self.assertEqual(r["source_status"], "missing-required")

    def test_source_partial_not_relabelled_complete(self):
        n = self.count(canonical(self.index.select("SQLite rollback", top_k=1)["records"]))
        s = self.index.select("SQLite rollback", top_k=2, max_bytes=n)
        self.assertEqual(s["status"], "partial-budget")
        r = fit_token_budget(s, 10000, self.count)
        self.assertEqual(r["status"], "source-incomplete")
        self.assertEqual(r["source_status"], "partial-budget")

    def test_tampered_required_metadata_refused(self):
        s = self.index.select_with_required("SQLite", ["policy"])
        s["required_ids"] = ["other"]
        with self.assertRaises(InputError):
            fit_token_budget(s, 1000, self.count)

    def test_tampered_record_refused(self):
        s = self.index.select(record_id="guide")
        s["records"][0]["text"] += "modified"
        with self.assertRaises(InputError):
            fit_token_budget(s, 1000, self.count)

    def test_invalid_tokenizer_failure_is_redacted(self):
        def failed(_):
            raise RuntimeError("private input")
        with self.assertRaisesRegex(InputError, "^tokenizer failed$"):
            fit_token_budget(self.index.select("SQLite"), 10, failed)
        for bad in (True, -1, 2.5):
            with self.subTest(bad=bad), self.assertRaises(InputError):
                fit_token_budget(self.index.select("SQLite"), 10, lambda _: bad)

    def test_no_silent_substitution_or_mutation(self):
        index = Index([Record("a", "rare common "+"detail "*500), Record("b","common")])
        s = index.select("rare common", top_k=2,max_bytes=9000)
        limit = self.count(canonical([s["records"][1]]))
        r = fit_token_budget(s,limit,self.count)
        self.assertEqual(r["status"], "token-budget-exceeded")
        self.assertEqual(r["records"],[])
        self.assertEqual(len(s["records"]),2)

    def test_callback_receives_canonical_records_only(self):
        s = self.index.select(record_id="policy")
        seen=[]
        def count(text):
            self.assertIsInstance(json.loads(text), list)
            seen.append(text)
            return len(text)
        result=fit_token_budget(s,1000,count)
        self.assertIn(canonical(s["records"]), seen)
        result["records"][0]["text"]="mutated"
        self.assertNotEqual(s["records"][0]["text"],"mutated")
