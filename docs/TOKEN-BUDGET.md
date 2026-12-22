# Token budget adapter — v0.6.0 (introduced in v0.5.0)

ERGON's responsibility is **context selection and budget**, not trust authorization (CERBERUS), recovery (AION), hosted model routing or subscription billing. The previous byte-budget contract is preserved. `fit_token_budget` optionally applies an exact, caller-provided tokenizer to the canonical selected record array after ordinary retrieval. Required records are atomic even under the new token budget; optional records are added in ranked order and the first non-fitting candidate stops selection. No silent substitution, truncation, or assumption that source retrieval is complete.

```python
from ergon_context import load_jsonl
from ergon_context.budget import fit_token_budget
# Caller supplies an already available and trusted exact tokenizer.
import tiktoken  # optional; not part of ERGON's dependencies
enc = tiktoken.get_encoding("o200k_base")
count = lambda text: len(enc.encode_ordinary(text))
index = load_jsonl("examples/records.jsonl")
selection = index.select_with_required("sqlite rollback", ["privacy"], top_k=1)
result = fit_token_budget(selection, 62, count)
assert result["retained_required_count"] == 1
```

The callback is trusted application code; never evaluate a callback supplied by untrusted text. Initializing an optional tokenizer can download its encoding if not already cached; ERGON itself imports no tokenizer or networks. The array count excludes the query, instruction and tool envelope, output, caching, provider overhead and costs. Check both `status` and `source_status` before using records. If even the empty array cannot fit, an explicit budget-too-small result may report an empty array count exceeding the limit, and must not be sent. Exceptions and invalid counter return values are rejected without a fallback. ERGON cannot independently detect a plausible but incorrect count; correctness of the callback remains the caller's responsibility.

**Local example on existing o200k_base encoding:** mandatory privacy record exactly 62 tokens; both privacy and database records 127 tokens. Budget 62 returned the mandatory record, explicitly partial; budget 127 returned both records. This is observable token measurement of an array, not a saving in commercial usage. The eleven original adapter tests exercise atomicity, mutation, exact fit, source failure status, redaction, and no silent substitutions; prior frozen byte metrics unchanged.

Next evidence target: a real coding-task A/B protocol with task quality, total input/output tokens and latency. No billed quota or broader superiority claimed.

# Continuous verification

GitHub Actions runs the project's original offline checks on push and pull request, accepts manual dispatch, and additionally schedules execution from the default branch at `13 11 * * *` UTC (approximately 07:13 in Mato Grosso). These checks run on standard public Linux runners, Python 3.10/3.12, with read-only permissions and pinned actions. No automatic publication, privileged tools or private data. No artifact or cache upload. Scheduled workflow runs are separate from the human/agent maintenance review; delayed or disabled schedules must not be mistaken for new passing evidence. GitHub notes schedules may be delayed or disabled after prolonged inactivity: [official workflow guidance](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule).

Release decisions are based on actual CI results and documented, measurable improvements. No artificial activity, invented adoption, or broad novelty claims.

## Additional contract checks in v0.6.0

```python
selection = index.select_with_required("sqlite rollback", ["privacy"], top_k=1)
result = fit_token_budget(selection, 127, count,
                          expected_required_ids=["privacy"],
                          tokenizer_id="o200k_base")
if result["status"] != "selected":
    raise RuntimeError("Context is incomplete; review before use")
assert result["expected_required_ids_checked"]
```

- Exact-ID and explicit-bundle source selections now carry an additive `required_ids` field in the existing `ergon-context/1` envelope. This preserves previously returned records, rankings, statuses and byte counts. Older serialized exact-ID/bundle results without this field require an independently supplied `expected_required_ids` to be processed by the new adapter; never infer missing required IDs from surviving rows.
- All modes validate source status, canonical array byte count and bound, record hashes, uniqueness and membership/count metadata as applicable. Declared required IDs are preserved in results, including abstentions; `expected_required_ids_checked` identifies an external expectation comparison, **not** signature verification.
- `source_optional_status` preserves the optional branch's source outcome, especially `no-match` when mandatory context alone was selected. The result additionally returns actual output bytes, source byte bounds, and optional caller-provided tokenizer identifier.
- Each record is snapshotted before invoking the caller, preventing callback-side mutation from changing the already validated rows. The tokenizer sees no source envelope.
- The selected source array may not exceed the 10,000,000-byte corpus bound. Cumulative serialized UTF-8 input to the tokenizer is capped at 128 MiB by default (caller may use a lower `max_counted_bytes`); the `tokenizer-work-budget-exceeded` status preserves only previously measured intact rows or none if required context could not be measured atomically. `counted_bytes` records this input work, not a provider bill. First non-fitting ranked candidate still stops selection because token counts need not be additive or monotonic; no silent substitution or guessed counting.
- A valid but dishonest source envelope can still be self-consistent, and a caller's independently expected IDs do not prove content authenticity. Use trusted source/digest policy and separate authorization where required. This adapter is not a prompt-injection detector or a full prompt/token-budget manager.
