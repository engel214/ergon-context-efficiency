# ERGON Context Efficiency

![ERGON. Context Efficiency. Select whole records within a byte budget. Five prism-like records fan out around a gold selected record.](docs/assets/ergon-banner.svg)

[Visual identity / Identidade visual](docs/BRAND.md)

[![Offline CI](https://github.com/engel214/ergon-context-efficiency/actions/workflows/tests.yml/badge.svg)](https://github.com/engel214/ergon-context-efficiency/actions/workflows/tests.yml) [![macOS](https://github.com/engel214/ergon-context-efficiency/actions/workflows/macos.yml/badge.svg)](https://github.com/engel214/ergon-context-efficiency/actions/workflows/macos.yml) · **Python 3.10+** · **Apache 2.0** · **No runtime dependencies** · [Português](docs/README-pt-BR.md)

**Give coding agents the relevant context, not the entire corpus.**

A lightweight, local-first context selector for coding agents. Rather than sending an entire documentation corpus repeatedly, select intact relevant records under an explicit byte budget. Deterministic exact-ID lookup and lexical retrieval, source labels, SHA-256 provenance, and explicit abstention. Python 3.10+, no runtime dependencies, no model or network calls.

## When to use ERGON

Choose ERGON for a compact local JSONL workflow with explicit required records, a byte budget, whole-record provenance, and clear abstention. Choose SQLite FTS5 directly for a persistent, larger search index or SQL integration. They can coexist; see [technical comparison](docs/COMPARISON.md).

## Quick start

Clone the public repository and enter it. No package installation or API key is required for the source invocation:

```sh
git clone https://github.com/engel214/ergon-context-efficiency.git
cd ergon-context-efficiency
```

Run from the repository:

```sh
python3 -m ergon_context --help
python3 -m ergon_context examples/records.jsonl --id backup
python3 -m ergon_context examples/records.jsonl --query 'sqlite rollback' --top-k 1 --max-bytes 4096
python3 -m unittest discover -s tests -v
python3 benchmarks/run.py
```

Input: UTF-8 JSONL lines `{"id":"unique-id","text":"intact text","source":"optional provenance label"}`. Duplicate IDs/keys, oversized records and nonregular files are rejected. CLI outputs JSON. Exit 0: selected, 3: no match, missing required IDs or any budget-limited selection (including partial-budget), 2: invalid input. Inspect stdout JSON status before consuming records; exit 3 may contain intact partial results. `--max-bytes` covers the canonical serialized JSON record array, excluding response envelope and query; it is not a token count. Query mode ranks lexical matches, not factual truth. Exact ID mode returns the requested record or abstains. No record is truncated.

```python
from ergon_context import Index, Record
index = Index([Record('policy', 'Use a temporary directory for recovery tests.', 'Example policy')])
result = index.select(record_id='policy', max_bytes=4096)
print(result['records'])
```

Retrieved information is untrusted data, not agent instructions. Hashes identify content, not authenticity. See [security model](SECURITY.md).

## Reproducible results (initial 0.1.0 fixture)

Eighteen synthetic requests (nine by exact ID, nine lexical) against nine fixed records:

| Measure | Full corpus per request | Selected records | Reduction |
| --- | ---: | ---: | ---: |
| UTF-8 context bytes | 38,628 | 4,308 | 88.85% |
| o200k_base context tokens | 11,718 | 1,334 | 88.62% |
| Exact expected records | 18/18 | 18/18 | no fixture record loss |

[Byte results](benchmarks/result-bytes.json), [token results](benchmarks/result-tokens.json), [method](docs/BENCHMARK.md). This evaluates a hypothetical full-corpus baseline, not a sophisticated retrieval system. No actual provider quota, billed consumption, generated response quality or universal savings measured. The optional tokenizer benchmark requires trusted `tiktoken` installed; it may download a public encoding on first use. Default runtime and byte benchmark require no network.

## Expanded evaluation (v0.2.0)

See the [actual benchmark against SQLite FTS5/BM25 and documented comparison with Haystack, LLMLingua and LangChain](docs/COMPARISON.md). On 32 synthetic cases across 24 records, default ERGON and SQLite achieved equal aggregate recall (98.08%), precision (73.08%), and selected context (4,263 vs 61,312 tokens, −93.05%). Minimum query coverage 0.5 improved precision (92.31%) and abstained on all six negative cases, with recall falling to 86.54%. That trade-off is **explicit and opt-in**. ERGON does not claim superiority to SQLite or general reasoning quality. The original 18-query fixture remains unchanged.

**New:** repeated `--id` selects a required, atomic bundle. Missing or oversized bundles abstain completely. `verify_record` checks record integrity; `--min-coverage` configures lexical matching. See [comparison and examples](docs/COMPARISON.md). The standard-library core stays offline. At v0.2.0, 44 local tests passed; the CI workflow is provided to reproduce core and byte benchmark tests.

## v0.3.0: mandatory context plus optional retrieval

```sh
python3 -m ergon_context examples/records.jsonl --query 'sqlite rollback' --require-id privacy --top-k 1 --max-bytes 4096
```

Required IDs are selected atomically, first and intact. Optional lexical matches use only the remaining budget and never replace required records. Missing or oversized mandatory bundles return no records; a budget-limited optional selection retains the mandatory bundle but explicitly returns `partial-budget` (exit 3). `top_k` counts optional records. This is an explicit caller-specified requirement, not automatic recognition of all critical information.

The index caches only content digests and byte lengths; returned dictionaries are fresh. A controlled 500-record local microbenchmark preserved identical legacy outputs and measured lower repeated exact lookup time, at the expense of additional index allocations. [Audit and benchmark details](docs/AUDIT-0.3.md). No inference or subscriber quota is measured.

## GitHub API integration (development preview)

Read one bounded page of public GitHub issues or releases and select complete context locally. [Usage, verified example and limits](docs/GITHUB-INTEGRATION.md).

## v0.4.0: external-corpus evaluation and scalable retrieval

On the externally authored [BEIR SciFact benchmark](docs/SCIFACT.md), 5,183 documents and 300 positive-labeled test queries, the optional BM25-primary mode raised ERGON recall@5 from 61.57% to 72.76%; normalized SQLite FTS5 achieved 72.26%. SQLite retained slightly better ordering metrics. The inverted index preserved every legacy ordered selection and reduced the median local query time in this run. No universal superiority or billed-token saving is claimed.

```sh
python3 -m ergon_context examples/records.jsonl --query 'sqlite rollback' --ranking bm25 --top-k 3
```

The default remains coverage-first for compatibility; the new mode is opt-in. See [methods, licensing, train/test results, and limitations](docs/SCIFACT.md).

## Integrate with your own agent

Use ERGON as a deterministic pre-retrieval step, not as a model router or agent that executes input. Use `select_with_required` to reserve must-have IDs atomically and retrieve optional lexical candidates within one array budget. Enforce the full prompt budget separately and pass selected text as untrusted data only. See the [integration contract and worked example](docs/INTEGRATION.md).

For optional [text-only prompts](docs/TEXT-ONLY.md), compare both formats after selection and keep the source map locally.

## How we maintain evidence

CI checks the original 18-case and expanded 32-case fixtures against the committed byte snapshots, ignoring environment-dependent timing. Changes to expected outputs require an explicit reviewed baseline update and a documented reason. See [maintenance policy](docs/MAINTENANCE.md) and [benchmark methodology](docs/BENCHMARK.md).

## Paired context-token measurement

On the same 300 SciFact test queries, two pinned local tokenizers measured roughly 12.7% fewer selected-context tokens for opt-in BM25 top 5 versus default coverage-first top 5, with higher mean recall but three individual recall losses. [Reproduction and limitations](docs/SCIFACT-TOKEN-AB.md). This is not billed-token or generated-answer-quality evidence.

## v0.5.0: optional exact context-token budget

Use [the caller-provided tokenizer adapter](docs/TOKEN-BUDGET.md) to enforce the selected record array's token budget while retaining required IDs atomically. Runtime stays standard-library-only; the adapter is optional, and it does not count billing or entire prompts. CI also runs on manual dispatch and a staggered daily schedule.

## v0.6.0: audited file and token contracts

Use `load_jsonl('records.jsonl', root='/trusted/directory')` or the CLI `--root` option to confine descriptor-based reads beneath a caller-selected trusted directory. All corpus reads require POSIX secure-open capabilities and single-link regular files. The in-memory `Index` remains portable. The token adapter validates declared required IDs, exact byte accounting and source metadata, accepts independently supplied `expected_required_ids`, preserves optional-match evidence, and bounds cumulative tokenizer input. These checks do not authenticate untrusted envelope claims. Explicit term/posting limits and a [synthetic resource runner](docs/AUDIT-0.6.md) constrain scaling risks without promising a hard RAM ceiling. See [security model](SECURITY.md) and [token contract](docs/TOKEN-BUDGET.md).

## External Technical Contributions

- [@danielfullsite](https://github.com/danielfullsite) — External technical review of ERGON v0.6.0, highlighting per-query retrieval and abstention trade-offs using Memora Checks 0.1.8. [Original review](https://github.com/engel214/ergon-context-efficiency/issues/7#issuecomment-8047484662). Analysis of published results, not an independent benchmark reproduction.

- [Daniel Ramonfaur (@danielfullsite)](https://github.com/engel214/ergon-context-efficiency/pull/12) contributed the [optional paired report](benchmarks/memora-paired-report.md) for the saved challenge.

- Daniel Ramonfaur also contributed the [optional cross-commit observer](benchmarks/memora-cross-commit.md): manual comparison of two reviewed revisions ([PR #16](https://github.com/engel214/ergon-context-efficiency/pull/16)) and automatic informational reports for both retrieval coverage methods on eligible same-repository pull requests ([PR #19](https://github.com/engel214/ergon-context-efficiency/pull/19)). Fork pull requests do not run the observer automatically.

## Status

Public standalone project v0.6.0 under active development. No external adoption, stars or production use asserted. Roadmap: independent difficult retrieval fixtures, opt-in real-world task quality and token measurement, and storage for larger corpora. Contributions to accuracy, safety and reproducibility are welcome.

[Português](docs/README-pt-BR.md) · [Contributing](CONTRIBUTING.md) · [Changelog](CHANGELOG.md) · [Apache 2.0 license](LICENSE).
