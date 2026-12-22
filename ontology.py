#!/usr/bin/env python3
"""What the words in an issue mean: the ontology and taxonomy that hold in its folder. The nearest definition wins.

Use: python3 ontology.py <folder> [issue]        (with an issue such as send-27: prints what holds there; without: checks everything, exit code 0 when clean)
How it works is written in ontology/README.md, beside this file.
"""
import json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.join(HERE, "ontology")
SECTIONS = ("node_types", "link_types", "concepts", "axes")
FIXED = "link_types"                                   # a verb is never overridden: a link is read from both ends
flat = lambda s: " ".join(str(s).split())
many = lambda v: v if isinstance(v, list) else [v]

def load(path):
    return json.load(open(path, encoding="utf-8")) if os.path.isfile(path) else {}

def chain(folder):
    """The levels that hold in a folder, top first: [(folder, data), ...]. "extends" is a path from the folder, or "base"."""
    levels = []
    while folder:
        folder = os.path.abspath(folder)
        if folder in [f for f, _ in levels]: raise ValueError("extends goes round in a circle")
        if not os.path.isfile(os.path.join(folder, "ontology.json")): raise ValueError(f"extends {os.path.basename(folder)}, which has no ontology.json")
        data, tax = load(os.path.join(folder, "ontology.json")), load(os.path.join(folder, "taxonomy.json"))
        data = {**data, "axes": {**data.get("axes", {}), **tax.get("axes", {})}}
        levels.append((folder, data)); up = data.get("extends")
        if not up and folder != BASE: raise ValueError("extends nothing, so it never reaches the base")
        folder = up and (BASE if up == "base" else os.path.join(folder, up))
    return levels[::-1]

def resolve(folder):
    """The effective ontology of a folder, and what is wrong with the folder's own definitions."""
    eff, bad = {s: {} for s in SECTIONS}, []
    for where, data in chain(folder):
        bad, name = [], "base" if where == BASE else os.path.basename(where)     # only the last level's problems are kept
        def put(into, key, d, term):
            if not re.fullmatch(r"[a-z0-9][a-z0-9.-]*", key): bad.append(f"{term}: a name is small letters, digits, dots and hyphens")
            if not d.get("description"): bad.append(f"{term} has no description")
            old = d.get("superseded")
            if old and key not in into: bad.append(f"{term}: superseded, but nothing above defines it")
            if key in into:
                if term.startswith(FIXED): bad.append(f"{term}: a verb cannot be redefined, add a new one"); return
                if not old: bad.append(f"{term} is already defined in {into[key]['from']}, and superseded does not say so"); return
                if flat(old.get("description")) != flat(into[key]["description"]): bad.append(f"{term}: superseded is not the description it has in {into[key]['from']}")
                for k in ("why", "by"):
                    if not old.get(k): bad.append(f"{term}: superseded has no {k}")
            into[key] = {**d, "from": name}
        for s in SECTIONS:
            for key, d in data.get(s, {}).items():
                if s != "axes": put(eff[s], key, d, f"{s}/{key}"); continue
                if key not in eff[s]: put(eff[s], key, {**d, "values": {}}, f"axes/{key}")
                elif set(d) != {"values"}: bad.append(f"axes/{key} is already defined above: only values can be added")
                eff[s][key] = {**eff[s][key], "values": dict(eff[s][key]["values"])}
                for v, vd in d.get("values", {}).items(): put(eff[s][key]["values"], v, vd, f"axes/{key}/{v}")
    return eff, bad

def verbs(eff):
    """Every verb in both directions: verb -> (meaning, from types, to types, inverse)."""
    out = {}
    for v, d in eff["link_types"].items():
        inverse, start, end = d.get("inverse_verb"), d.get("source_types", []), d.get("target_types", [])
        out[v] = (d.get("description"), start, end, inverse)
        out.setdefault(inverse, ("The other end of " + v, end, start, v))
    return out

def is_a(eff, kind, wanted):
    seen = set()
    while kind and kind not in seen:
        if kind in wanted: return True
        seen.add(kind); kind = eff["node_types"].get(kind, {}).get("is_a")
    return False

def kind_of(root, eff, name):
    """The node type of a concept or an issue, or None when there is no such thing."""
    return eff["concepts"][name].get("node_type") if name in eff["concepts"] else load(os.path.join(root, "issues", name, "issue.json")).get("node_type")

def link_problems(root, eff, kind, links):
    known = verbs(eff)
    for l in links:
        verb, to = l.get("verb"), l.get("target"); end = kind_of(root, eff, str(to))
        if verb not in known: yield f"verb {verb!r} is not defined here or above"
        elif not end: yield f"{verb} {to}: there is no such concept or issue"
        elif not is_a(eff, kind, known[verb][1]) or not is_a(eff, end, known[verb][2]): yield f"{verb} {to}: this verb does not go from {kind} to {end}"

