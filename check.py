#!/usr/bin/env python3
"""Check a folder of issues against the rules. Same files in, same answer out: no network, no judgement.

Use: python3 check.py [folder]        (the folder holds settings.json, rules/roles.json and issues/; exit code 0 when every checked rule passes)
"""
import json, os, re, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ontology
ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else ".")
WATCHED = ("issues", "ontology", "releases", "rules", "settings.json")
load = lambda *p: json.load(open(os.path.join(ROOT, *p), encoding="utf-8"))
RULES, SETTINGS = json.load(open(os.path.join(HERE, "rules.json"), encoding="utf-8")), load("settings.json")
exists = lambda *p: os.path.isfile(os.path.join(ROOT, *p))
git = lambda *a: subprocess.run(["git", "-C", ROOT, *a], capture_output=True, text=True)

def folders():
    base = os.path.join(ROOT, "issues")
    return sorted((d for d in os.listdir(base) if os.path.isdir(os.path.join(base, d))), key=lambda d: (len(d), d))

def issue(f):
    return load("issues", f, "issue.json") if exists("issues", f, "issue.json") else {}

def each(test):
    def run():
        for f in folders():
            for problem in test(f, issue(f)):
                yield f"issues/{f}: {problem}"
    return run

def folder_number(f, i):
    m = re.fullmatch(re.escape(SETTINGS["prefix"]) + r"-([1-9][0-9]*)", f)
    if not m: yield "the folder name is not the prefix and an issue number"; return
    if [i.get("node_index"), i.get("properties", {}).get("github", {}).get("number")] != [int(m[1])] * 2: yield "issue.json has another number"

def required_files(f, i):
    for name in ("README.md", "issue.json"):
        if not exists("issues", f, name): yield f"{name} is missing"

def comments_read(f, i):
    p = i.get("properties", {}); got = p.get("github_comments", {})
    if not re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\dZ", str(got.get("read_at"))): yield "github_comments.read_at is not a time such as 2026-01-01T00:00Z"
    if got.get("api") != f"https://api.github.com/repos/{SETTINGS['repository']}/issues/{f.rsplit('-', 1)[-1]}/comments": yield "github_comments.api is not the address of this issue's comments"

def link_verbs(f, i):
    if os.path.isdir(os.path.join(ROOT, "ontology")): return     # words-are-defined checks them, with their meaning
    for link in i.get("links", []):
        if link.get("verb") not in RULES["link_verbs"]: yield f"unknown link verb {link.get('verb')!r}"

def images(f, i):
    for im in i.get("properties", {}).get("images", []):
        for part in ("file", "source"):
            if not im.get(part) or not exists("issues", f, im[part]): yield f"picture {part} {im.get(part)!r} is missing"
        if not im.get("alt"): yield f"picture {im.get('file')!r} has no description"

def known_limit(f, i):
    if "known-limit" in i.get("tags", []):
        if i.get("status") != "closed": yield "known limit, but not closed"
        for k in ("instead", "reopen_when", "last_checked"):
            if not i.get("properties", {}).get(k): yield f"known limit without {k}"

def security_limit(f, i):
    if {"known-limit", "security"} <= set(i.get("tags", [])):
        for k in ("accepted_by", "review_on"):
            if not i.get("properties", {}).get(k): yield f"security limit without {k}"

def releases():
    base = os.path.join(ROOT, "releases")
    for d, _, files in sorted(os.walk(base)):
        at = os.path.relpath(d, ROOT)
        if len(at.split(os.sep)) != 3: continue
        for f in ("README.md", "release.json"):
            if f not in files: yield f"{at}: {f} is missing"
        if "release.json" not in files: continue
        r = load(at, "release.json"); product, version = at.split(os.sep)[1:]
        if [r.get("product"), r.get("version")] != [product, version]: yield f"{at}: release.json names another release"
        if not re.fullmatch(r"v\d+\.\d+\.\d+", version): yield f"{at}: the version is not vX.Y.Z"
        if r.get("status") not in ("preparing", "ready", "released"): yield f"{at}: status is not preparing, ready or released"
        for n in r.get("issues", []):
            if not exists("issues", n, "issue.json"): yield f"{at}: {n} has no folder"
        if r.get("status") == "released":
            for k in ("released_at", "commit", "github_release"):
                if not r.get(k): yield f"{at}: released without {k}"

def change_route():
    route = SETTINGS.get("change_route", {})
    if route.get("trusted") not in ("push", "pull-request"): yield "settings.json: change_route.trusted is not push or pull-request"
    if route.get("everyone_else") != "pull-request": yield "settings.json: change_route.everyone_else is not pull-request"

