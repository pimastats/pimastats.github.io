"""Minimal GitHub API client shared by the pre-render scripts (stdlib only)."""

import json
import os
import subprocess
import urllib.request

API = "https://api.github.com"


def get_token(*env_vars):
    """First non-empty env var among `env_vars`, else the gh CLI token, else None."""
    for var in env_vars:
        if os.environ.get(var):
            return os.environ[var]
    try:
        out = subprocess.run(["gh", "auth", "token"], capture_output=True, text=True, timeout=10)
        return out.stdout.strip() or None
    except (OSError, subprocess.SubprocessError):
        return None


class GitHub:
    def __init__(self, token):
        self.headers = {"Accept": "application/vnd.github+json", "User-Agent": "pimastats-site"}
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

    def user(self, login):
        if login not in self._users:
            self._users[login] = self.get(f"/users/{login}")
        return self._users[login]

    def user_name(self, login):
        try:
            return self.user(login).get("name") or login
        except Exception:
            return login
