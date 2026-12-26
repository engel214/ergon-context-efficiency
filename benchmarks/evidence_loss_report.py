#!/usr/bin/env python3
"""List saved queries whose expected sources were lost or moved (offline, informational)."""
import argparse
import hashlib
from pathlib import Path
import re
import sys

from memora_paired_report import inputs, label, read_snapshot


def analyse(row_before, row_after, k):
    """Return the change for one answerable query, or None if nothing changed."""
    before, after = row_before["retrieved"], row_after["retrieved"]
    old = {source: before.index(source) + 1 for source in before}
    new = {source: after.index(source) + 1 for source in after}
    expected = row_before["relevant"]
    in_old = [s for s in expected if old.get(s, k + 1) <= k]
    in_new = [s for s in expected if new.get(s, k + 1) <= k]
    lost = [s for s in in_old if s not in in_new]
    gained = [s for s in in_new if s not in in_old]
    moved = [s for s in in_old if s in in_new and old[s] != new[s]]
    empty = not after[:k]
    if not (lost or gained or moved or empty):
        return None
    ranks = [(s, old.get(s), new.get(s)) for s in expected if s in {*lost, *gained, *moved}]
    return {"id": row_before["id"], "lost": lost, "gained": gained, "moved": moved,
            "ranks": ranks, "empty": empty, "was_empty": not before[:k]}


def rank(value):
    return "-" if value is None else str(value)


def commit(value):
    if not re.fullmatch(r"[0-9a-f]{7,64}", value):
        raise argparse.ArgumentTypeError("expected a hexadecimal commit ID")
    return value


def threshold(value):
    if not re.fullmatch(r"[01](\.[0-9]{1,6})?", value) or float(value) > 1:
        raise argparse.ArgumentTypeError("expected a number in 0..1")
    return value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="saved comparison JSON")
    parser.add_argument("before", nargs="?", default="ergon_default")
    parser.add_argument("after", nargs="?", default="ergon_coverage_0_5")
    parser.add_argument("--before-commit", type=commit, help="commit that produced the before rows")
    parser.add_argument("--after-commit", type=commit, help="commit that produced the after rows")
    parser.add_argument("--threshold", type=threshold, help="retrieval threshold used for the after rows")
    args = parser.parse_args()
    try:
        data = read_snapshot(args.source)
        k = data["top_k"]
        if type(k) is not int or not 1 <= k <= 4096:
            raise ValueError("top_k must be an integer in 1..4096")
        old, new = inputs(data, args.before), inputs(data, args.after)
        if len({row["id"] for row in old}) != len(old):
            raise ValueError("duplicate query ID")
        revision = data.get("fixture_sha256")
        if revision is None:
            revision = "not recorded"
        elif not isinstance(revision, str) or not re.fullmatch(r"[0-9a-f]{64}", revision):
            raise ValueError("invalid fixture_sha256")
        digest = hashlib.sha256(args.source.read_bytes()).hexdigest()
        pairs = [(a, b) for a, b in zip(old, new) if a["relevant"]]
        found = [change for a, b in pairs if (change := analyse(a, b, k))]
        missing = "not recorded"
        print(f"methods: {label(args.before)} -> {label(args.after)}")
        print(f"commits: {args.before_commit or missing} -> {args.after_commit or missing}")
        print(f"fixture sha256: {revision}")
        print(f"snapshot sha256: {digest}")
        print(f"k: {k}; threshold: {args.threshold or missing}")
        print(f"answerable queries: {len(pairs)}; with lost sources: {sum(bool(c['lost']) for c in found)}; "
              f"rank-only: {sum(bool(c['moved']) and not c['lost'] and not c['gained'] for c in found)}; "
              f"empty after: {sum(c['empty'] for c in found)}")
        print(f"negative queries not assessed here: {len(old) - len(pairs)}")
        if not found:
            print("\nNo expected source was lost, gained or moved, and no answerable query is empty.")
            return 0
        print("\n| Query | Lost sources | Ranks (before -> after) | Empty answerable result |\n| --- | --- | --- | --- |")
        for change in found:
            ranks = "; ".join(f"{s}: {rank(a)} -> {rank(b)}" for s, a, b in change["ranks"]) or "-"
            empty = ("yes, already empty" if change["was_empty"] else "yes") if change["empty"] else "no"
            print(f"| {change['id']} | {', '.join(change['lost']) or '-'} | {ranks} | {empty} |")
        return 0  # Informational: findings never fail the run.
    except (OSError, RecursionError, KeyError, TypeError, ValueError) as error:
        print(f"evidence loss report: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
