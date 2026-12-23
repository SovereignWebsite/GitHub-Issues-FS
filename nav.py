#!/usr/bin/env python3
"""Put the same navigation on every Markdown page of the issues, so that a reader on GitHub can always get back to the issue.

python3 nav.py <folder with issues/ and settings.json>          writes it, and says how many pages changed
python3 nav.py <folder> --check                                 changes nothing, and fails if a page is missing it or is out of date
python3 nav.py <folder> --only send-187                         one issue

It writes one block, under the title, between two comments. It touches nothing else, and running it twice changes nothing.
Every word comes from the files: issue.json gives the title and what the issue is part of, and the folder gives the pages.
"""
import json, os, re, sys
from urllib.parse import quote
START, END = "<!-- nav: made by nav.py, do not edit by hand -->", "<!-- /nav -->"
BLOCK = re.compile(re.escape(START) + r".*?" + re.escape(END) + r"\n*", re.S)
root = os.path.abspath(sys.argv[1]); check = "--check" in sys.argv
only = sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else None
SET = json.load(open(os.path.join(root, "settings.json"), encoding="utf-8"))
GH, WEB = "https://github.com/" + SET["repository"], SET["site"].rstrip("/") + "/"
top = os.path.join(root, "issues")
label = lambda s: re.sub(r"([\[\]|])", r"\\\1", s)

def pages(folder):
    """The Markdown pages of one issue, without what other programs need to find untouched."""
    found = []
    for d, dirs, files in os.walk(folder):
        dirs.sort()
        found += [os.path.join(d, f) for f in sorted(files) if f.endswith(".md") and f not in ("start-prompt.md", "join-prompt.md")]
    return found

def block(issue, info, page, all_pages):
    here = os.path.dirname(page); folder = os.path.join(top, issue)
    to = lambda p: quote(os.path.relpath(p, here).replace(os.sep, "/"))
    number = info["node_index"]; home = os.path.join(folder, "README.md"); rel = os.path.relpath(page, folder).replace(os.sep, "/")
    line = [f"[All issues]({WEB})"]
    up = [l["target"] for l in info.get("links", []) if l["verb"] == "part-of" and os.path.isfile(os.path.join(top, l["target"], "README.md"))]
    if up: line.append(f"Part of [{up[0]}]({to(os.path.join(top, up[0], 'README.md'))})")
    line.append(f"**{issue}**" if page == home else f"[{issue}: {label(info['title'])}]({to(home)})")
    out = [" / ".join(line), f"**[Comment on issue #{number}]({GH}/issues/{number})** · [This issue on the web]({WEB}issues/{issue}/)"]
    others = [p for p in all_pages if p != home]
    if others:
        names = [os.path.relpath(p, folder).replace(os.sep, "/") for p in others]
        shown = [f"**{n}**" if p == page else f"[{n}]({to(p)})" for p, n in zip(others, names)]
        out.append("Pages: " + " · ".join(shown[:12]) + (f" · and {len(shown) - 12} more" if len(shown) > 12 else ""))
    return START + "\n" + "\n".join("> " + l + ("<br>" if l != out[-1] else "") for l in out) + "\n" + END + "\n\n"

changed = seen = 0
for issue in sorted(os.listdir(top)):
    f = os.path.join(top, issue, "issue.json")
    if not os.path.isfile(f) or (only and issue != only): continue
    info = json.load(open(f, encoding="utf-8")); every = pages(os.path.join(top, issue))
    for p in every:
        with open(p, encoding="utf-8", newline="") as h: old = h.read()
        bare = BLOCK.sub("", old, count=1); m = re.match(r"\s*# [^\n]*\n+", bare); seen += 1
        if not m: print("no title, left alone:", os.path.relpath(p, root)); continue
        new = bare[:m.end()] + block(issue, info, p, every) + bare[m.end():]
        if new != old:
            changed += 1
            if check: print("out of date:", os.path.relpath(p, root))
            else:
                with open(p, "w", encoding="utf-8", newline="") as h: h.write(new)
print(f"{seen} pages, {changed} {'to change' if check else 'changed'}")
sys.exit(1 if check and changed else 0)
