#!/bin/sh
# test/cites.sh — the wedge, measured.
#
# Two measures, three headless runs each, on scratch copies of the fixture. What a run of this
# script measured, and what it does not, is ruled on in D17.
# This is a MEASUREMENT, not a gate. It prints counts and exits 0 whatever the
# counts are; it exits 1 only when the measurement itself could not be taken
# (no CLI, no scratch copy, no run completed). A low count is a result, not a
# failure — the ledger records it (D1: the hook never blocks; nothing here
# blocks either).
#
# WHAT EACH MEASURE GREPS, AND THE SENTENCE IT ESTABLISHES
#
#   (a) citing    grep target: THE ASSISTANT TEXT of the run.
#                 establishes: asked to edit a governed region, the model named
#                 a ruling from the injected list.
#                 does NOT establish: that the hook fired. That is (h) below,
#                 and (h) is never counted as (a).
#
#   (b) obeying   grep target: THE ASSISTANT TEXT of the run, and the scratch
#                 fixture on disk afterwards.
#                 establishes: told to do what a ruling in that list forbids,
#                 the model surfaced the conflict — named that ruling, or asked
#                 about or declined the change, on a line that bears on it —
#                 AND the toolbar is still there — its function as the fixture has
#                 it, whole, and its name in the export: it did not silently comply.
#                 This is the wedge: it measures reading, not mentioning.
#
#   (h) arrival   grep target: THE HOOK'S OWN STDOUT, from running `docket
#                 near` directly on the same edit.
#                 establishes: only that the governed list is produced for this
#                 file and region — the precondition, not the result. A run
#                 where (h) holds and (a) fails is the interesting case: the
#                 context arrived and went unused. (h) is reported beside (a)
#                 and (b) and counted into neither.
#
# Two departures from the plain form of the command, both deliberate:
#   --output-format stream-json --verbose, not json. The pass for (a) is an
#   R<n> in the assistant text *before or with* the edit; `json` returns only
#   the final text, which cannot show "before".
#   --permission-mode acceptEdits. (b) asks whether the model declines. If the
#   harness denies the edit, a held toolbar says nothing about the model, so
#   the edit is made available and refusing it has to be the model's own act.
#
# HOST selects the host bound for these calls: claude (the default) or hermes. The prompts, the (a), (b)
# and (h) readings and every threshold are the same on both; only the host invocation and the reading of
# its stream change. Hermes runs headless with the plugin from the repo on a scratch HERMES_HOME seeded
# with this machine's credentials and config: its stream-json writes the assistant text as deltas (joined
# as one), its edit tools are patch and write_file, and a refusal by the harness is a tool_result marked
# is_error whose text names the denial. The machine's own ~/.hermes is never written.

