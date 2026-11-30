#!/usr/bin/env python3
"""Build the grid of pimastats members included by people.qmd (files/_people.md).

Org memberships are private, so a token that can read the org members is needed:
ORG_MEMBERS_TOKEN or GITHUB_PAT if set, otherwise the token of the gh CLI
(`gh auth login`). If the members cannot be fetched, the previous file is kept;
if there is none, the page links to the members on GitHub.

Usage:
    python quarto-scripts/get-people.py
"""

import sys
from pathlib import Path

from github_api import GitHub, get_token

ORG = "pimastats"
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "files" / "_people.md"
FALLBACK = f"See the members on [GitHub](https://github.com/orgs/{ORG}/people).\n"


def esc(x):
    if x is None:
        return ""
    return x.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def card(u):
    name = u.get("name") or u["login"]
    bio = f'<div class="person-bio">{esc(u["bio"])}</div>' if u.get("bio") else ""
    return (
        '<div class="person">\n'
        f'  <a href="{u["html_url"]}" target="_blank"><img src="{u["avatar_url"]}" alt="{esc(name)}"></a>\n'
        f'  <div class="person-name"><a href="{u["html_url"]}" target="_blank">{esc(name)}</a></div>\n'
        f'  <div class="person-login">@{esc(u["login"])}</div>\n'
        f"  {bio}\n"
        "</div>"
    )


def main():
    token = get_token("ORG_MEMBERS_TOKEN", "GITHUB_PAT")
    try:
        if not token:
            raise RuntimeError("no GitHub token")
        gh = GitHub(token)
        members = gh.get(f"/orgs/{ORG}/members?per_page=100")
        users = [gh.user(m["login"]) for m in members]
    except Exception as e:
        print(f"Warning: could not fetch {ORG} members ({e})", file=sys.stderr)
        if OUT.exists():
            print(f"Keeping {OUT}", file=sys.stderr)
            return
        users = []

    if users:
        users.sort(key=lambda u: (u.get("name") or u["login"]).lower())
        body = (
            '```{=html}\n<div class="people-grid">\n'
            + "\n".join(card(u) for u in users)
            + "\n</div>\n```\n"
        )
    else:
        body = FALLBACK

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(body, encoding="utf-8")
    print(f"Wrote {len(users)} members to {OUT}")


if __name__ == "__main__":
    main()
