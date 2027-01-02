---
name: rule
description: Record a decision where it will be found — five questions, a confirm block only you can answer, then one entry appended to the ledger and checked.
---

Follow the intake below to the letter: the five questions, the refusal
rules, the escalation, the confirm block. It is `intake/RULE.md`. This host
does not splice a file into a skill at load, so run the core yourself — the
one command this skill uses:

    node "$DOCKET_PLUGIN_ROOT/core/docket.js" intake rule

The principles to choose from, spliced now from the ledger's own reading:

    node "$DOCKET_PLUGIN_ROOT/core/docket.js" principles

If `DOCKET_PLUGIN_ROOT` is unset in your shell, the project's `.docket/core` file
holds the absolute path of the core on its one line; use that in place of
`"$DOCKET_PLUGIN_ROOT/core/docket.js"`.

The arguments given: the text after the command in the person's message. None:
a new ruling, from the five questions. `--addendum <id> "<why>"`: an addendum,
from the intake's last section — the route a judge's STALE verdict gives, put
to the person behind its own confirm block.

Run every command the intake names as
`node "$DOCKET_PLUGIN_ROOT/core/docket.js" <subcommand> …`. Stop at the confirm
block and wait for the person. On their `confirm`, run `append` and report its
output as printed.
