# Changelog

## 0.6.0 — 2026-12-22
- Stable bounded POSIX file reads; reject hardlinks, same-inode changes and unsafe rooted path traversal. Optional trusted-root CLI/API; in-memory retrieval remains portable.
- Include declared required IDs in exact/bundle responses. Validate the adapter envelope and exact bytes; optional independent expected IDs, preserve optional-match metadata and bound cumulative tokenizer work. Older serialized exact/bundle envelopes need an explicit independent ID list; legacy retrieval and byte fixtures remain unchanged.
- Explicit limits for distinct terms and posting entries; synthetic resource-envelope runner. Extend CI with macOS, version consistency and package smoke checks; no runtime dependency added. Modern SPDX package license metadata (setuptools 77+ build-only).

## 0.5.0 — 2026-12-22
- Optional exact selected-record token budget via trusted counter; required-first integrity, explicit incomplete states, no added runtime dependency.
- 11 additional regression tests and actual local o200k_base example. Daily/manual CI verification.

## 0.4.0 — 2026-12-22

- Inverted lexical index with identical legacy ordering, optional explicit BM25-primary ranking, seven new tests.
- Evaluation against an external corpus (BEIR SciFact, 5,183 records, 809 positive-labeled train and 300 test queries) with SQLite baseline; reports aggregate metrics, limitations and licensed dataset origin without redistributing content.
- 71 local regression tests; previous byte fixtures unchanged. Published independent-corpus evidence is internally executed, not an independent third-party review.

## 0.3.0 — 2026-12-22

- Combined mandatory bundle + lexical retrieval with explicit partial-budget and missing-required statuses.
- Cache record digests and byte lengths; return fresh dictionaries, enforce exact corpus array bound and reject extreme invalid coverage safely.
- 16 new focused regression tests; 64 local tests and unchanged frozen byte benchmark snapshots. Documented microbenchmark trade-off and explicit CLI statuses.
- CI matrix for Python 3.10 and 3.12.

### Additional improvements since 0.2.0

- Contributor-facing project identity, onboarding and integration guide, maintenance policy and case-level byte benchmark regression gate. Existing runtime and metrics unchanged.

## 0.2.0 — 2026-12-22

- Atomic required-record bundles, explicit lexical coverage threshold, content-fingerprint verifier and 15 additional regression tests.
- 32-case labeled fixture, actual comparison with SQLite FTS5, documented trade-offs, competitor references, roadmap and reproducible offline CI.
- No external adoption, billing or universal quality claims.

## 0.1.0 — 2026-12-22

Initial standalone candidate: exact ID and lexical selection, source and SHA-256 fingerprints, strict JSONL validation, explicit budget abstention, CLI/library, 29 unit/CLI tests and synthetic benchmark. No hosted integrations.
