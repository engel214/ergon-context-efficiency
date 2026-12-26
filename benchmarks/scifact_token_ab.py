"""Paired, local-only token and labeled retrieval measurement on pinned BEIR SciFact.

No answer generation, model or provider call. Only canonical record array tokens,
not query/template/chat overhead. Data is separately obtained, never redistributed.
"""
import argparse
import importlib.metadata
import json
import platform
import sqlite3
import statistics
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from benchmarks.scifact import read_data
from ergon_context import Index, Record, __version__, bytesize, canonical, terms

ARCHIVE_SHA256 = "536e14446a0ba56ed1398ab1055f39fe852686ecad24a6306c80c490fa8e0165"
ENCODINGS = ("cl100k_base", "o200k_base")
MAX_BYTES = 100_000
TOKENIZER_VERSION = "0.12.0"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    import tiktoken
    if importlib.metadata.version("tiktoken") != TOKENIZER_VERSION:
        raise ValueError(f"Use tiktoken=={TOKENIZER_VERSION} for reproducibility")
    encoders = {name: tiktoken.get_encoding(name) for name in ENCODINGS}

    def context_tokens(payload):
        text = canonical(payload)
        return {
            name: len(enc.encode_ordinary(text))
            for name, enc in encoders.items()
        }

    docs, queries, qrels, digest = read_data(args.archive, "test")
    if digest != ARCHIVE_SHA256 or len(docs) != 5183 or len(qrels) != 300:
        raise ValueError("Unexpected archive digest or fixed test-split dimensions")
    index = Index(Record(*row) for row in docs)
    full = index.all_records()
    by_id = {r["id"]: r for r in full}
    assert all(doc in by_id for gold in qrels.values() for doc in gold)
    # Full context is invariant by query; count it once, not per 300 requests.
    full_tokens = context_tokens(full)
    baseline = {name: count * len(qrels) for name, count in full_tokens.items()}
    names = ("ergon_coverage_top5", "ergon_bm25_top5", "ergon_bm25_top20",
             "sqlite_bm25_top5")
    rows = {name: [] for name in names}
    conn = sqlite3.connect(":memory:")
    try:
        conn.execute("CREATE VIRTUAL TABLE docs USING fts5(id UNINDEXED,text,tokenize='unicode61 remove_diacritics 2')")
        conn.executemany("INSERT INTO docs VALUES (?,?)", [(id_, " ".join(terms(body))) for id_, body, _ in docs])

        def sqlite_rank(q):
            query = " OR ".join('"' + word + '"' for word in sorted(set(terms(q))))
            if not query:
                return [], "no-match"
            result = []
            for (key,) in conn.execute(
                "SELECT id FROM docs WHERE docs MATCH ? ORDER BY bm25(docs), id LIMIT 5",
                (query,)
            ):
                if bytesize(result + [by_id[key]]) > MAX_BYTES:
                    return result, "partial-budget" if result else "budget-exceeded"
                result.append(by_id[key])
            return result, "selected" if result else "no-match"

        for key in sorted(qrels):
            q = queries[key]
            gold = set(qrels[key])
            sets = {}
            for name, rank, k in (("ergon_coverage_top5", "coverage-first", 5),
                                  ("ergon_bm25_top5", "bm25", 5),
                                  ("ergon_bm25_top20", "bm25", 20)):
                out = index.select(q, ranking=rank, top_k=k, max_bytes=MAX_BYTES)
                sets[name] = (out["records"], out["status"])
            sets["sqlite_bm25_top5"] = sqlite_rank(q)
            for name in names:
                recs, status = sets[name]
                ids = {item["id"] for item in recs}
                assert len(ids) == len(recs)
                assert all(item == by_id[item["id"]] for item in recs)
                assert bytesize(recs) <= MAX_BYTES
                hits = len(ids & gold)
                rows[name].append({
                    "recall": hits / len(gold),
                    "precision": hits / len(ids) if ids else 0,
                    "complete_gold": gold <= ids,
                    "zero_gold": hits == 0,
                    "context_bytes": bytesize(recs),
                    "tokens": context_tokens(recs),
                    "status": status,
                })
    finally:
        conn.close()

    def aggregate(data):
        totals = {enc: sum(r["tokens"][enc] for r in data) for enc in ENCODINGS}
        return {
            "mean_positive_recall": round(statistics.mean(r["recall"] for r in data), 6),
            "mean_positive_precision": round(statistics.mean(r["precision"] for r in data), 6),
            "complete_gold_cases": sum(r["complete_gold"] for r in data),
            "zero_gold_cases": sum(r["zero_gold"] for r in data),
            "context_bytes_total": sum(r["context_bytes"] for r in data),
            "tokens_total": totals,
            "median_context_tokens": {enc: statistics.median(r["tokens"][enc] for r in data)
                                      for enc in ENCODINGS},
            "reduction_vs_theoretical_full_percent": {
                enc: round(100 * (1 - totals[enc] / baseline[enc]), 6)
                for enc in ENCODINGS
            },
            "status_counts": dict(sorted(Counter(r["status"] for r in data).items())),
            "all_returned_records_intact": True,
        }

    stats = {name: aggregate(rows[name]) for name in names}
    pair_names = [("ergon_bm25_top5", "ergon_bm25_top20"),
                  ("ergon_bm25_top5", "sqlite_bm25_top5"),
                  ("ergon_bm25_top5", "ergon_coverage_top5")]
    pairs = {}
    for candidate, reference in pair_names:
        data_a, data_b = rows[candidate], rows[reference]
        pairs[candidate + "_vs_" + reference] = {
            "same_recall_cases": sum(a["recall"] == b["recall"] for a, b in zip(data_a, data_b)),
            "higher_recall_cases": sum(a["recall"] > b["recall"] for a, b in zip(data_a, data_b)),
            "lower_recall_cases": sum(a["recall"] < b["recall"] for a, b in zip(data_a, data_b)),
            "complete_gold_lost_cases": sum(not a["complete_gold"] and b["complete_gold"]
                                            for a, b in zip(data_a, data_b)),
            "token_reduction_percent": {
                enc: round(100 * (1 - stats[candidate]["tokens_total"][enc] /
                                   stats[reference]["tokens_total"][enc]), 6)
                for enc in ENCODINGS
            },
        }

    print(json.dumps({
        "schema": "ergon/scifact-token-ab/1",
        "ergon_version": __version__,
        "archive_sha256": digest,
        "split": "test",
        "records": len(full),
        "queries": len(qrels),
        "python": platform.python_version(),
        "sqlite": sqlite3.sqlite_version,
        "tiktoken": TOKENIZER_VERSION,
        "max_selected_context_bytes": MAX_BYTES,
        "encodings": list(ENCODINGS),
        "baseline_full_corpus_theoretical": {
            "context_bytes_per_query": bytesize(full),
            "tokens_per_query": full_tokens,
            "tokens_total": baseline,
            "mean_positive_recall": 1.0,
            "complete_gold_cases": len(qrels),
            "zero_gold_cases": 0,
        },
        "summary": stats,
        "paired_comparisons": pairs,
        "limitations": [
            "Full corpus is a theoretical baseline and may exceed model context windows.",
            "Same fixed external relevance labels and queries across methods; retrieval only.",
            "SciFact test split was used in prior project evaluation: not a new blind holdout.",
            "No provider usage or generated response quality evaluated; no paid API.",
            "Exact encoding counts apply to the serialized record array, not complete messages, billing, or arbitrary models.",
            "Positive relevance annotations may be incomplete; unlabeled documents are not assured irrelevant.",
        ],
    }, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
