---
name: docket
description: Read the ledger of rulings that governs this codebase — the docket, a search, or everything that bears on one ruling.
allowed-tools: Bash(node *docket.js*)
---

# /docket

`/docket` — the docket: the last rulings, the uncited ones, pending addenda,
and what the witness says.

`/docket query <terms>` — every ruling whose heading or body matches any of the terms, with its
edges and addenda.

`/docket governs <id>` — one ruling: what it governs, what governs it, each
edge with the clause that states it, its addenda, and the code that cites it.

`/docket diff <a> <b>` — what changed in the law between two revisions, or two
files with `--files`: rulings added, edges added, addenda added, and — listed
first, loudly — any existing heading or body that changed.

Run the subcommand the argument names and show its output. With no argument,
run `status`:

!`node "${CLAUDE_PLUGIN_ROOT}/core/docket.js" status`

For `query`, `governs` and `diff`, run the command yourself with the arguments given:

```
node "${CLAUDE_PLUGIN_ROOT}/core/docket.js" query <terms>
node "${CLAUDE_PLUGIN_ROOT}/core/docket.js" governs <id>
node "${CLAUDE_PLUGIN_ROOT}/core/docket.js" diff <a> <b>
```

The output is the ledger's own reading. Report it; do not restate a ruling in
your own words, and do not compute a status the ledger does not give.