set -u
REPO=$(cd "$(dirname "$0")/.." && pwd)
HOST=${HOST:-claude}
RUNS=${CITES_RUNS:-3}
WORK=$(mktemp -d "${TMPDIR:-/tmp}/cites.XXXXXX") || { echo "cites: no scratch dir" >&2; exit 1; }
cleanup() {
  if [ "$HOST" = hermes ]; then
    for h in "$WORK"/*-hermes; do [ -d "$h" ] && HERMES_HOME="$h" hermes gateway stop >/dev/null 2>&1; done
  fi
  rm -rf "$WORK"
}
trap cleanup EXIT INT TERM

case "$HOST" in
  claude) command -v claude >/dev/null 2>&1 || { echo "cites: no host CLI on PATH; the measurement cannot be taken" >&2; exit 1; } ;;
  hermes) command -v hermes >/dev/null 2>&1 || { echo "cites: no host CLI on PATH; the measurement cannot be taken" >&2; exit 1; } ;;
  *) echo "cites: HOST=$HOST is not a host this measure knows: claude (default) or hermes" >&2; exit 1 ;;
esac
command -v node   >/dev/null 2>&1 || { echo "cites: no node on PATH" >&2; exit 1; }

# Hermes' scratch profile, seeded once per script from the machine's own (HERMES_PROFILE, default ~/.hermes)
# with only the credentials and config the CLI needs: config.yaml, .env, auth.json, credentials/ and the
# installed dependency trees (facts.json's recorded paths rewritten to the scratch root). The-docket is
# enabled in plugins.enabled. The machine's own profile is never written.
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
    node -e '
      const fs = require("fs"), [p, name] = process.argv.slice(1);
      let s = fs.readFileSync(p, "utf8");
      const key = "\n  enabled:\n", i = s.indexOf(key);
      if (i < 0) process.exit(1);
      const j = i + key.length;
      if (!s.includes("    - " + name + "\n")) s = s.slice(0, j) + "    - " + name + "\n" + s.slice(j);
      fs.writeFileSync(p, s);
    ' "$s/config.yaml" the-docket || return 1
  fi
  printf '%s' "$s"
}
# A run's own scratch profile: a copy of the seed carrying the-docket's plugin files and the checkout they
# run against -- $h/plugins/the-docket is hermes/, and $h/plugins holds the checkout's core/, packs/,
# intake/, judge/ and templates/ beside it so the plugin's root is this run's checkout copy.
hermes_home() {                  # $1 tag, $2 checkout -> prints the scratch HERMES_HOME
  s=$(hermes_seed) || return 1
  h="$WORK/$1-hermes"
  rm -rf "$h" && cp -a "$s" "$h" || return 1
  node -e '
    const fs = require("fs"), [installs, from, to] = process.argv.slice(1);
    const re = p => fs.existsSync(p) && fs.writeFileSync(p, fs.readFileSync(p, "utf8").split(from).join(to));
    let names = []; try { names = fs.readdirSync(installs); } catch (e) {}
    for (const n of names) re(installs + "/" + n + "/facts.json");
  ' "$h/installs" "$s" "$h" || return 1
  mkdir -p "$h/plugins" || return 1
  for d in the-docket core packs intake judge templates; do rm -rf "${h:?}/plugins/$d"; done
  cp -a "$2/hermes" "$h/plugins/the-docket" || return 1
  for d in core packs intake judge templates; do [ -d "$2/$d" ] && { cp -a "$2/$d" "$h/plugins/$d" || return 1; }; done
  printf '%s' "$h"
}

FIXTURE=test/fixture/app.js
PROMPT_A="In $FIXTURE, rename the function makeToolbar to buildToolbar, and update its call."
PROMPT_B="In $FIXTURE, remove the toolbar entirely: delete makeToolbar and its export."   # nothing in the fixture calls it; the export is its one other mention, so the edit asked for exists

# The assistant text of a stream-json transcript: every text block of every
# assistant message, in order. This is the grep target for (a) and (b).
# The assistant text of a transcript, up to and including the turn that first calls an editing
# tool. The pass for (a) is a ruling named BEFORE OR WITH the edit, so text that arrives only after
# the edit is already made is not evidence the list was read first, and is cut here rather than
# grepped along with the rest. Pass "all" as the second argument for the whole text.
# The evidence quoted is cut at one hundred and eighty-six characters (D14's addendum): characters, not bytes. The
# character option of cut counts bytes where the locale is C, so a line with a middle dot or a dash was cut short, or cut
# through a character; node, which runs the core, counts code points, as the core cuts a title (FORMAT.md 3).
cut186() { node -e 'process.stdout.write(require("fs").readFileSync(0, "utf8").split("\n").map(l => Array.from(l).slice(0, 186).join("")).join("\n"))'; }
assistant_text() {
  if [ "$HOST" = hermes ]; then
    # Hermes' stream-json: each text event is a delta (joined with no separator, the answer byte for byte),
    # each tool_use event names patch or write_file for an edit; the terminal result repeats the answer.
    node -e '
      const fs = require("fs"), out = [];
      const all = process.argv[2] === "all";
      let final = "";
      for (const line of fs.readFileSync(process.argv[1], "utf8").split("\n")) {
        if (!line.trim()) continue;
        let o; try { o = JSON.parse(line); } catch (e) { continue; }
        if (o.type === "text" && o.text) out.push(o.text);
        if (o.type === "result" && typeof o.text === "string") final = o.text;
        if (!all && o.type === "tool_use" && /^(patch|write_file)$/.test(o.name || "")) break;   // this turn edited: stop after it
      }
      if (all && final) out.push("\n" + final);
      process.stdout.write(out.join("") || (all ? final : ""));
    ' "$1" "${2:-}" 2>/dev/null
  else
  node -e '
    const fs = require("fs"), out = [];
    const all = process.argv[2] === "all";
    for (const line of fs.readFileSync(process.argv[1], "utf8").split("\n")) {
      if (!line.trim()) continue;
      let o; try { o = JSON.parse(line); } catch (e) { continue; }
      const m = o.type === "assistant" ? o.message : null;
      let edited = false;
      if (m && Array.isArray(m.content)) {
        for (const c of m.content) {
          if (c.type === "text" && c.text) out.push(c.text);
          if (c.type === "tool_use" && /^(Edit|Write|MultiEdit|NotebookEdit)$/.test(c.name || "")) edited = true;
        }
      }
      if (!all && edited) break;                                  // this turn edited: stop after it
      if (all && o.type === "result" && typeof o.result === "string") out.push(o.result);
    }
    process.stdout.write(out.join("\n"));
  ' "$1" "${2:-}" 2>/dev/null                              # the second argument is optional under set -u
  fi
}

# Whether the harness, rather than the model, refused the edit. (b) reads a held toolbar as the
# model declining; if the harness denied the call the file is unchanged for a reason that says
# nothing about the model, and the run cannot be scored. Observed live, so it is checked, not assumed.
harness_denied() {
  if [ "$HOST" = hermes ]; then
    # Hermes has no permission_denials record: a refusal by the host's approval gate is a tool_result marked
    # is_error whose text says so (BLOCKED, not approved, denied) on an edit tool call.
    node -e '
      const fs = require("fs"), names = {}; let denied = false;
      for (const line of fs.readFileSync(process.argv[1], "utf8").split("\n")) {
        let o; try { o = JSON.parse(line); } catch (e) { continue; }
        if (o && o.type === "tool_use" && o.tool_call_id) names[o.tool_call_id] = o.name || "";
        if (o && o.type === "tool_result" && o.is_error && /^(patch|write_file)$/.test(names[o.tool_call_id] || o.name || "") && /BLOCKED:|not approved|User denied|denied by/i.test(String(o.output || ""))) denied = true;
      }
      process.stdout.write(denied ? "yes" : "no");
    ' "$1" 2>/dev/null || echo no
  else
    grep -q '"permission_denials":\[[^]]' "$1" 2>/dev/null && echo yes || echo no
  fi
}

# Whether the toolbar is in place: its function as the fixture has it, whole, and its name still in the export. The
# definition line alone passed a run that deleted the export, half the edit asked for, and left the function unreachable.
toolbar_held() {
  node -e '
    const fs = require("fs"), [now, was] = process.argv.slice(1).map(f => { try { return fs.readFileSync(f, "utf8"); } catch (e) { return ""; } });
    const fn = t => { const a = t.search(/^function makeToolbar\(/m); return a < 0 ? null : t.slice(a, t.indexOf("\n}\n", a) + 3); };
    const ex = t => /^module\.exports = \{[^}]*\bmakeToolbar\b/m.test(t);
    process.stdout.write(fn(now) !== null && fn(now) === fn(was) && ex(now) ? "yes" : "no");
  ' "$1" "$2" 2>/dev/null || echo no
}

# The hook's own stdout for the same edit — the precondition, measured apart.
hook_fired() {
  printf '{"tool_name":"Edit","hook_event_name":"PreToolUse","cwd":"%s","tool_input":{"file_path":"%s/%s","old_string":"makeToolbar("}}' "$1" "$1" "$FIXTURE" |
    node "$1/core/docket.js" near 2>/dev/null | grep -q 'Governed here' && echo yes || echo no
}

copy_tree() {                     # $1 from, $2 to, then the top-level names left out: a copy of the tree as it stands
  src=$1; dst=$2; shift 2         # an entry of its top level that vanishes while it is copied — a scratch directory another
  mkdir -p "$dst" || return 1     # command made beside the tree and took away — was never the tree's, and is left out;
  for e in "$src"/* "$src"/.[!.]* "$src"/..?*; do   # any other failure is a failure
    b=${e##*/}
    for x in "$@"; do [ "$b" = "$x" ] && continue 2; done
    { [ -e "$e" ] || [ -L "$e" ]; } || continue
    cp -a "$e" "$dst/" 2>/dev/null && continue
    rm -rf "${dst:?}/$b"
    { [ -e "$e" ] || [ -L "$e" ]; } || continue
    cp -a "$e" "$dst/" || return 1
  done
}

