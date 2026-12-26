"""Shared four-case contract plus independent, simulated cross-commit cases."""
import copy
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

AVAILABLE = importlib.util.find_spec("memora_checks") is not None
if AVAILABLE:
    import memora_cross_commit as cross

DIR = Path(__file__).resolve().parent
SHARED = json.loads((DIR / "paired-evidence-cases.json").read_text())


def rows(ids):
    return {"schema": "ergon-context-comparison/1", "top_k": 3, "fixture_sha256": "a"*64,
            "rows": [{"id": i, "query": i, "expected": expected, "methods": {"ergon_default": {"retrieved": retrieved}}}
                     for i, expected, retrieved in ids]}


@unittest.skipUnless(AVAILABLE, "install optional pinned memora-checks==0.1.10")
class Contract(unittest.TestCase):
    def test_maintainers_shared_four_cases(self):
        r = cross.comparison(SHARED, SHARED, "before", "after")
        self.assertEqual(r["comparable"], 4)
        self.assertEqual((r["summary"]["recall_before"], r["summary"]["recall_after"]), (1, 0.625))
        f = {x["id"]:x for x in r["findings"]}
        self.assertEqual(set(f), {"rank-only", "partial-loss", "empty-answerable"})
        self.assertEqual(f["rank-only"]["ranks"], [("a",1,2)])
        self.assertEqual(f["rank-only"]["lost"], [])
        self.assertEqual(f["partial-loss"]["lost"], ["b"])
        self.assertEqual(f["empty-answerable"]["lost"], ["a"])
        self.assertTrue(f["empty-answerable"]["empty"])
        self.assertEqual(r["summary"]["abstentions"], 0)

    def test_unchanged_control(self):
        r = cross.comparison(SHARED, SHARED, "before", "before")
        self.assertEqual(r["findings"], [])
        self.assertEqual(r["summary"]["recall_before"], r["summary"]["recall_after"])

    def test_added_removed_relabel_and_query_change_are_not_losses(self):
        a = rows([("same",["a"],["a"]),("removed",["a"],["a"]),("label",["a"],["a"]),("text",["a"],["a"])])
        b = rows([("same",["a"],["a"]),("new",["a"],[]),("label",["b"],[]),("text",["a"],[])])
        b["rows"][-1]["query"] = "changed"
        r = cross.comparison(a,b,"ergon_default","ergon_default")
        self.assertEqual(r["added"], ["new"])
        self.assertEqual(r["removed"], ["removed"])
        self.assertEqual(r["relabeled"], ["label","text"])
        self.assertEqual(r["findings"], [])
        self.assertEqual(r["summary"]["scored"], 1)

    def test_reordered_labels_not_relabeled(self):
        a = rows([("q",["a","b"],["a","b"])])
        b = rows([("q",["b","a"],["a","b"])])
        r = cross.comparison(a,b,"ergon_default","ergon_default")
        self.assertEqual(r["relabeled"], [])
        self.assertEqual(r["comparable"], 1)

    def test_mixed_gain_does_not_hide_loss(self):
        a = rows([("q",["a","b"],["a","x"])])
        b = rows([("q",["a","b"],["b","x"])])
        r = cross.comparison(a,b,"ergon_default","ergon_default")
        self.assertEqual(r["summary"]["recall_before"], r["summary"]["recall_after"])
        self.assertEqual(r["findings"][0]["lost"], ["a"])
        self.assertEqual(r["findings"][0]["gained"], ["b"])
        self.assertEqual(r["findings"][0]["category"], "mixed")

    def test_negative_stop_and_start_abstaining(self):
        a = rows([("bad",[],[]),("good",[],["x"]),("quiet",[],[])])
        b = rows([("bad",[],["y"]),("good",[],[]),("quiet",[],[])])
        r = cross.comparison(a,b,"ergon_default","ergon_default")
        self.assertEqual(r["negatives"], [{"id":"bad","status":"stopped abstaining"},{"id":"good","status":"started abstaining"}])
        self.assertEqual(r["summary"]["recall_before"], None)
        self.assertEqual(r["findings"], [])

    def test_existing_empty_is_not_new_loss(self):
        a = rows([("q",["a"],[])])
        r = cross.comparison(a,a,"ergon_default","ergon_default")
        self.assertTrue(r["findings"][0]["was_empty"])
        self.assertEqual(r["findings"][0]["lost"], [])

    def test_rank_gain_is_visible(self):
        a = rows([("q",["a"],["x","a"])])
        b = rows([("q",["a"],["a","x"])])
        r = cross.comparison(a,b,"ergon_default","ergon_default")
        self.assertEqual(r["findings"][0]["ranks"], [("a",2,1)])

    def test_no_common_queries(self):
        a = rows([("one",["a"],["a"])])
        b = rows([("two",["a"],[])])
        self.assertIsNone(cross.comparison(a,b,"ergon_default","ergon_default")["summary"])

    def test_different_k_rejected(self):
        b = copy.deepcopy(SHARED); b["top_k"] = 2
        with self.assertRaises(ValueError):
            cross.comparison(SHARED,b,"before","after")

    def test_duplicate_query_rejected(self):
        b = copy.deepcopy(SHARED); b["rows"].append(b["rows"][0])
        with self.assertRaises(ValueError):
            cross.comparison(SHARED,b,"before","after")

    def test_unsafe_id_rejected(self):
        b = copy.deepcopy(SHARED); b["rows"][0]["id"] = "bad|row"
        with self.assertRaises(ValueError):
            cross.comparison(SHARED,b,"before","after")

    def test_unknown_method_rejected(self):
        with self.assertRaises(ValueError):
            cross.comparison(SHARED,SHARED,"before","unknown")

    def test_cli_returns_zero_for_regressions(self):
        a = rows([("q",["a"],["a"]),("negative",[],[])])
        b = rows([("q",["a"],[]),("negative",[],["x"])])
        with tempfile.TemporaryDirectory() as d:
            paths = [Path(d)/"a.json",Path(d)/"b.json"]
            for path,data in zip(paths,(a,b)): path.write_text(json.dumps(data))
            cmd = [sys.executable,str(DIR/"memora_cross_commit.py"),*map(str,paths),
                   "--base-sha","a"*40,"--head-sha","b"*40]
            r = subprocess.run(cmd,capture_output=True,text=True)
            self.assertEqual(r.returncode,0,r.stderr)
            self.assertIn("Queries with newly lost sources: 1; empty answerable after: 1",r.stdout)
            self.assertIn("negative: stopped abstaining",r.stdout)
            self.assertIn("a"*40,r.stdout)
            self.assertIn("b"*40,r.stdout)
            b["top_k"] = 4; paths[1].write_text(json.dumps(b))
            self.assertEqual(subprocess.run(cmd,capture_output=True).returncode,2)

    def test_missing_fixture_provenance_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/"source.json"; p.write_text(json.dumps(SHARED))
            with self.assertRaises(ValueError):
                cross.snapshot(p)


if __name__ == "__main__":
    unittest.main()
