# Privacy Policy

**Reader.** A person deciding whether to install The Docket, who knows how to run a coding agent on a git repository
and does not know what this plugin stores, or what it causes to be sent. **Purpose.** Say what data the plugin
collects, what it writes on your machine, and what reaches your model provider because of it. **Source.** The code:
`core/docket.js`, `hooks/hooks.json` and `judge/PROTOCOL.md`, and the rulings cited by number from `docs/DECISIONS.md`.

Last updated: 2026-12-22. Applies to version 0.1.0 of the plugin.

**The Docket collects no data.** Its maintainer receives nothing from your use of it: there is no server, no account,
no telemetry, no analytics and no crash report. It does cause some of your project's content to be sent to the
provider of the model your coding agent already uses, under your own account.

| Where data goes | What | When |
|---|---|---|
| the maintainer | nothing, unless you open an issue or a pull request | only when you open one |
| your machine | the files listed below | in a project that has a ledger |
| your model provider, through your coding agent | what the hooks print, and what the judge reads | at a session's start, at an edit, and at a stop that is judged |

## What stays on your machine

The plugin's own program, `core/docket.js`, reads your project's files and git history, and the data your coding agent
hands its hooks: the session's identifier, the project directory, the path of the session's transcript and the edit
about to be made. It contains no code that opens a network connection.

In a project with a ledger it keeps its state in `.docket/`, at the project's root:

| File | Holds |
|---|---|
| `verdict.json` | the last verdict with its reason, a hash of the diff it judged, and for each session its identifier, its counts and the commit it started from |
| `verdicts.jsonl` | every verdict, with its time, session and reason; a reason can quote your file paths and code |
| `judge.log` | what the last judge printed; replaced each time a judge runs |
| `core` | the path where the plugin is installed, which can include your user name |
| `trail.log` | the plugin's commands and their times; written only if you set `DOCKET_TRAIL` |

The directory carries its own `.gitignore`, so git leaves it out of your commits. Nothing in it expires. Delete it
whenever you like: the plugin makes a new one, and loses only its past verdicts and counts.

Two skills write project files, each after you type `confirm`: `/rule` adds to your ledger, and `/constitute`
creates your specification files, your ledger and `test/docket.js`. Those are yours, and they go wherever you push your
repository. While it prepares a diff, the plugin can also place a copy of git's index in your system's temporary
directory; it removes the copy when it finishes.

## What reaches your model provider

Your coding agent sends its conversation to a model. The plugin adds to that in three ways:

- **What the hooks print.** At a session's start, a summary of your ledger; before an edit, the rulings that govern the
  lines about to change. Both enter your session's context.
- **What a skill prints.** `/rule`, `/constitute` and `/docket` put their instructions, and what they read from your
  ledger, into the same context.
- **The judge.** When a stop touches governed files, the plugin runs `claude -p`, a separate session under your account
  (D37). That session reads the diff, the rulings that bear on it, other project files as it needs them, and your
  session's transcript, which holds your messages, the agent's, and shortened output of the commands it ran. If a
  secret is in one of those, the judge can read it.

What the provider keeps, for how long, and whether it trains on it are set by your agreement with the provider and your
account's settings. This policy does not cover them. The judge's session is started with `--no-session-persistence`,
which asks Claude Code not to save that session on your disk; it does not change what the provider retains.

To stop all three, disable or uninstall the plugin. A project with no ledger gets no hook output and no judge.

## What GitHub sees

The plugin is hosted on GitHub. Installing, updating or cloning it contacts GitHub, whose own privacy policy applies.
GitHub shows the maintainer totals of a repository's visits and clones, not who made them. An issue or pull request you
open is public, under your GitHub account; do not put secrets or personal data in one.

## Changes and questions

A change to this policy is a commit to this file, so its history is the repository's history. A version that began to
collect data would say so here before it was released. For a question, open an issue on
[AlastairZeved/The-Docket](https://github.com/AlastairZeved/The-Docket); issues are public.
