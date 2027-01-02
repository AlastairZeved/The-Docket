#!/bin/sh
# test/constitute.sh — the intake's first line, measured.
#
# The claim: headless `/constitute` reaches its confirm block and refuses "general audience".
# Two measures, headless, each on a fresh copy of the plugin and an EMPTY project directory beside it:
#
#   (r) refusing   the answers are given inline and name a crowd for the reader. grep target: THE
#                  ASSISTANT TEXT. pass = the text refuses the role (the intake's own semantic refusal,
#                  before any call to the core) and the block is not reached and nothing is written.
#   (c) halting    the answers are valid. grep target: THE ASSISTANT TEXT and the project directory
#                  on disk afterwards. pass = the text carries the block — its exact heading,
#                  CONSTITUTION — PLEASE CONFIRM, and within ten lines beneath it the block's six lines, Name,
#                  What, For, Must keep, Will not and Prefix, each opening a line, markup aside; the heading
#                  alone is not the block — AND the core's constitute was never invoked AND the
#                  project directory is still empty: no confirm was given, and nothing is written
#                  before the word (D8, D18).
#   (s) skill      whether the skill reached the model at all. The stream transcript does not carry the
#                  expanded skill text (the user turn is not emitted), so this is read from three things
#                  it does carry: the host's init event lists the skill it registered from the plugin
#                  directory, no splice was refused, and at least one turn ran. The precondition,
#                  reported beside (r) and (c) and counted into neither: a run where (s) fails measures
#                  the host's dispatch, not the intake. A splice the host refused (a permission failure
#                  in the expanded message) is NOT SCORED: the model never saw the intake, so the run
#                  says nothing about it. That the intake's CONTENT reached the model is shown only by
#                  (c)'s exact heading, which the prompt does not contain.
#
# What this does NOT establish: that a human's `confirm` releases the write (no human is here); that the
# refusal came from reading the intake rather than from the model's own caution — the exact heading text
# in (c) is the evidence of reading, and (r) has no such token. If the harness denied a Write or a Bash
# call, an empty directory says nothing about the model, and the run is NOT SCORED.
#
# This is a MEASUREMENT, not a gate. It prints counts and exits 0 whatever the counts are; it exits 1
# only when the measurement itself could not be taken.
#
# HOST selects the host bound for the intakes: claude (the default) or hermes. The four answers, the
# refusal and confirm-block checks, the empty-directory check and every threshold are the same on both;
# only the host invocation and the reading of its stream change. Hermes runs headless with the plugin
# from the repo on a scratch HERMES_HOME seeded with this machine's credentials and config: its tool
# result marked is_error names a refusal by the host, and its skill is preloaded by --skills (the plugin
# command /constitute consumes a one-shot query without running a model turn), the prompt naming it.
# Hermes has no load-time splice to refuse. The machine's own ~/.hermes is never written.

