"""The benchmark gate must not hide changes to outputs."""
import unittest
from benchmarks.verify import stable, differences

class EvidenceGateTests(unittest.TestCase):
    def test_timings_and_versions_only_are_ignored(self):
        original = {"python": "3.10", "rows": [{"id": "a", "latency_ms": 1, "context": 22}]}
        next_run = {"python": "3.12", "rows": [{"id": "a", "latency_ms": 5, "context": 22}]}
        self.assertEqual(stable(original), stable(next_run))

    def test_case_and_byte_changes_rejected(self):
        old = {"rows": [{"retrieved": ["a"], "context": 22}]}
        new = {"rows": [{"retrieved": ["b"], "context": 21}]}
        self.assertEqual(set(differences(stable(old), stable(new))),
                         {"$.rows[0].retrieved[0]", "$.rows[0].context"})

    def test_added_or_omitted_keys_and_rows_rejected(self):
        self.assertEqual(set(differences({"rows": [1]}, {"rows": [], "added": 3})),
                         {"$.added", "$.rows.length"})

    def test_bool_not_integer(self):
        self.assertEqual(list(differences({"intact": True}, {"intact": 1})), ["$.intact"])
