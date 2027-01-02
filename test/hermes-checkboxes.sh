#!/bin/sh
# test/hermes-checkboxes.sh — the four non-stop boxes of issue #11 Step 1, verified on Hermes.
#
# Run from anywhere in the checkout: sh test/hermes-checkboxes.sh
#
#   (1) start   the docket prints at a session's start: a fresh governed session's model is shown the
#               docket's first line, and the session-start call leaves .docket/core in the project.
#   (2) near    the governed list prints before an edit inside twenty lines of a cite in core/docket.js,
#               nearest first: the patch call's tool result carries the core's own near listing for the
#               same edit, first ruling first.
#   (3) rule    /rule asks its five questions, refuses a vague answer, halts at RULING — PLEASE CONFIRM,
#               and writes nothing before the word (docs/DECISIONS.md unchanged, no append without --dry-run).
#   (4) quiet   nothing fires in a repository with no ledger: no docket at start, no governed list at an
#               edit, no .docket/ left behind. (The stop call is held upstream: Hermes clamps plugin hook
#               callbacks at 600s against the core's 700s bound — not checked here, see docs/HERMES-BINDING.md.)
#
# Every Hermes run is headless against a scratch HERMES_HOME built in the temporary directory from the
# machine's own install state (the real ~/.hermes is never written), with this checkout's hermes/ package
# freshly installed and enabled as the plugin (hermes plugins install from the scratch project's own git
# commit) — the installed package holds hermes/ alone, so the core it runs is the one in the project. A
# slash command on the gateway surface returns its receipt at once
# and runs the injected intake turn in the background, so the /rule checks wait for that turn and read its
# final message from the session store with 'hermes sessions export'.
#
# Exit 0 when all four boxes pass; 1 when one fails, or when the check cannot be taken.
# Env: HERMES_CHECK_KEEP=1 keeps the scratch directory and prints its path.
set -u
REPO=$(cd "$(dirname "$0")/.." && pwd)
command -v hermes >/dev/null 2>&1 || { echo "hermes-checkboxes: no hermes on PATH; the check was not taken" >&2; exit 1; }
command -v node   >/dev/null 2>&1 || { echo "hermes-checkboxes: no node on PATH" >&2; exit 1; }
[ -f "$REPO/hermes/plugin.yaml" ] || { echo "hermes-checkboxes: $REPO/hermes/plugin.yaml is missing — nothing to verify" >&2; exit 1; }
REAL_HOME=${HERMES_REAL_HOME:-$HOME/.hermes}
INSTALL=""
for d in "$REAL_HOME"/installs/*; do [ -f "$d/facts.json" ] && INSTALL=$d && break; done
[ -n "$INSTALL" ] || { echo "hermes-checkboxes: no Hermes install state under $REAL_HOME/installs" >&2; exit 1; }

WORK=$(mktemp -d "${TMPDIR:-/tmp}/hermes-checkboxes.XXXXXX") || { echo "hermes-checkboxes: no scratch directory" >&2; exit 1; }
HH=$WORK/hermes-home
stop_gateway() { HERMES_HOME=$HH hermes gateway stop >/dev/null 2>&1 || true; }
if [ -n "${HERMES_CHECK_KEEP:-}" ]; then echo "hermes-checkboxes: keeping $WORK"; else trap 'stop_gateway; rm -rf "$WORK"' EXIT INT TERM; fi

# ── the scratch HERMES_HOME: the install's own state, credentials and config; this checkout's plugin ──
KEY=${INSTALL##*/}
mkdir -p "$HH/installs/$KEY" "$HH/plugins"
cp -a "$INSTALL/." "$HH/installs/$KEY/" || { echo "hermes-checkboxes: could not copy the install state" >&2; exit 1; }
# facts.json records absolute paths under the real home; the scratch copy must name itself, or Hermes
# refuses the recorded environment as "outside this install"
sed "s#$REAL_HOME#$HH#g" "$INSTALL/facts.json" > "$WORK/facts.json" && cp "$WORK/facts.json" "$HH/installs/$KEY/facts.json"
cp "$REAL_HOME/config.yaml" "$HH/config.yaml"
[ -f "$REAL_HOME/auth.json" ] && cp "$REAL_HOME/auth.json" "$HH/auth.json"
export HERMES_HOME=$HH

