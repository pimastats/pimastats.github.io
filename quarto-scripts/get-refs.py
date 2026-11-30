#!/usr/bin/env python3
"""Download a BibTeX library from the Zotero API into files/references.bib.

Usage:
    python quarto-scripts/get-refs.py            # uses the pimastats Zotero group
    python quarto-scripts/get-refs.py URL
    python quarto-scripts/get-refs.py URL -o path/to/output.bib

The Zotero API returns at most 100 items per request, so the script pages
through the results using `start`/`limit` until all items are downloaded.
"""

import argparse
import sys
import urllib.parse
import urllib.request
from pathlib import Path

PAGE_SIZE = 100
ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUT = ROOT / "files" / "references.bib"
DEFAULT_URL = "https://api.zotero.org/groups/6782981/items?format=bibtex"


def with_params(url, **params):
    parts = urllib.parse.urlsplit(url)
    query = dict(urllib.parse.parse_qsl(parts.query))
    query.update({k: str(v) for k, v in params.items()})
    query.setdefault("format", "bibtex")
    return urllib.parse.urlunsplit(parts._replace(query=urllib.parse.urlencode(query)))


def fetch(url):
    req = urllib.request.Request(url, headers={"Zotero-API-Version": "3"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        total = resp.headers.get("Total-Results")
        body = resp.read().decode("utf-8")
    return body, int(total) if total is not None else None


def download(url):
    chunks = []
    start = 0
    while True:
        body, total = fetch(with_params(url, start=start, limit=PAGE_SIZE))
        if body.strip():
            chunks.append(body.strip())
        start += PAGE_SIZE
        if total is None or start >= total or not body.strip():
            break
    return "\n\n".join(chunks) + "\n", total


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("url", nargs="?", default=DEFAULT_URL,
                        help="Zotero API items URL (default: pimastats group)")
    parser.add_argument("-o", "--output", type=Path, default=DEFAULT_OUT,
                        help=f"output .bib file (default: {DEFAULT_OUT.relative_to(ROOT)})")
    args = parser.parse_args()

    try:
        bib, total = download(args.url)
    except Exception as e:  # network / HTTP errors
        if args.output.exists():
            # don't break `quarto render` when offline: keep the existing file
            print(f"Warning: could not download references ({e}); keeping {args.output}",
                  file=sys.stderr)
            return
        sys.exit(f"Error downloading references: {e}")

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(bib, encoding="utf-8")
    n = bib.count("\n@") + bib.startswith("@")
    print(f"Wrote {n} entries to {args.output}" + (f" (Zotero reports {total})" if total is not None else ""))


if __name__ == "__main__":
    main()
