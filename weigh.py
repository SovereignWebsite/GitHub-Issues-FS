#!/usr/bin/env python3
"""Weigh a branch before it goes in: what would it add to every clone, for ever?

Use: python3 weigh.py [folder] [base] [head]     (default: . origin/dev HEAD; exit code 0 when nothing is too heavy)

It looks at the whole history of the branch and not only at the last commit, because a file that was added and then deleted
is still in every clone. The limits are the ones below. A repository can set its own in settings.json, as "weight": they are
read from the base, so a branch cannot raise its own limits.
"""
import json, re, subprocess, sys, zlib
LIMITS = {
    "branch_kb": 1000,       # everything the branch adds, compressed
    "file_kb": 300,          # one file
    "left_behind_kb": 100,   # versions that are in the history of the branch, but not in its result
    "packed_kb": 20,         # a picture, a letter type or a film written as text inside another file
    "commits": 10,           # commits of its own, merges not counted
}
PACKED = re.compile(rb"data:[\w.+/-]+(?:;[\w=.-]+)*;base64,([A-Za-z0-9+/=\s]+)")
root, base, head = (sys.argv[1:] + [".", "origin/dev", "HEAD"][len(sys.argv) - 1:])[:3]

def git(*a, data=None):
    r = subprocess.run(["git", "-C", root, *a], input=data, capture_output=True)
    if r.returncode: sys.exit(f"git {a[0]}: {r.stderr.decode().strip()}")
    return r.stdout

def limits():
    r = subprocess.run(["git", "-C", root, "show", f"{base}:settings.json"], capture_output=True)
    own = json.loads(r.stdout).get("weight", {}) if r.returncode == 0 else {}
    return {**LIMITS, **own}

def blobs():
    """Each new version of a file: its id, its path and its content."""
    paths = dict(l.split(" ", 1) for l in git("rev-list", "--objects", head, f"^{base}").decode().splitlines() if " " in l)
    out, at = git("cat-file", "--batch", data="\n".join(paths).encode() + b"\n") if paths else b"", 0
    while at < len(out):
        end = out.index(b"\n", at); oid, kind, size = out[at:end].decode().split(); size = int(size)
        if kind == "blob": yield oid, paths[oid], out[end + 1:end + 1 + size]
        at = end + size + 2

def main():
    most, kb = limits(), lambda n: f"{n / 1000:,.0f} KB"
    result = {l.split()[2] for l in git("ls-tree", "-r", head).decode().split("\n") if l}
    commits = int(git("rev-list", "--count", "--no-merges", head, f"^{base}"))
    total = left = 0; files, problems = [], []
    for oid, path, content in blobs():
        size = len(zlib.compress(content)); total += size; files.append((size, path, oid in result))
        if oid not in result: left += size
        if size > most["file_kb"] * 1000: problems.append(f"{path} is {kb(size)}. The most for one file is {most['file_kb']} KB.")
        packed = 0 if b"\0" in content[:8000] else sum(len(m[1]) for m in PACKED.finditer(content))
        if packed > most["packed_kb"] * 1000: problems.append(f"{path} has {kb(packed)} of picture or other data written as text inside it. Draw it with code, or keep one small file.")
    if total > most["branch_kb"] * 1000: problems.insert(0, f"The branch adds {kb(total)} to every clone. The most is {most['branch_kb']:,} KB.")
    if left > most["left_behind_kb"] * 1000: problems.append(f"{kb(left)} of it is in the history only: files that were replaced or deleted again. Make the branch again from {base}, with the result only.")
    if commits > most["commits"]: problems.append(f"The branch has {commits} commits. The most is {most['commits']}. Put them together into a few that each say one thing.")
    print(f"{commits} commits, {len(files)} new versions of files, {kb(total)} added to every clone, {kb(left)} of that not in the result")
    for size, path, kept in sorted(files, reverse=True)[:5]: print(f"  {kb(size):>10}  {path}{'' if kept else '  (not in the result)'}")
    for p in problems: print("TOO HEAVY", p)
    if not problems: print("ok: light enough")
    return 1 if problems else 0

if __name__ == "__main__": sys.exit(main())
