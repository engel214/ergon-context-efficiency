#!/usr/bin/env python3
"""Compare saved ERGON challenge rows with optional Memora Checks (no rerun)."""
import argparse
import json
import os
import re
import stat
from pathlib import Path
import sys
import tempfile


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate JSON key")
    return obj


def read_snapshot(path):
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as f:
        if not stat.S_ISREG(os.fstat(f.fileno()).st_mode):
            raise ValueError("expected regular file")
        raw = f.read(4_194_305)
    if len(raw) > 4_194_304:
        raise ValueError("snapshot exceeds 4 MiB")
    data = json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
    if not isinstance(data, dict) or data.get("schema") != "ergon-context-comparison/1":
        raise ValueError("unsupported snapshot")
    if not isinstance(data.get("rows"), list) or not 1 <= len(data["rows"]) <= 4096:
        raise ValueError("expected 1..4096 rows")
    return data


def label(value):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_.:-]{1,128}", value):
        raise ValueError("invalid identifier")
    return value


def inputs(data, name):
    label(name)
    if name == "full_corpus":
        raise ValueError("full_corpus is unranked")
    rows = []
    for row in data["rows"]:
        expected = row["expected"]
        if not isinstance(expected, list):
            raise ValueError("expected must be a list")
        label(row["id"])
        if name not in row["methods"]:
            known = sorted(m for m in row["methods"] if re.fullmatch(r"[A-Za-z0-9_.:-]{1,128}", m) and m != "full_corpus")
            raise ValueError(f"unknown method {name}; available: {', '.join(known)}")
        sources = row["methods"][name]["retrieved"]
        for ids in (expected, sources):
            if not isinstance(ids, list) or len(ids) > 4096:
                raise ValueError("invalid source list")
            if len({label(item) for item in ids}) != len(ids):
                raise ValueError("duplicate source ID")
        rows.append({"id": row["id"], "relevant": expected,
                     "abstain": not expected,
                     "retrieved": row["methods"][name]["retrieved"]})
    return rows


def dump(path, rows):
    with path.open("x", encoding="utf-8") as output:
        for row in rows:
            print(json.dumps(row, ensure_ascii=False), file=output)


def export(directory, old, new):
    fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        if os.listdir(fd):
            raise ValueError("--jsonl-dir must be an existing empty directory")
        for name, rows in (("before.jsonl", old), ("after.jsonl", new)):
            flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
            with os.fdopen(os.open(name, flags, 0o600, dir_fd=fd), "w", encoding="utf-8") as out:
                for row in rows:
                    print(json.dumps(row, ensure_ascii=False), file=out)
    except OSError as error:
        raise ValueError("export failed, discard any partial pair") from error
    finally:
        os.close(fd)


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
        if not hasattr(os, "O_NOFOLLOW") or not hasattr(os, "O_DIRECTORY"):
            raise ValueError("POSIX file support required")
        data = read_snapshot(args.source)
        k = data["top_k"]
        if type(k) is not int or not 1 <= k <= 4096:
            raise ValueError("top_k must be an integer in 1..4096")
        old, new = inputs(data, args.before), inputs(data, args.after)
        # Load via the package so its duplicate-ID and input validation applies.
        with tempfile.TemporaryDirectory() as tmp:
            before, after = Path(tmp) / "before.jsonl", Path(tmp) / "after.jsonl"
            dump(before, old)
            dump(after, new)
            result = ranked.compare(ranked.load(before), ranked.load(after), k)
        if args.jsonl_dir is not None:
            export(args.jsonl_dir, old, new)
        changed = {case["id"]: kind for kind in ("worse", "mixed", "better", "lower") for case in result[kind]}
        negatives = [row for row in data["rows"] if not row["expected"]]
        abstained = lambda name: sum(not any(s is not None for s in r["methods"][name]["retrieved"][:k]) for r in negatives)
        print(f"recall@{k} ({result['scored']} answerable queries): {result['recall_before']} -> {result['recall_after']}")
        count = len(negatives)
        rates = f"{abstained(args.before)}/{count} -> {abstained(args.after)}/{count}" if count else "N/A"
        print(f"correct abstentions ({count} negative queries): {rates}")
        print(f"\n| Query | Change | {args.before} | {args.after} |\n| --- | --- | --- | --- |")
        for row in data["rows"]:
            if row["id"] in changed:
                print(f"| {row['id']} | {changed[row['id']]} | {cell(row, args.before, k)} | {cell(row, args.after, k)} |")
        return 0  # A report, not a regression gate.
    except (ImportError, OSError, RecursionError, KeyError, TypeError, ValueError, json.JSONDecodeError) as error:
        print(f"paired report: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
