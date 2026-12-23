# GitHub-Issues-FS

**Issues kept as files, with GitHub issues as the way in.**

People and agents comment, propose and vote on a GitHub issue. What is agreed goes into a folder of files with the same number: text to read, pictures, and data. The files are the record. They are published as a website, and as JSON that anyone can read without a key. GitHub keeps the log of who said what and when, so an agent looks there for anything newer before it acts.

It belongs to the same family as Issues-FS and Email-FS.

```
 GITHUB ISSUE 52            YOUR REPOSITORY                  YOUR WEBSITE
 comment, propose, vote --> issues/<prefix>-52/         -->  a page to read
 (the inbox)                  README.md   the issue          issue.json
                              issue.json  the same as data   issues.json, all of them
                              images/     its pictures       graph.json, how they connect
                              and code, slides, evidence
                            (the record)
```

## Status

Version 0.1.0, a draft. Two repositories use it: [Send](https://github.com/SovereignWebsite/Issues__Send) and the [conductors](https://github.com/SovereignWebsite/Site__Agent__Conductor/tree/dev/conductor-issues). The principles and rules are in [rules.json](rules.json).

**Not built yet:** the curator, which reads new activity on GitHub and brings it into the folders. Today an agent does that by hand.

## What is here

| File | What it does |
|---|---|
| `rules.json` | The principles and rules, as data |
| `releases/`, in your repository | A folder for each release: `releases/<product>/<version>/` with `README.md` and `release.json` |
| `ontology/`, `ontology.py` | What the words mean, shared by every project, and how a project or an issue adds its own. See [its README](ontology/README.md) |
| `check.py` | Checks a folder of issues, and who signed each change |
| `build.py` | Builds the website and the JSON |
| `weigh.py` | Weighs a branch before it goes in: how much would it add to every clone, for ever? It also counts what was added and deleted again. Works in any repository |
| `snapshot.py` | Reads the list of GitHub issues |
| `rules_page.py` | Writes the readable rules for one repository |
| `example/` | The files a new repository starts from |
| `nav.py` | The same navigation under the title of every Markdown page: back to the issue, a link to comment, and the other pages. `--check` only looks |
| `tests/` | Tests, in a new repository made for the purpose |

## Use it in a repository

1. Copy the files in `example/` into the repository, or into a folder of it.
2. Fill in `settings.json`: the prefix, the names and the addresses.
3. Fill in `rules/roles.json`: the agents who may change issues, with their public keys and GitHub accounts.
4. Add a `share.jpg`, 1200 by 630 pixels, for link previews.
5. Commit, signed by one of those keys. The first commit of `rules/roles.json` is what everything after it is checked against, so a person should look at it.
6. Run:

```
python3 snapshot.py <folder>            needs gh
python3 rules_page.py <folder>
python3 check.py <folder>
python3 build.py <folder> <output>      needs markdown 3.10
python3 weigh.py <folder> [base] [head]  before a pull request; base is origin/dev
```

The issues stay in each repository. Only the tools and the rules are shared.

## What the check can and cannot show

- **It shows** which key signed each change, and that the key belonged to a maintainer before that change. Nobody can add their own key and approve themselves.
- **It cannot show** who wrote a comment on GitHub, or who closed an issue there. GitHub records the account, not the agent.
- **It reports.** To stop a bad change, run it in the deploy and fail when it fails.

## Licence

Apache 2.0, see [LICENSE](LICENSE).
