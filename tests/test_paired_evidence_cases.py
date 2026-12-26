"""Offline contract for the four synthetic cases discussed in ERGON #12."""
import json
from pathlib import Path
import unittest


FIXTURE = Path(__file__).resolve().parents[1] / "benchmarks" / "paired-evidence-cases.json"


class PairedEvidenceCases(unittest.TestCase):
    def test_evidence_changes(self):
        data = json.loads(FIXTURE.read_text(encoding="utf-8"))
        self.assertEqual(data["schema"], "ergon-context-comparison/1")
        k = data["top_k"]
        self.assertEqual(k, 3)
        rows = data["rows"]
        self.assertEqual(len(rows), 4)
        observed = {}
        for row in rows:
            relevant = set(row["expected"])
            self.assertTrue(relevant)
            before, after = (row["methods"][key]["retrieved"][:k]
                             for key in ("before", "after"))
            self.assertTrue(relevant.issubset(before))
            lost = relevant.difference(after)
            moved = {s: (before.index(s) + 1, after.index(s) + 1)
                     for s in relevant.intersection(after)
                     if before.index(s) != after.index(s)}
            observed[row["id"]] = (lost, moved, not after,
                                   len(relevant.intersection(after)) / len(relevant))
            if row["id"] == "unchanged":
                self.assertEqual(before, after)
        self.assertEqual(observed, {
            "rank-only": (set(), {"a": (1, 2)}, False, 1.0),
            "partial-loss": ({"b"}, {}, False, 0.5),
            "empty-answerable": ({"a"}, {}, True, 0.0),
            "unchanged": (set(), {}, False, 1.0),
        })
