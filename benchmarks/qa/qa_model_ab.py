"""Frozen paired context QA experiment; run with ERGON v0.6.0 on PYTHONPATH.
Default: token accounting and gold evidence coverage only, never answer quality.
Optional: --local-llama evaluates a prestarted localhost llama.cpp server.
"""
import argparse, hashlib, json, re, sys, urllib.request
from pathlib import Path
from ergon_context import Record, Index, canonical, __version__
import tiktoken
FIXTURE_SHA256 = "51611ef8826728d37e44875b0597d9d5b9fa0634ad1575b4bd6298a0336c727d"
def normal(s):
    return re.sub(r"\s+", " ", s.strip().lower().rstrip("."))
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        raise RuntimeError("redirect blocked")
def local_post(route, body):
    assert route in ("/completion","/tokenize")
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    req=urllib.request.Request("http://127.0.0.1:18081"+route,data=json.dumps(body).encode(),headers={"Content-Type":"application/json"})
    with opener.open(req,timeout=90) as r:
        raw=r.read(1_000_001)
        if len(raw)>1_000_000: raise ValueError("response too large")
        return json.loads(raw)
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--fixture",type=Path,default=Path(__file__).with_name("qa-fixture.json"))
    p.add_argument("--local-llama",action="store_true")
    p.add_argument("--chatml",action="store_true",help="Use the verified local SmolLM2 chat template; exploratory follow-up")
    p.add_argument("--model-identity",help="Record exact pinned local model artifact SHA256 and runtime version")
    a=p.parse_args()
    if a.local_llama and not a.model_identity: p.error("--model-identity required")
    raw=a.fixture.read_bytes(); assert hashlib.sha256(raw).hexdigest()==FIXTURE_SHA256
    assert tiktoken.__version__=="0.12.0"
    data=json.loads(raw); ix=Index(Record(*r) for r in data["records"]); full=ix.all_records()
    assert len(full)==24 and len(data["cases"])==20
    enc={n:tiktoken.get_encoding(n) for n in ("cl100k_base","o200k_base")}
    modes=("full","coverage_top5","bm25_top5"); rows=[]
    for qid,q,gold,ids in data["cases"]:
        selections={"full":full}
        for mode,rank in (("coverage_top5","coverage-first"),("bm25_top5","bm25")):
            selections[mode]=ix.select(q,top_k=5,max_bytes=100000,ranking=rank)["records"]
        for mode in modes:
            docs=selections[mode]; selected=[r["id"] for r in docs]
            assert all(r in full for r in docs)
            # Raw text shared identically between conditions; same question/instructions.
            prompt="Answer the question using the records only. Give only the short answer, or UNKNOWN if not supported.\nRecords:\n"+canonical(docs)+"\nQuestion: "+q+"\nAnswer:"
            if a.chatml:
                prompt="<|im_start|>system\nAnswer the question using the records only. Give only the short answer, or UNKNOWN if not supported.<|im_end|>\n<|im_start|>user\nRecords:\n"+canonical(docs)+"\nQuestion: "+q+"<|im_end|>\n<|im_start|>assistant\n"
            row={"id":qid,"mode":mode,"gold":gold,"answerable":bool(ids),"required_ids":ids,"selected_ids":selected,"all_gold_present":set(ids)<=set(selected) if ids else None,"prompt_tokens":{n:len(e.encode_ordinary(prompt)) for n,e in enc.items()}}
            if a.local_llama:
                try:
                    tok=local_post("/tokenize",{"content":prompt,"add_special":True})
                    res=local_post("/completion",{"prompt":prompt,"n_predict":16,"temperature":0,"seed":42,"cache_prompt":False,"stop":["\n","<|im_end|>"] if a.chatml else ["\n"]})
                    response=res["content"]
                    assert isinstance(response,str)
                    row.update({"answer":response,"correct":normal(response)==normal(gold),"model_prompt_tokens":len(tok["tokens"]),"runtime_prompt_evaluated":res.get("tokens_evaluated"),"model_output_tokens":res.get("tokens_predicted")})
                except Exception as exc:
                    row["error"]=type(exc).__name__
            rows.append(row)
    summary={}
    for mode in modes:
        m=[r for r in rows if r["mode"]==mode]; answerable=[r for r in m if r["answerable"]]
        summary[mode]={"prompt_tokens_total":{n:sum(r["prompt_tokens"][n] for r in m) for n in enc},"answerable_count":len(answerable),"all_gold_present":sum(r["all_gold_present"] for r in answerable)}
        if a.local_llama:
            ok=[r for r in m if "correct" in r]
            summary[mode].update({"responses":len(ok),"correct":sum(r["correct"] for r in ok),"unknown_correct":sum(r["correct"] for r in ok if not r["answerable"]),"answerable_correct":sum(r["correct"] for r in ok if r["answerable"]),"model_input_tokens_total":sum(r["model_prompt_tokens"] for r in ok),"model_output_tokens_total":sum(r["model_output_tokens"] or 0 for r in ok)})
    print(json.dumps({"schema":"ergon/synthetic-context-qa/1","fixture_sha256":FIXTURE_SHA256,"ergon_version":__version__,"model_identity":a.model_identity if a.local_llama else None,"inference_measured":a.local_llama,"prompt_protocol":"chatml" if a.chatml else "raw","summary":summary,"rows":rows},sort_keys=True,indent=2))
if __name__=="__main__": main()
