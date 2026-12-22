#!/usr/bin/env python3
"""Read the list of GitHub issues into data/github-issues.json, with the gh command.

It then says which folders disagree with GitHub about open or closed, and ends with 1 when any does: the site shows the folder.

Use: python3 snapshot.py [folder]
"""
import datetime, json, os, subprocess, sys
ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else ".")
repo = json.load(open(os.path.join(ROOT, "settings.json")))["repository"]
issues, page = [], 1
while True:
    got = json.loads(subprocess.run(["gh", "api", f"repos/{repo}/issues?state=all&per_page=100&page={page}"], check=True, capture_output=True, text=True).stdout)
    issues += [{"number": i["number"], "title": i["title"], "state": i["state"], "state_reason": i.get("state_reason"), "labels": sorted(l["name"] for l in i["labels"]),
                "updated_at": i["updated_at"], "comments": i["comments"], "url": i["html_url"]} for i in got if "pull_request" not in i]
    if len(got) < 100: break
    page += 1
os.makedirs(os.path.join(ROOT, "data"), exist_ok=True)
json.dump({"v": 1, "about": "A copy of the list of GitHub issues, so the site can show all of them. GitHub is the source for these fields.",
           "read_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), "issues": sorted(issues, key=lambda i: i["number"])},
          open(os.path.join(ROOT, "data", "github-issues.json"), "w"), indent=1, ensure_ascii=False)
print(len(issues), "issues read from", repo)
wrong = []
for i in issues:
    p = os.path.join(ROOT, "issues", f"{json.load(open(os.path.join(ROOT, 'settings.json')))['prefix']}-{i['number']}", "issue.json")
    if os.path.isfile(p):
        here = "closed" if json.load(open(p, encoding="utf-8")).get("status") == "closed" else "open"
        if here != i["state"]: wrong.append(f"#{i['number']} is {i['state']} on GitHub and {here} in its folder")
for w in wrong: print("DIFFERENT", w)
sys.exit(bool(wrong))
