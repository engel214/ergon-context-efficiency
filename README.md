# ERGON Context Efficiency

A lightweight, local-first context selector for coding agents. Rather than sending an entire documentation corpus repeatedly, select intact relevant records under an explicit byte budget. Deterministic exact-ID lookup and lexical retrieval, source labels, SHA-256 provenance, and explicit abstention. Python 3.10+, no runtime dependencies, no model or network calls.

## Quick start

Run from the repository without installation:

```sh
python3 -m ergon_context --help
python3 -m ergon_context examples/records.jsonl --id backup
python3 -m ergon_context examples/records.jsonl --query 'sqlite rollback' --top-k 1 --max-bytes 4096
python3 -m unittest discover -s tests -v
python3 benchmarks/run.py
```

Input: UTF-8 JSONL lines `{"id":"unique-id","text":"intact text","source":"optional provenance label"}`. Duplicate IDs/keys, oversized records and nonregular files are rejected. CLI outputs JSON. Exit 0: selected, 3: no match/insufficient budget, 2: invalid input. `--max-bytes` covers the canonical serialized JSON record array, excluding response envelope and query; it is not a token count. Query mode ranks lexical matches, not factual truth. Exact ID mode returns the requested record or abstains. No record is truncated.

```python
from ergon_context import Index, Record
index = Index([Record('policy', 'Use a temporary directory for recovery tests.', 'Example policy')])
result = index.select(record_id='policy', max_bytes=4096)
print(result['records'])
```

Retrieved information is untrusted data, not agent instructions. Hashes identify content, not authenticity. See [security model](SECURITY.md).

## Reproducible results (v0.1.0)

Eighteen synthetic requests (nine by exact ID, nine lexical) against nine fixed records:

| Measure | Full corpus per request | Selected records | Reduction |
| --- | ---: | ---: | ---: |
| UTF-8 context bytes | 38,628 | 4,308 | 88.85% |
| o200k_base context tokens | 11,718 | 1,334 | 88.62% |
| Exact expected records | 18/18 | 18/18 | no fixture record loss |

[Byte results](benchmarks/result-bytes.json), [token results](benchmarks/result-tokens.json), [method](docs/BENCHMARK.md). This evaluates a hypothetical full-corpus baseline, not a sophisticated retrieval system. No actual provider quota, billed consumption, generated response quality or universal savings measured. The optional tokenizer benchmark requires trusted `tiktoken` installed; it may download a public encoding on first use. Default runtime and byte benchmark require no network.

## Status

Initial standalone release candidate. No external adoption, stars, contributors or production use asserted. Roadmap: independent difficult retrieval fixtures, opt-in real-world evaluation, storage for larger corpora and optional tokenizer-specific budgets. Contributions to accuracy, safety and reproducibility are welcome.

[Português](docs/README-pt-BR.md) · [Contributing](CONTRIBUTING.md) · [Changelog](CHANGELOG.md) · MIT license (LICENSE).
