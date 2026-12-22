# Maintenance and release policy

The mission of ERGON is useful, auditable local context selection with measurable trade-offs.

## Cadence
- Daily review of CI, regressions, newly reported issues and relevant security findings when access is available.
- Weekly technical review of retrieval methods, benchmark coverage, compatibility and the highest-impact roadmap item.
- Publish only meaningful tested changes, not cosmetic commits merely to create activity. This is a maintenance target, not a service-level guarantee.

## Release gates
1. Propose an isolated change and document the problem, scope and trade-offs.
2. Keep the standard-library runtime offline. Review new dependencies and third-party licenses separately.
3. Run the full test suite and freeze test fixtures before comparing. CI verifies existing byte benchmark records exactly (platform-specific durations are not gates).
4. If expected retrieval changes, explain every affected case and the quality trade-off. Never erase a failing case or move a benchmark target to inflate the claim.
5. Review changes for secret leakage, authorization assumptions and unsafe input behavior. No private data, credentials, or unrelated proprietary code.
6. Promote only when checks pass, retain the prior version, document rollback and update reproducible evidence and changelog.

## Independent evaluation and contributions

External users can reproduce the public fixtures and submit their own authorized, reproducible cases. Do not send personal data, secrets, private code, or unlicensed corpora. See [contributing](../CONTRIBUTING.md), [security](../SECURITY.md), and [roadmap](ROADMAP.md). Report actual platform-specific performance and limitations. No invented adoption, endorsement, credit savings, or superiority claims.

Maintained by Yan Engel. Development is open under the repository MIT license.

## v0.6 compatibility checks
The regular offline test matrix covers Linux on Python 3.10/3.12 and macOS Python 3.12, with exact historical benchmark snapshots checked on Linux and macOS. Release commits/tags must agree with source, package metadata, changelog and documented version. Package smoke tests build an isolated wheel using the declared setuptools build dependency, install it without runtime dependencies and invoke the installed CLI outside the checkout. Packaging smoke may use the public build-dependency index; it is separate from the offline selection/regression core and is not run as a scheduled daily dependency fetching job.
