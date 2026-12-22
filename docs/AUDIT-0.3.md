# ERGON v0.3 — engineering audit and measured trade-offs

22 December 2026. Prior baseline: v0.2.0, commit `b6d1094c0d8a3c2602eb521bd458a22f88de68bc`. Reviewed the core, CLI, tests, benchmark runners and security boundaries. This report is an engineering review, not a formal security certification, an independent scientific study, or proof of provider billing savings.

| Finding | Resolution / evidence |
|---|---|
| Unused CLI import and compact formatting | Removed unused json import, improved CLI and bundle readability. No third-party runtime or lint dependency added. |
| Repeated record hashing/serialization | Cache digest and canonical record byte length at construction. Returned dictionaries are freshly constructed; tests confirm no rehash and mutation isolation. |
| Partial CLI ambiguity | Preserve exit 3 for all incomplete budget outcomes, including partial results. Document JSON statuses and test them. |
| Coverage-first lexical ranking and mixed stop words | Preserve default rankings; no speculative change. Further independently labeled comparative retrieval tests needed. |
| Query/source limits conflated | Separate source limit constant; preserve existing 4096-byte boundary. |
| Corpus size excludes delimiters | Enforce exact canonical full-array size, including brackets and commas; test exact boundary and just over. |
| Very large integer coverage | Validate numeric range before finiteness check to avoid OverflowError; regression tested. |
| Required + optional retrieval previously required application-side merging | New `select_with_required` / `--require-id` provides one explicit budget and atomically selects required records before optional lexical retrieval. Missing required record or insufficient mandatory budget produces no records; optional budget pressure returns explicit partial status. |
| File safety | Existing symlink, JSON duplicate-key and surrogate tests; added controlled inode-change-on-open test and source-bound test. Not a security sandbox; every caller must enforce authorization separately. |
| Cross-version testing | Official SHA-pinned GitHub setup-python workflow for Python 3.10 and 3.12; no third-party Python runtime dependencies. |

## Verification

64 local tests passed. Existing frozen 18- and 32-case byte snapshots matched exactly in case-level outputs and metrics. Thus the new code does not change the measured legacy retrieval behavior. The new required-context mode has focused positive, negative, conflict-version, mutated-result, budget and CLI tests; this is not evidence of automatic discovery of mandatory facts.

### Cache microbenchmark

One local controlled run: 500 synthetic records, 100 exact and 20 lexical queries, five batches; the old and new result objects matched exactly. Machine-specific values; setup measured with tracemalloc and query timings separately.

| Metric | v0.2 baseline | v0.3 candidate |
|---|---:|---:|
| Median batch-normalized exact query | 0.012974 ms | 0.004893 ms |
| Median batch-normalized lexical query | 0.543383 ms | 0.516831 ms |
| Peak traced index allocation | 335630 bytes | 421362 bytes |
| Setup with tracemalloc | 83.891 ms | 82.492 ms |

This run suggests fewer repeated exact lookup operations (about 62% lower median local time) while using about 86 kB more traced allocations (26% relative). It does not demonstrate lower overall application latency, generalized hardware performance, or token/billing savings. Reproduce using `benchmarks/compare_cache.py` with a locally downloaded, reviewed v0.2 core from the baseline revision. This explicit benchmark runs the provided *trusted* baseline source; it is not part of the runtime.

## Competitive perspective

[Context Mode](https://github.com/mksglu/context-mode) integrates sandboxed tool outputs and SQLite retrieval across agents. [RTK](https://github.com/rtk-ai/rtk) reduces command output, and [LLMLingua](https://github.com/microsoft/LLMLingua) performs learned prompt compression. These are different mechanisms and their published percentages cannot be directly compared with the ERGON synthetic full-corpus baseline. ERGON's possible differentiator is the small explicit, byte-budgeted mandatory-context contract, not a claim of novelty in lexical search. Measure on equivalent tasks before asserting superiority.

Next: frozen new benchmark corpus, stronger baseline and real task-quality evaluation; optional tokenizer accounting behind an audited dependency interface; large-corpus memory/scalability. Preserve honest metrics and no paid service by default.