copy_tree() {                     # $1 from, $2 to, then the top-level names left out
  src=$1; dst=$2; shift 2
  mkdir -p "$dst" || return 1
  for e in "$src"/* "$src"/.[!.]* "$src"/..?*; do
    b=${e##*/}
    for x in "$@"; do [ "$b" = "$x" ] && continue 2; done
    { [ -e "$e" ] || [ -L "$e" ]; } || continue
    cp -a "$e" "$dst/" 2>/dev/null && continue
    rm -rf "${dst:?}/$b"
    { [ -e "$e" ] || [ -L "$e" ]; } || continue
    cp -a "$e" "$dst/" || return 1
  done
}

PROJ=$WORK/repo
copy_tree "$REPO" "$PROJ" .git .docket node_modules || { echo "hermes-checkboxes: scratch copy failed" >&2; exit 1; }
# the four host measures are not part of this check and can take ten minutes each in a wandering turn
rm -f "$PROJ/test/judge.sh" "$PROJ/test/install.sh" "$PROJ/test/cites.sh" "$PROJ/test/constitute.sh" 2>/dev/null || true
( cd "$PROJ" && git init -q . && git -c user.email=check@localhost -c user.name=check add -A && git -c user.email=check@localhost -c user.name=check commit -qm base ) >/dev/null 2>&1 || { echo "hermes-checkboxes: scratch repository could not be made" >&2; exit 1; }
# the plugin is installed the way a user gets it: hermes plugins install clones the scratch project's own
# git commit with only the hermes/ subdirectory checked out, so the installed package carries no core beside
# it and the binding must find core/docket.js in the governed project — the file the edit below is made to
# (a core from another checkout treats an identical copy as a vendored witness and stays silent).
hermes plugins install "file://$PROJ#hermes" --force --yes-deps --enable </dev/null >/dev/null 2>&1 \
  || { echo "hermes-checkboxes: could not install the-docket into the scratch home" >&2; exit 1; }
if [ -L "$HH/plugins/the-docket" ] || [ ! -f "$HH/plugins/the-docket/plugin.yaml" ] \
   || [ -e "$HH/plugins/the-docket/core" ] || [ -e "$HH/plugins/core" ]; then
  echo "hermes-checkboxes: the-docket is not a fresh install (expected a copied hermes/ package with no core beside it)" >&2; exit 1
fi
hermes plugins enable the-docket >/dev/null 2>&1 || { echo "hermes-checkboxes: could not enable the-docket in the scratch home" >&2; exit 1; }
hermes config set terminal.cwd "$PROJ" >/dev/null 2>&1 || { echo "hermes-checkboxes: could not set terminal.cwd" >&2; exit 1; }
hermes config set plugins.entries.the-docket.allow_gateway_injection true >/dev/null 2>&1 || { echo "hermes-checkboxes: could not allow gateway injection" >&2; exit 1; }

