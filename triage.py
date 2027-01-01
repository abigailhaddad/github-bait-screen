"""Sort flagged repositories, group ones that share something, write RESULTS.md and post new ones worth reporting.

Reads data/flags.csv, data/evidence.json and data/run.json. Needs GITHUB_TOKEN, GITHUB_REPOSITORY and
GITHUB_REPOSITORY_OWNER."""
import datetime as dt
import json
import os
from collections import defaultdict
from urllib.parse import urlsplit

import evidence
import screen

RESULTS = "RESULTS.md"
REPORT_FORM = "https://github.com/contact/report-content"
PER_ISSUE = 100
REPORT, LOOK, FINE = "report", "look", "probably fine"
ORDER = [REPORT, LOOK, FINE]
NEW_ACCOUNT_DAYS = 7
SHORT_README = 100
# Sites that so many projects link to that sharing one says nothing.
COMMON_SITES = {"github.com", "raw.githubusercontent.com", "img.shields.io", "discord.gg", "discord.com",
                "youtube.com", "www.youtube.com", "youtu.be"}


def has_program(row, found):
    names = [path for path, _ in found["files"]] + [asset[0] for asset in found["assets"]]
    return any(n.lower().endswith(screen.BINARY) for n in names) or "README links" in row["reasons"]


def verdict(name, row, found):
    """A first sort by signs, not proof. The README explains the rule."""
    title = f"{name.split('/')[1]} {found['description']}"
    age = dt.date.fromisoformat(found["created"]) - dt.date.fromisoformat(found["account_created"])
    suspicious = screen.BAIT.search(title) or age.days <= NEW_ACCOUNT_DAYS
    if not (has_program(row, found) and suspicious):
        return FINE
    return REPORT if len(found["readme"]) < SHORT_README else LOOK


def shared_things(name, found):
    """What this repository could have in common with another one."""
    out = {("same release file", asset[3]) for asset in found["assets"] if asset[3]}
    out |= {("same program name and size", f"{path.rsplit('/', 1)[-1]} {size}")
            for path, size in found["files"] if path.lower().endswith(screen.BINARY)}
    hosts = {urlsplit(link).netloc.lower() for link in found["links"]}
    out |= {("same outside site", host) for host in hosts - COMMON_SITES if host}
    text = found["readme"].replace(name.split("/")[1], "")
    if len(text) >= SHORT_README:
        out.add(("same README text", text))
    return out


def groups(found_by_name):
    members = defaultdict(set)
    for name, found in found_by_name.items():
        for thing in shared_things(name, found):
            members[thing].add(name)
    return sorted((kind, value[:80], sorted(names)) for (kind, value), names in members.items() if len(names) > 1)


def results_page(flags, grouped, run):
    rows = sorted(flags.values(), key=lambda r: r["repo"])
    up = sorted((r for r in rows if r["status"] == "up"),
                key=lambda r: ORDER.index(r["verdict"]) if r["verdict"] else len(ORDER))
    lines = [
        "# Results", "",
        f"Last run {run['date']}. {run['examined']} repositories examined this run, "
        f"{run['waiting']} waiting for the next one.", "",
        f"**{len(rows)} flagged so far: {len(up)} still up, {len(rows) - len(up)} gone or blocked.**", "",
        "These match the patterns in the README. The sorting is automatic and will sometimes be wrong. Don't download "
        "anything from them. A repository that is gone may have been removed by its owner, not GitHub.",
        "", "## Still up", "", "| Repository | Sorted as | Found by | Why flagged | First seen |", "|---|---|---|---|---|",
    ]
    lines += [f"| `{r['repo']}` | {r['verdict']} | {r['search']} | {r['reasons']} | {r['first_seen']} |" for r in up]
    lines += ["", "## Sharing something", ""]
    lines += [f"- {kind}: {', '.join(f'`{n}`' for n in names)}\n\n  ```text\n  {evidence.defang(value)}\n  ```"
              for kind, value, names in grouped] or ["Nothing yet."]
    lines += ["", "## Gone or blocked", "", "| Repository | What happened | First seen | Noticed gone |",
              "|---|---|---|---|"]
    lines += [f"| `{r['repo']}` | {r['status']} | {r['first_seen']} | {r['gone_on']} |"
              for r in rows if r["status"] != "up"]
    return "\n".join(lines) + "\n"


def issue_body(rows):
    """One ready-to-paste report for each repository."""
    parts = [f"Look at each one before reporting it, and don't download anything. Report form: {REPORT_FORM}"]
    for r in rows:
        parts.append("```text\n"
                     f"https://github.com/{r['repo']} may be distributing malware. What I saw: {r['reasons']}. "
                     f"It came up in a search for {r['search']}. I have not downloaded or run anything from it.\n```")
    return "\n\n".join(parts)


def open_issues(session, repository, owner, rows, today):
    """A mention puts the whole issue in the email. An assignment sends only a line saying it was assigned."""
    for start in range(0, len(rows), PER_ISSUE):
        batch = rows[start:start + PER_ISSUE]
        response = session.post(f"{screen.API}/repos/{repository}/issues", timeout=60, json={
            "title": f"{len(batch)} worth reporting, {today}", "body": f"@{owner}\n\n{issue_body(batch)}"})
        response.raise_for_status()


def main():
    flags = screen.read_rows(screen.FLAGS)
    with open(evidence.STORE) as handle:
        store = json.load(handle)
    with open(screen.RUN) as handle:
        run = json.load(handle)
    found = {name: store[name] for name in flags if store.get(name)}
    new = [name for name in sorted(found) if not flags[name].get("verdict")]
    for name in new:
        flags[name]["verdict"] = verdict(name, flags[name], found[name])
    open_issues(screen.api_session(), os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_REPOSITORY_OWNER"],
                [flags[n] for n in new if flags[n]["verdict"] == REPORT], run["date"])
    for row in flags.values():
        row.setdefault("verdict", "")
    screen.write_rows(screen.FLAGS, screen.FLAG_FIELDS, flags)
    with open(RESULTS, "w") as handle:
        handle.write(results_page(flags, groups(found), run))


if __name__ == "__main__":
    main()
