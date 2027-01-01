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

## How they are sorted

Only a repository that offers a program, and either promises something like a free or cracked game or comes from an
account made within a week of it, gets past "probably fine". Of those, one with next to no README is "report" and the
rest are "look". RESULTS.md also lists repositories that share a release file, a program, an outside site or README text.

New "report" ones are posted as an issue that mentions the repository owner, with text ready to paste for each. The
sorting is a guess from a few examples. Look before reporting.

## Run

Actions runs it daily. To run it yourself:

    uv venv myenv && uv pip install -p myenv -r requirements.txt
    export GITHUB_TOKEN=... GITHUB_REPOSITORY=you/repo GITHUB_REPOSITORY_OWNER=you
    myenv/bin/python screen.py && myenv/bin/python evidence.py && myenv/bin/python triage.py

If your repository is listed and shouldn't be, open an issue.
