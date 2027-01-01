"""Find GitHub repositories that match download-bait patterns, and record when they disappear.

Reads repository names, descriptions, READMEs and file lists through GitHub's API. Never downloads or runs a file.
Opens an issue for new flags.
Needs GITHUB_TOKEN, GITHUB_REPOSITORY and GITHUB_REPOSITORY_OWNER."""
import base64
import csv
import datetime as dt
import os
import re
import time

import requests

API = "https://api.github.com"
SEARCHES = [
    '"free robux" in:name,description',
    '"free vbucks" in:name,description',
    '"gta 6" download in:name,description',
    '"gta vi" download in:name,description',
    'cheat injector free in:name,description',
    'executor roblox download in:name,description',
    'crack download photoshop in:name,description',
    '"free download" adobe in:name,description',
    'aimbot free download in:name,description',
    'fortnite cheat free in:name,description',
    'valorant hack free in:name,description',
    'minecraft hacked client download in:name,description',
    'keygen download in:name,description',
    'activator windows office download in:name,description',
    '"discord nitro" free in:name,description',
    '"free skins" download in:name,description',
]
# A repository that only offers releases is often honest, so it needs one of these in its name or description.
BAIT = re.compile(r"free|crack|cheat|hack|executor|inject|keygen|activator|aimbot|generator", re.IGNORECASE)
REPORT_FORM = "https://github.com/contact/report-content"
PER_ISSUE = 100
DAYS_BACK = 30
PER_SEARCH = 100
# The token Actions provides allows 1,000 requests an hour: 3 per new repository, 1 per recheck, 1 per flag.
NEW_PER_RUN = 200
RECHECKS_PER_RUN = 150
SEARCH_PAUSE_SECONDS = 3
BINARY = (".exe", ".zip", ".rar", ".7z", ".msi", ".scr", ".bat", ".apk", ".jar", ".iso", ".dmg")
NOT_CODE = (".md", ".txt", ".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".pdf")
NOT_CODE_NAMES = ("license", "readme", ".gitignore", ".gitattributes")
LINK = re.compile(r"https?://[^\s)\]\"'>]+\.(?:exe|zip|rar|7z|msi|apk|scr)\b", re.IGNORECASE)
FLAG_FIELDS = ["repo", "search", "reasons", "repo_created", "account_created", "first_seen", "last_checked", "status",
               "gone_on"]
SEEN_FIELDS = ["repo", "pushed_at"]
FLAGS = "data/flags.csv"
SEEN = "data/seen.csv"
RESULTS = "RESULTS.md"


def get(session, path, params=None, allowed=()):
    """One API request. Returns None for a status in `allowed`, and fails on any other error."""
    response = session.get(API + path, params=params, timeout=60)
    if response.status_code in allowed:
        return None
    response.raise_for_status()
    return response.json()


def search(session, query, since):
    found = get(session, "/search/repositories",
                {"q": f"{query} created:>{since}", "sort": "updated", "per_page": PER_SEARCH})
    return found["items"]


def candidates(session, since):
    """Every repository the searches return, once, with the first search that matched it."""
    out = {}
    for query in SEARCHES:
        for repo in search(session, query, since):
            out.setdefault(repo["full_name"], (query.split(" in:")[0], repo))
        time.sleep(SEARCH_PAUSE_SECONDS)
    return out


def contents(session, repo):
    """File paths, release file names and README text. 404 and 409 mean there is nothing there."""
    name = repo["full_name"]
    tree = get(session, f"/repos/{name}/git/trees/{repo['default_branch']}", {"recursive": "1"}, allowed=(404, 409, 451))
    releases = get(session, f"/repos/{name}/releases", {"per_page": 10}, allowed=(404, 451))
    paths = [item["path"] for item in tree["tree"] if item["type"] == "blob"] if tree else []
    if tree and tree["truncated"]:
        paths.append("too-many-files-to-list.code")
    assets = [asset["name"] for release in releases or [] for asset in release["assets"]]
    return paths, assets, contents_readme(session, name)


def contents_readme(session, name):
    readme = get(session, f"/repos/{name}/readme", allowed=(404, 451))
    return base64.b64decode(readme["content"]).decode("utf-8", "replace") if readme else ""


def is_code(path):
    name = path.rsplit("/", 1)[-1].lower()
    return not (name.endswith(BINARY) or name.endswith(NOT_CODE) or name in NOT_CODE_NAMES)


def reasons(paths, assets, readme, title, name):
    """Why a repository is flagged. An empty list means it is not. Any source code at all clears it."""
    if any(is_code(path) for path in paths):
        return []
    out = []
    files = [p for p in paths if p.lower().endswith(BINARY)]
    if files:
        out.append(f"no source code, {len(files)} program or archive file(s)")
    if BAIT.search(title) and any(a.lower().endswith(BINARY) for a in assets):
        out.append("no source code, program or archive in releases")
    # A link to its own releases is judged by the releases rule above, not this one.
    own = f"github.com/{name}/releases/".lower()
    if any(own not in link.lower() for link in LINK.findall(readme)):
        out.append("no source code, README links to a program or archive")
    return out


def status(session, name):
    response = session.get(f"{API}/repos/{name}", timeout=60)
    if response.status_code == 200:
        return "up"
    if response.status_code == 404:
        return "gone"
    if response.status_code == 451 or (response.status_code == 403 and "access blocked" in response.text.lower()):
        return "blocked"
    response.raise_for_status()
    raise RuntimeError(f"unexpected status {response.status_code} for {name}")


def api_session():
    session = requests.Session()
    session.headers.update({"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}",
                            "Accept": "application/vnd.github+json"})
    return session


def read_rows(path):
    if not os.path.exists(path):
        return {}
    with open(path, newline="") as handle:
        return {row["repo"]: row for row in csv.DictReader(handle)}


def write_rows(path, fields, rows):
    with open(path, "w", newline="") as handle:
        writer = csv.DictWriter(handle, fields)
        writer.writeheader()
        writer.writerows(rows[key] for key in sorted(rows))


def recheck(session, flags, today):
    """Check the flagged repositories that are still listed as up, longest unchecked first."""
    due = sorted((r for r in flags.values() if r["status"] == "up" and r["last_checked"] < today),
                 key=lambda r: r["last_checked"])
    for row in due[:RECHECKS_PER_RUN]:
        row["status"], row["last_checked"] = status(session, row["repo"]), today
        if row["status"] != "up":
            row["gone_on"] = today


def screen_new(session, found, flags, seen, today):
    """Examine repositories that are new or have changed since they were last examined."""
    new = [(name, item) for name, item in found.items()
           if name not in flags and seen.get(name, {}).get("pushed_at") != item[1]["pushed_at"]]
    for name, (query, repo) in new[:NEW_PER_RUN]:
        why = reasons(*contents(session, repo), f"{repo['name']} {repo['description'] or ''}", name)
        seen[name] = {"repo": name, "pushed_at": repo["pushed_at"]}
        if not why:
            continue
        owner = get(session, f"/users/{repo['owner']['login']}", allowed=(404,))
        flags[name] = {"repo": name, "search": query, "reasons": "; ".join(why),
                       "repo_created": repo["created_at"][:10],
                       "account_created": owner["created_at"][:10] if owner else "",
                       "first_seen": today, "last_checked": today, "status": "up", "gone_on": ""}
    return len(new[:NEW_PER_RUN]), max(len(new) - NEW_PER_RUN, 0)


def issue_body(rows):
    """One ready-to-paste report for each newly flagged repository."""
    parts = [f"Look at each one before reporting it, and don't download anything. Report form: {REPORT_FORM}"]
    for r in rows:
        parts.append("```text\n"
                     f"https://github.com/{r['repo']} may be distributing malware. What I saw: {r['reasons']}. "
                     f"It came up in a search for {r['search']}. I have not downloaded or run anything from it.\n```")
    return "\n\n".join(parts)


def open_issues(session, repository, owner, rows, today):
    """Tell the owner about new flags. Assigning the issue to them is what sends the email."""
    for start in range(0, len(rows), PER_ISSUE):
        batch = rows[start:start + PER_ISSUE]
        response = session.post(f"{API}/repos/{repository}/issues", timeout=60, json={
            "title": f"{len(batch)} new flagged repositories, {today}", "body": issue_body(batch),
            "assignees": [owner]})
        response.raise_for_status()


def results_page(flags, examined, waiting, today):
    rows = sorted(flags.values(), key=lambda r: (r["first_seen"], r["repo"]), reverse=True)
    up = [r for r in rows if r["status"] == "up"]
    lines = [
        "# Results", "",
        f"Last run {today}. {examined} repositories examined this run, {waiting} waiting for the next one.", "",
        f"**{len(rows)} flagged so far: {len(up)} still up, {len(rows) - len(up)} gone or blocked.**", "",
        "These match the patterns in the README. Nobody has checked them, and some will be innocent. "
        "Don't download anything from them. A repository that is gone may have been removed by its owner, not GitHub.",
        "", "## Still up", "", "| Repository | Found by | Why | Account made | First seen |", "|---|---|---|---|---|",
    ]
    lines += [f"| `{r['repo']}` | {r['search']} | {r['reasons']} | {r['account_created']} | {r['first_seen']} |"
              for r in up]
    lines += ["", "## Gone or blocked", "", "| Repository | What happened | First seen | Noticed gone |",
              "|---|---|---|---|"]
    lines += [f"| `{r['repo']}` | {r['status']} | {r['first_seen']} | {r['gone_on']} |"
              for r in rows if r["status"] != "up"]
    return "\n".join(lines) + "\n"


def main():
    session = api_session()
    today = dt.date.today().isoformat()
    since = (dt.date.today() - dt.timedelta(days=DAYS_BACK)).isoformat()
    flags, seen = read_rows(FLAGS), read_rows(SEEN)
    recheck(session, flags, today)
    known = set(flags)
    examined, waiting = screen_new(session, candidates(session, since), flags, seen, today)
    write_rows(FLAGS, FLAG_FIELDS, flags)
    write_rows(SEEN, SEEN_FIELDS, seen)
    with open(RESULTS, "w") as handle:
        handle.write(results_page(flags, examined, waiting, today))
    open_issues(session, os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_REPOSITORY_OWNER"],
                [flags[name] for name in sorted(set(flags) - known)], today)
    print(f"examined {examined}, waiting {waiting}, flagged in total {len(flags)}")


if __name__ == "__main__":
    main()
