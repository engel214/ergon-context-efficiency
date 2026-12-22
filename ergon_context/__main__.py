"""Command line interface; stdout is machine-readable JSON."""
import argparse
import sys
from . import __version__, InputError, load_jsonl, canonical


def main(argv=None):
    p = argparse.ArgumentParser(description='Select intact local records under an explicit UTF-8 JSON byte budget.')
    p.add_argument('--version', action='version', version=__version__)
    p.add_argument('corpus', help='UTF-8 JSONL file (relative when --root is set)')
    p.add_argument('--root', help='Trusted directory; reject symlink and cross-device traversal beneath it')
    q = p.add_mutually_exclusive_group(required=True)
    q.add_argument('--id', dest='record_ids', action='append', help='Repeat to require an atomic bundle of IDs')
    q.add_argument('--query')
    p.add_argument('--require-id', dest='required_ids', action='append',
                   help='With --query, reserve an atomic required bundle before optional lexical retrieval')
    p.add_argument('--max-bytes', type=int, default=8192)
    p.add_argument('--top-k', type=int, default=3)
    p.add_argument('--min-coverage', type=float, default=0.0,
                   help='Minimum fraction of normalized query terms in each lexical match')
    p.add_argument('--ranking', choices=['coverage-first', 'bm25'], default='coverage-first',
                   help='Optional BM25-primary ranking; default preserves legacy order')
    args = p.parse_args(argv)
    try:
        if args.required_ids and args.query is None:
            raise InputError('--require-id requires --query')
        index = load_jsonl(args.corpus, root=args.root)
        if args.required_ids:
            result = index.select_with_required(args.query, args.required_ids,
                max_bytes=args.max_bytes, top_k=args.top_k, min_coverage=args.min_coverage, ranking=args.ranking)
        elif args.record_ids and len(args.record_ids) > 1:
            result = index.select_ids(args.record_ids, max_bytes=args.max_bytes)
        else:
            result = index.select(args.query, record_id=args.record_ids[0] if args.record_ids else None,
                max_bytes=args.max_bytes, top_k=args.top_k, min_coverage=args.min_coverage, ranking=args.ranking)
    except InputError as exc:
        print(canonical({'status': 'invalid-input', 'error': str(exc)}), file=sys.stderr)
        return 2
    print(canonical(result))
    # Keep nonzero exit for partial context. Inspect JSON status before consuming records.
    return 0 if result['status'] == 'selected' else 3


if __name__ == '__main__':
    raise SystemExit(main())