def level_problems(root, folder):
    """A folder's own definitions, checked against its own level and those above."""
    try: eff, bad = resolve(folder)
    except (ValueError, KeyError) as e: yield str(e); return
    yield from bad
    own = chain(folder)[-1][1]
    for n, d in own.get("node_types", {}).items():
        for t in many(d.get("is_a", [])):
            if t not in eff["node_types"]: yield f"node_types/{n}: is_a {t!r} is not defined here or above"
        if not all(d.get("statuses", {}).values()): yield f"node_types/{n}: a status has no meaning"
        if d.get("statuses") and d.get("default_status") not in d["statuses"]: yield f"node_types/{n}: default_status is not one of its statuses"
    for n, d in own.get("link_types", {}).items():
        if n != d.get("inverse_verb") and d.get("inverse_verb") in eff["link_types"]: yield f"link_types/{n}: the inverse is also defined as a verb of its own"
        if n in ("relates-to", "related-to"): yield f"link_types/{n}: everything relates to everything, say how"
        if not (d.get("inverse_verb") and d.get("source_types") and d.get("target_types")): yield f"link_types/{n}: needs inverse_verb, source_types and target_types"
        for t in d.get("source_types", []) + d.get("target_types", []):
            if t not in eff["node_types"]: yield f"link_types/{n}: node type {t!r} is not defined here or above"
    for a, d in own["axes"].items():
        for v, vd in d.get("values", {}).items():
            if "issue" in vd and vd["issue"] not in issues(root): yield f"axes/{a}/{v}: there is no issue {vd['issue']}"
    for n, d in own.get("concepts", {}).items():
        if d.get("node_type") not in eff["node_types"]: yield f"concepts/{n}: node type {d.get('node_type')!r} is not defined here or above"
        if folder != BASE and not d.get("source"): yield f"concepts/{n} has no source"
        for p in link_problems(root, eff, d.get("node_type"), d.get("links", [])): yield f"concepts/{n}: {p}"

def place_problems(eff, place, issue):
    """The place in the taxonomy: known words only, and never against the labels and fields the issue already has."""
    fields, labels = issue.get("properties", {}).get("fields", {}), set(issue.get("tags", []))
    for a, got in place.items():
        if a not in eff["axes"]: yield f"axis {a!r} is not defined here or above"; continue
        if len(many(got)) > 1 and not eff["axes"][a].get("many"): yield f"{a}: takes one value"
        for v in many(got):
            if v not in eff["axes"][a]["values"]: yield f"{a}: {v!r} is not defined here or above"
    for a, d in eff["axes"].items():
        says = {l[len(d["label"]):] for l in labels if d.get("label") and l.startswith(d["label"])}
        says |= {v for v, vd in d["values"].items() if vd.get("label") in labels}
        labels -= {d.get("label", "") + v for v in says} | {d["values"].get(v, {}).get("label") for v in says}
        written = fields.get(d.get("field"))
        from_field = {v for v, vd in d["values"].items() if written in [v] + vd.get("written_as", [])} if written else set()
        if written and not from_field: yield f"{a}: the field says {written!r}, which has no meaning here"
        for v in sorted((says | from_field) - set(many(place.get(a, [])))): yield f"{a}: the issue's own label or field says {v!r}, the place does not"
        if (says or from_field) and not d.get("many") and set(many(place.get(a, []))) - (says | from_field): yield f"{a}: the place says something the label or field does not"
    for l in sorted(labels): yield f"label {l!r} has no meaning here"

def issue_problems(root, name):
    folder = os.path.join(root, "issues", name); own, issue = load(os.path.join(folder, "ontology.json")), load(os.path.join(folder, "issue.json"))
    if not own: yield "ontology.json is missing"; return
    if own.get("issue") != name: yield "ontology.json names another issue"
    found = list(level_problems(root, folder)); yield from found
    try: eff, _ = resolve(folder)
    except (ValueError, KeyError): return
    kind = issue.get("node_type")
    if kind not in eff["node_types"]: yield f"issue.json: node type {kind!r} is not defined here or above"
    elif issue.get("status") not in eff["node_types"][kind].get("statuses", {}): yield f"issue.json: a {kind} cannot have the status {issue.get('status')!r}"
    yield from place_problems(eff, own.get("place", {}), issue)
    facts = [(l["verb"], l["target"]) for l in issue.get("links", [])]
    for p in link_problems(root, eff, kind, issue.get("links", [])): yield f"issue.json: {p}"
    yield from link_problems(root, eff, kind, own.get("links", []))
    for l in own.get("links", []):
        if l.get("target") in eff["concepts"]: continue
        at = f"{l.get('verb')} {l.get('target')}"
        if (l.get("verb"), l.get("target")) in facts: yield f"{at}: already in issue.json"
        text = os.path.join(root, "issues", l.get("quote_from", name), "README.md")
        text = flat(open(text, encoding="utf-8").read()) if os.path.isfile(text) else ""
        if not l.get("why"): yield f"{at}: no reason given"
        if not l.get("quote") or flat(l["quote"]) not in text: yield f"{at}: the quote is not in the text of {l.get('quote_from', name)}"

