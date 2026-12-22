#!/usr/bin/env python3
"""Make small branches, and prove that light ones pass and heavy ones are caught. Use: python3 tests/weigh_test.py"""
import base64, json, os, random, shutil, subprocess, sys, tempfile
WEIGH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "weigh.py")
R = tempfile.mkdtemp(); noise = random.Random(1).randbytes; bad = 0
ENV = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}
def git(*a): subprocess.run(["git", "-C", R, "-c", "user.name=t", "-c", "user.email=t@example.invalid", *a], check=True, capture_output=True, env=ENV)
def put(name, content=None):
    p = os.path.join(R, name)
    os.remove(p) if content is None else open(p, "wb").write(content)
    git("add", "-A"); git("commit", "-q", "-m", name)
def case(name, want, change):
    global bad
    git("checkout", "-q", "-B", "work", "dev"); change()
    r = subprocess.run([sys.executable, WEIGH, R, "dev", "work"], capture_output=True, text=True, env=ENV)
    got = [l for l in r.stdout.splitlines() if l.startswith("TOO HEAVY")]
    ok = r.returncode == bool(want) and len(got) == len(want) and all(any(w in g for g in got) for w in want); bad += not ok
    print("ok  " if ok else "BAD ", name, "" if ok else f"wanted {want}, got {r.stdout}{r.stderr}")
def merged():
    put("mine.txt", b"mine"); git("checkout", "-q", "dev"); put("theirs.bin", noise(290_000)); put("theirs2.bin", noise(290_000)); put("theirs3.bin", noise(290_000)); put("theirs4.bin", noise(290_000))
    git("checkout", "-q", "work"); git("merge", "-q", "--no-edit", "dev")
try:
    git("init", "-q", "-b", "dev"); put("a.txt", b"a")
    case("no change", [], lambda: None)
    case("a small change", [], lambda: put("a.txt", b"b"))
    case("a big text that compresses well", [], lambda: put("a.txt", b"the same line\n" * 100_000))
    case("one big file", ["is 320 KB"], lambda: put("b.png", noise(320_000)))
    case("many files", ["adds 1,2"], lambda: [put(f"{n}.png", noise(200_000)) for n in range(6)])
    case("added, then deleted", ["in the history only"], lambda: [put("b.png", noise(200_000)), put("b.png")])
    case("the same picture made again", ["in the history only"], lambda: [put("b.png", noise(120_000)) for _ in range(2)])
    case("a picture packed in an svg", ["written as text"], lambda: put("b.svg", b'<svg><image href="data:image/png;base64,' + base64.b64encode(noise(30_000)) + b'"/></svg>'))
    case("a small icon in a page", [], lambda: put("b.html", b'<img src="data:image/png;base64,' + base64.b64encode(noise(3_000)) + b'">'))
    case("too many commits", ["11 commits"], lambda: [put("a.txt", b"%d" % n) for n in range(11)])
    case("a branch cannot raise its own limits", ["is 320 KB"], lambda: [put("settings.json", json.dumps({"weight": {"file_kb": 9000}}).encode()), put("b.png", noise(320_000))])
    case("what came in from dev is not counted", [], merged)
    git("checkout", "-q", "dev"); put("settings.json", json.dumps({"weight": {"file_kb": 400}}).encode())
    case("the repository can set its own", [], lambda: put("b.png", noise(320_000)))
finally: shutil.rmtree(R)
print("all as expected" if not bad else f"{bad} not as expected"); sys.exit(bool(bad))
