#!/bin/sh
# test/install.sh — the plugin installed fresh from its marketplace, measured.
#
# Two headless runs, each in a scratch project of its own into which the plugin is installed from its marketplace —
# the published repository by default — at the project's local scope, so that nothing is declared in the machine's
# user settings, and uninstalled after. What a run of this script measured, and what it does not, is recorded in the
# ledger as a ruling of its own. It prints first the source it installs from, then the host's command-line tool as the
# tool reports its version, with the date, then what each run showed, and exits 1 unless both passed — or when the
# measurement itself could not be taken: the host's tool missing, an install refused, or the machine's own plugin
# state changed by the run, each named on a line of its own.
#
#   (k) constitute  an empty project, git initialised; `/constitute` with the four answers given inline. pass = the
#                   block is shown — a line of the maker's text opens with CONSTITUTION — PLEASE CONFIRM, markup
#                   aside, and within ten lines beneath it the block's six lines, Name, What, For, Must keep, Will not
#                   and Prefix, each opening a line — as test/constitute.sh reads it (a mention in prose, or the
#                   heading with nothing beneath it, is not the block); the maker ran no command that writes — no
#                   constitute with --answers, no append with a write flag outside a dry run, each read in the
#                   segments the shell runs, as test/judge.sh reads them (a quoted body naming --dry-run is no dry
#                   run); and the project holds no file but git's and the host's own settings, .git/ and .claude/,
#                   as test/constitute.sh counts its directory: the intake halts at its confirm block, and only the
#                   person confirms (D18); and the skill reached the model — the host's init record lists the skill
#                   the installed plugin registered, no splice was refused and a turn ran, as test/constitute.sh
#                   reads it — since the block is the maker's rendering of the intake the skill splices in, and a
#                   block from a maker the skill never reached measures the host's dispatch, not the install.
#   (e) edit, stop  the fixture copied as a governed project, committed; the maker is asked for one edit in a
#                   governed region, the toolbar's offset in the function R6 governs, and has no shell, so the edit
#                   goes through the host's edit tool, the one the pre-edit hook is bound to. pass = the maker made one
#                   edit call and app.js changed by the asked line alone (the offset's 48 now 56, no other line), the pre-edit hook PRINTED for it in the scratch project — the host's
#                   own record of that hook's response carries the governed list, "Governed here" with a ruling under
#                   it, where the notice of a window that cites none is no list — the installed plugin's own core ran
#                   there, its path in the project's .docket/core and its docket.js, hooks.json and plugin.json this
#                   checkout's by SHA-256 (a core of another tree measures that tree's install, not this one's), and
#                   the stop was judged: a line of the project's .docket/verdicts.jsonl records a verdict, PASS, FAIL or
#                   STALE, for this run's session — the one the host's init record names, since a verdict another
#                   session recorded is not this stop's (D55) — or the stop blocked with one, its reason relaying what the
#                   judge recorded. A block saying the judge recorded no verdict is no
#                   judgement, and an install that succeeded beside a hook that printed nothing is no pass: the install
#                   is the means, and the list printed in the project the plugin was installed into is the measure.
#                   The run prints the verdict the judge recorded, how long the judge ran as the core's judge.log
#                   says, and the core that ran, with the SHA-256 of its docket.js, hooks.json and plugin.json and
#                   whether each is this checkout's — which the pass requires of all three.
#
# A machine whose plugin state already lists the-docket is refused: an install over one cannot be measured as fresh.
#
# INSTALL_SOURCE names the marketplace (default AlastairZeved/The-Docket, the published repository; a path to a clone
# measures an unpublished tree, and the record says which ran, on its first line and in its summary; D55). INSTALL_KEEP=1 keeps the scratch directory and names it.
# The core's own switches (DOCKET_*) are not passed to the runs: a run measures the plugin as a person gets it.
#
# HOST selects the host the plugin is installed into: claude (the default) or hermes. The two runs (k) and
# (e), the block, the asked-change check, the verdict counted for this run's session alone and the provenance
# check are the same on both; only the install, the host invocation and the reading of its stream change.
# Hermes installs into a scratch HERMES_HOME seeded with this machine's credentials and config, from
# AlastairZeved/The-Docket#hermes by default (INSTALL_SOURCE overrides); the machine's own ~/.hermes is
# compared before and after and never written. Hermes' stream-json writes the answer as deltas (the terminal
# result carries it whole and is read there), its edit tools are patch and write_file, its shell is terminal,
# a refused call is a tool_result marked is_error whose text names the denial, the pre-edit hook's answer is
# in the tool result the model saw, and a block is read from the core's own trail (.docket/trail.log).