def issues(root):
    base = os.path.join(root, "issues")
    return sorted((d for d in os.listdir(base) if os.path.isfile(os.path.join(base, d, "issue.json"))), key=lambda d: (len(d), d))

def check(root):
    """Every problem in the ontology of a repository. A repository without an ontology/ folder does not use one, and has none."""
    if not os.path.isdir(os.path.join(root, "ontology")): return
    parts = [("base", level_problems, BASE), ("ontology", level_problems, os.path.join(root, "ontology"))]
    for name, test, what in parts + [(f"issues/{n}", issue_problems, n) for n in issues(root)]:
        try:
            for p in test(root, what): yield f"{name}: {p}"
        except (ValueError, KeyError, TypeError, AttributeError) as e: yield f"{name}: not in the agreed shape ({type(e).__name__}: {e})"

def all_links(root):
    """Every link of every issue: (issue, verb, target)."""
    for n in issues(root):
        for f in ("issue.json", "ontology.json"):
            for l in load(os.path.join(root, "issues", n, f)).get("links", []): yield n, l["verb"], l["target"]

def show(root, name):
    folder = os.path.join(root, "issues", name); own, issue = load(os.path.join(folder, "ontology.json")), load(os.path.join(folder, "issue.json"))
    eff, _ = resolve(folder); known, links = verbs(eff), list(all_links(root))
    title = lambda n: load(os.path.join(root, "issues", n, "issue.json")).get("title", "")
    print(f"{name}: {issue['title']}\n\nLevels, nearest first: " + " > ".join("base" if f == BASE else os.path.basename(f) for f, _ in chain(folder)[::-1]))
    up, path = name, [name]
    while up: up = next((t for n, v, t in links if n == up and v == "part-of" and t not in path), None); path += [up] if up else []
    print(f"Part of: {' > '.join(path[1:]) or 'nothing'}\n\n{issue['node_type']}: {eff['node_types'][issue['node_type']]['description']}\n{issue['status']}: {eff['node_types'][issue['node_type']]['statuses'][issue['status']]}\n\nPlace")
    for a, got in own.get("place", {}).items():
        for v in many(got): print(f"  {a}: {v} ({eff['axes'][a]['values'][v]['description']})")
    owner = str(issue.get("properties", {}).get("owner"))
    who = [c for c, d in eff["concepts"].items() if is_a(eff, d["node_type"], ["actor"]) and any(re.search(rf"(?<![\w.@-]){re.escape(w)}(?![\w.-])", owner) for w in [c] + d.get("written_as", []))]
    print(f"\nOwner: {owner}" + "".join(f"\n  {c}: {eff['concepts'][c]['description']}" for c in who) + "\n\nLinks")
    for n, v, t in links:
        if n == name: print(f"  {v} {t}: {title(t) or eff['concepts'][t]['description']}")
        elif t == name: print(f"  {known.get(v, ('', '', '', v))[3]} {n}: {title(n)}")
    linked = {t for n, _, t in links if n == name} | {n for n, _, t in links if t == name}
    same = lambda n, t: resolve(os.path.join(root, "issues", n))[0]["concepts"][t]["description"] == eff["concepts"][t]["description"]     # one word can mean two things in two folders
    shared = {t: [f"{n} {v}" for n, v, u in links if u == t and n != name and n not in linked and same(n, t)] for n, _, t in links if n == name and t in eff["concepts"]}
    print("\nMeets other issues only through a shared concept" + "".join(f"\n  {t}: {', '.join(w)}" for t, w in shared.items() if w))
    print("\nDefined or replaced here")
    for s in SECTIONS:
        for k, d in own.get(s, {}).items(): print(f"  {s}/{k}: {d.get('description', 'more values')}" + (f"\n    in place of: {d['superseded']['description']}\n    because: {d['superseded']['why']}" if "superseded" in d else ""))
    print("\nWords that hold here")
    for s in SECTIONS: print(f"  {s}: {', '.join(eff[s])}")

def main():
    root = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else ".")
    if len(sys.argv) > 2: show(root, sys.argv[2]); return 0
    problems = list(check(root))
    for p in problems: print(p)
    print(f"{len(problems)} problems" if problems else f"clean: {len(issues(root))} issues")
    return 1 if problems else 0

if __name__ == "__main__": sys.exit(main())
