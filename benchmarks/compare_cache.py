"""Offline comparison for the cached index; supply a trusted prior core source file.

This executes the explicitly supplied Python source; only use a reviewed baseline.
No network or external provider calls. Times are platform-specific, not quality or billing evidence.
"""
import argparse
import importlib.util
import json
import statistics
import sys
import time
import tracemalloc
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ergon_context import Index, Record

def load_baseline(path):
    spec = importlib.util.spec_from_file_location("ergon_benchmark_baseline", path)
    if spec is None or spec.loader is None:
        raise ValueError("Specify a trusted Python baseline file")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module

def corpus():
    return [(f"r{i:04}", (f"topic{i%20} shared recovery validation " + ("sample detail " * 50)), "synthetic")
            for i in range(500)]

def measure(module, data):
    records = [module.Record(*row) for row in data]
    tracemalloc.start()
    start = time.perf_counter()
    index = module.Index(records)
    setup_ms = (time.perf_counter() - start) * 1000
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    exact = [f"r{i:04}" for i in range(100)]
    query = [f"topic{i%20} recovery" for i in range(20)]
    def run_exact():
        return [index.select(record_id=k) for k in exact]
    def run_lexical():
        return [index.select(q, top_k=3, max_bytes=8192) for q in query]
    outputs = (run_exact(), run_lexical())
    def median(runner, count):
        times = []
        for _ in range(5):
            start = time.perf_counter()
            runner()
            times.append((time.perf_counter() - start) * 1000 / count)
        return round(statistics.median(times), 6)
    return {"setup_ms_with_tracemalloc": round(setup_ms, 3),
            "index_peak_bytes_traced": peak,
            "exact_median_ms": median(run_exact, len(exact)),
            "lexical_median_ms": median(run_lexical, len(query))}, outputs

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path, help="Reviewed prior ergon_context/__init__.py")
    args = parser.parse_args()
    import ergon_context as current
    baseline = load_baseline(args.baseline)
    docs = corpus()
    first, a = measure(baseline, docs)
    second, b = measure(current, docs)
    assert a == b, "Output mismatch in old and new selection contracts"
    print(json.dumps({"scope":"500 synthetic records, 100 exact and 20 lexical queries; 5 batches",
        "output_equal": True, "baseline": first, "candidate": second}, indent=2))
if __name__ == "__main__":
    main()
