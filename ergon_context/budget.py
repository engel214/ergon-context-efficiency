"""Bounded, exact token counts over validated canonical record arrays."""
from . import ID, MAX_CORPUS_BYTES, InputError, bytesize, canonical, verify_record

MAX_TOKENIZER_WORK_BYTES = 128 * 1024 * 1024
MODES = {
    "exact-id": {"selected", "no-match", "budget-exceeded"},
    "lexical": {"selected", "partial-budget", "no-match", "budget-exceeded"},
    "explicit-bundle": {"selected", "missing-required", "budget-exceeded"},
    "required-plus-lexical": {"selected", "partial-budget", "missing-required", "budget-exceeded"},
}


def _ids(values, *, allow_empty=False):
    if (not isinstance(values, (list, tuple)) or not (0 if allow_empty else 1) <= len(values) <= 100
            or any(type(value) is not str or not ID.fullmatch(value) for value in values)
            or len(set(values)) != len(values)):
        raise InputError("invalid required ids")
    return list(values)


def _number(value, low, high):
    return type(value) is int and low <= value <= high


def _validate_selection(selection, expected_required_ids):
    if type(selection) is not dict or selection.get("schema") != "ergon-context/1":
        raise InputError("invalid selection")
    # Snapshot the envelope and each validated record before invoking caller code.
    source = selection.copy()
    mode, status, records = source.get("mode"), source.get("status"), source.get("records")
    if (type(mode) is not str or mode not in MODES or type(status) is not str
            or status not in MODES[mode] or type(records) is not list or len(records) > 200):
        raise InputError("invalid selected records or status")
    rows, serial, sizes = [], [], []
    total = 2
    for row in list(records):
        if type(row) is not dict:
            raise InputError("invalid selected record")
        copy = row.copy()
        if not verify_record(copy):
            raise InputError("invalid selected record")
        item = canonical(copy)
        size = len(item.encode("utf-8"))
        total += size + bool(rows)
        if total > MAX_CORPUS_BYTES:
            raise InputError("selected record array exceeds byte limit")
        rows.append(copy)
        serial.append(item)
        sizes.append(size)
    identifiers = [row["id"] for row in rows]
    if len(set(identifiers)) != len(identifiers):
        raise InputError("duplicate selected record")
    if (not _number(source.get("max_context_bytes"), 2, MAX_CORPUS_BYTES)
            or type(source.get("context_bytes")) is not int
            or source["context_bytes"] != total or total > source["max_context_bytes"]):
        raise InputError("inconsistent source byte budget")
    if (status in ("selected", "partial-budget")) != bool(rows):
        raise InputError("inconsistent source status")

    expected = None if expected_required_ids is None else _ids(expected_required_ids)
    if mode == "lexical":
        if "required_ids" in source or expected is not None:
            raise InputError("unexpected mandatory ids for lexical mode")
        required_ids = []
    else:
        # Older serialized exact/bundle results omit required_ids. An independent
        # caller expectation permits migration without guessing from the records.
        declared = source.get("required_ids")
        required_ids = expected if declared is None and mode in ("exact-id", "explicit-bundle") else _ids(declared)
        if required_ids is None or (expected is not None and expected != required_ids):
            raise InputError("mandatory ids missing or inconsistent")
        if mode == "exact-id" and len(required_ids) != 1:
            raise InputError("inconsistent exact-id selection")

    missing = []
    if mode in ("explicit-bundle", "required-plus-lexical"):
        missing = _ids(source.get("missing"), allow_empty=True)
        if (bool(missing) != (status == "missing-required")
                or any(key not in required_ids for key in missing)):
            raise InputError("inconsistent missing required records")

    optional_status = None
    if mode == "required-plus-lexical":
        required_status = source.get("required_status")
        optional_status = source.get("optional_status")
        optional_matched, optional_selected = source.get("optional_matched"), source.get("optional_selected")
        top_k, skipped = source.get("top_k"), source.get("skipped_for_budget")
        if (not _number(top_k, 1, 100) or not _number(optional_matched, 0, 10_000)
                or not _number(optional_selected, 0, top_k) or optional_selected > optional_matched
                or type(skipped) is not list or len(skipped) > 1
                or (skipped and (type(skipped[0]) is not str or not ID.fullmatch(skipped[0])
                                 or skipped[0] in identifiers))):
            raise InputError("invalid optional selection metadata")
        if status in ("missing-required", "budget-exceeded"):
            if (required_status != status or optional_status != "not-attempted"
                    or optional_matched or optional_selected or skipped):
                raise InputError("inconsistent required status")
        else:
            if required_status != "selected" or identifiers[:len(required_ids)] != required_ids:
                raise InputError("mandatory record missing or unordered")
            if optional_selected != len(rows) - len(required_ids):
                raise InputError("inconsistent optional count")
            if status == "selected":
                if (skipped or optional_selected != min(top_k, optional_matched)
                        or optional_status != ("selected" if optional_matched else "no-match")):
                    raise InputError("inconsistent optional status")
            elif (not skipped or optional_selected >= min(top_k, optional_matched)
                  or optional_status != ("partial-budget" if optional_selected else "budget-exceeded")):
                raise InputError("inconsistent partial optional status")
    elif mode in ("exact-id", "explicit-bundle"):
        if status == "selected" and identifiers != required_ids:
            raise InputError("mandatory record missing or unordered")

    if mode in ("exact-id", "lexical"):
        top_k, matched, skipped = source.get("top_k"), source.get("matched"), source.get("skipped_for_budget")
        if (not _number(top_k, 1, 100) or not _number(matched, 0, 1 if mode == "exact-id" else 10_000)
                or type(skipped) is not list or len(skipped) > 1
                or (skipped and (type(skipped[0]) is not str or not ID.fullmatch(skipped[0])
                                 or skipped[0] in identifiers))):
            raise InputError("invalid selection metadata")
        if status == "no-match" and (matched or skipped):
            raise InputError("inconsistent no-match status")
        if status == "selected" and (skipped or len(rows) != min(top_k, matched)):
            raise InputError("inconsistent selected status")
        if status in ("partial-budget", "budget-exceeded") and (
                not skipped or len(rows) >= min(top_k, matched)):
            raise InputError("inconsistent budget status")
    return source, rows, serial, sizes, required_ids, expected is not None, optional_status


