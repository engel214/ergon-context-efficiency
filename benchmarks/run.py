"""Synthetic comparison, corpus fixed independently of output. No model/API calls."""
import argparse,json,sys,time,statistics,platform
from pathlib import Path
# Runs from repository root without installation.
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from ergon_context import Index, Record, canonical, bytesize

FACTS=[('backup','backup restoration recovery evidence','Verify a restored sample and record the checksum before relying on a recovery point.'),('sqlite','sqlite atomic transaction rollback','Group related updates in a transaction; validate rollback on simulated failure.'),('privacy','privacy confidential secrets credentials','Keep secrets outside prompts and permit external access only with approval.'),('queues','queue concurrency cancel reservation','Check cancel before starting; keep the reservation until the worker exits.'),('docs','documentation version provenance citation','Consult the appropriate version and record the original source.'),('assets','image assets compression accessibility','Compress large images while retaining readable alternatives and responsive layout.'),('testing','regression testing fixture assertions','Use paired fixtures and preserve a traceable failure before fixing.'),('budget','budget token accounting latency','Separate measured bytes, tokenizer counts, and actual platform billing.'),('network','network loopback firewall socket','Bind local diagnostics to loopback and avoid unapproved remote exposure.')]

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--tokenizer',choices=['none','o200k_base'],default='none');args=p.parse_args()
    if args.tokenizer!='none':
        import tiktoken
        enc=tiktoken.get_encoding(args.tokenizer)
        count=lambda x:len(enc.encode_ordinary(canonical(x)))
        unit='tokens:'+args.tokenizer
    else:
        count=bytesize;unit='UTF-8 JSON bytes'
    docs=[Record(k,f'{keywords}. {text}', 'synthetic-v1') for k,keywords,text in FACTS]
    # Distractors and uneven topics included, exact record IDs hidden from lexical query.
    ix=Index(docs);baseline=ix.all_records();cases=[]
    for k,keywords,_ in FACTS:
        cases.extend([(k,'id',k),(k,'query',keywords)])
    rows=[]
    for target,mode,value in cases:
        start=time.perf_counter_ns();r=ix.select(record_id=value,top_k=1) if mode=='id' else ix.select(value,top_k=1)
        elapsed=time.perf_counter_ns()-start
        expected=next(x for x in baseline if x['id']==target)
        correct=r['records']==[expected]
        rows.append(dict(id=target,mode=mode,correct=correct,baseline=count(baseline),candidate=count(r['records']),local_selection_ms=round(elapsed/1e6,6)))
    before=sum(x['baseline'] for x in rows);after=sum(x['candidate'] for x in rows)
    # Negative retrieval and budget contract are measured separately.
    negatives={'unknown':ix.select('quantum astrophysics')['status'],'over_budget':ix.select(record_id='backup',max_bytes=2)['status']}
    assert all(x['correct'] for x in rows),rows
    assert negatives=={'unknown':'no-match','over_budget':'budget-exceeded'}
    result=dict(schema='ergon-context-benchmark/1',method='Hypothetical full-corpus JSON vs intact selected record. No hosted model, billed tokens, or end-to-end answer evaluation.',unit=unit,records=len(docs),queries=len(rows),exact_record_matches=sum(x['correct'] for x in rows),baseline_total=before,selected_total=after,reduction_percent=round((before-after)*100/before,2),unmatched_and_budget=negatives,local_selection_median_ms=round(statistics.median(x['local_selection_ms'] for x in rows),6),python=platform.python_version(),rows=rows)
    print(json.dumps(result,ensure_ascii=False,indent=2))

if __name__=='__main__':main()
