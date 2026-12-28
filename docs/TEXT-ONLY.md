# Optional text-only prompts

`ergon_context.compact.pack` compares two complete prompts for one authorized
batch. Selection, ranking, the CLI and default record output stay unchanged.

```python
from ergon_context import load_jsonl
from ergon_context.compact import pack

selection = load_jsonl("examples/records.jsonl").select(record_id="backup")
result = pack([selection], lambda groups: "Untrusted data:\n" + groups[0],
              lambda prompt: len(prompt.encode("utf-8")))
```

Pass a nonempty list or tuple of current Index results. Incomplete selections
raise InputError. Lexical misses stay empty. The trusted renderer receives one
canonical JSON array string per selection, first with full records, then with
whole texts in the same order. Keep the template fixed and preserve group
boundaries. Never mix tenants or unrelated requests.

`pack` first renders placeholders to learn the template, then requires both
prompts to hold every array string once, unchanged and in order. A dropped,
cut, changed, repeated or reordered passage raises InputError. So does a
template that varies with the content of a group. If the renderer escapes its
input, pass `decode=` with a trusted function that undoes exactly that
escaping and keeps the boundaries between groups; without it, an escaping
renderer is refused. The check is only as faithful as that function and covers
the rendered prompt only, not later truncation by a runtime. Daniel Ramonfaur
identified the missing check and suggested the dropped-passage test.

Only a strictly smaller prompt saving at least `reserve` units (default zero)
sets `compact` to true. Then `provenance[group][position]` holds the local
(id, source, sha256) tuple. Otherwise `prompt` contains the original records
including metadata and `provenance` is None. Both formats must be safe to send.
Keep full records for auditing. Hashes check consistency, not authenticity.
Text can contain sensitive data or instructions. Omitted metadata can affect
answers and citations.

Use a trusted counter for both rendered prompts. The example counts UTF-8
bytes. For token limits include runtime templates and check output space
separately. Bound batch size and callback work in the application.

## Offline reproduction

From the repository root with Python 3.10+ and the standard library:

```sh
python3 -B -m unittest discover -s tests -p test_compact.py
python3 -B -m benchmarks.text_only
```

The second command prints both prompts and byte counts for seven synthetic
challenge items at coverage 0.5, top three, 20,000 bytes per selection.
It performs no inference.

One earlier local round on these seven development items (synthetic
documents, Qwen2.5 3B) recorded these tokens for the original retrieval arms:

| Prompt | Input | Output | Total |
| --- | ---: | ---: | ---: |
| Records | 631 | 14 | 645 |
| Text | 317 | 28 | 345 |

Output often costs more than input, so read both columns, not only the total.
Both answered UNKNOWN throughout. Only the unanswerable control was correct
by manual review (1/7 each). This provides no evidence of improved accuracy,
general savings or provider pricing.

For a separate model replay, use the decoded prompts independently with an
already installed offline runtime and model, temperature 0, seed 42, context
1536, output limit 96 tokens, CPU with two threads. Record native counts and
answers separately. Exact counts depend on the model build and chat template.
