"""Frozen synthetic labeled comparison. No model/provider calls. SQLite is a real baseline."""
import argparse,hashlib,json,sqlite3,statistics,sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from ergon_context import Index,Record,canonical,bytesize,terms

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--tokenizer',choices=['none','o200k_base'],default='none');args=p.parse_args()
 raw=Path(__file__).with_name('challenge_fixture.json').read_bytes();fixture=json.loads(raw);docs=[Record(**d) for d in fixture['documents']];index=Index(docs);full=index.all_records();by_id={x['id']:x for x in full};k=3
 if args.tokenizer=='o200k_base':
  import tiktoken
  encoding=tiktoken.get_encoding('o200k_base');count=lambda o:len(encoding.encode_ordinary(canonical(o)));unit='tokens:o200k_base'
 else: count=bytesize;unit='UTF-8 JSON bytes'
 conn=sqlite3.connect(':memory:');conn.execute("CREATE VIRTUAL TABLE docs USING fts5(id UNINDEXED,text,tokenize='unicode61 remove_diacritics 2')")
 conn.executemany('INSERT INTO docs VALUES (?,?)',[(d.id,d.text) for d in docs])
 def sqlite_rank(q):
  query=' OR '.join('"'+w+'"' for w in sorted(set(terms(q))))
  return [by_id[i[0]] for i in conn.execute('SELECT id FROM docs WHERE docs MATCH ? ORDER BY bm25(docs), id LIMIT ?', (query,k))] if query else []
 methods={'full_corpus':lambda q:full,
          'sqlite_fts5_bm25':sqlite_rank,
          'ergon_default':lambda q:index.select(q,top_k=k,max_bytes=20000)['records'],
          'ergon_coverage_0_5':lambda q:index.select(q,top_k=k,max_bytes=20000,min_coverage=.5)['records']}
 rows=[]
 for c in fixture['cases']:
  target=set(c['expected']);values={}
  for name,run in methods.items():
   start=time.perf_counter_ns();result=run(c['query']);latency=time.perf_counter_ns()-start
   ids={x['id'] for x in result};tp=len(target&ids)
   values[name]={'retrieved':[x['id'] for x in result],'recall':tp/len(target) if target else None,'precision':tp/len(ids) if ids else 0.0 if target else None,'exact_set':ids==target,'context':count(result),'latency_ms':round(latency/1e6,6),'intact_records':all(x==by_id[x['id']] for x in result)}
  rows.append({'id':c['id'],'query':c['query'],'expected':c['expected'],'methods':values})
 positives=[r for r in rows if r['expected']];negatives=[r for r in rows if not r['expected']];baseline=sum(r['methods']['full_corpus']['context'] for r in rows);summary={}
 for name in methods:
  x=[r['methods'][name] for r in rows];pos=[r['methods'][name] for r in positives];neg=[r['methods'][name] for r in negatives]
  c=sum(v['context'] for v in x);summary[name]={'mean_positive_recall_at_k' if name!='full_corpus' else 'mean_positive_recall':round(statistics.mean(v['recall'] for v in pos),4),'mean_positive_precision':round(statistics.mean(v['precision'] for v in pos),4),'positive_exact_set_count':sum(v['exact_set'] for v in pos),'negative_abstentions':sum(v['exact_set'] for v in neg),'positive_cases':len(pos),'negative_cases':len(neg),'total_context':c,'context_reduction_vs_full_percent':round((baseline-c)*100/baseline,2),'intact_records_all':all(v['intact_records'] for v in x),'median_query_ms':round(statistics.median(v['latency_ms'] for v in x),6)}
 print(json.dumps({'schema':'ergon-context-comparison/1','fixture_sha256':hashlib.sha256(raw).hexdigest(),'database':sqlite3.sqlite_version,'records':len(docs),'top_k':k,'cases':len(rows),'metric_unit':unit,'scope':'Synthetic labels; retrieval only. Full corpus has no top-k limitation; FTS5 and ERGON share top-k=3, with full-record outputs. Coverage .5 predeclared, not tuned. Relevance is a judgment on this fixture, no hosted LLM, no subscription savings.', 'summary':summary,'rows':rows},ensure_ascii=False,indent=2))
 conn.close()
if __name__=='__main__':main()
