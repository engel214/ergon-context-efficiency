# Changelog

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
