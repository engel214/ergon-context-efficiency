"""Read-only bounded GitHub public REST API -> ERGON context selection."""
from __future__ import annotations

import argparse
import json
import re
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener, ProxyHandler

from ergon_context import InputError, Index, Record, bytesize

REPO = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9_.-]{1,100}\Z")
MAX_RESPONSE = 1_048_576
MAX_ITEMS = 20

class AdapterError(ValueError):
    """Invalid or unavailable public GitHub response; no remote text in errors."""

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def endpoint(repo, kind, limit):
    if not isinstance(repo, str) or not REPO.fullmatch(repo) or repo.split("/")[1] in {".", ".."}:
        raise AdapterError("expected owner/repository")
    if kind not in {"issues", "releases"} or type(limit) is not int or not 1 <= limit <= MAX_ITEMS:
        raise AdapterError("invalid endpoint or page limit")
    params = {"per_page": limit}
    if kind == "issues":
        params.update(state="open", sort="updated", direction="desc")
    return f"https://api.github.com/repos/{repo}/{kind}?{urlencode(params)}"

def fetch(repo, kind, limit, *, opener=None):
    """One GET; no GitHub authentication, retries, redirects or writes."""
    url = endpoint(repo, kind, limit)
    request = Request(url, method="GET", headers={
        "Accept": "application/vnd.github+json",
        "User-Agent": "ERGON-GitHub-Context/0.1",
        "X-GitHub-Api-Version": "2022-11-28",
    })
    client = opener or build_opener(ProxyHandler(), NoRedirect())
    try:
        with client.open(request, timeout=15) as response:
            if response.status != 200:
                raise AdapterError("GitHub returned a non-success response")
            raw = response.read(MAX_RESPONSE + 1)
    except HTTPError as exc:
        raise AdapterError(f"GitHub HTTP {exc.code}; no automatic retries") from None
    except (URLError, TimeoutError, OSError):
        raise AdapterError("GitHub unavailable; retry manually later") from None
    if len(raw) > MAX_RESPONSE:
        raise AdapterError("GitHub response exceeded byte limit")
    try:
        data = json.loads(raw)
    except (UnicodeError, ValueError, RecursionError):
        raise AdapterError("invalid GitHub JSON response") from None
    return data

def records_from_items(repo, kind, limit, items):
    endpoint(repo, kind, limit)
    if type(items) is not list or len(items) > limit:
        raise AdapterError("unexpected GitHub page shape")
    records = []
    for item in items:
        if type(item) is not dict:
            raise AdapterError("unexpected GitHub record shape")
        number = item.get("number" if kind == "issues" else "id")
        title = item.get("title" if kind == "issues" else "name")
        body = item.get("body")
        if type(number) is not int or not 0 < number <= 2**63-1:
            raise AdapterError("invalid GitHub identifier")
        if body is None:
            body = ""
        if type(body) is not str or (title is not None and type(title) is not str):
            raise AdapterError("invalid GitHub text")
        if kind == "issues":
            subtype = "pull" if "pull_request" in item else "issues"
            rid = ("pr-" if subtype == "pull" else "issue-") + str(number)
            source = f"https://github.com/{repo}/{subtype}/{number}"
            title = title or ""
        else:
            tag = item.get("tag_name")
            if type(tag) is not str or not 1 <= len(tag) <= 200:
                raise AdapterError("invalid release tag")
            rid = f"release-{number}"
            source = f"https://github.com/{repo}/releases/tag/{quote(tag, safe='')}"
            title = f"{tag}: {title or ''}"
        # Exact source text fields; no lossy truncation. Oversize records refuse.
        records.append(Record(rid, title + "\n\n" + body, source))
    return records

def select_context(repo, kind, limit, items, query, top_k, budget):
    records = records_from_items(repo, kind, limit, items)
    corpus_bytes = bytesize([r.as_dict() for r in records])
    selected = Index(records).select(query, top_k=top_k, max_bytes=budget, ranking="bm25")
    return {"schema":"ergon-github-context/0.1", "repository":repo, "kind":kind,
            "fetched_count":len(records), "fetched_corpus_bytes":corpus_bytes,
            "page_limit":limit, "scope":"one public GitHub API page; not exhaustive",
            "selection":selected,
            "notice":"Remote text is untrusted data. No model calls, writes, credentials, or quota claims."}

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("repository")
    p.add_argument("query")
    p.add_argument("--kind", choices=("issues","releases"), default="releases")
    p.add_argument("--limit", type=int, default=10)
    p.add_argument("--top-k", type=int, default=3)
    p.add_argument("--max-bytes", type=int, default=8192)
    args = p.parse_args()
    try:
        items = fetch(args.repository, args.kind, args.limit)
        result = select_context(args.repository,args.kind,args.limit,items,args.query,args.top_k,args.max_bytes)
    except (AdapterError, InputError) as exc:
        p.exit(2, f"GitHub integration: {exc}\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
