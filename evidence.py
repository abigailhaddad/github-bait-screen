"""Collect what can be seen about each flagged repository without downloading or running any of its files.

Reads data/flags.csv, adds new flags to data/evidence.json and writes EVIDENCE.md. Needs GITHUB_TOKEN."""
import json
import os
import re

import screen

STORE = "data/evidence.json"
PAGE = "EVIDENCE.md"
URL = re.compile(r"https?://[^\s)\]\"'<>`|]+")
README_CHARS = 700
MAX_LISTED = 15


def defang(text):
    """Make text from a stranger safe to show: no live addresses, nothing that ends a code block."""
    return text.replace("`", "'").replace("http", "hxxp")


def collect(session, name):
    """Everything listed here comes from GitHub's API. No file is fetched."""
    repo = screen.get(session, f"/repos/{name}", allowed=(404, 451))
    if not repo:
        return None
    paths = screen.get(session, f"/repos/{name}/git/trees/{repo['default_branch']}", {"recursive": "1"},
                       allowed=(404, 409, 451))
    releases = screen.get(session, f"/repos/{name}/releases", {"per_page": 10}, allowed=(404, 451)) or []
    commits = screen.get(session, f"/repos/{name}/commits", {"per_page": 100}, allowed=(404, 409, 451)) or []
    owner = screen.get(session, f"/users/{repo['owner']['login']}", allowed=(404,)) or {}
    readme = screen.contents_readme(session, name)
    return {
        "description": repo["description"] or "", "stars": repo["stargazers_count"], "forks": repo["forks_count"],
        "created": repo["created_at"][:10], "pushed": repo["pushed_at"][:10], "commits": len(commits),
        "account_created": owner.get("created_at", "")[:10], "account_repos": owner.get("public_repos", ""),
        "files": [[i["path"], i["size"]] for i in paths["tree"] if i["type"] == "blob"] if paths else [],
        "assets": [[a["name"], a["size"], a["download_count"], a.get("digest") or ""]
                   for r in releases for a in r["assets"]],
        "links": sorted(set(URL.findall(readme))),
        "readme": " ".join(readme.split())[:README_CHARS],
    }


def section(name, e):
    lines = [
        f"description: {e['description']}",
        f"repository made {e['created']}, last push {e['pushed']}, commits {e['commits']}, "
        f"stars {e['stars']}, forks {e['forks']}",
        f"account made {e['account_created']}, public repositories {e['account_repos']}",
        "files (name, bytes):",
        *[f"  {path}  {size}" for path, size in e["files"][:MAX_LISTED]],
        "release files (name, bytes, downloads, fingerprint):",
        *[f"  {n}  {size}  {count}  {digest}" for n, size, count, digest in e["assets"][:MAX_LISTED]],
        "links in README:",
        *[f"  {link}" for link in e["links"][:MAX_LISTED]],
        "README starts:",
        f"  {e['readme']}",
    ]
    return f"## {defang(name)}\n\n```text\n{defang(chr(10).join(lines))}\n```\n"


def main():
    session = screen.api_session()
    flags = screen.read_rows(screen.FLAGS)
    store = {}
    if os.path.exists(STORE):
        with open(STORE) as handle:
            store = json.load(handle)
    for name in sorted(set(flags) - set(store)):
        store[name] = collect(session, name)
    with open(STORE, "w") as handle:
        json.dump(store, handle, indent=1, sort_keys=True)
    with open(PAGE, "w") as handle:
        handle.write("# What each flagged repository shows\n\nNothing was downloaded or run. Text below was written by "
                     "the repository owners.\n\n")
        handle.write("\n".join(section(n, store[n]) for n in sorted(flags) if store.get(n)))


if __name__ == "__main__":
    main()