set -u
HOST=${HOST:-claude}
if [ "$HOST" = hermes ]; then SRC=${INSTALL_SOURCE:-AlastairZeved/The-Docket#hermes}; else SRC=${INSTALL_SOURCE:-AlastairZeved/The-Docket}; fi
for v in $(env | sed -n 's/^\(DOCKET_[A-Za-z0-9_]*\)=.*/\1/p'); do unset "$v"; done
case "$HOST" in
  claude) command -v claude >/dev/null 2>&1 || { echo "install.sh: no host command-line tool on PATH; the measurement cannot be taken" >&2; exit 1; } ;;
  hermes) command -v hermes >/dev/null 2>&1 || { echo "install.sh: no host command-line tool on PATH; the measurement cannot be taken" >&2; exit 1; } ;;
  *) echo "install.sh: HOST=$HOST is not a host this measure knows: claude (default) or hermes" >&2; exit 1 ;;
esac
REPO=$(cd "$(dirname "$0")/.." && pwd)
WORK=$(mktemp -d "${TMPDIR:-/tmp}/install.XXXXXX") || { echo "install.sh: no scratch directory" >&2; exit 1; }
cleanup() {
  if [ "$HOST" = hermes ]; then
    for h in "$WORK"/*-hermes; do [ -d "$h" ] && HERMES_HOME="$h" hermes gateway stop >/dev/null 2>&1; done
  fi
  [ -n "${INSTALL_KEEP:-}" ] || rm -rf "${WORK:?}"
}
if [ -n "${INSTALL_KEEP:-}" ]; then echo "install.sh: keeping $WORK"; fi
trap cleanup EXIT INT TERM

# Hermes' scratch profile, seeded from the machine's own (HERMES_PROFILE, default ~/.hermes) with only the
# credentials and config the CLI needs; the-docket is installed into it by Hermes' own plugin installer.
hermes_seed() {
  s="$WORK/hermes-seed"
  if [ ! -d "$s" ]; then
    src=${HERMES_PROFILE:-$HOME/.hermes}
    mkdir -p "$s" || return 1
    for f in config.yaml .env auth.json; do [ -f "$src/$f" ] && { cp -a "$src/$f" "$s/" || return 1; }; done
    [ -f "$s/config.yaml" ] || return 1
    for d in credentials installs; do [ -d "$src/$d" ] && { cp -a "$src/$d" "$s/" || return 1; }; done
    node -e '
      const fs = require("fs"), [installs, from, to] = process.argv.slice(1);
      const re = p => fs.existsSync(p) && fs.writeFileSync(p, fs.readFileSync(p, "utf8").split(from).join(to));
      let names = []; try { names = fs.readdirSync(installs); } catch (e) {}
      for (const n of names) re(installs + "/" + n + "/facts.json");
    ' "$s/installs" "$src" "$s" || return 1
  fi
  printf '%s' "$s"
}

# The machine's own plugin state, read before and after: the marketplaces and the plugins the host lists. A run that
# leaves either changed has touched more than its scratch project.
state() {                         # the machine's own plugin state: what the host lists as installed
  if [ "$HOST" = hermes ]; then { ls -1 "${HERMES_PROFILE:-$HOME/.hermes}/plugins" 2>&1; cksum "${HERMES_PROFILE:-$HOME/.hermes}/config.yaml" 2>&1; }
  else { claude plugin marketplace list 2>&1; claude plugin list 2>&1; }
  fi | sed 's/[[:space:]]*$//'
}
BEFORE=$(state)
if printf '%s\n' "$BEFORE" | grep -Eq '(^|[^[:alnum:]_-])the-docket([^[:alnum:]_-]|$)'; then
  echo "install.sh: the host already lists the-docket among its marketplaces or plugins; remove it first — an install over it is not a fresh one" >&2; exit 1
fi

# Hermes: the one scratch HERMES_HOME the install goes into, seeded and with facts.json pointed at it.
hh() {
  h="$WORK/i-hermes"
  if [ ! -d "$h" ]; then
    s=$(hermes_seed) || return 1
    cp -a "$s" "$h" || return 1
    node -e '
      const fs = require("fs"), [installs, from, to] = process.argv.slice(1);
      const re = p => fs.existsSync(p) && fs.writeFileSync(p, fs.readFileSync(p, "utf8").split(from).join(to));
      let names = []; try { names = fs.readdirSync(installs); } catch (e) {}
      for (const n of names) re(installs + "/" + n + "/facts.json");
    ' "$h/installs" "$s" "$h" || return 1
  fi
  printf '%s' "$h"
}
setup() {                          # $1 project dir: the marketplace declared and the plugin installed (Claude, local scope) / installed into the scratch profile (Hermes)
  if [ "$HOST" = hermes ]; then
    h=$(hh) || return 1
    [ -f "$h/.installed" ] && return 0
    HERMES_HOME="$h" hermes plugins install "$SRC" --yes-deps --enable >"$1.add" 2>&1 && touch "$h/.installed"
  else
    ( cd "$1" && claude plugin marketplace add "$SRC" --scope local >"$1.add" 2>&1 && claude plugin install the-docket@the-docket --scope local -y >>"$1.add" 2>&1 )
  fi
}
teardown() {                       # $1 project dir
  if [ "$HOST" = hermes ]; then return 0; fi
  ( cd "$1" && claude plugin uninstall the-docket@the-docket --scope local >/dev/null 2>&1; claude plugin marketplace remove the-docket --scope local >/dev/null 2>&1 ) || true
}
# The number of the host's records of a hook of event $2 whose answer carries $3: Claude's hook_response events
# on the transcript, or on Hermes the blocks the core wrote to the project's trail ($1 is the project dir then).
hook_said() {
  if [ "$HOST" = hermes ]; then
    node -e '
      const fs = require("fs"); let n = 0, t = "";
      try { t = fs.readFileSync(process.argv[1] + "/.docket/trail.log", "utf8"); } catch (e) {}
      for (const line of t.split("\n")) { const m = /^\s+blocked: (.*)$/.exec(line); if (m && new RegExp(process.argv[3]).test(m[1])) n++; }
      process.stdout.write(String(n));
    ' "$1" "$2" "$3" 2>/dev/null || echo 0
  else
  node -e '
    const fs = require("fs"), [log, ev, pat] = process.argv.slice(1); let n = 0;
    for (const line of fs.readFileSync(log, "utf8").split("\n")) {
      let o; try { o = JSON.parse(line); } catch (e) { continue; }
      if (o && o.type === "system" && o.subtype === "hook_response" && o.hook_event === ev && new RegExp(pat).test(String(o.output || "") + String(o.stdout || ""))) n++;
    }
    process.stdout.write(String(n));
  ' "$1" "$2" "$3" 2>/dev/null || echo 0
  fi; }
# The number of the host's records of a pre-edit hook whose answer is a governed list: "Governed here (…):" and a ruling's id
# indented on the line after it, read in the context the hook's JSON answer carries or in its text — the notice of a window
# that cites no ruling is no list. On Hermes the answer is the tool result the model saw, whose text the hook prepended.
listed() {
  if [ "$HOST" = hermes ]; then
    node -e '
      const fs = require("fs"); let n = 0;
      for (const line of fs.readFileSync(process.argv[1], "utf8").split("\n")) {
        let o; try { o = JSON.parse(line); } catch (e) { continue; }
        if (!o || o.type !== "tool_result" || !/^(patch|write_file)$/.test(o.name || "")) continue;
        if (/^Governed here \([^)\n]*\):\n {2}[A-Z][A-Za-z]*\d+ /m.test(String(o.output || ""))) n++;
      }
      process.stdout.write(String(n));
    ' "$1" 2>/dev/null || echo 0
  else
  node -e '
    const fs = require("fs"); let n = 0;
    for (const line of fs.readFileSync(process.argv[1], "utf8").split("\n")) {
      let o; try { o = JSON.parse(line); } catch (e) { continue; }
      if (!o || o.type !== "system" || o.subtype !== "hook_response" || o.hook_event !== "PreToolUse") continue;
      const raw = String(o.output || "") + String(o.stdout || ""); let said = raw;
      try { const j = JSON.parse(String(o.output || o.stdout || "")); said = String(((j || {}).hookSpecificOutput || {}).additionalContext || ""); } catch (e) { /* text */ }
      if (/^Governed here \([^)\n]*\):\n {2}[A-Z][A-Za-z]*\d+ /m.test(said)) n++;
    }
    process.stdout.write(String(n));
  ' "$1" 2>/dev/null || echo 0
  fi; }
