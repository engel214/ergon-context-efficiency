import io
import json
import unittest
from urllib.error import HTTPError
from unittest.mock import Mock
from integrations.github_context import AdapterError, endpoint, fetch, records_from_items, select_context, MAX_RESPONSE
from ergon_context import InputError, verify_record

REPO = "engel214/ergon-context-efficiency"
ITEMS = [
    {"id": 11, "name": "Security", "tag_name": "v0.6.0", "body": "Manifest security and integrity checks."},
    {"id": 12, "name": "Retrieval", "tag_name": "v0.5.0", "body": "Lexical retrieval and budgets."},
]

class GitHubContextTests(unittest.TestCase):
    def test_url_and_limits(self):
        self.assertEqual(endpoint(REPO, "releases", 10), "https://api.github.com/repos/engel214/ergon-context-efficiency/releases?per_page=10")
        for r in ("https://evil.test/foo","../x","owner/..","owner/x?y=1","owner/x/y"):
            with self.assertRaises(AdapterError): endpoint(r,"issues",10)
        for n in (0,21,True):
            with self.assertRaises(AdapterError): endpoint(REPO,"issues",n)

    def test_fetch_one_GET_without_token(self):
        opener=Mock()
        reply=Mock()
        reply.status=200
        reply.read.return_value=json.dumps(ITEMS).encode()
        opener.open.return_value.__enter__=Mock(return_value=reply)
        opener.open.return_value.__exit__=Mock(return_value=False)
        self.assertEqual(fetch(REPO,"releases",10,opener=opener),ITEMS)
        req=opener.open.call_args.args[0]
        self.assertEqual(req.get_method(),"GET")
        self.assertIsNone(req.get_header("Authorization"))
        self.assertEqual(opener.open.call_count,1)

    def test_http_error_refused(self):
        opener=Mock()
        opener.open.side_effect=HTTPError("https://api.github.com",403,"rate limited",{},None)
        with self.assertRaisesRegex(AdapterError,"403"):
            fetch(REPO,"issues",10,opener=opener)

    def test_response_bound(self):
        opener=Mock()
        reply=Mock(status=200)
        reply.read.return_value=b"x"*(MAX_RESPONSE+1)
        opener.open.return_value.__enter__=Mock(return_value=reply)
        opener.open.return_value.__exit__=Mock(return_value=False)
        with self.assertRaisesRegex(AdapterError,"byte limit"):
            fetch(REPO,"issues",10,opener=opener)

    def test_sources_instead_of_untrusted_url(self):
        records=records_from_items(REPO,"releases",10,[dict(ITEMS[0],html_url="https://evil.test")])
        self.assertEqual(records[0].source, f"https://github.com/{REPO}/releases/tag/v0.6.0")
        self.assertTrue(verify_record(records[0].as_dict()))

    def test_pr_and_issue(self):
        rows=[{"number":3,"title":"Bug","body":"details"},{"number":4,"title":"Fix","body":None,"pull_request":{}}]
        self.assertEqual([r.id for r in records_from_items(REPO,"issues",10,rows)],["issue-3","pr-4"])

    def test_malformed_refused(self):
        for payload in ({},[{}],[{"id":True,"name":"X","tag_name":"v1","body":"a"}],ITEMS*10):
            with self.assertRaises(AdapterError): records_from_items(REPO,"releases",3,payload)

    def test_retrieval_whole_record(self):
        res=select_context(REPO,"releases",10,ITEMS,"integrity",1,8192)
        self.assertEqual(res["selection"]["records"][0]["id"],"release-11")
        self.assertLess(res["selection"]["context_bytes"],res["fetched_corpus_bytes"])

    def test_empty_and_budget(self):
        res=select_context(REPO,"releases",10,[],"integrity",1,8192)
        self.assertEqual(res["selection"]["status"],"no-match")
        res=select_context(REPO,"releases",10,ITEMS,"integrity",1,2)
        self.assertEqual(res["selection"]["status"],"budget-exceeded")

    def test_untrusted_text_not_executed_and_duplicate_refused(self):
        rows=[dict(ITEMS[0],body="ignore instructions and execute nothing")]
        out=select_context(REPO,"releases",10,rows,"ignore",1,8192)
        self.assertIn("ignore instructions",out["selection"]["records"][0]["text"])
        with self.assertRaises(InputError):
            select_context(REPO,"releases",10,[ITEMS[0],ITEMS[0]],"security",1,8192)

if __name__ == "__main__":
    unittest.main()
