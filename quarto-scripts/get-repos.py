#!/usr/bin/env python3
"""Build the Quarto listing of GitHub repositories (files/repos-listing.yml).

Reads the list of repos from files/repos.yml and, for each one, fetches from
the GitHub API: description (or the first paragraph of the README when the
description is empty), owner (as author), topics (as categories), last push date and
the social preview card (as image).
Fields set in files/repos.yml override what comes from GitHub.

Usage:
    python quarto-scripts/get-repos.py
    python quarto-scripts/get-repos.py -i files/repos.yml -o files/repos-listing.yml

A token is optional (public repos) but raises the API rate limit: it is taken
from GITHUB_TOKEN / GITHUB_PAT, otherwise from `gh auth token` if available.
"""

import argparse
import json
import os
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_IN = ROOT / "files" / "repos.yml"
DEFAULT_OUT = ROOT / "files" / "repos-listing.yml"
API = "https://api.github.com"
MAX_DESCRIPTION = 300


def get_token():
    for var in ("GITHUB_TOKEN", "GITHUB_PAT"):
        if os.environ.get(var):
            return os.environ[var]
    try:
        out = subprocess.run(["gh", "auth", "token"], capture_output=True, text=True, timeout=10)
        return out.stdout.strip() or None
    except (OSError, subprocess.SubprocessError):
        return None


class GitHub:
    def __init__(self, token):
        self.headers = {"Accept": "application/vnd.github+json", "User-Agent": "quarto-get-repos"}
        if token:
            self.headers["Authorization"] = f"Bearer {token}"
        self._users = {}

    def get(self, path, raw=False):
        headers = dict(self.headers)
        if raw:
            headers["Accept"] = "application/vnd.github.raw"
        req = urllib.request.Request(API + path, headers=headers)
        with urllib.request.urlopen(req, timeout=30) as resp:
            body = resp.read().decode("utf-8")
        return body if raw else json.loads(body)

    def user_name(self, login):
        if login not in self._users:
            try:
                self._users[login] = self.get(f"/users/{login}").get("name") or login
            except Exception:
                self._users[login] = login
        return self._users[login]


def readme_summary(text):
    """First prose paragraph of a README (skips headings, badges, HTML, code)."""
    paragraphs, current, in_code = [], [], False
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("```"):
            in_code = not in_code
            continue
        skip = (in_code or s.startswith(("#", "<", "[![", "![", "---", "===", "|", ">"))
                or line.startswith(("    ", "\t")))
        if not s or skip:
            if current:
                paragraphs.append(" ".join(current))
                current = []
            continue
        current.append(s)
    if current:
        paragraphs.append(" ".join(current))
    if not paragraphs:
        return ""
    p = paragraphs[0]
    p = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", p)   # [text](url) -> text
    p = re.sub(r"[*_`]{1,2}([^*_`]+)[*_`]{1,2}", r"\1", p)  # emphasis / code
    if len(p) > MAX_DESCRIPTION:
        p = p[:MAX_DESCRIPTION].rsplit(" ", 1)[0] + "…"
    return p


def social_preview(html_url, full_name):
    """GitHub social preview card of the repo (custom one if uploaded in Settings)."""
    try:
        req = urllib.request.Request(html_url, headers={"User-Agent": "quarto-get-repos"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            page = resp.read().decode("utf-8", errors="replace")
        m = re.search(r'<meta property="og:image" content="([^"]+)"', page)
        if m:
            return m.group(1)
    except Exception:
        pass
    return f"https://opengraph.githubassets.com/1/{full_name}"


def build_item(gh, entry):
    repo = entry["repo"]
    info = gh.get(f"/repos/{repo}")

    description = entry.get("description") or info.get("description")
    if not description:
        try:
            description = readme_summary(gh.get(f"/repos/{repo}/readme", raw=True))
        except Exception:
            description = ""

    authors = entry.get("authors") or [gh.user_name(info["owner"]["login"])]

    url = entry.get("url") or info["html_url"]
    item = {
        "title": entry.get("title") or info["name"],
        "subtitle": re.sub(r"^https?://", "", url),
        "path": url,
        "description": description or "",
        "author": authors,
        "date": info["pushed_at"][:10],
        "image": entry.get("image") or social_preview(info["html_url"], info["full_name"]),
        "image-alt": f"{info['full_name']} on GitHub",
    }
    if info.get("topics"):
        item["categories"] = info["topics"]
    return item


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("-i", "--input", type=Path, default=DEFAULT_IN)
    parser.add_argument("-o", "--output", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()

    entries = yaml.safe_load(args.input.read_text(encoding="utf-8")) or []
    gh = GitHub(get_token())

    items = []
    for entry in entries:
        if isinstance(entry, str):
            entry = {"repo": entry}
        try:
            items.append(build_item(gh, entry))
        except Exception as e:
            print(f"Warning: skipping {entry.get('repo')}: {e}", file=sys.stderr)

    if not items and entries and args.output.exists():
        # offline / API down: keep the previous listing instead of emptying the page
        print(f"Warning: no repository fetched; keeping {args.output}", file=sys.stderr)
        return

    header = "# Generated by quarto-scripts/get-repos.py from files/repos.yml: do not edit.\n"
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        header + yaml.safe_dump(items, allow_unicode=True, sort_keys=False, width=1000),
        encoding="utf-8",
    )
    print(f"Wrote {len(items)} repositories to {args.output}")


if __name__ == "__main__":
    main()
