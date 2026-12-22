"""Compare fresh byte benchmark outputs with committed deterministic evidence."""
import argparse
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
VOLATILE = frozenset({"local_selection_median_ms", "local_selection_ms",
                      "median_query_ms", "latency_ms", "python", "database"})

def stable(value):
    if isinstance(value, dict):
        return {k: stable(v) for k, v in value.items() if k not in VOLATILE}
    if isinstance(value, list):
        return [stable(v) for v in value]
    return value

def differences(expected, actual, path="$"):
    if isinstance(expected, dict) and isinstance(actual, dict):
        for key in sorted(expected.keys() | actual.keys()):
            p = f"{path}.{key}"
            if key not in expected or key not in actual:
                yield p
            else:
                yield from differences(expected[key], actual[key], p)
    elif isinstance(expected, list) and isinstance(actual, list):
        if len(expected) != len(actual):
            yield path + ".length"
        for i, (a, b) in enumerate(zip(expected, actual)):
            yield from differences(a, b, f"{path}[{i}]")
    elif type(expected) is not type(actual) or expected != actual:
        yield path

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("basic", type=Path)
    parser.add_argument("challenge", type=Path)
    args = parser.parse_args()
    pairs = [(HERE / "result-bytes.json", args.basic),
             (HERE / "challenge-bytes.json", args.challenge)]
    failures = []
    for expected, actual in pairs:
        a = stable(json.loads(expected.read_text(encoding="utf-8")))
        b = stable(json.loads(actual.read_text(encoding="utf-8")))
        # Compare SQLite as well; differences on another SQLite version are
        # evidence to investigate, not silently approved. Runtime timings vary.
        failures.extend(f"{expected.name}:{p}" for p in differences(a, b))
    if failures:
        for failure in failures[:30]:
            print("Regression:", failure)
        if len(failures) > 30:
            print(f"... and {len(failures) - 30} more")
        return 1
    print("Both benchmark snapshots match: case-level retrieval, integrity, and byte counts.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
