import json, math, subprocess, sys, unittest
from ergon_context import Index, Record, InputError, verify_record, bytesize

class BundleTests(unittest.TestCase):
    def setUp(self):
        self.records=[Record('a','Payment approval requires an authorized reviewer.','policy-v1'),Record('b','Payment approval may require an authorized reviewer and a second approver.','policy-v2')]
        self.index=Index(self.records)
    def test_complete_ordered_bundle(self):
        r=self.index.select_ids(['b','a']);self.assertEqual(r['records'],[x.as_dict() for x in reversed(self.records)])
    def test_missing_record_abstains(self):
        r=self.index.select_ids(['a','missing']);self.assertEqual(r['status'],'missing-required');self.assertEqual(r['records'],[]);self.assertEqual(r['missing'],['missing'])
    def test_budget_abstains_atomically(self):
        r=self.index.select_ids(['a','b'],max_bytes=bytesize([self.records[0].as_dict()]));self.assertEqual(r['status'],'budget-exceeded');self.assertEqual(r['records'],[])
    def test_bundle_rejects_duplicate(self):
        with self.assertRaises(InputError): self.index.select_ids(['a','a'])
    def test_bundle_rejects_empty(self):
        with self.assertRaises(InputError): self.index.select_ids([])
    def test_bundle_rejects_malformed_ids(self):
        with self.assertRaises(InputError): self.index.select_ids(['../private'])
    def test_coverage_strict(self):
        r=self.index.select('payment astronomy constellation', min_coverage=.5);self.assertEqual(r['status'],'no-match')
    def test_coverage_zero_compatible(self):
        r=self.index.select('payment astronomy constellation');self.assertEqual(r['status'],'selected')
    def test_coverage_valid(self):
        self.assertEqual(self.index.select('payment approval',min_coverage=1)['matched'],2)
    def test_coverage_invalid(self):
        for v in (True, float('nan'), float('inf'), -1, 2, '1'):
            with self.subTest(v=v):
                with self.assertRaises(InputError): self.index.select('payment',min_coverage=v)
    def test_verify(self): self.assertTrue(verify_record(self.records[0].as_dict()))
    def test_verify_tamper(self):
        r=self.records[0].as_dict();r['text']+=' extra';self.assertFalse(verify_record(r))
    def test_verify_source_tamper(self):
        r=self.records[0].as_dict();r['source']='unknown';self.assertFalse(verify_record(r))
    def test_verify_invalid_schema(self): self.assertFalse(verify_record({'id':'a'}))
    def test_bundle_cli(self):
        p=subprocess.run([sys.executable,'-m','ergon_context','examples/records.jsonl','--id','backup','--id','privacy'],capture_output=True,text=True)
        self.assertEqual(p.returncode,0);self.assertEqual([r['id'] for r in json.loads(p.stdout)['records']],['backup','privacy'])

if __name__=='__main__': unittest.main()
