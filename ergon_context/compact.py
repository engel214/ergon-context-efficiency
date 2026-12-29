"""Optional whole-text prompts for a single authorized batch."""
from secrets import token_hex

from . import InputError, canonical
from .budget import _validate_selection


def pack(selections, render, count, *, reserve=0, decode=None):
    """Compare complete prompts with a trusted renderer and counter.

    render receives one canonical JSON string per selection. Keep the original
    on ties. reserve is the minimum saving in the counter's units.

    render must place every group once, unchanged and in order, in a template
    that does not depend on their content; anything else raises InputError. If
    render escapes its input, decode must undo exactly that and return a str.
    """
    if type(reserve) is not int or reserve < 0:
        raise InputError("invalid reserve")
    if not callable(render) or not callable(count):
        raise InputError("expected renderer and counter")
    if decode is not None and not callable(decode):
        raise InputError("invalid decoder")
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

    def draw(groups):
        prompt = render(list(groups))
        if type(prompt) is not str or not prompt.strip():
            raise InputError("invalid prompt")
        try:
            shown = prompt if decode is None else decode(prompt)
        except Exception as error:
            raise InputError("invalid decoded prompt") from error
        if type(shown) is not str:
            raise InputError("invalid decoded prompt")
        return prompt, shown

    # Learn the fixed template from unique placeholders, then compare exactly.
    slot = token_hex(16)  # never reaches the result
    marks = [canonical([f"{slot}-{n}"]) for n in range(len(full))]
    parts, rest = [], draw(marks)[1]
    for mark in marks:
        if rest.count(mark) != 1:
            raise InputError("renderer lost, repeated or changed a passage")
        before_mark, rest = rest.split(mark)
        parts.append(before_mark)

    def measure(groups):
        prompt, shown = draw(groups)
        if shown != "".join(a + b for a, b in zip(parts, groups)) + rest:
            raise InputError("renderer lost, repeated or changed a passage")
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
