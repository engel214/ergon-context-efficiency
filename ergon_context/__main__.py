"""Command line interface; stdout is machine-readable JSON."""
import argparse
import json
import sys
from . import __version__, InputError, load_jsonl, canonical

def main(argv=None):
    p=argparse.ArgumentParser(description='Select intact local records under an explicit UTF-8 JSON byte budget.')
    p.add_argument('--version',action='version',version=__version__)
    p.add_argument('corpus',help='UTF-8 JSONL file')
    q=p.add_mutually_exclusive_group(required=True)
    q.add_argument('--id',dest='record_id')
    q.add_argument('--query')
    p.add_argument('--max-bytes',type=int,default=8192)
    p.add_argument('--top-k',type=int,default=3)
    args=p.parse_args(argv)
    try:
        result=load_jsonl(args.corpus).select(args.query,record_id=args.record_id,max_bytes=args.max_bytes,top_k=args.top_k)
    except InputError as exc:
        print(canonical({'status':'invalid-input','error':str(exc)}),file=sys.stderr)
        return 2
    print(canonical(result))
    return 0 if result['status']=='selected' else 3

if __name__=='__main__':
    raise SystemExit(main())
