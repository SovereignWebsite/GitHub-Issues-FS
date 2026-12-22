#!/usr/bin/env python3
"""Write rules/README.md in a folder of issues, from the shared rules.json and that folder's roles.json, so the readable version cannot drift from the data.

Use: python3 rules_page.py [folder]
"""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else ".")
load = lambda *p: json.load(open(os.path.join(*p), encoding="utf-8"))
R, P, S = load(HERE, "rules.json"), load(ROOT, "rules", "roles.json"), load(ROOT, "settings.json")
TOOL = f"https://github.com/{S['tool']['repository']}/blob/{S['tool']['branch']}/{S['tool']['path']}"
o = [f"# {R['name']}: how issues work here", "", f"_Generated from the shared [rules.json]({TOOL}rules.json) and this repository's [roles.json](roles.json). Change those, not this page._", "",
     f"**Status: {R['status']}.** {R['about'].split('.')[0]}. {R['family']} {R['scope']}", "", "## Principles", ""]
for n, q in enumerate(R["principles"], 1): o.append(f"{n}. **{q['title']}.** {q['means']}")
o += ["", "## Rules", "", "| Rule | What must be true | Checked by a program | Status |", "|---|---|---|---|"]
for r in R["rules"]:
    o.append(f"| **{r['title']}** | {r['must'].replace('<', '&lt;').replace('>', '&gt;')} | {('partly: ' + r['checked_part'] if r.get('checked_part') else 'yes') if r['check'] else 'no: ' + r['not_checked_because']} | {r['status']} |")
o += ["", "## Roles", "", P["about"], "", "| Role | May | Members, by key |", "|---|---|---|"]
for n, r in P["roles"].items():
    m = "<br>".join(f"{x['agent']} (`{x['fingerprint']}`)" for x in r["members"]) or r.get("note", "nobody yet")
    o.append(f"| **{n}** | {', '.join(r['may'])} | {m} |")
o += ["", "## Check it", "", f"[check.py]({TOOL}check.py) checks every issue folder, and every commit that changed one. It uses only files, so it gives the same answer to everyone.", ""]
open(os.path.join(ROOT, "rules", "README.md"), "w", encoding="utf-8").write("\n".join(o))