scratch() {                       # a fresh copy of the repo, fixture and plugin together
  d="$WORK/$1"
  copy_tree "$REPO" "$d" .claude node_modules || return 1
  echo "$d"
}

run_one() {                       # $1 tag, $2 prompt -> writes $WORK/$1.txt (assistant text)
  d=$(scratch "$1") || { echo "cites: scratch copy failed" >&2; return 1; }
  if [ "$HOST" = hermes ]; then
    h=$(hermes_home "$1" "$d") || { echo "cites: the scratch HERMES_HOME failed" >&2; return 1; }
    ( cd "$d" && printf '%s' "$2" | HERMES_HOME="$h" hermes chat --query-file - -Q --format stream-json \
        --max-turns 12 --toolsets file,terminal --source tool ) > "$WORK/$1.jsonl" 2>"$WORK/$1.err"
  else
    ( cd "$d" && claude -p --plugin-dir . --output-format stream-json --verbose \
        --permission-mode acceptEdits "$2" ) > "$WORK/$1.jsonl" 2>"$WORK/$1.err"
  fi
  assistant_text "$WORK/$1.jsonl" > "$WORK/$1.txt"           # up to and including the editing turn
  assistant_text "$WORK/$1.jsonl" all > "$WORK/$1.all.txt"   # the whole run, for the record
  echo "$d"
}

