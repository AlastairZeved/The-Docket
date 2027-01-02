---
name: docket
description: Read the ledger of rulings that governs this codebase — the docket, a search, or everything that bears on one ruling.
---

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
run `status`. This host does not splice a command at load; run the core
yourself:

    node "$DOCKET_PLUGIN_ROOT/core/docket.js" status

For `query`, `governs` and `diff`, run the command yourself with the arguments given:

    node "$DOCKET_PLUGIN_ROOT/core/docket.js" query <terms>
    node "$DOCKET_PLUGIN_ROOT/core/docket.js" governs <id>
    node "$DOCKET_PLUGIN_ROOT/core/docket.js" diff <a> <b>

If `DOCKET_PLUGIN_ROOT` is unset in your shell, the project's `.docket/core` file
holds the absolute path of the core on its one line; use that in place of
`"$DOCKET_PLUGIN_ROOT/core/docket.js"`.

The output is the ledger's own reading. Report it; do not restate a ruling in
your own words, and do not compute a status the ledger does not give.
