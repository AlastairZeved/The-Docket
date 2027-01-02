---
name: constitute
description: Give a new project its spine before the first line — four gated questions, a confirm block, then PRD, UIUX and DECISIONS written and the witness vendored.
---

Follow the intake below to the letter: the four gated questions, their
refusal rules, the escalation, the confirm block. It is `intake/CONSTITUTE.md`.
This host does not splice a file into a skill at load, so run the core
yourself — the one command this skill uses:

    node "$DOCKET_PLUGIN_ROOT/core/docket.js" intake constitute

If `DOCKET_PLUGIN_ROOT` is unset in your shell, the project's `.docket/core` file
holds the absolute path of the core on its one line; use that in place of
`"$DOCKET_PLUGIN_ROOT/core/docket.js"`.

Stop at the block and wait for the person. On their `confirm`, write the answers to
a temporary JSON file and run

    node "$DOCKET_PLUGIN_ROOT/core/docket.js" constitute --answers <file>

from the project's root. Report its output as printed. It ends with a section
for the repository's agent-instructions file — here, `AGENTS.md`, the file a
Hermes project keeps its instructions in — which you offer to add, and do not
add unasked.
