# Maintainer roadmap

Current: 0.4.0 early public development; no adoption metrics are claimed. We commit to evaluating improvements against documented fixtures and reporting regressions openly.

- v0.3 delivered: explicit required-first retrieval, digest/length cache and stronger regression coverage. Next: independently supplied difficult retrieval fixtures, case-level failure taxonomy and optional semantic backend only if tested with a zero-dependency core fallback.
- v0.4 delivered: internal inverted postings index, explicit BM25-primary option, SciFact public test dataset and comparative evidence. Next: persistent index and incremental rebuild where justified; evaluate domain-specific multilingual/code workloads and larger corpora.
- v0.5 candidate: opt-in tokenizer budgets and agent adapters; preserve exact records, limited output and no automatic external provider calls.
- Ongoing: maintain CI, respond to legitimate issue reports, review contributions, document security limits, release only verified improvements. No claims of users or funding before evidence.

The project welcomes contributions of publicly licensed benchmark data and independent comparisons. It does not include any proprietary parent-system implementation or user data.
