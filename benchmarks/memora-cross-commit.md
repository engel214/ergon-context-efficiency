# Optional independent cross-commit report

This workflow complements ERGON's native offline report in #15. It compares the *same* synthetic retrieval method across two ERGON commits, using the separately installed Memora Checks 0.1.10 package. Nothing changes in the native report, production runtime, or default test dependency set.

The shared four-case fixture is ERGON #13, including rank 1 → 2, partial loss, empty answerable and unchanged control. Rank-only changes are informational. Lost and gained expected IDs are shown individually even when the average stays flat. Questions added, removed, relabeled or whose text changed are excluded from the paired recall denominator and listed separately. Newly non-abstaining negatives and newly/already empty answerable cases are distinct. This measures synthetic retrieval evidence, not generated-answer quality or release approval.

## Review and manual test

- Do not make this a required check. It runs by itself only on `pull_request`, for branches of this repository that change `ergon_context/`, `benchmarks/challenge_fixture.json` or `benchmarks/compare.py`. It compares the head with the commit where the branch left its target and prints one summary for each method, `ergon_default` and `ergon_coverage_0_5`, from the same two snapshots. Everything else, forks included, stays manual.
- For a manual run, a maintainer must review the workflow ref and both exact full commit SHAs before entering them and affirming the reviewed checkbox. Use commits from this repository; forks never run automatically. Do not run on confidential data. The runner is not a sandbox for untrusted code.
- Read-only repo permission; no configured secrets, no persisted checkout credentials, no PR comments or artifact uploads. The challenge runs with sanitized environment, uses the default local bytes mode, and the final output is job summary only. GitHub's hosted runner and package installation require network services. The workflow pins the two actions, Python version, Memora wheel hash and benchmark harness blob. Do not infer offline network enforcement or free CI quota.
- The comparison requires the fixed, reviewed harness blob `db03e58340d382b93d87252eb6c17b5e5658953c` (k=3; coverage threshold 0.0 or 0.5). A harness change requires review, not silent comparison: the run says "Not compared" and ends red, so it never reads as a clean result. Fixture changes are explicitly disclosed; they may reflect changed corpus content rather than changed retriever behavior.
- Findings return 0; malformed or incompatible input returns 2; a failed benchmark or installation is an execution error, not a clean result. A run with no comparable queries has no verdict.
- To reproduce the adapter locally without CI, install the exact verified wheel in an isolated venv using the lockfile (or a predownloaded wheel with no network access), then run:
  ```sh
  python -m unittest discover -s benchmarks -p test_memora_cross_commit.py -v
  python benchmarks/memora_cross_commit.py base.json head.json --base-sha BASE_40_HEX --head-sha HEAD_40_HEX --method ergon_default
  ```
  Generate the two JSON files from their respective reviewed revisions with `python benchmarks/compare.py --tokenizer none`. Use full actual SHAs, never placeholders. The native #15 report remains unchanged.

The tests for this adapter are run by hand, with the command above. ERGON's CI does not run them: its test pattern does not match the file name, and they are skipped when `memora-checks` is not installed.
