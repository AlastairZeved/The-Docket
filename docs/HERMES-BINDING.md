# HERMES-BINDING.md — binding the core to Hermes Agent

**Reader.** The owner approving this plan (#11 Step 0), and the worker who wires it once approved. Knows Hermes' plugin SDK and the three calls in `docs/PROTOCOL-BINDING.md`; does not know which of Hermes' hooks and fields carry them. **Purpose.** Map the three calls, the judge command, the permission and the four measures onto Hermes Agent v1.1.2, and say what is held. **Source.** D1, D13, D14, D37, D40, D42, D43, D44, D46, D47, D50, D55 in `docs/DECISIONS.md`; #11; `docs/PROTOCOL-BINDING.md`.

**Status: plan for approval.** No file under `hermes/` is wired from this document until the owner approves it (#11 Step 0, D14). Call 3, the stop, is **held**: Hermes clamps a plugin hook callback at 600 seconds and the core's stop bound is 700 seconds (D42). It is wired only after Hermes ships a raised cap (upstream issue NousResearch/hermes-agent#182110) or the owner rules otherwise. No lower `--wait` is passed.

## What installed Hermes gives the binding

The installed host reports **v1.1.2** (`hermes --version`: "Hermes Agent v1.1.2 (2026.9.24) · stable · local d8778557d325"; `~/.hermes/hermes-agent/install-stamp.json` and the git tag v1.1.2 agree; only `pyproject.toml` still says 1.0.6). Read from the installed tree (`~/.hermes/hermes-agent`), 2027-01-02. The tree ships the Python SDK `hermes_sdk` (its `API_VERSION` is `0.1.0-beta`); Hermes docs quote 1.1.0+ for the SDK, which v1.1.2 meets, so the manifest's `requires_hermes` floor is the version the Step 1 probe passes on v1.1.2 (at least 1.1.0), not a guessed number.

- **Plugin.** A module-level `plugin = Plugin()`; hooks by `@plugin.on(hook)` with a handler `(ctx, event)`; a read-only skill by `plugin.skill(name, path, description)` with `path` relative to the plugin package; a slash command by `plugin.command(name, description=...)` with a handler `(ctx, args)` whose returned string Hermes prints to the person. `ctx.session` carries `session_id`, `cwd`, `source`; `ctx.services` carries the profile's services.
- **Hooks.** `tool.before_call` (`pre_tool_call`, `ToolProposed`: `tool_name`, `args`, `tool_call_id`, `session_id`; may return `ToolBlock`); `tool.transform_result` (`transform_tool_result`, `ToolResultReady`: `tool_call_id`, `tool_name`, `result`, ...; may return `ReplaceResult`); `turn.before_start` (`pre_llm_call`, `TurnInput`: `session_id`, `turn_id`, `user_message`, `is_first_turn`; may return `AddContext`); `turn.before_verify` (`pre_verify`, `VerifyStop`: `session_id`, `coding`, `attempt`, `final_response`, `changed_paths`; may return `ContinueTurn`). `session.started` fires only during the first turn of a new session, never when one is reopened, so it is not used.
- **Tools.** Hermes' edit tools are `write_file` (`path`, `content`) and `patch` (`path`, `old_string`, `new_string`, `replace_all`, or a V4A `patch` body); the shell tool is `terminal` (`command`). Their toolsets are `file` and `terminal`.
- **Headless.** `hermes chat --query-file - -Q --max-turns N --toolsets terminal,file --source tool` reads its prompt from stdin verbatim; `--format stream-json` writes JSONL. No flag disables hooks alone (`--safe-mode` also disables plugins), so judge recursion is guarded by the core's own `DOCKET_JUDGE` (below).
- **Install.** Hermes installs `owner/repo#subdir` as a blobless clone with a sparse checkout of that subdirectory (`hermes_cli/plugins_cmd_git.py`): only `hermes/` lands in the plugin directory, without `core/docket.js`, `packs/`, `judge/` or `intake/` (see the install measure below).
- **Hook timeout** (unchanged in v1.1.2). `plugins.hook_callback_timeout` defaults to 30 s and is clamped to `_MAX_HOOK_CALLBACK_TIMEOUT_SECS = 600.0` (`hermes_cli/plugins_dispatch.py`); `pre_tool_call`, `transform_tool_result`, `pre_llm_call` and `pre_verify` are bounded and fail open — on timeout the callback's worker is abandoned and its answer dropped. Setting the value to `0` runs callbacks synchronously with no cap; that is an existing path for the whole profile, recorded here and not used.

## The three calls

| Call | Hermes surface | Core command | Hermes answer |
|---|---|---|---|
| 1. Before an edit ("near") | `tool.before_call` + `tool.transform_result` | `node core/docket.js near` | `ReplaceResult` (prepends the list); never denies |
| 2. Session start ("status") | first `turn.before_start` of the session | `node core/docket.js status --session-start` | `AddContext` with its stdout |
| 3. At "done" ("stop"), HELD | `turn.before_verify` | `node core/docket.js stop --permission ... --judge ...` | `ContinueTurn` on a block; `None` on allow |

All three run the core with `DOCKET_PLUGIN_ROOT` set, so the core writes `.docket/core` in the project (`docs/FORMAT.md` 16; D20, D37) and finds its packs and protocol. The binding finds `core/docket.js` in this order: `DOCKET_PLUGIN_ROOT/core/docket.js`; the checkout that holds the installed plugin (`<plugin package dir>/../core/docket.js` in a checkout, and up from the package dir to the repo root); the project's `.docket/core` breadcrumb; the project's own `core/docket.js`. `DOCKET_PLUGIN_ROOT` is then the directory that holds `core/`.

### 1. Before an edit — near

`tool.before_call` watches `write_file` and `patch`, translates the call into the core's JSON, runs `near`, and stashes its stdout by `event.tool_call_id`. `tool.transform_result` prepends that text to the matching tool result (`near text + blank line + original result`) and returns `ReplaceResult`; nothing stashed, nothing changed.

| Hermes call | Core JSON `tool_name` / `tool_input` |
|---|---|
| `write_file` `{path, content}` | `Write` / `{file_path: path, content}` |
| `patch` replace shape `{path, old_string, new_string, replace_all}` | `Edit` / `{file_path: path, old_string, new_string, replace_all}` |
| `patch` V4A `patch` body | one `Edit` per Update/Move hunk from its context and `-` lines; an Add/Delete/Move with no hunk is a `Write` of the whole-file view |

The JSON also carries `"cwd": ctx.session.cwd` and `"session_id": event.session_id or ctx.session.session_id`, which the core reads (D13's addendum, D40, D44). `before_call` always returns `None`: it never denies (D1). Empty stdout (no ledger, a new file, no match) stashes nothing and the tool result is untouched. The hook gives the core 5 seconds (D14's addendum) and is silent on failure.

### 2. At session start — status

The first `turn.before_start` of each session (`TurnInput.is_first_turn`, with a per-session mark so it runs once even if a host's flag drifts) runs `node core/docket.js status --session-start` with stdin `{"session_id": ..., "cwd": ctx.session.cwd, "source": ctx.session.source}` and returns its stdout as `AddContext` text. `session.started` is not used because it never fires for a reopened session. No ledger prints nothing, and the hook returns `None` — nothing fires in an ungoverned project. The hook is skipped when `DOCKET_JUDGE` is set.

### 3. At "done" — stop (HELD)

`turn.before_verify` builds the core's stop input and runs:

```
node core/docket.js stop --permission "node *docket.js*" --judge "hermes chat --query-file - -Q --max-turns 60 --toolsets terminal,file --source tool"
```

The core waits on the judge up to its default 700 seconds (D42), runs it as `exec <judge>`, feeds it the prompt on stdin, and sets `DOCKET_JUDGE`, `DOCKET_SESSION`, `DOCKET_ROOT` and `DOCKET_STOP` in its environment. The judge runs on the profile's configured model; no model is named (D43). The judge command loads the enabled plugin, which is how the permission and the write denial are enforced.

**The stop input.** `VerifyStop` has no `cwd`, `transcript_path` or `stop_hook_active`, so the binding supplies them:

| Core field | Where the binding gets it |
|---|---|
| `session_id` | `event.session_id` (else `ctx.session.session_id`) |
| `cwd` | `ctx.session.cwd` |
| `transcript_path` | the binding's own JSONL, below |
| `stop_hook_active` | `true` only when this binding's own last answer for this session and turn was `ContinueTurn` from a docket block, else `false` |

`attempt > 0` is not used for `stop_hook_active`: `VerifyStop.attempt` also counts Hermes' own verify continuations, which would mark an unjudged first stop as a re-entry and let it pass (D11).

**The answer.** The core prints nothing (or `{}` with `--json`) to allow the stop, and `{"decision":"block","reason":...}` to block. An allow returns `None`. A block returns `ContinueTurn(message=reason)` and records the session and turn as continued for the next `before_verify`.

**The judge's guard, in `tool.before_call`.** When `DOCKET_JUDGE` is set (the judge session inherits it from `stop`), the hook returns `ToolBlock` for `patch`, `write_file`, `process_manage` and any other writing tool, and for a `terminal` command that is not the one permission: a command whose first word is `node` and whose arguments name a `docket.js`, the shape `node *docket.js*` matches (D25, D37's addendum). `read_file` and `search_files` stay allowed. Calls 2 and 3 skip a judge session. In a maker session the same hook only runs near and never blocks.

**The transcript.** The decisions pack's F11 and the code pack's F6 read the maker's calls and results (tool arguments and terminal output), and Hermes' `SessionReader` rows carry only `role`, `text`, `timestamp` and `tool_name` (`SessionMessage`), losing arguments. The binding therefore writes its own JSONL in the one shape `node core/docket.js transcript <path>` reads — `{"type":"user"|"assistant","message":{"role":...,"content":[...]}}` — one line per event: the user's message from `TurnInput.user_message`; each tool call as an assistant `tool_use` block (`terminal`: `input.command`; `patch`/`write_file`: `input.file_path`, the ledger's own name kept whole per D51); its result as a `tool_result` block from `tool.transform_result` (the text the model actually saw); and the final assistant text from `VerifyStop.final_response` just before the stop runs. The file lives in the plugin's own state directory in the profile, outside the governed tree (its exact path is fixed by the Step 1 probe), one file per session. Step 1 confirms `docket transcript` reads it.

**Why call 3 is held.** Hermes abandons a `pre_verify` callback at 600 s and drops its answer, so a stop still waiting on its judge — the core's bound is 700 s, and Claude's hook timeout is 730 s — would be allowed with no verdict and no block. The upstream issue asks for a ceiling of at least 730 s (or no clamp on an explicit value): NousResearch/hermes-agent#182110. Until that ships, or the owner rules otherwise, call 3, the two stop checkboxes and the judge and install measures wait.

## Skills, commands and the hand judge

A binding may contain a hook per call, a judge declaration and a skill per intake (`docs/PROTOCOL-BINDING.md`). On Hermes:

- `hermes/plugin.yaml`: `name: the-docket`, version, description, the verified `requires_hermes` floor, no `python_dependencies` (the SDK ships with Hermes), `provides_hooks` generated by `hermes plugins manifest hermes` from `plugin.declarations()`, and only the `capabilities` the code uses (none privileged: hooks, skills and commands need none). `hermes plugins validate hermes --require-sdk --install-deps` and `hermes plugins doctor hermes --ci` pass.
- `hermes/__init__.py` and helpers beside it: imports the core nothing host-named (D13); registers the hooks, skills and commands through the public SDK only.
- **Skills** `hermes/skills/rule/SKILL.md`, `constitute/SKILL.md`, `docket/SKILL.md`, registered by `plugin.skill`. Hermes skills are read-only files with no `!` command splice, so each says: run `node <core> intake rule` (and `principles`), `node <core> intake constitute`, or `node <core> status` with the terminal, then follow the printed text to the letter; stop at the confirm block and wait for the person. `docket` runs `status` with no argument and the named subcommand with its arguments (D48: no splice carries the argument text).
- **Commands** `/rule`, `/constitute`, `/docket` registered by `plugin.command`. A plugin command's returned text is printed to the person and starts no model turn, so the handler prints the short line and hands the intake text to the model as the session's next user message (`ctx.session.inject`); Hermes lets a plugin command win over a same-named skill. If the Step 1 probe shows `inject` is refused in a one-shot `-q` run, the command is dropped and the skill's own `/rule` path carries it; the probe's result is recorded here before wiring.
- **Hand judge**: Hermes v1.1.2's plugin manifest has no agent declaration, so the hand judge is a read-only skill (`plugin.skill("docket-judge", ...)`) carrying Claude's `agents/docket-judge.md` text: read `.docket/core`, run `node <core> protocol`, follow it step by step, write nothing. Its write denial is the skill's word; the enforced guard is the `DOCKET_JUDGE` path the stop starts.

## The four measures: what each reuses, what changes

Each script gains a host switch whose default stays Claude, and the Claude path is unchanged. Every Hermes run uses a scratch `HERMES_HOME` seeded only with the credentials and config the CLI needs, so the machine's real `~/.hermes` plugin state is untouched. Runs use `hermes chat --query-file - -Q --format stream-json --max-turns N --toolsets file,terminal --source tool` with the plugin enabled from the repo; prompts, fixtures, scoring and thresholds stay identical.

- **`test/cites.sh`** (D17): same two prompts, three runs each, same (a), (b) and (h) readings. Changes: the Hermes invocation and prompt on stdin; assistant text read from Hermes' stream-json events; the edit tool names (`patch`/`write_file`) when checking when the edit was called; the core's provenance.
- **`test/constitute.sh`** (D18): same four answers, same refusal and confirm-block checks, same empty-directory check, same "no confirm, nothing written". Changes: Hermes invocation and event parsing; the skill-precondition (s) read from Hermes' session registration of the plugin skill and a turn that ran (exact event fixed by the probe); there is no splice to refuse on Hermes.
- **`test/judge.sh`** (D15, D19, D24, D47): same six scenarios, same scoring, same D47 pins printed (protocol and packs unchanged). Changes: maker and judge invocation, the judge command above, denial evidence, and block evidence from the host's turns and the core's own trail (`DOCKET_TRAIL` → `.docket/trail.log`). Held with call 3.
- **`test/install.sh`** (D50, D55): fresh install into a scratch `HERMES_HOME` and scratch project; same (k) constitute block and (e) edit-and-stop checks; verdict counted for the run's own session alone (D55); the machine's real `~/.hermes` compared before and after. **Install source.** `AlastairZeved/The-Docket#hermes` sparse-checks out `hermes/` alone, so that tree has no `core/docket.js`, `packs/`, `judge/PROTOCOL.md` or `intake/` and the installed plugin could not run the core. The Step 1 probe confirms the source that carries the core — the whole repository from `AlastairZeved/The-Docket` with a Hermes manifest at its root, or another form Hermes accepts. If the fix needs a manifest at the repo root or anything beyond `hermes/`, it goes to the owner before it is built (D13, D14). Held with call 3.

## What Step 1 must confirm before the code takes these shapes

Probed in a scratch `HERMES_HOME`, read-only, before any file is wired: the plugin loads and its hooks fire in a one-shot `hermes chat --query-file -` run; stream-json event shapes for assistant text, tool calls, results and skill registration; `patch`, `write_file` and `terminal` argument names (their schemas say `path`/`content`, `path`/`old_string`/`new_string`/`replace_all`, `command`); whether `pre_verify` fires in one-shot runs and for shell-made edits (`coding`); `is_first_turn` on a resumed session; the profile directory the binding writes transcripts to; whether `ctx.session.inject` works in a one-shot run; the SDK import; the install source that carries the core whole (the `#hermes` subdir install does not); `hermes plugins manifest`, `validate --require-sdk --install-deps` and `doctor --ci`. If a seam is missing, stop and ask the owner; Hermes core is never patched or wrapped (#11 Step 1).

## What is put to the owner

1. Approve this plan as #11 Step 0, so the plugin, skills and measures may be wired.
2. The held stop: call 3 waits on the raised Hermes hook cap (NousResearch/hermes-agent#182110); no lower `--wait` and no `hook_callback_timeout: 0` unless the owner says otherwise.
