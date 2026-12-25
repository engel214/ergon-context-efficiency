#!/usr/bin/env python3
"""Compare saved ERGON challenge rows with optional Memora Checks (no rerun)."""
import argparse
import json
from pathlib import Path
import sys
import tempfile


def inputs(data, name):
    rows = []
    for row in data["rows"]:
        expected = row["expected"]
        if not isinstance(expected, list):
            raise ValueError("expected must be a list")
        rows.append({"id": row["id"], "relevant": expected,
                     "abstain": not expected,
                     "retrieved": row["methods"][name]["retrieved"]})
    return rows


def dump(path, rows):
    path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")


def recall(expected, retrieved, k):
    return len(set(expected) & set(retrieved[:k])) / len(set(expected))


def cell(row, name, k):
    got = [source for source in row["methods"][name]["retrieved"][:k] if source is not None]
    if row["expected"]:
        return f"recall {recall(row['expected'], got, k):.2f}" + ("" if got else ", returned nothing")
    return "returned " + ", ".join(got) if got else "abstained"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="saved ERGON challenge JSON")
    parser.add_argument("before", nargs="?", default="ergon_default")
    parser.add_argument("after", nargs="?", default="ergon_coverage_0_5")
    parser.add_argument("--jsonl-dir", type=Path, help="optional existing empty directory for before.jsonl and after.jsonl")
    args = parser.parse_args()
    try:
        from memora_checks import ranked
        data = json.loads(args.source.read_text(encoding="utf-8"))
        k = data["top_k"]
        if type(k) is not int or k < 1:
            raise ValueError("top_k must be a positive integer")
        old, new = inputs(data, args.before), inputs(data, args.after)
        # Load via the package so its duplicate-ID and input validation applies.
        with tempfile.TemporaryDirectory() as tmp:
            before, after = Path(tmp) / "before.jsonl", Path(tmp) / "after.jsonl"
            dump(before, old)
            dump(after, new)
            result = ranked.compare(ranked.load(before), ranked.load(after), k)
        if args.jsonl_dir is not None:
            directory = args.jsonl_dir
            if not directory.is_dir() or any(directory.iterdir()):
                raise ValueError("--jsonl-dir must be an existing empty directory")
            dump(directory / "before.jsonl", old)
            dump(directory / "after.jsonl", new)
        changed = {case["id"]: kind for kind in ("worse", "mixed", "better", "lower") for case in result[kind]}
        negatives = [row for row in data["rows"] if not row["expected"]]
        abstained = lambda name: sum(not any(s is not None for s in r["methods"][name]["retrieved"][:k]) for r in negatives)
        print(f"recall@{k} ({result['scored']} answerable queries): {result['recall_before']} -> {result['recall_after']}")
        print(f"correct abstentions ({len(negatives)} negative queries): {abstained(args.before)}/{len(negatives)} -> {abstained(args.after)}/{len(negatives)}")
        print(f"\n| Query | Change | {args.before} | {args.after} |\n| --- | --- | --- | --- |")
        for row in data["rows"]:
            if row["id"] in changed:
                print(f"| {row['id']} | {changed[row['id']]} | {cell(row, args.before, k)} | {cell(row, args.after, k)} |")
        return 0  # A report, not a regression gate.
    except (ImportError, OSError, KeyError, TypeError, ValueError, json.JSONDecodeError) as error:
        print(f"paired report: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
