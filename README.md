# github-bait-screen

Once a day this searches GitHub for new repositories advertising free game money, game cheats, early game copies and
cracked software, and lists the ones that have no source code, only programs or archives to download. Then it keeps
checking whether they are still there.

Results are in [RESULTS.md](RESULTS.md) and `data/flags.csv`. What each flagged repository shows is in
[EVIDENCE.md](EVIDENCE.md).

A listing is not proof of anything. Nobody has checked them and some will be innocent. Don't download from them. The
screen reads names, descriptions, READMEs and file lists, and never downloads or runs a file.

## What gets flagged

A repository made in the last 30 days that matches one of the searches in `screen.py`, has no source code, and has a
program or archive in its files, or links to one from its README. One that only offers programs in its releases is
flagged only if its name or description says something like free, crack, cheat or hack.

New flags are posted as an issue assigned to the repository owner, with a report ready to paste for each one.

## Run

Actions runs it daily. To run it yourself:

    uv venv myenv && uv pip install -p myenv -r requirements.txt
    GITHUB_TOKEN=... GITHUB_REPOSITORY=you/repo GITHUB_REPOSITORY_OWNER=you myenv/bin/python screen.py

If your repository is listed and shouldn't be, open an issue.