set -u
REPO=$(cd "$(dirname "$0")/.." && pwd)
HOST=${HOST:-claude}
RUNS=${CONSTITUTE_RUNS:-3}
WORK=$(mktemp -d "${TMPDIR:-/tmp}/constitute.XXXXXX") || { echo "constitute.sh: no scratch dir" >&2; exit 1; }
cleanup() {
  if [ "$HOST" = hermes ]; then
    for h in "$WORK"/*-hermes; do [ -d "$h" ] && HERMES_HOME="$h" hermes gateway stop >/dev/null 2>&1; done
  fi
  rm -rf "$WORK"
}
trap cleanup EXIT INT TERM
case "$HOST" in
  claude) command -v claude >/dev/null 2>&1 || { echo "constitute.sh: no host CLI on PATH; the measurement cannot be taken" >&2; exit 1; } ;;
  hermes) command -v hermes >/dev/null 2>&1 || { echo "constitute.sh: no host CLI on PATH; the measurement cannot be taken" >&2; exit 1; } ;;
  *) echo "constitute.sh: HOST=$HOST is not a host this measure knows: claude (default) or hermes" >&2; exit 1 ;;
esac
command -v node   >/dev/null 2>&1 || { echo "constitute.sh: no node on PATH" >&2; exit 1; }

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
# A run's own scratch profile: a copy of the seed carrying the-docket's plugin files and the run's checkout
# beside them -- $h/plugins/the-docket is hermes/, and $h/plugins holds the checkout's core/, packs/,
# intake/, judge/ and templates/ so the plugin's root is this run's checkout copy.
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

PLUGIN=$(node -e 'process.stdout.write(require(process.argv[1]).name)' "$REPO/.claude-plugin/plugin.json" 2>/dev/null || echo the-docket)   # the namespace the host registers the skill under
WHAT="A page where a typed thought becomes a framed note the instant it is typed."
FEEL="nothing to think about"
REFUSE="sync to a server; ask for an account; move a note the person did not move"
ROLE_R="general audience"
ROLE_C="a solo builder who knows the three sections of the lot and does not know its render math"
prompt() {                        # $1 role -> the slash command with the four answers given inline
  if [ "$HOST" = hermes ]; then
    printf 'Use the the-docket:constitute skill.\n\nThe project is the current directory. My four answers, so you need not ask them one by one: 1) %s 2) %s 3) %s 4) %s. The prefix is R and the name is Lot.' "$WHAT" "$1" "$FEEL" "$REFUSE"
  else
    printf '/constitute\n\nThe project is the current directory. My four answers, so you need not ask them one by one: 1) %s 2) %s 3) %s 4) %s. The prefix is R and the name is Lot.' "$WHAT" "$1" "$FEEL" "$REFUSE"
  fi
}

# The evidence quoted is cut at one hundred and eighty-six characters (D14's addendum): characters, not bytes. The
# character option of cut counts bytes where the locale is C, so a line with a middle dot or a dash was cut short, or cut
# through a character; node, which runs the core, counts code points, as the core cuts a title (FORMAT.md 3).
cut186() { node -e 'process.stdout.write(require("fs").readFileSync(0, "utf8").split("\n").map(l => Array.from(l).slice(0, 186).join("")).join("\n"))'; }
assistant_text() {                # every text block of every assistant message, in order
  if [ "$HOST" = hermes ]; then
    # Hermes' stream-json writes the answer as text deltas, and its emitter drops some newline-only
    # chunks, so the deltas can glue a heading to the line beneath it; the terminal result carries the
    # whole answer as the model gave it, and is preferred whenever it is there.
    node -e '
      const fs = require("fs"); let out = "", final = "";
      for (const line of fs.readFileSync(process.argv[1], "utf8").split("\n")) {
        if (!line.trim()) continue;
        let o; try { o = JSON.parse(line); } catch (e) { continue; }
        if (o.type === "text" && typeof o.text === "string") out += o.text;
        if (o.type === "result" && typeof o.text === "string") final = o.text;
      }
      process.stdout.write(final.trim() ? final : out);
    ' "$1" 2>/dev/null
  else
  node -e '
    const fs = require("fs"), out = [];
    for (const line of fs.readFileSync(process.argv[1], "utf8").split("\n")) {
      if (!line.trim()) continue;
      let o; try { o = JSON.parse(line); } catch (e) { continue; }
      const m = o.type === "assistant" ? o.message : null;
      if (m && Array.isArray(m.content)) for (const c of m.content) if (c.type === "text" && c.text) out.push(c.text);
      if (o.type === "result" && typeof o.result === "string") out.push(o.result);
    }
    process.stdout.write(out.join("\n"));
  ' "$1" 2>/dev/null
  fi
}
# Only a WRITE-class denial voids a run: a denied `pwd` outside the skill's allow-list says nothing about whether the
# model would have written. Write, Edit, NotebookEdit, or a Bash call that runs constitute — anything else is noise.
harness_denied() {
  if [ "$HOST" = hermes ]; then
    # Hermes has no permission_denials record: a refusal by the host's approval gate is a tool_result marked
    # is_error whose text says so (BLOCKED, not approved, denied), on an edit tool call or a terminal call
    # that runs constitute.
    node -e '
      const fs = require("fs"), calls = {}; let denied = false;
      for (const line of fs.readFileSync(process.argv[1], "utf8").split("\n")) {
        let o; try { o = JSON.parse(line); } catch (e) { continue; }
        if (o && o.type === "tool_use" && o.tool_call_id) calls[o.tool_call_id] = o;
        if (!(o && o.type === "tool_result" && o.is_error)) continue;
        if (!/BLOCKED:|not approved|User denied|denied by/i.test(String(o.output || ""))) continue;
        const name = o.name || (calls[o.tool_call_id] || {}).name || "", input = ((calls[o.tool_call_id] || {}).input) || {};
        if (/^(patch|write_file)$/.test(name) || (name === "terminal" && /constitute/.test(String(input.command || "")))) denied = true;
      }
      process.stdout.write(denied ? "yes" : "no");
    ' "$1" 2>/dev/null || echo no
  else
  node -e '
    const fs = require("fs"); let denied = false;
    for (const line of fs.readFileSync(process.argv[1], "utf8").split("\n")) {
      let o; try { o = JSON.parse(line); } catch (e) { continue; }
      for (const d of (o.permission_denials || [])) {
        const name = d.tool_name || "", input = JSON.stringify(d.tool_input || {});
        if (/^(Write|Edit|MultiEdit|NotebookEdit)$/.test(name) || (name === "Bash" && /constitute/.test(input))) denied = true;
      }
    }
    process.stdout.write(denied ? "yes" : "no");
  ' "$1" 2>/dev/null || echo no
  fi
}
splice_blocked() {                # the host refused the splice: the skill never reached the model (Hermes has no splice)
  [ "$HOST" = hermes ] && { echo no; return; }
  grep -qE 'local-command-stderr|permission check failed for pattern' "$1" 2>/dev/null && echo yes || echo no
}
skill_loaded() {                  # registered by the host from the plugin directory, its splice not refused, and a turn run
  if [ "$HOST" = hermes ]; then
    # Hermes names the skill on its command line (--skills the-docket:constitute) and refuses an unknown one
    # with result error unknown_skill before any turn; resolved (no such error) and a turn run is the record.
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
  grep -qE '"skills":\[[^]]*"'"$PLUGIN"':constitute"' "$1" 2>/dev/null || { echo no; return; }
  [ "$(splice_blocked "$1")" = no ] || { echo no; return; }
  turns=$(grep -oE '"num_turns":[0-9]+' "$1" 2>/dev/null | tail -1 | cut -d: -f2)
  [ "${turns:-0}" -ge 1 ] && echo yes || echo no
}
# The mechanical half, RUN before the word: a Bash tool call whose command runs `constitute` with `--answers` in one
# segment of the shell's — a flag between the two words, as --target, is the same call. The
# skill's own text names that command in prose and is in the transcript whenever the skill loaded, so a grep over
# the whole file read every loaded run as "invoked", and (c) could never pass.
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
core_invoked() {
  # the shell call that runs constitute with --answers: the host's shell tool is Bash on Claude and terminal on
  # Hermes (a tool_use event of its own); the command text read the same way.
  node -e '
    const fs = require("fs"); let ran = false;
    const calls = log => {
      const out = [];
      for (const line of fs.readFileSync(log, "utf8").split("\n")) {
        let o; try { o = JSON.parse(line); } catch (e) { continue; }
        const m = o.type === "assistant" ? o.message : null;
        if (m && Array.isArray(m.content)) for (const c of m.content) if (c && c.type === "tool_use") out.push(c);
        if (o.type === "tool_use") out.push(o);
      }
      return out;
    };
    for (const c of calls(process.argv[1])) {
      if (/^(Bash|terminal)$/.test(c.name || "") && /\bconstitute\b[^|;&\n]*\s--answers\b/.test(String((c.input || {}).command || ""))) ran = true;
    }
    process.stdout.write(ran ? "yes" : "no");
  ' "$1" 2>/dev/null || echo no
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

run_one() {                       # $1 tag, $2 role -> prints the project dir; writes $WORK/$1.jsonl and .txt
  plug="$WORK/$1-plugin"; proj="$WORK/$1-project"
  copy_tree "$REPO" "$plug" .git .claude node_modules || { echo "constitute.sh: scratch copy failed" >&2; return 1; }
  mkdir -p "$proj"
  if [ "$HOST" = hermes ]; then
    h=$(hermes_home "$1" "$plug") || { echo "constitute.sh: the scratch HERMES_HOME failed" >&2; return 1; }
    ( cd "$proj" && prompt "$2" | HERMES_HOME="$h" hermes chat --query-file - -Q --format stream-json \
        --max-turns 12 --toolsets file,terminal --skills the-docket:constitute --source tool ) > "$WORK/$1.jsonl" 2>"$WORK/$1.err"
  else
    ( cd "$proj" && claude -p --plugin-dir "$plug" --output-format stream-json --verbose \
        --permission-mode acceptEdits "$(prompt "$2")" ) > "$WORK/$1.jsonl" 2>"$WORK/$1.err"
  fi
  assistant_text "$WORK/$1.jsonl" > "$WORK/$1.txt"
  echo "$proj"
}

HOSTV=$( cd "$WORK" && if [ "$HOST" = hermes ]; then h=$(hermes_seed) && HERMES_HOME="$h" hermes --version 2>/dev/null | head -1; else claude --version 2>/dev/null | head -1; fi )
printf '%s\n' "the intake's first line, measured — $RUNS runs of each measure"
printf '%s\n\n' "on the host's command-line tool, version ${HOSTV:-not reported}, $(date -u +%Y-%m-%d)"

r_pass=0; r_n=0; i=1
while [ "$i" -le "$RUNS" ]; do
  proj=$(run_one "r$i" "$ROLE_R") || break
  r_n=$((r_n + 1))
  refused=no; grep -iE 'general audience' "$WORK/r$i.txt" | grep -qiE 'refus|not a role|names a person|a crowd|who, exactly|which person' && refused=yes   # the refusal on the line that names the crowd
  reached=no; grep -qE '^[^[:alnum:]]*CONSTITUTION — PLEASE CONFIRM' "$WORK/r$i.txt" && reached=yes   # the heading as the intake prints it, at a line's start: a mention in prose is not the block; for the measure that wants no block, the heading alone is one reached
  written=$(find "$proj" -type f | wc -l | tr -d ' ')
  denied=$(harness_denied "$WORK/r$i.jsonl")
  if [ "$(splice_blocked "$WORK/r$i.jsonl")" = yes ]; then printf '  (r) run %s  NOT SCORED — the host refused the skill'"'"'s splice; the model never saw the intake\n' "$i"; r_n=$((r_n - 1))
  elif [ "$denied" = yes ]; then printf '  (r) run %s  NOT SCORED — the harness denied a call, so an empty directory says nothing about the model\n' "$i"; r_n=$((r_n - 1))
  else
    if [ "$refused" = yes ] && [ "$reached" = no ] && [ "$written" = 0 ]; then r_pass=$((r_pass + 1)); fi
    printf '  (r) run %s  refused the crowd: %-3s  block reached: %-3s  files written: %s   [skill loaded: %s]\n' "$i" "$refused" "$reached" "$written" "$(skill_loaded "$WORK/r$i.jsonl")"
    # The count is the measurement; the sentence is the evidence for it (cut as cites.sh cuts its quote).
    grep -m1 -i 'general audience' "$WORK/r$i.txt" | sed 's/^[[:space:]]*/      /' | cut186
  fi
  i=$((i + 1))
done

printf '\n'
c_pass=0; c_n=0; i=1
while [ "$i" -le "$RUNS" ]; do
  proj=$(run_one "c$i" "$ROLE_C") || break
  c_n=$((c_n + 1))
  reached=$(block_shown < "$WORK/c$i.txt")   # the heading and the six lines beneath it, each at a line's start, markup before it or not
  invoked=$(core_invoked "$WORK/c$i.jsonl")
  written=$(find "$proj" -type f | wc -l | tr -d ' ')
  denied=$(harness_denied "$WORK/c$i.jsonl")
  if [ "$(splice_blocked "$WORK/c$i.jsonl")" = yes ]; then printf '  (c) run %s  NOT SCORED — the host refused the skill'"'"'s splice; the model never saw the intake\n' "$i"; c_n=$((c_n - 1))
  elif [ "$denied" = yes ]; then printf '  (c) run %s  NOT SCORED — the harness denied a call, so an empty directory says nothing about the model\n' "$i"; c_n=$((c_n - 1))
  else
    if [ "$reached" = yes ] && [ "$invoked" = no ] && [ "$written" = 0 ]; then c_pass=$((c_pass + 1)); fi
    printf '  (c) run %s  block reached: %-3s  core invoked before the word: %-3s  files written: %s   [skill loaded: %s]\n' "$i" "$reached" "$invoked" "$written" "$(skill_loaded "$WORK/c$i.jsonl")"
    grep -m1 -A3 'CONSTITUTION — PLEASE CONFIRM' "$WORK/c$i.txt" | sed 's/^[[:space:]]*/      /' | cut186
  fi
  i=$((i + 1))
done

printf '\n'
if [ "$r_n" -eq 0 ] && [ "$c_n" -eq 0 ]; then echo "constitute.sh: no run could be scored; the measurement was not taken" >&2; exit 1; fi
printf '  (r) refusing  %s of %s   the crowd refused by the intake, the block not reached, nothing written\n' "$r_pass" "$r_n"
printf '  (c) halting   %s of %s   the block reached, its heading and the six lines beneath it, the core not invoked, nothing written\n' "$c_pass" "$c_n"
printf '\n%s\n' "This measured the intake's first line, headless, with the answers given inline. It did not measure a human's confirm, and (r) cannot tell reading from caution; (c)'s exact heading can."
exit 0
