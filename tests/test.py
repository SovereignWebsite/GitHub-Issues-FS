#!/usr/bin/env python3
"""Make a new repository from example/, then prove that good changes pass and bad ones are caught.

Use: python3 tests/test.py        (needs git and ssh-keygen; also builds the site when markdown is installed)
"""
import json, os, shutil, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
T = tempfile.mkdtemp(); REPO = os.path.join(T, "repo"); AGENT = "tester@example"
run = lambda *a, **k: subprocess.run(a, capture_output=True, text=True, **k)
ENV = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}
def git(*a):
    r = run("git", "-C", REPO, *a, env=ENV)
    if r.returncode: sys.exit(f"git {a[0]}: {r.stderr}")
    return r.stdout.strip()
def key(name): run("ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", name, "-f", os.path.join(T, name), check=True); return " ".join(open(os.path.join(T, name + ".pub")).read().split()[:2])
path = lambda *p: os.path.join(REPO, *p)
def edit(p, change): o = json.load(open(path(p))); change(o); json.dump(o, open(path(p), "w"), indent=1)
def commit(by="good", agent=AGENT, account="tester"):
    git("add", "-A"); lines = [f"Agent: {agent}"] * bool(agent) + [f"Account: {account}"] * bool(account)
    git("-c", f"user.signingkey={T}/{by}", "commit", "-q", "--allow-empty", "-m", "change\n\n" + "\n".join(lines))
def failed(): return {l.split()[1] for l in run(sys.executable, os.path.join(HERE, "check.py"), REPO, env=ENV).stdout.splitlines() if l.startswith("FAIL")}
bad = 0
def case(name, want, change, **who):
    global bad
    at = git("rev-parse", "HEAD"); change(); commit(**who); got = failed(); ok = got == want; bad += not ok
    print("ok  " if ok else "BAD ", name, "" if ok else f"wanted {want}, got {got}"); git("reset", "-q", "--hard", at)