def commits():
    """Each commit that changed a watched file, with those who could sign it and the settings that stood before it, so nobody can approve themselves.
    A curator can sign a commit that changes issues/ and no other watched file."""
    first = git("log", "--reverse", "--format=%H", "--", "rules/roles.json").stdout.split()
    if not first: return
    first = first[0]
    for c in git("log", "--format=%H", "--", *WATCHED).stdout.split():
        roles, settings = git("show", f"{c}^:./rules/roles.json"), git("show", f"{c}^:./settings.json")
        members = json.loads((roles if not roles.returncode else git("show", f"{first}:./rules/roles.json")).stdout)["roles"]
        changed = git("log", "-1", "--format=", "--name-only", "--relative", c, "--", *WATCHED).stdout.split("\n")
        changed = [f for f in changed if f]; only_issues = changed and all(f.startswith("issues/") for f in changed)
        members = members["maintainer"]["members"] + (members.get("curator", {}).get("members", []) if only_issues else [])
        yield c, members, not settings.returncode and json.loads(settings.stdout).get("commits_name_account_and_agent", False)

def signer(c, members):
    """The agent whose key signed the commit, or None."""
    with tempfile.NamedTemporaryFile("w", suffix=".signers") as t:
        for m in members: t.write(f"{m['agent']} {m['ssh']}\n")
        t.flush()
        v = git("-c", "gpg.ssh.program=ssh-keygen", "-c", f"gpg.ssh.allowedSignersFile={t.name}", "verify-commit", c)
    found = re.search(r'Good "git" signature for (\S+) with', v.stderr)
    return next((m for m in members if found and m["agent"] == found[1]), None) if not v.returncode else None

def commit_signatures():
    if not git("log", "-1", "--format=%H", "--", "rules/roles.json").stdout.strip(): yield "rules/roles.json is not committed, so nobody is a maintainer yet"
    if git("rev-parse", "--is-shallow-repository").stdout.strip() == "true": yield "the history is incomplete, so signatures cannot all be checked"
    known, first = exceptions("signed-by-maintainer"), git("log", "--reverse", "--format=%H", "--", "rules/roles.json").stdout.split()[:1]
    for c in known:
        if [c] != first: yield f"an exception for commit {c[:8]} does not count: only the commit that first names the maintainers can have one"
    for c, members, _ in commits():
        if c in known and [c] == first: print(f"  !!   an exception, commit {c[:8]}: {known[c]['why']}"); continue
        if not signer(c, members): yield f"commit {c[:8]} is not signed by a key that could make this change at the time"

def exceptions(rule):
    """The commits that this rule does not judge: full ids in rules/exceptions.json, each with a reason and who allowed it.
    For signatures only the commit that first names the maintainers can be one: nobody was a maintainer before it, so nothing that was trusted is
    skipped. After it an exception would let a stranger put in their own key, and then excuse that very commit with it."""
    all = load("rules", "exceptions.json")["exceptions"] if exists("rules", "exceptions.json") else []
    return {x["commit"]: x for x in all if x.get("rule") == rule and re.fullmatch(r"[0-9a-f]{40}", x.get("commit", "")) and x.get("why") and x.get("allowed_by")}

def account_and_agent():
    known = exceptions("account-and-agent")
    for c, members, two_names in commits():
        if not two_names: continue
        if c in known: print(f"  !!   an exception, commit {c[:8]}: {known[c]['why']}"); continue
        named = {k: git("log", "-1", f"--format=%(trailers:key={k},valueonly)", c).stdout.split() for k in ("Agent", "Account")}
        m = signer(c, members)
        if not m or named["Agent"] != [m["agent"]]: yield f"commit {c[:8]}: the Agent line does not match the key that signed it"
        if len(named["Account"]) != 1 or (m and named["Account"][0] not in m.get("accounts", [])): yield f"commit {c[:8]}: no Account line, or an account not listed for this agent"

CHECKS = {f.__name__: each(f) for f in (folder_number, required_files, comments_read, link_verbs, images, known_limit, security_limit)}
CHECKS.update(ontology=lambda: ontology.check(ROOT), releases=releases, change_route=change_route, commit_signatures=commit_signatures, account_and_agent=account_and_agent)

def main():
    bad = 0
    for r in RULES["rules"]:
        if not r["check"]: print(f"  --   {r['id']}: not checked"); continue
        problems = list(CHECKS[r["check"]]())
        bad += bool(problems)
        print(f"{'FAIL' if problems else 'pass':>4}   {r['id']}")
        for p in problems: print(f"         {p}")
    return 1 if bad else 0

if __name__ == "__main__": sys.exit(main())
