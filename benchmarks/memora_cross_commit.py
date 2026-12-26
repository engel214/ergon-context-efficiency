#!/usr/bin/env python3
"""Independent, informational cross-revision observer for ERGON snapshots."""
import argparse
import hashlib
import json
import re
import sys
import tempfile
from pathlib import Path

from memora_paired_report import read_snapshot, inputs
from memora_checks import ranked

METHODS = {"ergon_default": "0.0", "ergon_coverage_0_5": "0.5"}
COMMIT = re.compile(r"[0-9a-f]{40}")
DIGEST = re.compile(r"[0-9a-f]{64}")


def indexed(data, method):
    normalized = inputs(data, method)
    result = {}
    for source, row in zip(data["rows"], normalized):
        ident = row["id"]
        if ident in result:
            raise ValueError("duplicate query ID")
        query = source.get("query")
        if query is not None and not isinstance(query, str):
            raise ValueError("invalid query")
        result[ident] = {**row, "relevant": sorted(row["relevant"]), "query": query}
    return result


def comparison(before, after, method_before, method_after):
    k = before.get("top_k")
    if type(k) is not int or k != 3 or type(after.get("top_k")) is not int or after["top_k"] != k:
        raise ValueError("expected fixed k=3 in both snapshots")
    left, right = indexed(before, method_before), indexed(after, method_after)
    added = sorted(right.keys() - left.keys())
    removed = sorted(left.keys() - right.keys())
    common = sorted(left.keys() & right.keys())
    relabeled = [i for i in common if (left[i]["relevant"], left[i]["query"]) !=
                 (right[i]["relevant"], right[i]["query"])]
    comparable = [i for i in common if i not in relabeled]
    summary = None
    if comparable:
        with tempfile.TemporaryDirectory() as tmp:
            paths = [Path(tmp) / name for name in ("base.jsonl", "head.jsonl")]
            for path, rows in zip(paths, (left, right)):
                with path.open("x", encoding="utf-8") as stream:
                    for ident in comparable:
                        row = {key: rows[ident][key] for key in ("id", "relevant", "retrieved", "abstain")}
                        print(json.dumps(row), file=stream)
            summary = ranked.compare(ranked.load(paths[0]), ranked.load(paths[1]), k)
    categories = {} if summary is None else {
        c["id"]: kind for kind in ("worse", "mixed", "better", "lower") for c in summary[kind]
    }
    findings, negatives = [], []
    for i in comparable:
        old, new = left[i], right[i]
        a, b = old["retrieved"], new["retrieved"]
        if not old["relevant"]:
            if bool(a[:k]) != bool(b[:k]):
                negatives.append({"id": i, "status": "stopped abstaining" if b[:k] else "started abstaining"})
            continue
        # Memora is the comparison authority for losses/gains; the displayed
        # movement includes upward ranks too, which ranked.compare need not classify.
        match = next((c for kind in ("worse", "mixed", "better", "lower")
                      for c in summary[kind] if c["id"] == i), None)
        lost = [] if match is None else [m["source"] for m in match["lost"]]
        gained = [] if match is None else [m["source"] for m in match["found"]]
        def rank(ids, source):
            return ids.index(source) + 1 if source in ids else None
        ranks = []
        for source in old["relevant"]:
            p, q = rank(a, source), rank(b, source)
            if p != q and (p is not None and p <= k or q is not None and q <= k):
                ranks.append((source, p, q))
        if ranks or not b[:k]:
            findings.append({"id": i, "lost": lost, "gained": gained, "ranks": ranks,
                             "empty": not b[:k], "was_empty": not a[:k],
                             "category": categories.get(i, "rank-only" if ranks else "empty")})
    return {"k": k, "added": added, "removed": removed, "relabeled": relabeled,
            "comparable": len(comparable), "summary": summary, "findings": findings,
            "negatives": negatives}


def snapshot(path):
    data = read_snapshot(path)
    digest = data.get("fixture_sha256")
    if not isinstance(digest, str) or not DIGEST.fullmatch(digest):
        raise ValueError("missing or invalid fixture digest")
    return data, digest, hashlib.sha256(path.read_bytes()).hexdigest()


def report(before, after, base_sha, head_sha, method, left_info, right_info):
    result = comparison(before, after, method, method)
    summary = result["summary"]
    pretty = lambda ids: ", ".join(ids) or "-"
    fmt_rank = lambda n: "-" if n is None else str(n)
    lines = ["# ERGON / Memora Checks cross-revision report",
             "Informational only; retrieval on synthetic labels, not answer quality or production approval.",
             f"Base: `{base_sha}`  ",
             f"Head: `{head_sha}`  ",
             f"Method: `{method}`; k=3; coverage threshold={METHODS[method]}; Memora Checks 0.1.10",
             f"Fixture SHA-256 (base / head): `{left_info[0]}` / `{right_info[0]}`",
             f"Snapshot SHA-256 (base / head): `{left_info[1]}` / `{right_info[1]}`",
             "Fixture changed; differences may include corpus changes." if left_info[0] != right_info[0] else "Same fixture digest.",
             f"Comparable: {result['comparable']}; added: {pretty(result['added'])}; removed: {pretty(result['removed'])}; relabeled or query changed: {pretty(result['relabeled'])}."]
    if summary is None:
        lines.append("No comparable queries; no recall or regression verdict.")
        return "\n".join(lines) + "\n"
    negatives = summary["abstentions"]
    lines.extend([f"Answerable: {summary['scored']}; mean recall: {summary['recall_before']} → {summary['recall_after']}.",
                  f"Negative queries: {negatives if negatives else 'N/A'}; stopped abstaining: {sum(row['status']=='stopped abstaining' for row in result['negatives']) if negatives else 'N/A'}.",
                  f"Queries with newly lost sources: {sum(bool(row['lost']) for row in result['findings'])}; empty answerable after: {sum(row['empty'] for row in result['findings'])}.",
                  "", "| Query ID | Lost | Gained | Ranks (base → head) | Empty answerable |", "| --- | --- | --- | --- | --- |"])
    for item in result["findings"]:
        ranks = "; ".join(f"{s}: {fmt_rank(p)} → {fmt_rank(q)}" for s,p,q in item["ranks"]) or "-"
        empty = "yes (already empty)" if item["was_empty"] and item["empty"] else "yes" if item["empty"] else "no"
        lines.append(f"| {item['id']} | {pretty(item['lost'])} | {pretty(item['gained'])} | {ranks} | {empty} |")
    if not result["findings"]:
        lines.append("| - | - | - | No relevant rank or evidence change | no |")
    lines.extend(["", "Negative-query changes:", *[f"- {n['id']}: {n['status']}" for n in result["negatives"]]])
    if not result["negatives"]:
        lines.append("- None." if negatives else "- N/A.")
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("head", type=Path)
    parser.add_argument("--base-sha", required=True)
    parser.add_argument("--head-sha", required=True)
    parser.add_argument("--method", choices=METHODS, default="ergon_default")
    args = parser.parse_args()
    try:
        if not all(COMMIT.fullmatch(s) for s in (args.base_sha, args.head_sha)):
            raise ValueError("both commits must be full lowercase hexadecimal SHA-1s")
        base, bf, bs = snapshot(args.base)
        head, hf, hs = snapshot(args.head)
        print(report(base, head, args.base_sha, args.head_sha, args.method,
                     (bf, bs), (hf, hs)), end="")
        return 0
    except (OSError, ValueError, TypeError, KeyError, RecursionError) as error:
        print(f"Cannot compare: {type(error).__name__}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
