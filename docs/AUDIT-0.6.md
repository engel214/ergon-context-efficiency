# ERGON v0.6.0 — independent maintenance audit

This release hardens the **public standalone context selection package**, not any private system. No runtime dependency, hosted inference, external action authorization or private data was added. The older complete-record rankings and frozen byte benchmark fixtures are preserved; new exact/bundle response metadata is additive.

| Finding | Remediation / evidence |
|---|---|
| In-place file changes and hardlinks could pass earlier lstat/open identity checks. | Single-link file, full before/open/after descriptor stat comparison, exact bounded read, explicit unsupported capability rejection. Synthetic tests modify temporary files deterministically. |
| Explicit selected path could traverse caller-unchecked ancestors. | Default caller-trusted ancestry documented; optional trusted-root directory descriptors refuse symlinks, absolute/parent paths and cross-device traversal below that root. |
| Earlier token adapter checked individual hashes but not the complete bundle contract or actual selected byte array size. | Add mandatory declaration, verify exact actual byte count, source status/mode/membership/optional counts, support caller's independent expected IDs; legacy serialized bundles need independent IDs if declaration absent. No authenticity claim. |
| Optional source no-match disappeared after token fit and callback could observe caller mutations. | Preserve source optional status and freeze validated row copies/metadata before callback; redacted adapter errors. |
| Array/prefix allocation could amplify resource usage. | Enforce 10 MB canonical array bound; cap cumulative serialized input sent to tokenizer (128 MiB default, caller may lower). Explicit incomplete status, no guessed or additive counts. Limit index to 250,000 distinct terms and 1,000,000 posting entries. |
| Previous tests used Linux only and did not check installed distribution version. | Add macOS regression job, CI tag/source/pyproject/changelog/version checks and build/installed CLI smoke. Payload has no runtime dependencies. |

## Synthetic resource envelope (not a quality benchmark)

Run in a separate process on your hardware:

```sh
python3 -B benchmarks/resource_envelope.py --target-bytes 1000000 --profile common
python3 -B benchmarks/resource_envelope.py --target-bytes 5000000 --profile mixed
python3 -B benchmarks/resource_envelope.py --target-bytes 9000000 --profile rare
```

Each generated corpus uses complete deterministic synthetic records, target canonical byte size, repeated common or distinct lexical terms, three predefined probes and seven warm repeats. Build timing includes tracing overhead, peak Python traced allocations describe index construction only, and whole-process RSS is a separate platform-dependent peak. A refusal at a posting limit is explicitly reported rather than hidden. The CI runs a small synthetic fixture to ensure the runner works, not to gate platform performance. These boundaries limit selected work, not every CPU, memory, or wall-clock cost.

### Candidate measurements (Linux, Python 3.12.16, separate local cloud processes)

| Synthetic profile | Canonical bytes / records | Outcome | Peak Python traced build allocations | Whole-process RSS |
|---|---:|---|---:|---:|
| common / 1 MB target | 999,001 / 999 | measured | 698,763 bytes | 17,821,696 bytes |
| mixed / 5 MB target | 4,999,249 / 4,194 | measured | 57,331,626 bytes | 148,189,184 bytes |
| rare / 9 MB target | 8,998,769 / 6,502 attempted | distinct-term limit refusal | 67,595,209 bytes | not collected |

These single-process measurements demonstrate amplification and an explicit safe refusal at a distinct-term limit, not a measured improvement ratio, a hard memory bound, or Mac behavior.

The existing SciFact test archive was separately obtained with the original SHA-256 `536e14446a0ba56ed1398ab1055f39fe852686ecad24a6306c80c490fa8e0165`. On 5,183 records and 300 positive-labeled test queries, the v0.6 candidate reproduced the previous recall@5 (61.5667% default, 72.7611% BM25-primary and 72.2611% SQLite normalized, now SQLite 3.55.0), nDCG, MRR, complete recall counts and context-byte aggregates exactly. All records remained intact. The 8,445,828-byte canonical corpus complied with the new bounds. Neither the dataset nor private sources are redistributed.

## Evaluation still outstanding

SciFact is externally authored but the existing evaluation was performed internally on positive-labeled scientific retrieval, not agent tasks; see [the original methodology and results](SCIFACT.md). A robust next benchmark should preregister unseen multilingual coding/search tasks, negative cases, mandatory evidence IDs and paired comparison with normalized SQLite and current retrieval/prompt-compression baselines at the relevant layer. Score both task correctness/abstention and input/output tokens using actual encoding; report paired recall uncertainty and CPU/RSS/timing distributions. Do not equate context-byte reductions or this new resource profile with provider quota, billing or quality preservation.

No automatic publication or authentication decision is performed by ERGON. Use independently trusted record sources and digests, separate application authorization, and proven storage/recovery systems for their distinct responsibilities.
