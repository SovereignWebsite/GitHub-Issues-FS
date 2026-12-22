# What the words mean: ontology and taxonomy

**An ontology says which things exist and how they may connect. A taxonomy says where each issue belongs.** This folder holds the ones that every project shares. Each project, and each issue, can add to them or change them.

The ideas come from Issues-FS. The library of the first project that uses this, Send, [lists the sources](https://github.com/SovereignWebsite/Issues__Send/blob/dev/library/issues-fs.md).

```
 1. BASE      GitHub-Issues-FS/ontology/     true for any project: task, decision, blocks
                    ^
                    | extends
 2. PROJECT   ontology/                      what this project speaks of
                    ^
                    | extends
 3. ISSUE     issues/send-51/ontology.json   its place, its links, and any word of its own
                    ^
                    | extends (an issue may extend another issue)
              issues/send-54/ontology.json

 Looking up a word: this folder first, then each one above. The first one found is used.
 Found nowhere: the check reports it.
```

## The files

| File | Where | Holds |
|---|---|---|
| `ontology.json` | Levels 1, 2 and 3 | The words, and which level is above |
| `taxonomy.json` | Levels 1 and 2 | The axes. An issue with an axis of its own puts it in its `ontology.json` |

A definition looks the same at every level:

```
 "extends": "base"                  or a path from this folder: "../../ontology", "../send-51"

 "node_types": {"decision": {"description": "...", "is_a": "issue",
                             "statuses": {"open": "...", "waiting": "...", "closed": "..."}, "default_status": "open"}}
 "link_types": {"blocks":   {"description": "...", "inverse_verb": "blocked-by",
                             "source_types": ["issue"], "target_types": ["issue"]}}
 "concepts":   {"checker":  {"description": "...", "node_type": "system", "source": "...",
                             "links": [{"verb": "uses", "target": "issue-rules"}]}}
 "axes":       {"kind":     {"description": "the question it asks", "label": "kind:", "values": {"product": {"description": "..."}}}}
```

- **A type owns its statuses,** as in Issues-FS.
- **A verb has a name in both directions** and says which types it may join. `relates-to` is not allowed: say how.
- **A concept** is a thing that issues are about. Below the base it names its source.
- **An axis** asks one question. `label` and `field` tie it to the GitHub labels and the fields an issue already has. `many` allows several answers.

An issue adds three parts of its own:

```
 "issue": "send-50"
 "place": {"kind": "workflow", "clarity": "partial", "missing": ["owner", "decision"]}
 "links": [{"verb": "uses", "target": "agent-identity"},
           {"verb": "depends-on", "target": "send-51", "why": "...", "quote": "...", "quote_from": "send-51"}]
```

- **Links in `issue.json` are facts from GitHub.** Links here are our reading. A link to another issue needs a reason, and a quote that is in the text of the issue named by `quote_from`, or of this issue.
- **A link is written once.** The program works out the other direction.
- **`clarity` says when an issue is too thin to classify further,** and `missing` says what it lacks. A thin issue gets a short file. Nothing is padded.

## How the words for a folder are worked out

1. Follow `extends` up to the base. Every chain must reach it, and none may go round in a circle.
2. Start with the base and come down. Each level adds its words.
3. If a level defines a word that already exists above, the nearest definition is used. It must say what it replaces.
4. Only definitions pass down. The place and the links of an issue are its own.

**Replacing a word** is done in the definition itself. The old meaning stays visible:

```
 "checker": {"description": "the new meaning", ...,
             "superseded": {"description": "the exact old meaning", "by": "who decided", "why": "the reason"}}
```

If the meaning above changes later, the old one no longer matches and the check says so.

| | May a lower level... |
|---|---|
| Add a type, verb, concept, axis or value | Yes |
| Replace a type, a concept or a value | Yes, with `superseded` |
| Change an axis that exists | It may add values. It may not change the question |
| Replace a verb | No. A link is read from both ends, by issues in other folders. Add a new verb |

## Where the sources give no answer

These answers are **ours**. Issues-FS does not say.

| Question | Our answer |
|---|---|
| How does a folder remove a word it does not want? | It does not. It leaves the word unused. Other folders may link to it |
| Is a definition replaced whole, or in part? | Whole. What you read in the nearest folder is all there is. Only an axis is added to |
| Who reviews a replacement? | Nobody has to approve it first. It is a signed change by a maintainer, like any other, and it holds only in that folder and those that extend it. A change to the base is proposed for Dinis to agree |
| Where does an issue keep its words? | In `ontology.json` in its folder. Issues-FS describes `config/node-types.json` and `config/link-types.json`. We use one file, because most issues need a few lines |
| What if a word is defined nowhere? | The check reports it. Define it in the folder, and it is accepted |
| May a folder loosen a rule? | No. This is about words. The rules in `rules.json` hold everywhere |

**When two issues need the same new word, move it up** to the nearest level they share.

## Use it

```
python3 ontology.py <folder>             checks everything; exit code 0 when clean
python3 ontology.py <folder> send-54     prints what holds in that issue
```

The second also shows the issues that meet only through a shared concept. That is where a missing link is likely.
