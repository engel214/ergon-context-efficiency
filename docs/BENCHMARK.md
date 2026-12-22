# Benchmark protocol

Nine original synthetic documentation records in `benchmarks/run.py`; no private corpus, conversations, proprietary code or third-party documents. For all 18 requests the baseline serializes the entire corpus, while the candidate returns one intact source record. Nine requests provide ID and nine lexical words. Exact equality of the target record, source and digest determines a pass. Additional no-match and low-budget controls must abstain. 

Measures UTF-8 JSON bytes or local o200k_base tokenizer counts using tiktoken 0.14.0. No generation, billed tokens, model calls, cached input or quotas. Query and response envelope excluded consistently. Timing reflects local selection only. Synthetic fixtures are deliberately small and favor matches; they are not a blinded holdout or statistical proof of general quality. No external adoption asserted.

Reproduce `python3 benchmarks/run.py` or `python3 benchmarks/run.py --tokenizer o200k_base` (requires trusted tiktoken, optional public encoding download if not cached).
