# Technical comparison and reproducible evidence

Date: 2026-12-22. ERGON Context Efficiency is an initial independent project for auditable local selection, not a replacement for modern semantic retrieval or learned prompt compression. We compare actual retrieval contracts and test what runs locally. No competitor source code is copied or republished.

## Alternatives and the right use case

| Alternative | What it does | When to choose it | ERGON difference | Evidence |
|---|---|---|---|---|
| SQLite FTS5 | Search engine with indexing, query syntax and BM25 ranking | Persistent full-text retrieval, large data or SQL integration | Small dependency-free Python API, intact records, byte-budget abstention, exact bundles and record digests | [FTS5 documentation](https://sqlite.org/fts5.html); executed below |
| Haystack InMemoryBM25Retriever | Keyword retriever inside a configurable retrieval pipeline | Existing Haystack applications and pipeline composition | Standalone selector without a framework, with an explicit byte and provenance contract | [Haystack documentation](https://docs.haystack.deepset.ai/docs/3.5/inmemorybm25retriever); documented only, not executed |
| LLMLingua / LLMLingua-2 | Learned compression of prompts through model-based scoring/token removal | Token-level compression of free text where fidelity has been measured | Whole-record selection never rewrites the selected record or loads a model; it cannot compress within one selected record | [Microsoft repository](https://github.com/microsoft/LLMLingua); documented only, not executed |
| LangChain retrievers/compressors | Retrieval and contextual document compression via configurable integrations | Existing agent chains, richer connector/model integrations | Small inspectable contract, no default network, no model, no third-party runtime dependencies | [Retriever integrations](https://docs.langchain.com/oss/python/integrations/retrievers); documented only, not executed |

Prefer established tools for their strengths. ERGON can coexist alongside them. We make no claim of broad superiority; SQLite may be faster or more scalable, learned compression may retrieve or compress semantically better, and framework integrations offer more breadth.

## Fixed 32-case benchmark — actual local comparison

The [fixture](../benchmarks/challenge_fixture.json) is 24 synthetic records with overlapping terminology, version pairs, Portuguese accents, multi-record expectations and six negative queries. There are 26 labeled positive queries; six negative controls should abstain. Top-k=3 for SQLite and ERGON; the full-corpus hypothetical baseline gives all records and therefore is not top-k constrained. Lexical preprocessing is the same for SQLite query construction and ERGON; SQLite uses its own FTS5 tokenizer and rank. Coverage threshold 0.5 was set before running, not tuned against these labels. Tokenizer counts canonical serialized record arrays using o200k_base. No prompt envelope, generated answer, API billing or external service is evaluated.

| Method | Mean positive recall | Mean positive precision | Exact positive sets | Negative abstentions | Context tokens | Reduction vs full |
|---|---:|---:|---:|---:|---:|---:|
| Full-corpus hypothetical | 100% | 5.29% | 0/26 | 0/6 | 61,312 | 0% |
| SQLite FTS5/BM25 | 98.08% | 73.08% | 11/26 | 4/6 | 4,263 | 93.05% |
| ERGON default | 98.08% | 73.08% | 11/26 | 4/6 | 4,263 | 93.05% |
| ERGON minimum coverage 0.5 | 86.54% | 92.31% | 21/26 | 6/6 | 2,209 | 96.40% |

All returned records match their source records exactly. ERGON's default matches the aggregate retrieval and context-token results of SQLite in this fixture; it does **not** defeat SQLite. Stricter coverage reduces context and false positives **at the cost of recall**. Use the default for higher-recall lexical discovery; use explicit atomic ID bundles when the required records (including conflicting policy versions) are known. The strict threshold is opt-in; do not claim it preserves all relevant information. Synthetic evidence does not establish production/general-purpose answer quality, quota savings, or better performance on other corpora. Larger independent benchmarks are welcome.

[Byte results](../benchmarks/challenge-bytes.json) · [Token results](../benchmarks/challenge-tokens.json) · [Runner](../benchmarks/compare.py). Reproduce `python3 benchmarks/compare.py`; `python3 benchmarks/compare.py --tokenizer o200k_base` uses optional tiktoken and cached public encoding. SQLite FTS5 support is required for this benchmark, not the ERGON runtime.

## More defensible use: exact required records

```sh
python3 -m ergon_context examples/records.jsonl --id backup --id privacy --max-bytes 4096
```

The whole explicitly required bundle is returned in order, or no records are returned when a required ID is absent or the budget is too small. `verify_record` checks returned hashes against unchanged record contents. Neither an unkeyed hash nor exact selection verifies a factual claim or author identity. Untrusted records are data, never agent instructions.
