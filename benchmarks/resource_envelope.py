"""Deterministic synthetic stress profiles for index allocation and cold/warm query cost.

Run each profile in a fresh process. No external datasets, API calls or billing claims.
"""
import argparse
import json
import platform
import statistics
import sys
import time
import tracemalloc
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ergon_context import (Index, InputError, Record, MAX_CORPUS_BYTES, MAX_RECORDS,
                           MAX_POSTING_ENTRIES, MAX_POSTING_TERMS, bytesize, verify_record)


def corpus(target, profile):
    rows = []
    total = 2
    for number in range(MAX_RECORDS):
        words = []
        for item in range(96):
            if profile == "common" or (profile == "mixed" and item % 2):
                words.append(f"common{item % 16:02d}")
            else:
                words.append(f"term{number:05d}{item:03d}")
        row = Record(f"doc{number:05d}", " ".join(words), "synthetic-resource-v1")
        size = bytesize(row.as_dict()) + bool(rows)
        if total + size > target and rows:
            break
        rows.append(row)
        total += size
    return rows, total


def measure(target, profile):
    rows, serialized_bytes = corpus(target, profile)
    tracemalloc.start()
    start = time.perf_counter()
    try:
        index = Index(rows)
    except InputError as exc:
        elapsed = time.perf_counter() - start
        _, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        if str(exc) not in ("index distinct-term limit exceeded", "index posting-entry limit exceeded"):
            raise
        return {"status": "bounded-index-refusal", "reason": str(exc),
                "records": len(rows), "array_bytes": serialized_bytes,
                "build_ms_with_tracing": round(elapsed*1e3, 6),
                "build_peak_python_traced_bytes": peak}
    elapsed = time.perf_counter() - start
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    cases = ["term00000000", "common00 common01", "unlikelynonmatchingterm"]
    samples = []
    for query in cases:
        started = time.perf_counter_ns()
        first = index.select(query, top_k=3)
        initial_ms = (time.perf_counter_ns() - started)/1e6
        repeats = []
        for _ in range(7):
            began = time.perf_counter_ns()
            result = index.select(query, top_k=3)
            repeats.append((time.perf_counter_ns() - began)/1e6)
            if result != first or not all(verify_record(record) for record in result["records"]):
                raise RuntimeError("selection changed or record hash invalid")
        samples.append({"query": query, "first_query_ms": round(initial_ms, 6),
                        "warm_median_query_ms": round(statistics.median(repeats), 6),
                        "matched": first["matched"], "selected": len(first["records"])})
    try:
        import resource
        raw = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        # Linux reports KiB, macOS bytes; leave other systems in native units.
        rss = raw * 1024 if sys.platform.startswith("linux") else raw if sys.platform == "darwin" else None
    except (ImportError, AttributeError):
        rss = None
    return {"status": "measured", "records": len(rows), "array_bytes": serialized_bytes,
            "build_ms_with_tracing": round(elapsed*1e3, 6),
            "build_peak_python_traced_bytes": peak,
            "whole_process_peak_rss_bytes": rss, "queries": samples}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--target-bytes", type=int, default=1_000_000)
    p.add_argument("--profile", choices=["common", "rare", "mixed"], default="mixed")
    a = p.parse_args()
    if not 4096 <= a.target_bytes <= MAX_CORPUS_BYTES:
        p.error("target must be between 4096 and the canonical corpus cap")
    result = measure(a.target_bytes, a.profile)
    print(json.dumps({"schema": "ergon-resource-envelope/1", "profile": a.profile,
                      "target_bytes": a.target_bytes, "platform": platform.system(),
                      "python": platform.python_version(),
                      "limits": {"distinct_terms": MAX_POSTING_TERMS,
                                 "posting_entries": MAX_POSTING_ENTRIES},
                      "result": result,
                      "notice": "Synthetic index profile; tracemalloc affects build time, RSS covers the whole process, no hard RAM or billed-token claim."}, indent=2))


if __name__ == "__main__":
    main()