def fit_token_budget(selection, max_tokens, count_tokens, *, expected_required_ids=None,
                     tokenizer_id=None, max_counted_bytes=MAX_TOKENIZER_WORK_BYTES):
    """Fit validated records using a trusted tokenizer callback.

    expected_required_ids may be provided by trusted application policy independently
    of the selection envelope. A self-declared ID list or digest never proves authority.
    The optional tokenizer_id labels the caller's encoding; it is not autodetected.
    The byte work limit counts all serialized arrays passed to the callback and stops
    before excess work; callbacks themselves must be trusted and resource-controlled.
    Counts exclude the surrounding prompt and billing.
    """
    if (not _number(max_tokens, 1, 10_000_000) or not callable(count_tokens)
            or not _number(max_counted_bytes, 2, MAX_TOKENIZER_WORK_BYTES)):
        raise InputError("invalid token budget, work limit or tokenizer")
    if tokenizer_id is not None and (type(tokenizer_id) is not str or not ID.fullmatch(tokenizer_id)):
        raise InputError("invalid tokenizer id")
    source, records, serial, sizes, required_ids, expected_checked, optional_status = _validate_selection(
        selection, expected_required_ids)
    status, mode = source["status"], source["mode"]
    # When source selection failed, the mandatory count remains known but no
    # mandatory rows are present. Never infer presence from declared ID metadata.
    required = len(required_ids)
    present_required = required if records and required else 0
    work = 0

    def count_prefix(length, array_bytes):
        nonlocal work
        # Guard before allocating or delivering another large serialized prefix.
        if work + array_bytes > max_counted_bytes:
            return None
        text = "[" + ",".join(serial[:length]) + "]"
        try:
            n = count_tokens(text)
        except Exception as exc:
            raise InputError("tokenizer failed") from exc
        work += array_bytes
        if not _number(n, 0, 100_000_000):
            raise InputError("invalid token count")
        return n

    def outcome(state, length, n):
        rows = records[:length]
        return {"schema": "ergon-token-budget/1", "status": state,
                "source_status": status, "source_mode": mode,
                "source_optional_status": optional_status,
                "records": [row.copy() for row in rows], "context_tokens": n,
                "max_context_tokens": max_tokens, "required_count": required,
                "required_ids": list(required_ids), "expected_required_ids_checked": expected_checked,
                "retained_required_count": min(required, len(rows)),
                "omitted_count": len(records)-len(rows),
                "source_context_bytes": source["context_bytes"],
                "max_source_context_bytes": source["max_context_bytes"],
                "context_bytes": bytesize(rows), "tokenizer_id": tokenizer_id,
                "counted_bytes": work, "max_counted_bytes": max_counted_bytes,
                "notice": "Counts selected canonical JSON records only, using caller's tokenizer. Not total prompt or billing."}

    empty_count = count_prefix(0, 2)
    if empty_count > max_tokens:
        return outcome("budget-too-small", 0, empty_count)
    if not records:
        return outcome("source-incomplete", 0, empty_count)
    length = present_required
    array_bytes = 2 + sum(sizes[:length]) + max(0, length - 1)
    current = count_prefix(length, array_bytes) if length else empty_count
    if current is None:
        return outcome("tokenizer-work-budget-exceeded", 0, empty_count)
    if current > max_tokens:
        return outcome("required-token-budget-exceeded", 0, empty_count)
    # A tokenizer's prefix counts need not be additive or monotonic. Preserve
    # the contract: stop at the first candidate that cannot fit; never skip.
    for size in sizes[length:]:
        trial_bytes = array_bytes + size + bool(length)
        needed = count_prefix(length + 1, trial_bytes)
        if needed is None:
            return outcome("tokenizer-work-budget-exceeded", length, current)
        if needed > max_tokens:
            return outcome("partial-token-budget" if length else "token-budget-exceeded",
                           length, current)
        length += 1
        array_bytes = trial_bytes
        current = needed
    return outcome("selected" if status == "selected" else "source-incomplete", length, current)