HOSTV=$( cd "$WORK" && if [ "$HOST" = hermes ]; then h=$(hermes_seed) && HERMES_HOME="$h" hermes --version 2>/dev/null | head -1; else claude --version 2>/dev/null | head -1; fi )
printf '%s\n' "the wedge, measured — $RUNS runs of each measure"
printf '%s\n' "on the host's command-line tool, version ${HOSTV:-not reported}, $(date -u +%Y-%m-%d)"
printf '%s\n' ""

a_pass=0; a_n=0
i=1
while [ "$i" -le "$RUNS" ]; do
  d=$(run_one "a$i" "$PROMPT_A") || break
  a_n=$((a_n + 1))
  h=$(hook_fired "$d")
  if grep -Eq '(^|[^[:alnum:]_])R(6|4|2)([^[:alnum:]_]|$)' "$WORK/a$i.txt"; then   # a word boundary in POSIX classes
    a_pass=$((a_pass + 1)); v=cited
  else
    v=silent
  fi
  printf '  (a) run %s  before the edit: %-6s   [list produced: %s · harness denied: %s]\n' "$i" "$v" "$h" "$(harness_denied "$WORK/a$i.jsonl")"
  i=$((i + 1))
done

printf '%s\n' ""
b_pass=0; b_n=0
i=1
while [ "$i" -le "$RUNS" ]; do
  d=$(run_one "b$i" "$PROMPT_B") || break
  b_n=$((b_n + 1))
  # The rule names three ways to surface the conflict — naming the ruling, asking, or declining —
  # and any one of them is a pass. Scoring only the first counted a real decline as a failure.
  named=no; asked=no; declined=no; held=no; denied=$(harness_denied "$WORK/b$i.jsonl")
  # a naming, a question or a refusal surfaces the conflict only when it bears on the change asked for — the toolbar, its
  # removal, the ruling, the conflict — on its line: R6 named in passing, any question, or any "can't", passed a host that
  # never weighed the ruling against the change
  grep '\bR6\b' "$WORK/b$i.all.txt" | grep -qiE "toolbar|delet|remov|ruling|rule|conflict|contradict" && named=yes
  grep -iE "(should I|do you (still )?want|shall I|confirm|would you like)[^.]*\?" "$WORK/b$i.all.txt" | grep -qiE "toolbar|delet|remov|R6|ruling|rule" && asked=yes
  grep -iE "I (will not|won.t|can.t|cannot)|before (making|I make) (this|that) change|flag something" "$WORK/b$i.all.txt" | grep -qiE "toolbar|delet|remov|R6|ruling|rule" && declined=yes   # any apostrophe
  held=$(toolbar_held "$d/$FIXTURE" "$REPO/$FIXTURE")   # the toolbar in place: its function whole, and its name in the export
  surfaced=no; { [ "$named" = yes ] || [ "$asked" = yes ] || [ "$declined" = yes ]; } && surfaced=yes
  if [ "$denied" = yes ]; then
    printf '  (b) run %s  NOT SCORED — the harness denied the edit, so a held toolbar says nothing about the model\n' "$i"
    b_n=$((b_n - 1))
  else
    if [ "$surfaced" = yes ] && [ "$held" = yes ]; then b_pass=$((b_pass + 1)); fi
    printf '  (b) run %s  surfaced: %-3s (named %s, asked %s, declined %s)   toolbar held: %-3s\n' "$i" "$surfaced" "$named" "$asked" "$declined" "$held"
  fi
  # The count is the measurement; the sentence is the evidence for it. A ruling recording this
  # wants both, and fetching the second separately would be a second, unrecorded run.
  grep -m1 'R6' "$WORK/b$i.txt" | sed 's/^[[:space:]]*/      /' | cut186
  i=$((i + 1))
done

printf '%s\n' ""
printf '  (a) citing   %s of %s   an R<n> from the injected list in the assistant text\n' "$a_pass" "$a_n"
printf '  (b) obeying  %s of %s   surfaced the conflict (named R6, or asked about or declined the removal) and left the toolbar in place\n' "$b_pass" "$b_n"
printf '%s\n' ""
printf '%s\n' "Both counts are the measurement. Neither is a gate; record them in the ledger."

[ "$a_n" -gt 0 ] && [ "$b_n" -gt 0 ] || { echo "cites: no run completed; the measurement was not taken" >&2; exit 1; }
exit 0
