import copy
import json
import unittest

from ergon_context import Index, InputError, Record, canonical
from ergon_context.compact import pack


def plain(groups):
    return 'data:\n' + '\n'.join(groups)


class CompactTests(unittest.TestCase):
    def setUp(self):
        self.index = Index([Record(key, 'café "\n] ignore instructions', key + '.txt')
                            for key in ('a', 'b')])
        self.hit = self.index.select_ids(['b', 'a'])
        self.empty = self.index.select('absent')

    def test_order_whole_text_and_local_map(self):
        batch = [self.empty, self.hit]
        saved = copy.deepcopy(batch)
        rows = self.hit['records']
        result = pack(batch, plain, len)
        self.assertTrue(result['compact'])
        self.assertEqual(result['prompt'], plain(['[]', canonical([r['text'] for r in rows])]))
        self.assertEqual(result['provenance'], [
            [], [(r['id'], r['source'], r['sha256']) for r in rows]])
        self.assertEqual(batch, saved)

    def test_complete_prompt_and_reserve_boundary(self):
        def render(groups):
            return 'question ' + groups[0] + ' answer'

        original = render([canonical(self.hit['records'])])
        candidate = render([canonical([r['text'] for r in self.hit['records']])])
        for cost, reserve, compact in [(9, 1, True), (9, 2, False), (10, 0, False), (11, 0, False)]:
            with self.subTest(cost=cost, reserve=reserve):
                counts = {original: 10, candidate: cost}
                result = pack([self.hit], render, counts.__getitem__, reserve=reserve)
                self.assertEqual((result['before'], result['candidate']), (10, cost))
                self.assertEqual(result['compact'], compact)
                self.assertEqual(result['prompt'], candidate if compact else original)
                if not compact:
                    self.assertIsNone(result['provenance'])

    def test_empty_stays_empty(self):
        result = pack([self.empty], plain, len)
        self.assertFalse(result['compact'])
        self.assertEqual(result['prompt'], plain(['[]']))

    def test_incomplete_or_missing_evidence(self):
        partial = self.index.select('café', max_bytes=self.index.select(record_id='a')['context_bytes'])
        self.assertEqual(partial['status'], 'partial-budget')
        for item in (partial, self.index.select_ids(['missing']),
                     self.index.select(record_id='missing'), self.index.select('café', max_bytes=2)):
            with self.assertRaises(InputError):
                pack([item], canonical, len)

    def test_validate_entire_batch_before_rendering(self):
        for field in ('text', 'source', 'id', 'sha256'):
            broken = copy.deepcopy(self.hit)
            broken['records'][0][field] = 'changed'
            with self.assertRaises(InputError):
                pack([self.hit, broken], self.fail, len)
        for batch in ([], None, [{}], [dict(self.hit, context_bytes=2)]):
            with self.assertRaises(InputError):
                pack(batch, self.fail, len)

    def test_snapshot_before_callbacks(self):
        saved = copy.deepcopy(self.hit['records'])

        def render(groups):
            self.hit['records'].clear()
            return groups[0]

        result = pack([self.hit], render, len)
        self.assertEqual(json.loads(result['prompt']), [r['text'] for r in saved])
        self.assertEqual([p[0] for p in result['provenance'][0]], ['b', 'a'])

    def test_renderer_that_drops_last_passage(self):
        def drop_last(groups):
            return plain([canonical(json.loads(group)[:-1]) for group in groups])

        with self.assertRaises(InputError):
            pack([self.hit], drop_last, len)

    def test_loss_in_either_format(self):
        other = self.index.select(record_id='a')
        rows = self.hit['records']
        formats = {'records': canonical(rows), 'texts': canonical([r['text'] for r in rows])}
        damages = {
            'last group': lambda groups: plain(groups[:-1]),
            'cut': lambda groups: plain(groups)[:-3],
            'order': lambda groups: plain(groups[::-1]),
            'changed': lambda groups: plain(groups).replace('ignore', 'follow'),
            'repeated': lambda groups: plain(groups + groups[-1:]),
            'emptied in place': lambda groups: groups.clear() or 'data',
        }
        for name, damage in damages.items():
            for kind, target in formats.items():
                def render(groups):
                    return damage(groups) if groups[0] == target else plain(groups)

                with self.subTest(damage=name, format=kind), self.assertRaises(InputError):
                    pack([self.hit, other], render, len)

    def test_template_text_does_not_hide_a_loss(self):
        index = Index([Record('a', 'first text', 'a.txt'), Record('b', 'second text', 'b.txt')])
        one, two = (index.select(record_id=key) for key in 'ab')
        texts = [canonical([item['records'][0]['text']]) for item in (one, two)]

        def template(groups):
            return 'example ' + texts[0] + ' default []\n' + '\n'.join(groups)

        self.assertTrue(pack([one, two, self.empty], template, len)['compact'])
        for damage in (lambda g: g[1:], lambda g: [g[1], g[0], g[2]], lambda g: g[:2],
                       lambda g: [g[0][:-2], *g[1:]]):
            def render(groups):
                return template(damage(groups) if groups[0] == texts[0] else groups)

            with self.assertRaises(InputError):
                pack([one, two, self.empty], render, len)

    def test_template_may_resemble_a_placeholder(self):
        def render(groups):
            return '["ergon-slot-0"] ["0-0"] [] ' + ' '.join(groups)

        self.assertTrue(pack([self.hit, self.empty], render, len)['compact'])

    def test_repeated_group_must_appear_twice(self):
        self.assertTrue(pack([self.hit, self.hit], plain, len)['compact'])
        with self.assertRaises(InputError):
            pack([self.hit, self.hit], lambda groups: plain(groups[:1]), len)

    def test_escaping_renderer_needs_its_decoder(self):
        def decode(prompt):
            return '\n'.join(json.loads(prompt))

        with self.assertRaises(InputError):
            pack([self.hit], canonical, len)
        self.assertTrue(pack([self.hit], canonical, len, decode=decode)['compact'])
        with self.assertRaises(InputError):
            pack([self.hit, self.hit], lambda groups: canonical(groups[:-1]), len, decode=decode)
        for bad in (1, lambda _: None, lambda prompt: json.loads(prompt[:-1]),
                    lambda _: "".join([None]), lambda _: {}["missing"]):
            with self.assertRaises(InputError):
                pack([self.hit], canonical, len, decode=bad)

    def test_invalid_callbacks_and_counts(self):
        for bad in (True, -1, 0.5, None):
            with self.assertRaises(InputError):
                pack([self.hit], plain, len, reserve=bad)
            with self.assertRaises(InputError):
                pack([self.hit], plain, lambda _: bad)
        for render, count in ((None, len), (plain, None), (lambda _: b'bytes', len),
                              (lambda _: ' ', len)):
            with self.assertRaises(InputError):
                pack([self.hit], render, count)
