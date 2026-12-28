"""Optional whole-text prompts for a single authorized batch."""
from . import InputError, canonical
from .budget import _validate_selection


def pack(selections, render, count, *, reserve=0):
    """Compare complete prompts with a trusted renderer and counter.

    render receives one canonical JSON string per selection. Keep the original
    on ties. reserve is the minimum saving in the counter's units.
    """
    if type(reserve) is not int or reserve < 0:
        raise InputError("invalid reserve")
    if not callable(render) or not callable(count):
        raise InputError("expected renderer and counter")
    if not isinstance(selections, (list, tuple)) or not selections:
        raise InputError("expected a nonempty batch")

    full, texts, provenance = [], [], []
    for selection in selections:
        source, rows, serial, *_ = _validate_selection(selection, None)
        if source["status"] != "selected" and not (
            source["mode"] == "lexical" and source["status"] == "no-match"
        ):
            raise InputError("incomplete selection")
        full.append("[" + ",".join(serial) + "]")
        texts.append(canonical([row["text"] for row in rows]))
        provenance.append([(row["id"], row["source"], row["sha256"]) for row in rows])

    def measure(groups):
        prompt = render(groups)
        if type(prompt) is not str or not prompt.strip():
            raise InputError("invalid prompt")
        size = count(prompt)
        if type(size) is not int or size < 0:
            raise InputError("invalid prompt count")
        return prompt, size

    original, before = measure(full)
    candidate, after = measure(texts)
    compact = after < before and before - after >= reserve
    return {
        "prompt": candidate if compact else original,
        "compact": compact,
        "before": before,
        "candidate": after,
        "provenance": provenance if compact else None,
    }
