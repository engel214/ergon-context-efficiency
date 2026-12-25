# Optional paired report for saved challenge rows

This optional example compares the two saved methods in `challenge-bytes.json` query by query, using Memora Checks **0.1.10**. It reads the published synthetic rows offline; it does **not** rerun ERGON, change its core, or add a runtime dependency. Results are from the checked-in v0.6.0 fixture and should not be treated as an independent reproduction, a production quality claim, external adoption, or an answer-quality evaluation.

Original report and integration tests by Daniel Ramonfaur (@danielfullsite), [PR #12](https://github.com/engel214/ergon-context-efficiency/pull/12). Memora Checks is separately licensed under Apache-2.0. No package code is bundled.

Use Python 3.10+ on Linux or macOS with a trusted working directory. Input is a regular UTF-8 ergon-context-comparison/1 file (4 MiB maximum, 1–4096 rows, k from 1 to 4096). Use ranked methods only. IDs use 1–128 ASCII letters, digits, dots, colons, underscores or hyphens. Lists must contain distinct string IDs without null placeholders. The summary uses the supplied rows, including subsets, rather than stored aggregate counts. Partial exports after I/O failure must be discarded. Use a fresh, private output directory for each attempt.

From the repository root:

```sh
work=$(mktemp -d) || exit 1
python3 -m venv "$work"/env
"$work"/env/bin/python -m pip install memora-checks==0.1.10
"$work"/env/bin/python benchmarks/memora_paired_report.py benchmarks/challenge-bytes.json
"$work"/env/bin/python -m unittest discover -s benchmarks -p 'test*paired*.py' -v
```

For offline setup use a preverified local wheel with pip --no-index --no-deps. The illustrated installation requires network access; the report and tests use local files. The fixture's `top_k` is used for both comparisons. Optionally choose the two method names as positional arguments. To export the inputs for the Memora Checks ranked CLI, first create an empty directory, then run:

```sh
mkdir "$work"/jsonl
"$work"/env/bin/python benchmarks/memora_paired_report.py benchmarks/challenge-bytes.json ergon_default ergon_coverage_0_5 --jsonl-dir "$work"/jsonl
"$work"/env/bin/python -m memora_checks "$work"/jsonl/before.jsonl "$work"/jsonl/after.jsonl --k 3
```

The reporting script exits **0** when successfully producing a report even when it identifies regressions; it exits **2** for an input, dependency, or output error. The Memora Checks ranked CLI is a separate optional gate: with default settings it exits **1** for the five regressions in this snapshot (and **0** with no regression). Do not treat the script's 0 as evidence that no regressions were found. The export directory must already exist and be empty, to avoid overwriting files. To re-run, use a new empty directory.

Expected report for the checked-in snapshot: mean recall@3 for 26 answerable queries changes from 0.9808 to 0.8654, while correct abstentions on six negative queries rise from 4/6 to 6/6. q14, q23, q24, q25 and q26 lose evidence; n04 and n06 correctly abstain. The coverage variant also returns no records on the answerable q23 and q26: correct negative abstentions alone are not a complete measure of the trade-off.

This example compares top-k source IDs and treats an empty expected list as a negative/abstention case. It does not score precision, rank improvements when no relevant source is lost, refusal reasons, retrieval latency, generated-answer quality, billed tokens or real-world users. The 32 queries are synthetic, and results depend on the saved rows and evaluation definitions. The ranked CLI can name lost sources and their ranks. Changes classified `lower` reflect lower rank for a retained relevant source; compare classification semantics with the installed package before using this report as a CI policy.