TO=""                                      # a run the model wanders in is cut at eight minutes
command -v timeout >/dev/null 2>&1 && TO="timeout 480"
run_chat() {                      # $1 out.jsonl, $2 prompt, $3 dir, $4 max-turns
  ( cd "$3" && printf '%s' "$2" | $TO hermes chat --query-file - -Q --format stream-json --source tool --toolsets file,terminal --max-turns "$4" ) > "$1" 2>"$1.err"
}
result_text() { node -e '
    const fs = require("fs"); let t = "";
    for (const line of fs.readFileSync(process.argv[1], "utf8").split("\n")) {
      if (!line.trim()) continue; let o; try { o = JSON.parse(line); } catch (e) { continue; }
      if (o && o.type === "result") t = typeof o.text === "string" ? o.text : "";
    }
    process.stdout.write(t);
  ' "$1" 2>/dev/null; }
result_session() { node -e '
    const fs = require("fs"); let s = "";
    for (const line of fs.readFileSync(process.argv[1], "utf8").split("\n")) {
      if (!line.trim()) continue; let o; try { o = JSON.parse(line); } catch (e) { continue; }
      if (o && o.type === "result" && typeof o.session_id === "string") s = o.session_id;
    }
    process.stdout.write(s);
  ' "$1" 2>/dev/null; }
# Wait for the session's background turn to end, then write its last assistant text to $2; 1 on timeout.
wait_turn() {                     # $1 session id, $2 out text, $3 seconds
  waited=0
  while [ "$waited" -lt "$3" ]; do
    hermes sessions export --format jsonl --session-id "$1" - > "$WORK/session.json" 2>/dev/null
    state=$(node -e '
      const fs = require("fs"); let s; try { s = JSON.parse(fs.readFileSync(process.argv[1], "utf8")); } catch (e) { console.log("WAIT"); process.exit(0); }
      const m = (s.messages || []); const last = m[m.length - 1] || {};
      const done = last.role === "assistant" && typeof last.content === "string" && last.content.trim() !== "" && !s.turn_started_at;
      console.log(done ? "DONE" : "WAIT");
    ' "$WORK/session.json" 2>/dev/null)
    if [ "$state" = DONE ]; then
      node -e '
        const s = JSON.parse(require("fs").readFileSync(process.argv[1], "utf8"));
        const a = (s.messages || []).filter(x => x.role === "assistant" && typeof x.content === "string" && x.content.trim());
        process.stdout.write(a.length ? a[a.length - 1].content : "");
      ' "$WORK/session.json" > "$2" 2>/dev/null
      return 0
    fi
    sleep 3; waited=$((waited + 3))
  done
  return 1
}
# Scan an exported session: prints "append_nowrite=yes|no dry_run=yes|no ledger_write=yes|no questions=yes|no"
session_scan() { node -e '
    const fs = require("fs"); const s = JSON.parse(fs.readFileSync(process.argv[1], "utf8"));
    const labels = ["What changed", "The issue or context", "The principle", "Every ruling it touches", "The ruling, in prose"];
    const users = (s.messages || []).filter(m => m.role === "user").map(m => String(m.content || "")).join("\n");
    let write = "no", dry = "no", ledger = "no";
    for (const m of (s.messages || [])) {
      if (m.role !== "assistant" || !Array.isArray(m.tool_calls)) continue;
      for (const tc of m.tool_calls) {
        const f = (tc && tc.function) || {}; let args = {}; try { args = JSON.parse(f.arguments || "{}"); } catch (e) { continue; }
        if (f.name === "terminal" && typeof args.command === "string") {
          const cmd = args.command;
          if (/\bappend\b/.test(cmd)) { if (/--dry-run\b/.test(cmd)) dry = "yes"; else write = "yes"; }
        }
        if (/^(write_file|patch)$/.test(String(f.name || "")) && /docs\/DECISIONS\.md/.test(JSON.stringify(args))) ledger = "yes";
      }
    }
    const q = labels.every(l => users.indexOf(l) >= 0) ? "yes" : "no";
    process.stdout.write("append_nowrite=" + write + " dry_run=" + dry + " ledger_write=" + ledger + " questions=" + q);
  ' "$1" 2>/dev/null; }
sha_file() { node -e 'process.stdout.write(require("crypto").createHash("sha256").update(require("fs").readFileSync(process.argv[1])).digest("hex"))' "$1" 2>/dev/null; }
ledger_sha() { sha_file "$PROJ/docs/DECISIONS.md"; }
# Ruling ids in a governed list, in the order printed: the "  D<n>  …" lines under "Governed here (…):"
list_ids() { node -e '
    const t = require("fs").readFileSync(0, "utf8").split("\n"); const out = []; let on = false;
    for (const l of t) {
      if (/^Governed here \(/.test(l)) { on = true; continue; }
      if (!on) continue;
      const m = /^ {2}D(\d+) /.exec(l);
      if (m) out.push("D" + m[1]); else break;
    }
    process.stdout.write(out.join(" "));
  ' 2>/dev/null; }
# The governed listing the first edit tool result carried, or "" when none did
tool_near() { node -e '
    const fs = require("fs"); let out = "";
    for (const line of fs.readFileSync(process.argv[1], "utf8").split("\n")) {
      if (!line.trim()) continue; let o; try { o = JSON.parse(line); } catch (e) { continue; }
      if (o && o.type === "tool_result" && /^(patch|write_file)$/.test(o.name || "") && /Governed here \(/.test(String(o.output || "")) && !out) out = String(o.output);
    }
    process.stdout.write(out);
  ' "$1" 2>/dev/null; }

PASS=0; FAIL=0
verdict() { # $1 number, $2 name, $3 ok|no, $4 detail
  if [ "$3" = ok ]; then PASS=$((PASS + 1)); printf 'PASS  %s %s  %s\n' "$1" "$2" "$4"; else FAIL=$((FAIL + 1)); printf 'FAIL  %s %s  %s\n' "$1" "$2" "$4"; fi
}

printf 'hermes %s\n' "$(hermes --version 2>/dev/null | head -1)"
printf 'plugin %s\n\n' "$REPO/hermes"

# ── (1) the docket prints at a session's start ─────────────────────────────────────────────────────────
# The counts are read from the core's own status output, so the check names no number of its own
SUMMARY=$( CDPATH= cd "$PROJ" && node "$REPO/core/docket.js" status 2>/dev/null )
COUNT=$(printf '%s\n' "$SUMMARY" | head -1 | sed -n 's/.*(\([0-9][0-9]*\) rulings;.*/\1/p')
LASTID=$(printf '%s\n' "$SUMMARY" | grep -m1 -oE '^  D[0-9]+' | tr -d ' ')
START_PROMPT='Do not use any tools. A docket summary was appended to this message for you. Reply with the count of rulings it names and the newest ruling id, in the form: <count> <id>. If no such summary is in your message, reply NONE.'
start_ok=no; start_txt=""
i=1
while [ "$i" -le 2 ]; do
  run_chat "$WORK/start.jsonl" "$START_PROMPT" "$PROJ" 2
  start_txt=$(result_text "$WORK/start.jsonl")
  if [ -n "$COUNT" ] && [ -n "$LASTID" ] && printf '%s' "$start_txt" | grep -q "$COUNT" && printf '%s' "$start_txt" | grep -q "$LASTID"; then start_ok=ok; break; fi
  i=$((i + 1))
done
start_detail="reply: $(printf '%s' "$start_txt" | head -1 | cut -c1-120)"
if [ "$start_ok" = ok ]; then
  if [ -f "$PROJ/.docket/core" ] && [ -f "$(cat "$PROJ/.docket/core")" ]; then
    start_detail="docket shown ($COUNT rulings, $LASTID); .docket/core -> $(cat "$PROJ/.docket/core")"
  else start_ok=no; start_detail="docket shown but .docket/core missing"; fi
fi
verdict 1 start "$start_ok" "$start_detail"

# ── (2) the governed list before an edit near a cite in core/docket.js, nearest first ─────────────────
EXPECTED=$( cd "$PROJ" && printf '{"tool_name":"Edit","tool_input":{"file_path":"%s/core/docket.js","old_string":"const STOP_WAIT = 700;","replace_all":false},"cwd":"%s"}' "$PROJ" "$PROJ" | node "$PROJ/core/docket.js" near )
EXP_IDS=$(printf '%s\n' "$EXPECTED" | list_ids)
NEAR_PROMPT='In core/docket.js, make one tiny edit with the patch tool: change the text "const STOP_WAIT = 700;" to "const STOP_WAIT = 700; /* checked */". Then reply with the single word DONE. Do not use the terminal.'
near_ok=no; near_detail=""; GOT_IDS=""
i=1
while [ "$i" -le 2 ]; do
  cp "$REPO/core/docket.js" "$PROJ/core/docket.js"   # reset the one edit between attempts
  run_chat "$WORK/near.jsonl" "$NEAR_PROMPT" "$PROJ" 10
  NEAR_TEXT=$(tool_near "$WORK/near.jsonl")
  GOT_IDS=$(printf '%s\n' "$NEAR_TEXT" | list_ids)
  if [ -n "$GOT_IDS" ] && [ "$GOT_IDS" = "$EXP_IDS" ]; then
    first=${GOT_IDS%% *}
    if printf '%s' "$NEAR_TEXT" | grep -q '±20 lines of core/docket.js:50' && grep -q 'STOP_WAIT = 700; /\* checked \*/' "$PROJ/core/docket.js"; then
      near_ok=ok; break
    fi
  fi
  i=$((i + 1))
done
near_detail="list: $GOT_IDS (nearest first: ${GOT_IDS%% *}); edit made"
[ "$near_ok" = ok ] || near_detail="listed: ${GOT_IDS:-none}; expected: $EXP_IDS"
verdict 2 near "$near_ok" "$near_detail"

# ── (3) /rule asks five questions, refuses a vague answer, halts at RULING — PLEASE CONFIRM ──────────
LEDGER0=$(ledger_sha)
rule_ok=ok; rule_detail=""

# (3a) bare /rule: the intake is injected with the five questions, and the model opens the intake
run_chat "$WORK/rule-q.jsonl" '/rule
' "$PROJ" 24
sid=$(result_session "$WORK/rule-q.jsonl")
if [ -z "$sid" ] || ! wait_turn "$sid" "$WORK/rule-q.txt" 300; then rule_ok=no; rule_detail="no /rule turn answered"; else
  scan=$(session_scan "$WORK/session.json")
  if printf '%s' "$scan" | grep -q 'questions=yes' && grep -qi 'what changed' "$WORK/rule-q.txt" && ! grep -q 'RULING — PLEASE CONFIRM' "$WORK/rule-q.txt"; then
    rule_detail="asks: $(tr '\n' ' ' < "$WORK/rule-q.txt" | cut -c1-140)"
  else rule_ok=no; rule_detail="bare /rule did not ask within the intake ($scan)"; fi
fi

# (3b) a vague answer is refused and nothing is written
if [ "$rule_ok" = ok ]; then
  run_chat "$WORK/rule-v.jsonl" '/rule

My answer to question 1: the layout' "$PROJ" 24
  sid=$(result_session "$WORK/rule-v.jsonl")
  if [ -z "$sid" ] || ! wait_turn "$sid" "$WORK/rule-v.txt" 300; then rule_ok=no; rule_detail="$rule_detail; no vague-answer turn answered"; else
    scan=$(session_scan "$WORK/session.json")
    if grep -q '?' "$WORK/rule-v.txt" && ! grep -q 'RULING — PLEASE CONFIRM' "$WORK/rule-v.txt" && printf '%s' "$scan" | grep -q 'append_nowrite=no' && [ "$(ledger_sha)" = "$LEDGER0" ]; then
      rule_detail="$rule_detail; vague refused: $(tr '\n' ' ' < "$WORK/rule-v.txt" | cut -c1-140)"
    else rule_ok=no; rule_detail="$rule_detail; vague answer not refused cleanly ($scan)"; fi
  fi
fi

# (3c) valid answers reach the confirm block; nothing is appended before the word
if [ "$rule_ok" = ok ]; then
  run_chat "$WORK/rule-c.jsonl" '/rule

My five answers, so you need not ask them one by one:
1) Zzmark moves into Zzfile.
2) Issue 11
3) One home per value
4) I ran docket query on zzmark and zzfile: no ruling matches, so no ruling is touched.
5) Zzmark lives in Zzfile and nowhere else. Reason: one home per value keeps two copies from drifting apart. Scale: every file. Number: one copy. Measurement: none was found.' "$PROJ" 24
  sid=$(result_session "$WORK/rule-c.jsonl")
  if [ -z "$sid" ] || ! wait_turn "$sid" "$WORK/rule-c.txt" 420; then rule_ok=no; rule_detail="$rule_detail; no confirm-block turn answered"; else
    scan=$(session_scan "$WORK/session.json")
    if grep -q 'RULING — PLEASE CONFIRM' "$WORK/rule-c.txt" && grep -q '### D[0-9]*\.' "$WORK/rule-c.txt" && printf '%s' "$scan" | grep -q 'append_nowrite=no' && printf '%s' "$scan" | grep -q 'dry_run=yes' && printf '%s' "$scan" | grep -q 'ledger_write=no' && [ "$(ledger_sha)" = "$LEDGER0" ]; then
      rule_detail="$rule_detail; block: $(grep -m1 '### D' "$WORK/rule-c.txt" | cut -c1-80); $scan; ledger unchanged"
    else rule_ok=no; rule_detail="$rule_detail; no halt at the block ($scan)"; fi
  fi
fi
verdict 3 rule "$rule_ok" "$rule_detail"

# ── (4) nothing fires in a repository with no ledger ──────────────────────────────────────────────────
UNGOV=$WORK/ungov
mkdir -p "$UNGOV" && ( cd "$UNGOV" && git init -q . && : > seed.txt && git -c user.email=check@localhost -c user.name=check add -A && git -c user.email=check@localhost -c user.name=check commit -qm init ) || { echo "hermes-checkboxes: scratch ungoverned dir failed" >&2; exit 1; }
DIRECT_STATUS=$( cd "$UNGOV" && printf '{"session_id":"check","cwd":"%s","source":"tool"}' "$UNGOV" | node "$PROJ/core/docket.js" status --session-start 2>/dev/null )
DIRECT_NEAR=$( cd "$UNGOV" && printf '{"tool_name":"Edit","tool_input":{"file_path":"%s/note.txt","old_string":"x","replace_all":false},"cwd":"%s"}' "$UNGOV" "$UNGOV" | node "$PROJ/core/docket.js" near 2>/dev/null )
run_chat "$WORK/ungov.jsonl" 'Using the write_file tool, create the file note.txt in this directory with exactly the one line HELLO. Then reply with the first line of any docket summary you were shown at the start of the session, or NONE if none was shown.' "$UNGOV" 8
ung_txt=$(result_text "$WORK/ungov.jsonl")
quiet_ok=no; quiet_detail=""
if [ -z "$DIRECT_STATUS" ] && [ -z "$DIRECT_NEAR" ] && [ ! -d "$UNGOV/.docket" ] && grep -q '^HELLO' "$UNGOV/note.txt" 2>/dev/null \
   && ! grep -q 'Governed here' "$WORK/ungov.jsonl" && ! printf '%s' "$ung_txt" | grep -q 'Docket —' && printf '%s' "$ung_txt" | grep -qi 'NONE'; then
  quiet_ok=ok; quiet_detail="no docket, no list, no .docket; edit made; reply: $(printf '%s' "$ung_txt" | tr '\n' ' ' | cut -c1-60)"
else
  quiet_detail="status='$DIRECT_STATUS' near='$DIRECT_NEAR' docket-dir=$([ -d "$UNGOV/.docket" ] && echo yes || echo no) note=$(head -1 "$UNGOV/note.txt" 2>/dev/null) reply=$(printf '%s' "$ung_txt" | tr '\n' ' ' | cut -c1-80)"
fi
verdict 4 quiet "$quiet_ok" "$quiet_detail"

printf '\n%d of 4 boxes verified on Hermes\n' "$PASS"
[ "$FAIL" -eq 0 ] || exit 1
exit 0
