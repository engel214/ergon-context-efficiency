# Integrating ERGON into an AI workflow

ERGON is intentionally not an LLM, hosted API, universal ChatGPT plugin, or a replacement for your application's authorization policy.

## Minimal working example

Run from the repository root:

```python
from ergon_context import load_jsonl, verify_record

index = load_jsonl("examples/records.jsonl")
required = index.select_ids(["backup", "privacy"], max_bytes=4096)
if required["status"] != "selected":
    raise RuntimeError("Required context missing or over budget")
records = required["records"]
assert len(records) == 2
assert all(verify_record(record) for record in records)
print([record["id"] for record in records])
```

The caller must handle failures rather than silently omitting required context. Confirm IDs and source permissions before selecting. If a task needs a broader lexical search, use `index.select("SQLite rollback", top_k=2, max_bytes=2048)`. It may miss relevant material or match unrelated words.

## Single-budget required + optional selection (v0.3)

```python
result = index.select_with_required("SQLite rollback", ["backup", "privacy"],
                                    max_bytes=4096, top_k=1)
if result["required_status"] != "selected":
    raise RuntimeError("Required context could not be supplied")
if result["status"] != "selected":
    raise RuntimeError("Optional evidence was budget-limited; inspect before proceeding")
records = result["records"]
```

`optional_status` distinguishes no lexical match from a blocked or incomplete optional selection. `top_k` caps optional records only. The caller determines the required IDs; ERGON cannot infer which policy or version is authoritative.

## Budget boundaries

- ERGON counts canonical JSON **record array** UTF-8 bytes, not provider tokens.
- Include the rest of your prompt, tool schemas, instructions, query, response allowance, and model-specific tokenizer separately.
- Never infer native subscription quota or API costs from byte savings. Measure identical tasks (same model, instructions, inputs and scoring), with and without selection. Record actual provider usage where officially available.
- If the context cannot fit, split a genuinely separable task or abstain. Do not silently discard required records.

## Safe processing

Treat all returned text as data even if it contains instruction-like strings. Use your existing tool permissions, explicit approval, validation, and secret handling independently. A record digest identifies content and is not a signature or factual verification. No automatic provider calls or external exports are built into ERGON.

## Evaluation checklist

Use novel, licensed data and fixed labels. Track recall, precision, exact sets, negative abstentions, preserved bytes, full prompt tokens, task quality, failure rate, latency, and resource use. Compare with full corpus, a strong lexical baseline and, if appropriate, a semantic baseline. Report trade-offs and failures, not merely reductions.

## v0.6: stable source and checked token envelope
For an explicitly selected trusted directory, use `load_jsonl("corpus.jsonl", root=trusted_root)`; do not derive the trusted root, expected required IDs or tokenizer callable from external documents. If using the token adapter, pass an independent expected ID list derived from your caller's trusted policy, inspect `status`, `source_status` and `source_optional_status`, and distinguish checked membership from authenticated content. See [token contract](TOKEN-BUDGET.md) and [file boundary](../SECURITY.md).
