"""Evaluate local lexical retrieval on a separately obtained BEIR SciFact archive.

The dataset is not bundled, downloaded, or redistributed by this program.
It measures document retrieval, not truth or generated answer quality.
"""
import argparse
import csv
import hashlib
import io
import json
import math
import sqlite3
import statistics
import sys
import time
from collections import defaultdict
from pathlib import Path
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import ergon_context as ergon
from benchmarks.compare_cache import load_baseline

SCIFACT_PATHS = ("scifact/corpus.jsonl", "scifact/queries.jsonl")
MAX_ARCHIVE = 40_000_000
MAX_MEMBER = 20_000_000


def read_data(path, split):
    qrels_path = f"scifact/qrels/{split}.tsv"
    if path.stat().st_size > MAX_ARCHIVE:
        raise ValueError("Archive exceeds allowed size")
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    with ZipFile(path) as archive:
        values = {}
        for name in (*SCIFACT_PATHS, qrels_path):
            info = archive.getinfo(name)
            if info.file_size > MAX_MEMBER:
                raise ValueError("Dataset member exceeds allowed size")
            # Read named members only. Never extract archives or execute content.
            with archive.open(info) as member:
                values[name] = member.read(MAX_MEMBER + 1)
            if len(values[name]) > MAX_MEMBER:
                raise ValueError("Dataset size exceeded")
    corpus = []
    for line in values[SCIFACT_PATHS[0]].splitlines():
        obj = json.loads(line)
        corpus.append((str(obj["_id"]), (obj["title"] + "\n" + obj["text"]).strip(), "BEIR SciFact"))
    queries = {str(obj["_id"]): obj["text"]
               for obj in (json.loads(line) for line in values[SCIFACT_PATHS[1]].splitlines())}
    qrels = defaultdict(dict)
    reader = csv.DictReader(io.StringIO(values[qrels_path].decode("utf-8")), delimiter="\t")
    for row in reader:
        if int(row["score"]) > 0:
            qrels[row["query-id"]][row["corpus-id"]] = int(row["score"])
    return corpus, queries, dict(qrels), digest


def evaluate(rank, ids, queries, qrels, by_id, budget):
    rows = []
    for key in ids:
        start = time.perf_counter_ns()
        records = rank(queries[key])
        latency = time.perf_counter_ns() - start
        selected = [r["id"] for r in records]
        gold = qrels[key]
        matches = set(selected) & set(gold)
        dcg = sum((2 ** gold.get(key2, 0) - 1) / math.log2(i + 2)
                  for i, key2 in enumerate(selected))
        ideal = sum((2 ** rel - 1) / math.log2(i + 2)
                    for i, rel in enumerate(sorted(gold.values(), reverse=True)[:5]))
        rows.append((len(matches) / len(gold), len(matches) / len(selected) if selected else 0,
                     dcg / ideal if ideal else 0,
                     next((1 / (i + 1) for i, doc in enumerate(selected) if doc in gold), 0),
                     ergon.bytesize(records), latency / 1e6, matches == set(gold),
                     all(r == by_id[r["id"]] for r in records), tuple(selected)))
        assert rows[-1][4] <= budget
    summary = {"recall_at_5": round(statistics.mean(r[0] for r in rows), 6),
               "precision_at_5": round(statistics.mean(r[1] for r in rows), 6),
               "ndcg_at_5": round(statistics.mean(r[2] for r in rows), 6),
               "mrr_at_5": round(statistics.mean(r[3] for r in rows), 6),
               "selected_context_bytes": sum(r[4] for r in rows),
               "median_query_ms": round(statistics.median(r[5] for r in rows), 6),
               "complete_recall_cases": sum(r[6] for r in rows),
               "all_records_intact": all(r[7] for r in rows)}
    return summary, [r[-1] for r in rows]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive", type=Path)
    p.add_argument("--split", choices=["train", "test"], default="test")
    p.add_argument("--baseline", type=Path, help="Optional previously reviewed ERGON core source to execute")
    args = p.parse_args()
    docs, queries, qrels, digest = read_data(args.archive, args.split)
    ids = sorted(qrels)
    assert all(q in queries for q in ids)
    index = ergon.Index(ergon.Record(*row) for row in docs)
    records = index.all_records()
    by_id = {r["id"]: r for r in records}
    assert all(doc in by_id for gold in qrels.values() for doc in gold)
    budget = 100_000
    def bounded(ids):
        out = []
        for key in ids:
            if ergon.bytesize(out + [by_id[key]]) > budget:
                break
            out.append(by_id[key])
        return out
    def rank_current(query):
        return index.select(query, top_k=5, max_bytes=budget)["records"]
    connection = sqlite3.connect(":memory:")
    connection.execute("CREATE VIRTUAL TABLE docs USING fts5(id UNINDEXED,text,tokenize='unicode61 remove_diacritics 2')")
    connection.executemany("INSERT INTO docs VALUES (?,?)", [(key, " ".join(ergon.terms(body))) for key, body, source in docs])
    def rank_sqlite(query):
        query = " OR ".join('"' + t + '"' for t in sorted(set(ergon.terms(query))))
        if not query:
            return []
        return bounded([r[0] for r in connection.execute(
            "SELECT id FROM docs WHERE docs MATCH ? ORDER BY bm25(docs), id LIMIT 5", (query,))])
    methods = {"ergon": rank_current, "sqlite_fts5_normalized": rank_sqlite,
               "ergon_bm25": lambda q: index.select(q, top_k=5, max_bytes=budget, ranking="bm25")["records"]}
    if args.baseline:
        module = load_baseline(args.baseline)
        prior = module.Index(module.Record(*row) for row in docs)
        methods["ergon_prior"] = lambda q: prior.select(q, top_k=5, max_bytes=budget)["records"]
    summary = {}
    selections = {}
    for name, rank in methods.items():
        summary[name], selections[name] = evaluate(rank, ids, queries, qrels, by_id, budget)
    if "ergon_prior" in selections:
        assert selections["ergon"] == selections["ergon_prior"], "Legacy ranking changed"
    connection.close()
    print(json.dumps({"schema": "ergon-scifact/1", "archive_sha256": digest,
        "split": args.split, "queries_with_positive_labels": len(ids), "records": len(docs),
        "top_k": 5, "max_bytes": budget, "sqlite": sqlite3.sqlite_version,
        "full_corpus_context_bytes_per_query": ergon.bytesize(records),
        "summary": summary, "legacy_selection_identical": (
            selections["ergon"] == selections["ergon_prior"] if "ergon_prior" in selections else None)}, indent=2))
if __name__ == "__main__":
    main()
