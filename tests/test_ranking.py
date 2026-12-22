"""Verify alternate ranking, default stability and shared required-contract behavior."""
import json
import subprocess
import sys
import unittest
from ergon_context import Index, InputError, Record, bytesize


class RankingTests(unittest.TestCase):
    def setUp(self):
        self.index = Index([Record('a', 'rare common ' + 'padding ' * 200),
                            Record('b', 'rare ' * 5),
                            Record('policy', 'Mandatory source.')] +
                           [Record(f'c{i}', 'common detail') for i in range(10)])

    def test_default_coverage_order_unchanged(self):
        default = self.index.select('rare common', top_k=1)
        explicit = self.index.select('rare common', top_k=1, ranking='coverage-first')
        self.assertEqual(default, explicit)
        self.assertEqual(default['records'][0]['id'], 'a')

    def test_bm25_opt_in_changes_rank_explicitly(self):
        result = self.index.select('rare common', top_k=1, ranking='bm25')
        self.assertEqual(result['records'][0]['id'], 'b')
        self.assertEqual(result['ranking'], 'bm25')

    def test_coverage_threshold_applies_to_bm25(self):
        result = self.index.select('rare common', top_k=1, ranking='bm25', min_coverage=1)
        self.assertEqual(result['records'][0]['id'], 'a')

    def test_required_context_preserved_on_bm25(self):
        result = self.index.select_with_required('rare common', ['policy'], top_k=1, ranking='bm25')
        self.assertEqual([r['id'] for r in result['records']], ['policy', 'b'])
        self.assertEqual(result['context_bytes'], bytesize(result['records']))
        self.assertEqual(result['required_status'], 'selected')

    def test_invalid_ranking_fails(self):
        with self.assertRaises(InputError):
            self.index.select('rare common', ranking='unknown')
        with self.assertRaises(InputError):
            self.index.select_with_required('rare common', ['policy'], ranking='unknown')

    def test_posting_order_deterministic(self):
        rows = [Record('b', 'same words'), Record('a', 'same words')]
        a = Index(rows)
        b = Index(list(reversed(rows)))
        for mode in ('coverage-first', 'bm25'):
            self.assertEqual(a.select('words same', ranking=mode), b.select('same words', ranking=mode))
            self.assertEqual(a.select('same', top_k=1, ranking=mode)['records'][0]['id'], 'a')

    def test_cli_ranking(self):
        result = subprocess.run([sys.executable, '-m', 'ergon_context',
            'examples/records.jsonl', '--query', 'sqlite rollback', '--ranking', 'bm25'],
            capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(json.loads(result.stdout)['ranking'], 'bm25')
