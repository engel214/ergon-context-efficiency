# Independently published corpus: BEIR SciFact

We evaluated ERGON on the externally authored [SciFact](https://github.com/allenai/scifact) dataset as distributed by [BEIR](https://github.com/beir-cellar/beir/wiki/Datasets-available). The questions and relevance annotations were written by the dataset creators, not ERGON. Our benchmark runner and analysis are internal, not an independent third-party evaluation. Scientific claim retrieval is not a programming-task quality benchmark.

## Reproduce

Obtain the SciFact ZIP separately from the [BEIR dataset distribution](https://public.ukp.informatik.tu-darmstadt.de/thakur/BEIR/datasets/scifact.zip). This repository does not redistribute its raw documents or claims. See the [dataset license](https://github.com/allenai/scifact/blob/master/LICENSE.md) (claims/evidence annotations CC BY 4.0; abstracts from S2ORC under ODC-By 1.0) and original paper [Fact or Fiction: Verifying Scientific Claims](https://arxiv.org/abs/2004.14974). BEIR's source dataset may have additional terms; review them for your usage.

```sh
python3 benchmarks/scifact.py /path/to/scifact.zip --split train
python3 benchmarks/scifact.py /path/to/scifact.zip --split test
```

Measured archive SHA-256: `536e14446a0ba56ed1398ab1055f39fe852686ecad24a6306c80c490fa8e0165`. 5,183 documents; 809 train and 300 test queries with positive relevance labels. Each document combines title and abstract. Top-k 5, per-query canonical context budget 100,000 bytes. SQLite 3.49.1 with the same normalization of document and query terms, OR query and its native BM25 ranking. ERGON uses a BM25-style score with either coverage-first or score-first ordering. The previously proposed score-first mode is explicit opt-in, preserving legacy behavior without tuning on external labels; the default baseline had already been measured on test before the opt-in comparison, so this is not a blind evaluation. No LLM calls or published corpus content.

## Test split (300 queries)

| Method | Recall@5 | Precision of returned | nDCG@5 | MRR@5 | Whole record bytes | Query p50 ms |
|---|---:|---:|---:|---:|---:|---:|
| ERGON v0.3 (prior) | 61.57% | 13.33% | 0.5412 | 0.5257 | 2,978,734 | 11.339 |
| ERGON v0.4 coverage-first | 61.57% | 13.33% | 0.5412 | 0.5257 | 2,978,734 | 3.917 |
| SQLite FTS5 normalized | 72.26% | 15.67% | 0.6435 | 0.6257 | 2,565,743 | 5.262 |
| ERGON v0.4 BM25-primary | 72.76% | 15.73% | 0.6406 | 0.6207 | 2,569,415 | 3.756 |

All returned records match original serialized records exactly; the default pipeline produced the exact same ordered selections as v0.3 for all 300 queries. BM25-primary improved recall by 11.19 percentage points relative to ERGON default, and by 0.50 points relative to this SQLite configuration. SQLite retains slightly higher nDCG and MRR, and uses slightly fewer context bytes. We do **not** claim broad superiority or statistical significance. The train split shows a similar directional benefit for BM25-primary (72.87% recall, versus 72.32% for SQLite and 62.73% coverage-first).

[Train metrics](../benchmarks/scifact-train-result.json) · [Test metrics](../benchmarks/scifact-test-result.json) · [Runner](../benchmarks/scifact.py).

### Local index scaling

The v0.4 inverted postings index replaces repeated per-record scanning. One controlled prior/candidate synthetic benchmark on 500 records (100 exact and 20 lexical queries, 5 batches, exact output equality):

- Peak traced index allocations: 431,354 → 197,641 bytes (54.2% lower in this specific run).
- Median lexical time: 0.507125 → 0.276744 ms (45.4% lower).
- Median exact lookup: 0.004928 → 0.004905 ms (essentially unchanged).

`benchmarks/compare_cache.py` with a locally obtained, reviewed v0.3 source file reproduces the measurement; no network and no hidden data. Timings and memory differ by workload, OS and interpreter. The real-corpus benchmark's query timings include ERGON returned JSON records and SQLite budget enforcement, not file reading, indexing or LLM inference. Corpus cap remains 10 MB canonical bytes; larger persistent indexes still need development. No subscription or provider-token savings are inferred from this experiment.

## Limitations & next stage

72.76% recall is not a satisfactory guarantee for mandatory evidence: callers should supply known required IDs or use a larger evaluated retrieval/fallback policy. No multilingual, code repair, real answer-quality, semantic retrieval or provider billing benchmark yet verifies our claims. Keep the legacy ranking default, offer BM25-primary for evaluated workloads, and report failed cases rather than redefining targets.
