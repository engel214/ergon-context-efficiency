"""Optional, caller-provided exact token budget over selected canonical record arrays."""
from . import InputError, canonical, verify_record

MODES = {"exact-id", "lexical", "explicit-bundle", "required-plus-lexical"}
STATUSES = {"selected", "no-match", "missing-required", "budget-exceeded", "partial-budget"}


def fit_token_budget(selection, max_tokens, count_tokens):
    """Fit an already-selected result using a trusted tokenizer callback.

    count_tokens receives the canonical JSON array string and must return its exact
    token count for the caller's chosen encoding. It is not given agent instructions.
    No model, tokenizer package, or network is imported by this module.
    Do not pass untrusted callbacks or claim this counts the full prompt.
    """
    if (type(max_tokens) is not int or not 1 <= max_tokens <= 10_000_000
            or not callable(count_tokens)):
        raise InputError("invalid token budget or tokenizer")
    if not isinstance(selection, dict) or selection.get("schema") != "ergon-context/1":
        raise InputError("invalid selection")
    mode = selection.get("mode")
    status = selection.get("status")
    records = selection.get("records")
    if (not isinstance(mode, str) or mode not in MODES or not isinstance(status, str)
            or status not in STATUSES or not isinstance(records, list) or len(records) > 200
            or not all(verify_record(row) for row in records)):
        raise InputError("invalid selected records or status")
    ids = [row["id"] for row in records]
    if len(set(ids)) != len(ids):
        raise InputError("duplicate selected record")
    if status in ("no-match", "missing-required", "budget-exceeded") and records:
        raise InputError("inconsistent source status")
    if status in ("selected", "partial-budget") and not records:
        raise InputError("inconsistent source status")
    if mode in ("exact-id", "explicit-bundle"):
        # These source modes never permit a partial bundle.
        if status == "partial-budget" or (mode == "exact-id" and len(records) > 1):
            raise InputError("inconsistent atomic selection")
        required = len(records)
    elif mode == "required-plus-lexical":
        declared = selection.get("required_ids")
        if (not isinstance(declared, list) or not 1 <= len(declared) <= 100
                or any(not isinstance(x, str) for x in declared) or len(set(declared)) != len(declared)):
            raise InputError("invalid required ids")
        if selection.get("required_status") == "selected":
            if status not in ("selected", "partial-budget") or ids[:len(declared)] != declared:
                raise InputError("mandatory record missing or unordered")
            required = len(declared)
        elif records or status not in ("missing-required", "budget-exceeded"):
            raise InputError("inconsistent required status")
        else:
            required = 0
    else:
        required = 0

    def count(items):
        try:
            n = count_tokens(canonical(items))
        except Exception as exc:
            raise InputError("tokenizer failed") from exc
        if type(n) is not int or not 0 <= n <= 100_000_000:
            raise InputError("invalid token count")
        return n

    def outcome(state, rows, n):
        return {"schema": "ergon-token-budget/1", "status": state,
                "source_status": status, "source_mode": mode,
                "records": [row.copy() for row in rows], "context_tokens": n,
                "max_context_tokens": max_tokens, "required_count": required,
                "retained_required_count": min(required, len(rows)),
                "omitted_count": len(records)-len(rows),
                "notice": "Counts selected canonical JSON records only, using caller's tokenizer. Not total prompt or billing."}

    empty_count = count([])
    if empty_count > max_tokens:
        return outcome("budget-too-small", [], empty_count)
    if not records:
        return outcome("source-incomplete", [], empty_count)
    selected = records[:required]
    current = count(selected) if required else empty_count
    if current > max_tokens:
        return outcome("required-token-budget-exceeded", [], empty_count)
    for row in records[required:]:
        trial = selected + [row]
        needed = count(trial)
        if needed > max_tokens:
            return outcome("partial-token-budget" if selected else "token-budget-exceeded",
                           selected, current)
        selected = trial
        current = needed
    return outcome("selected" if status == "selected" else "source-incomplete", selected, current)