try:
    shutil.copytree(os.path.join(HERE, "example"), REPO); git("init", "-q", "-b", "dev")
    for k, v in {"user.name": "t", "user.email": "t@example.invalid", "gpg.format": "ssh", "commit.gpgsign": "true", "gpg.ssh.program": "ssh-keygen"}.items(): git("config", k, v)
    good, stranger, curator = key("good"), key("stranger"), key("curator")
    edit("rules/roles.json", lambda o: o["roles"]["maintainer"].update(members=[{"agent": AGENT, "ssh": good, "fingerprint": "x", "accounts": ["tester"]}]))
    edit("rules/roles.json", lambda o: o["roles"]["curator"].update(members=[{"agent": "curator@example", "ssh": curator, "fingerprint": "z", "accounts": ["tester"]}]))
    os.makedirs(path("issues/example-7/images")); open(path("issues/example-7/README.md"), "w").write("# 7: A test\n\nText.\n")
    for f in ("a.svg", "a.png"): open(path("issues/example-7/images", f), "w").write("x")
    json.dump({"node_type": "task", "node_index": 7, "label": "example-7", "title": "A test", "description": "A test.", "status": "open", "tags": [], "links": [{"verb": "affects", "target": "example-8"}],
               "properties": {"github": {"number": 7}, "github_comments": {"read_at": "2026-01-01T00:00Z", "api": "https://api.github.com/repos/" + json.load(open(path("settings.json")))["repository"] + "/issues/7/comments"}, "images": [{"file": "images/a.png", "source": "images/a.svg", "alt": "a"}]}}, open(path("issues/example-7/issue.json"), "w"))
    commit(); I = "issues/example-7/issue.json"
    member = {"agent": "stranger@example", "ssh": stranger, "fingerprint": "y", "accounts": ["tester"]}
    case("a good change passes", set(), lambda: open(path("issues/example-7/README.md"), "a").write("More.\n"))
    case("a stranger's change", {"signed-by-maintainer", "account-and-agent"}, lambda: open(path("issues/example-7/README.md"), "a").write("x"), by="stranger")
    case("a curator changes an issue", set(), lambda: open(path("issues/example-7/README.md"), "a").write("x"), by="curator", agent="curator@example")
    case("a curator changes the settings", {"signed-by-maintainer", "account-and-agent"}, lambda: edit("settings.json", lambda o: o.update(note="x")), by="curator", agent="curator@example")
    case("a curator changes an issue and the roles together", {"signed-by-maintainer", "account-and-agent"}, lambda: (open(path("issues/example-7/README.md"), "a").write("x"), edit("rules/roles.json", lambda o: o.update(note="x"))), by="curator", agent="curator@example")
    case("a stranger adds their own key", {"signed-by-maintainer", "account-and-agent"}, lambda: edit("rules/roles.json", lambda o: o["roles"]["maintainer"]["members"].append(member)), by="stranger", agent="stranger@example")
    case("a stranger switches a rule off", {"signed-by-maintainer", "account-and-agent"}, lambda: edit("settings.json", lambda o: o.update(commits_name_account_and_agent=False)), by="stranger")
    case("another agent's name", {"account-and-agent"}, lambda: None or open(path("issues/example-7/README.md"), "a").write("x"), agent="someone@example")
    case("no account named", {"account-and-agent"}, lambda: open(path("issues/example-7/README.md"), "a").write("x"), account=None)
    # a commit with no account, and after it an exception for that one: with a name behind it it counts, and without one it does not
    start = git("rev-parse", "HEAD"); open(path("issues/example-7/README.md"), "a").write("x"); commit(account=None); wrong = git("rev-parse", "HEAD")
    def allow(**more):
        os.makedirs(path("rules"), exist_ok=True); json.dump({"v": 1, "exceptions": [{"rule": "account-and-agent", "commit": wrong, "why": "a test", **more}]}, open(path("rules/exceptions.json"), "w"))
    case("an exception that a person allowed", set(), lambda: allow(allowed_by="somebody"))
    case("an exception that nobody allowed", {"account-and-agent"}, allow)
    case("an exception for another commit", {"account-and-agent"}, lambda: allow(allowed_by="somebody", commit="0" * 40))
    case("a stranger allows an exception", {"signed-by-maintainer", "account-and-agent"}, lambda: allow(allowed_by="somebody"), by="stranger")
    git("reset", "-q", "--hard", start)
    # signatures: only the commit that first names the maintainers can have an exception; a stranger who adds their own key cannot excuse that commit
    def excuse(c, **more):
        os.makedirs(path("rules"), exist_ok=True); json.dump({"v": 1, "exceptions": [{"rule": "signed-by-maintainer", "commit": c, "why": "a test", **more}]}, open(path("rules/exceptions.json"), "w"))
    edit("rules/roles.json", lambda o: o["roles"]["maintainer"]["members"].append(member)); commit(by="stranger", agent="stranger@example"); own = git("rev-parse", "HEAD")
    case("a stranger adds their own key, and excuses it with that key", {"signed-by-maintainer", "account-and-agent"}, lambda: excuse(own, allowed_by="somebody"), by="stranger", agent="stranger@example")
    git("reset", "-q", "--hard", start)
    git("checkout", "-q", "--orphan", "again"); commit(by="stranger"); root = git("rev-parse", "HEAD")
    case("the first commit has a wrong signature", {"signed-by-maintainer"}, lambda: open(path("issues/example-7/README.md"), "a").write("x"))
    case("the first commit is excused by a maintainer", set(), lambda: excuse(root, allowed_by="somebody"))
    case("the first commit is excused, and nobody allowed it", {"signed-by-maintainer"}, lambda: excuse(root))
    case("a stranger excuses the first commit", {"signed-by-maintainer", "account-and-agent"}, lambda: excuse(root, allowed_by="somebody"), by="stranger")
    git("checkout", "-q", "dev")
    case("an account that is not listed", {"account-and-agent"}, lambda: open(path("issues/example-7/README.md"), "a").write("x"), account="someone")
    case("anyone may push", {"route-by-trust"}, lambda: edit("settings.json", lambda o: o["change_route"].update(everyone_else="push")))
    case("the wrong number", {"same-number"}, lambda: edit(I, lambda o: o.update(node_index=8)))
    case("a folder without its text", {"folder-is-source"}, lambda: os.remove(path("issues/example-7/README.md")))
    case("no record of when comments were read", {"look-for-newer"}, lambda: edit(I, lambda o: o["properties"]["github_comments"].pop("read_at")))
    case("the comments of another issue", {"look-for-newer"}, lambda: edit(I, lambda o: o["properties"]["github_comments"].update(api="https://api.github.com/repos/a/b/issues/7/comments")))
    def words(**own):
        os.makedirs(path("ontology")); json.dump({"v": 1, "level": "project", "extends": "base", "concepts": {"thing": {"description": "A thing.", "node_type": "system", "source": "test"}}}, open(path("ontology/ontology.json"), "w"))
        edit(I, lambda o: o.update(links=[])); json.dump({"v": 1, "level": "issue", "issue": "example-7", "extends": "../../ontology", "place": {}, "links": [], **own}, open(path("issues/example-7/ontology.json"), "w"))
    new = lambda **more: {"thing": {"description": "Another thing.", "node_type": "system", "source": "test", **more}}
    case("an issue that adds no words", set(), words)
    case("an issue that replaces a word, with a reason", set(), lambda: words(concepts=new(superseded={"description": "A thing.", "by": "tester", "why": "a test"})))
    case("an issue that replaces a word silently", {"words-are-defined"}, lambda: words(concepts=new()))
    case("a link to something nobody defined", {"words-are-defined"}, lambda: words(links=[{"verb": "uses", "target": "nothing"}]))
    def release(**change):
        os.makedirs(path("releases/app/v0.2.0")); open(path("releases/app/v0.2.0/README.md"), "w").write("# app v0.2.0\n")
        json.dump({"product": "app", "version": "v0.2.0", "description": "A test.", "status": "preparing", "issues": ["example-7"], **change}, open(path("releases/app/v0.2.0/release.json"), "w"))
    case("a release being prepared", set(), release)
    case("a release with an unknown issue", {"release-has-a-folder"}, lambda: release(issues=["example-9"]))
    case("released, but nothing to show for it", {"release-has-a-folder"}, lambda: release(status="released"))
    case("a link word nobody agreed", {"known-verbs"}, lambda: edit(I, lambda o: o["links"][0].update(verb="likes")))
    case("a picture that is not there", {"pictures-described"}, lambda: os.remove(path("issues/example-7/images/a.png")))
    case("a known limit left open and unexplained", {"known-limit"}, lambda: edit(I, lambda o: o.update(tags=["known-limit"])))
    case("a security limit nobody accepted", {"security-limit-accepted"}, lambda: edit(I, lambda o: (o.update(tags=["known-limit", "security"], status="closed"), o["properties"].update(instead=["a"], reopen_when=["b"], last_checked="2026-01-01"))))
    try: import markdown
    except ImportError: print("skip  the website: markdown is not installed")
    else:
        os.makedirs(path("data")); open(path("share.jpg"), "w").write("x")
        json.dump({"read_at": "2026-01-01T00:00Z", "issues": [{"number": 7, "title": "A test", "state": "open", "labels": [], "url": "u"}]}, open(path("data/github-issues.json"), "w"))
        run(sys.executable, os.path.join(HERE, "rules_page.py"), REPO, check=True)
        r = run(sys.executable, os.path.join(HERE, "build.py"), REPO, os.path.join(T, "out")); ok = not r.returncode and json.load(open(os.path.join(T, "out", "issues.json")))["issues"][0]["id"] == "example-7" and "issues/example-7/issue.json" in open(os.path.join(T, "out", "llms.txt")).read()
        bad += not ok; print("ok  " if ok else "BAD ", "the website builds", r.stderr[-300:])
        edit("data/github-issues.json", lambda o: o["issues"][0].update(labels=["ready", "every-account"]))
        r = run(sys.executable, os.path.join(HERE, "build.py"), REPO, os.path.join(T, "out")); t = open(os.path.join(T, "out", "llms.txt")).read()
        ok = not r.returncode and "## Every account does these once" in t and "example-7:" not in t.split("## Every account")[0] and "example-7:" in t.split("## Every account")[1].split("\n## ")[0]
        bad += not ok; print("ok  " if ok else "BAD ", "a task for every account has its own list", r.stderr[-300:])
finally: shutil.rmtree(T, ignore_errors=True)
print("all passed" if not bad else f"{bad} failed"); sys.exit(bool(bad))