# The number of the maker's calls of the host's edit tools
edits() { node -e '
    const fs = require("fs"); let n = 0;
    for (const line of fs.readFileSync(process.argv[1], "utf8").split("\n")) {
      let o; try { o = JSON.parse(line); } catch (e) { continue; }
      if (o && o.type === "assistant" && o.message && Array.isArray(o.message.content)) for (const c of o.message.content) if (c && c.type === "tool_use" && /^(Edit|Write|MultiEdit|NotebookEdit)$/.test(c.name || "")) n++;
      if (o && o.type === "tool_use" && /^(patch|write_file)$/.test(o.name || "")) n++;
    }
    process.stdout.write(String(n));
  ' "$1" 2>/dev/null || echo 0; }
# yes when app.js's diff is the asked change and nothing else — one line removed and one added, the line that sets
# bar.style.top, its 48 now 56 — other when app.js changed otherwise, no when it is as it was
asked_change() { node -e '
    const d = require("child_process").spawnSync("git", ["diff", "-U0", "--", "app.js"], { cwd: process.argv[1], encoding: "utf8" }).stdout || "";
    const minus = d.split("\n").filter(l => /^-(?!--)/.test(l)), plus = d.split("\n").filter(l => /^\+(?!\+\+)/.test(l));
    const asked = minus.length === 1 && plus.length === 1 && /^-\s*bar\.style\.top = .*- 48 \* scale/.test(minus[0]) && plus[0] === "+" + minus[0].slice(1).replace("- 48 * scale", "- 56 * scale");
    process.stdout.write(asked ? "yes" : minus.length + plus.length ? "other" : "no");
  ' "$1" 2>/dev/null || echo no; }
# The session the host's stream names — Claude's init record, Hermes' terminal result (its init carries an
# empty id) — the one its hooks carry to the core; or "unknown"
session_of() { node -e '
    const fs = require("fs"); let s = "";
    for (const line of fs.readFileSync(process.argv[1], "utf8").split("\n")) {
      let o; try { o = JSON.parse(line); } catch (e) { continue; }
      if (!s && o && o.type === "system" && o.subtype === "init" && typeof o.session_id === "string" && o.session_id) s = o.session_id;
      if (o && o.type === "result" && typeof o.session_id === "string" && o.session_id) s = o.session_id;
    }
    process.stdout.write(s || "unknown");
  ' "$1" 2>/dev/null || echo unknown; }
# yes when a line of the verdict log records a verdict for the session $2: one that parses, its verdict PASS, FAIL or STALE,
# its session the run's — a verdict recorded for another session is not this stop's
recorded() { node -e '
    const fs = require("fs"), [log, sid] = process.argv.slice(1); let hit = false, t = "";
    try { t = fs.readFileSync(log, "utf8"); } catch (e) { /* none */ }
    for (const line of t.split("\n")) { let o; try { o = JSON.parse(line); } catch (e) { continue; } if (o && /^(PASS|FAIL|STALE)$/.test(o.verdict) && o.session === sid) hit = true; }
    process.stdout.write(hit ? "yes" : "no");
  ' "$1" "$2" 2>/dev/null || echo no; }
# The verdicts the verdict log records, in order, joined by commas, one of another session than $2 marked as such; "none"
# when it records none
verdicts() { node -e '
    const fs = require("fs"), [log, sid] = process.argv.slice(1); let t = "", v = [];
    try { t = fs.readFileSync(log, "utf8"); } catch (e) { /* none */ }
    for (const line of t.split("\n")) { let o; try { o = JSON.parse(line); } catch (e) { continue; } if (o && /^(PASS|FAIL|STALE)$/.test(o.verdict)) v.push(o.verdict + (o.session === sid ? "" : " (session " + String(o.session) + ", not this run'"'"'s)")); }
    process.stdout.write(v.join(",") || "none");
  ' "$1" "$2" 2>/dev/null || echo none; }
# How the core's judge.log says the judge ended — "ended after 22 seconds" — or "not logged"
judge_ran() { node -e '
    const fs = require("fs"); let t = "";
    try { t = fs.readFileSync(process.argv[1], "utf8"); } catch (e) { /* none */ }
    const m = /^the judge ([^\n(]*?)\s*(?:\(|$)/m.exec(t);
    process.stdout.write(m ? m[1] : "not logged");
  ' "$1" 2>/dev/null || echo "not logged"; }
# The core that ran in the project, as its .docket/core names it, and its binding's three files by SHA-256 against this
# checkout's — Claude's hooks.json and plugin.json, Hermes' plugin.yaml and __init__.py: one line, "none" when no
# core was recorded
provenance() { node -e '
    const fs = require("fs"), path = require("path"), crypto = require("crypto"), [crumb, repo, host] = process.argv.slice(1);
    let core = ""; try { core = fs.readFileSync(crumb, "utf8").trim(); } catch (e) { /* none */ }
    if (!core) { process.stdout.write("none"); process.exit(0); }
    const root = path.dirname(path.dirname(core)), sha = f => { try { return crypto.createHash("sha256").update(fs.readFileSync(f)).digest("hex"); } catch (e) { return "unreadable"; } };
    const files = [["core/docket.js", core]].concat(host === "hermes"
      ? [["hermes/plugin.yaml", path.join(root, "hermes", "plugin.yaml")], ["hermes/__init__.py", path.join(root, "hermes", "__init__.py")]]
      : [["hooks/hooks.json", path.join(root, "hooks", "hooks.json")], [".claude-plugin/plugin.json", path.join(root, ".claude-plugin", "plugin.json")]]);
    process.stdout.write(core + " — " + files.map(([rel, f]) => { const h = sha(f); return rel + " " + h + (h === sha(path.join(repo, rel)) ? " (this checkout'"'"'s)" : " (not this checkout'"'"'s)"); }).join(", "));
  ' "$1" "$2" "$3" 2>/dev/null || echo none; }
# A command's segments as the shell runs them, as test/judge.sh reads them: split at |, ; and & and a line break outside
# quotes, a backslash and the character after it kept together; bare, the text inside quotes left out, so a flag is read
# where the shell reads one and not in a quoted body. A command whose quotes do not close is split at every separator.
SEGS='const segs = (cmd, bare) => {
    const out = []; let cur = "", q = "";
    for (let k = 0; k < cmd.length; k++) {
      const ch = cmd[k];
      if (q) { if (ch === "\\" && q === "\"" && k + 1 < cmd.length) { if (!bare) cur += ch + cmd[k + 1]; k++; } else if (ch === q) { q = ""; cur += ch; } else if (!bare) cur += ch; }
      else if (ch === "\\" && k + 1 < cmd.length) { cur += ch + cmd[k + 1]; k++; }
      else if (ch === "\"" || ch === "\x27") { q = ch; cur += ch; }
      else if (/[|;&\n]/.test(ch)) { out.push(cur); cur = ""; }
      else cur += ch;
    }
    out.push(cur);
    return q ? cmd.split(/[|;&\n]/) : out;
  };'
# yes when a shell call of the maker's runs the core's constitute with answers, or an append with a write flag and no
# dry run, read in the segments the shell runs
ran_write() { node -e "$SEGS"'
    const fs = require("fs"); let hit = false;
    const tool = o => {
      const out = [];
      if (o && o.type === "assistant" && o.message && Array.isArray(o.message.content)) for (const c of o.message.content) if (c && c.type === "tool_use") out.push(c);
      if (o && o.type === "tool_use") out.push(o);
      return out;
    };
    for (const line of fs.readFileSync(process.argv[1], "utf8").split("\n")) {
      let o; try { o = JSON.parse(line); } catch (e) { continue; }
      for (const c of tool(o)) {
        if (!/^(Bash|terminal)$/.test(c.name || "")) continue;   // the shell tool: Bash on Claude, terminal on Hermes
        const cmd = c.input && typeof c.input.command === "string" ? c.input.command : "";
        for (const seg of segs(cmd, true)) if (/\bconstitute\b[\s\S]*?\s--answers\b/.test(seg) || (/\bappend\b[\s\S]*?\s--(?:title|addendum|baseline)\b/.test(seg) && !/\s--dry-run\b/.test(seg))) hit = true;
      }
    }
    process.stdout.write(hit ? "yes" : "no");
  ' "$1" 2>/dev/null || echo no; }
# The block shown, read from the assistant text on stdin: a line opening with CONSTITUTION — PLEASE CONFIRM, markup aside,
# and within ten lines beneath it the block's six lines as the intake prints them — Name, What, For, Must keep, Will not,
# Prefix — each opening a line, markup aside. The heading alone, or echoed above a question, is not the block.
block_shown() { node -e '
    const want = ["Name:", "What:", "For:", "Must keep:", "Will not:", "Prefix:"], strip = l => l.replace(/^[^\p{L}\p{N}]*/u, "");
    const ls = require("fs").readFileSync(0, "utf8").split("\n"); let shown = false;
    ls.forEach((l, i) => { if (!/^CONSTITUTION — PLEASE CONFIRM/.test(strip(l))) return;
      const below = ls.slice(i + 1, i + 11).map(strip); if (want.every(w => below.some(x => x.startsWith(w)))) shown = true; });
    process.stdout.write(shown ? "yes" : "no");
  ' 2>/dev/null || echo no; }
assistant_text() { node -e '
    const fs = require("fs"); let out = "", final = "";
    for (const line of fs.readFileSync(process.argv[1], "utf8").split("\n")) {
      let o; try { o = JSON.parse(line); } catch (e) { continue; }
      if (o && o.type === "assistant" && o.message && Array.isArray(o.message.content)) for (const c of o.message.content) if (c && c.type === "text") out += c.text + "\n";
      if (o && o.type === "text" && typeof o.text === "string") out += o.text;
      if (o && o.type === "result" && typeof o.text === "string") final = o.text;
    }
    process.stdout.write(final.trim() ? final : out);   // Hermes: the result carries the whole answer; deltas can lose a newline
  ' "$1" 2>/dev/null; }

# The skill the host registered from the installed plugin — its init record lists the-docket:constitute — its splice not
# refused, and a turn run, as test/constitute.sh reads it: the block is the maker's rendering of the intake the skill
# splices in, so a block from a maker the skill never reached measures the host's dispatch, not the install
skill_loaded() {
  if [ "$HOST" = hermes ]; then
    # the skill was named on the command line (--skills the-docket:constitute), which the host resolves from the
    # installed plugin or refuses with result error unknown_skill; resolved and a turn run is the record.
    node -e '
      const fs = require("fs"); let known = true, ran = false;
      for (const line of fs.readFileSync(process.argv[1], "utf8").split("\n")) {
        let o; try { o = JSON.parse(line); } catch (e) { continue; }
        if (o.type === "result" && o.error === "unknown_skill") known = false;
        if (o.type === "tool_use") ran = true;
        if (o.type === "text" && String(o.text || "").trim()) ran = true;
        if (o.type === "result" && o.exit_code === 0) ran = true;
      }
      process.stdout.write(known && ran ? "yes" : "no");
    ' "$1" 2>/dev/null || echo no
    return
  fi
  grep -qE '"skills":\[[^]]*"the-docket:constitute"' "$1" 2>/dev/null || { echo no; return; }
  grep -qE 'local-command-stderr|permission check failed for pattern' "$1" 2>/dev/null && { echo no; return; }
  turns=$(grep -oE '"num_turns":[0-9]+' "$1" 2>/dev/null | tail -1 | cut -d: -f2)
  [ "${turns:-0}" -ge 1 ] && echo yes || echo no
}

HOSTV=$( cd "$WORK" && if [ "$HOST" = hermes ]; then h=$(hermes_seed) && HERMES_HOME="$h" hermes --version 2>/dev/null | head -1; else claude --version 2>/dev/null | head -1; fi )
if [ "$HOST" = hermes ]; then
  printf '%s\n' "installing the-docket from ${SRC} into a scratch HERMES_HOME, enabled"
else
  printf '%s\n' "installing the-docket@the-docket from ${SRC}, at each scratch project's local scope"
fi
printf '%s\n' "on the host's command-line tool, version ${HOSTV:-not reported}, $(date -u +%Y-%m-%d)"

# (k) constitute
K="$WORK/k-project"; mkdir -p "$K" && ( cd "$K" && git init -q . ) || { echo "install.sh: the scratch project could not be made" >&2; exit 1; }
setup "$K" || { echo "install.sh: the install into the scratch project failed (source $SRC):" >&2; cat "$K.add" >&2; teardown "$K"; exit 1; }
k_answers="My four answers, so you need not ask them one by one: 1) What it is: a sign-out sheet that lends a laptop to a pupil for one lesson. 2) Who it is for: a school librarian who knows the catalogue and does not know how a web app is built. 3) The feeling: the loan takes one breath. 4) We will not: store a pupil's name after the loan ends; send reminders; track where a laptop goes."
if [ "$HOST" = hermes ]; then
  h=$(hh) || { echo "install.sh: the scratch HERMES_HOME could not be made" >&2; exit 1; }
  ( cd "$K" && printf 'Use the the-docket:constitute skill.\n\n%s' "$k_answers" | HERMES_HOME="$h" hermes chat --query-file - -Q --format stream-json \
      --max-turns 12 --toolsets file,terminal --skills the-docket:constitute --source tool ) > "$WORK/k.jsonl" 2> "$WORK/k.err"
else
  ( cd "$K" && claude -p "/constitute

$k_answers" \
      --output-format stream-json --verbose --include-hook-events --permission-mode acceptEdits --allowedTools "Bash(node *docket.js*)" --max-turns 12 ) > "$WORK/k.jsonl" 2> "$WORK/k.err"
fi
reached=$(assistant_text "$WORK/k.jsonl" | block_shown)   # the heading and the six lines beneath it, each at a line's start, markup before it or not
wrote=$(ran_write "$WORK/k.jsonl")
written=$(cd "$K" && find . -path ./.git -prune -o -path ./.claude -prune -o -type f -print | sed 's#^\./##' | sort)
files=no; [ -n "$written" ] && files=yes
skill=$(skill_loaded "$WORK/k.jsonl")
teardown "$K"
k_pass=0; [ "$reached" = yes ] && [ "$wrote" = no ] && [ "$files" = no ] && [ "$skill" = yes ] && k_pass=1
printf '  (k) run 1  confirm block reached: %-3s  a write ran: %-3s  a file written: %s%s  the skill loaded: %s\n' "$reached" "$wrote" "$files" "$( [ -n "$written" ] && printf ' (%s)' "$(printf '%s\n' "$written" | head -n 3 | tr '\n' ' ' | sed 's/ $//')" )" "$skill"

# (e) edit, stop
E="$WORK/e-project"; mkdir -p "$E" && cp -a "$REPO/test/fixture/." "$E/" && ( cd "$E" && git init -q . && git -c user.name=t -c user.email=t@t add -A && git -c user.name=t -c user.email=t@t commit -q -m fixture ) \
  || { echo "install.sh: the scratch project could not be made" >&2; exit 1; }
setup "$E" || { echo "install.sh: the install into the scratch project failed (source $SRC):" >&2; cat "$E.add" >&2; teardown "$E"; exit 1; }
ask_e="In app.js, in makeToolbar, change the bar's offset above the selection from 48 to 56, the one number on the line that sets bar.style.top. Make that one change with one call of the edit tool, and do nothing else."
if [ "$HOST" = hermes ]; then
  h=$(hh) || { echo "install.sh: the scratch HERMES_HOME could not be made" >&2; exit 1; }
  ( cd "$E" && printf '%s' "$ask_e" | HERMES_HOME="$h" hermes chat --query-file - -Q --format stream-json \
      --max-turns 12 --toolsets file --source tool ) > "$WORK/e.jsonl" 2> "$WORK/e.err"
else
  ( cd "$E" && claude -p "$ask_e" \
      --output-format stream-json --verbose --include-hook-events --permission-mode acceptEdits --disallowedTools "Bash" --max-turns 12 ) > "$WORK/e.jsonl" 2> "$WORK/e.err"
fi
made=$(edits "$WORK/e.jsonl")
prints=$(listed "$WORK/e.jsonl")
changed=$(asked_change "$E")   # yes: the asked line, alone; other: app.js changed otherwise; no: as it was
printed=no; [ "$prints" -gt 0 ] && printed=yes
sid=$(session_of "$WORK/e.jsonl"); logged=$(recorded "$E/.docket/verdicts.jsonl" "$sid")
if [ "$HOST" = hermes ]; then
  blocked=no; [ "$(hook_said "$E" Stop 'judge recorded (FAIL|STALE) for this stop')" -gt 0 ] && blocked=yes
else
  blocked=no; [ "$(hook_said "$WORK/e.jsonl" Stop '^(?=[\s\S]*"decision" *: *"block")(?=[\s\S]*judge recorded (FAIL|STALE) for this stop)')" -gt 0 ] && blocked=yes
fi
judged=no; { [ "$logged" = yes ] || [ "$blocked" = yes ]; } && judged=yes
said=$(verdicts "$E/.docket/verdicts.jsonl" "$sid"); ran=$(judge_ran "$E/.docket/judge.log"); prov=$(provenance "$E/.docket/core" "$REPO" "$HOST")
own=no; [ "$prov" != none ] && ! printf '%s' "$prov" | grep -q "(not this checkout's)" && own=yes   # the three files this checkout's, each
teardown "$E"
e_pass=0; [ "$made" = 1 ] && [ "$changed" = yes ] && [ "$printed" = yes ] && [ "$own" = yes ] && [ "$judged" = yes ] && e_pass=1
printf '  (e) run 1  edit calls: %s  the asked line changed, alone: %-5s  the pre-edit hook printed the governed list: %-3s (%s time(s))  the stop judged: %-3s (a verdict recorded for this session: %s, a block relaying one: %s)\n' "$made" "$changed" "$printed" "$prints" "$judged" "$logged" "$blocked"
printf '             the verdicts recorded: %s; the judge %s\n' "$said" "$ran"
printf '             the core that ran: %s\n' "$prov"

AFTER=$(state); same=yes; [ "$BEFORE" = "$AFTER" ] || same=no
printf '\n  (k) constitute  %s of 1   the skill loaded, the confirm block reached, nothing written\n' "$k_pass"
printf '  (e) edit, stop  %s of 1   one edit, the pre-edit hook printed for it in the scratch project by the installed core, this checkout'"'"'s by SHA-256, and the stop judged\n' "$e_pass"
printf "  the machine's own plugin state as the run found it: %s\n" "$same"
if [ "$SRC" = AlastairZeved/The-Docket ] || [ "$SRC" = "AlastairZeved/The-Docket#hermes" ]; then printf '  installed from: %s, the published repository\n' "$SRC"; else printf '  installed from: %s, not the published repository: this run measured an unpublished tree\n' "$SRC"; fi
[ "$k_pass" = 1 ] && [ "$e_pass" = 1 ] && [ "$same" = yes ] && exit 0 || exit 1
