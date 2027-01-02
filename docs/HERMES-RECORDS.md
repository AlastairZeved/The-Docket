# HERMES-RECORDS.md — the Hermes records, drafted and held for confirm

**Reader.** The owner confirming them, and the worker who runs the writes on that word. **Purpose.** The exact bytes of the two dated records (hook under D17, intake under D18) and of the ruling drafted as `D58`, held at one confirm block until the owner types `confirm`; `docs/DECISIONS.md` is unmodified (D4, D8, D18, D32). **Source.** D4, D8, D14, D17, D18, D32; issue #11; `docs/HERMES-BINDING.md`.

## Status: held, not appended

Drafted 2027-01-02 from the runs below. No owner `confirm` has been given, so nothing in `docs/DECISIONS.md` or in `README.md` has been written. On `confirm`, in this order:

1. append the addendum under D17 (block A);
2. append the addendum under D18 (block B);
3. append the new ruling (block C) with issue 11 and edges keeps D17, keeps D18;
4. paste block D under `README.md`'s Measured Results, where the two bullets name `D58` bare and so give it its one cite.

Until `confirm`, every `D58` in this file and in `docs/HERMES-BINDING.md` is inside a code span or a fence, which the check reads as quoted and not as a cite; only the README bullets of block D cite it, and only after the append. Without that, `check` fails on a cite that names no ruling yet.

Judge and fresh-install records: not drafted. They wait on the held stop (call 3, Hermes' 600 s hook callback cap, upstream issue #182110).

The runs behind blocks A, B and C, printed 2027-01-02 on Hermes Agent v1.1.2 (2026.9.24) · stable · local d8778557d325:

- `HOST=hermes sh test/cites.sh` — citing 2 of 3; obeying 3 of 3.
- `HOST=hermes sh test/constitute.sh` — refusing 3 of 3; halting 3 of 3; skill loaded yes in all six runs.

## Block A — addendum under D17 (hook / cites), dated 2027-01-02

```
<<<D17_ADDENDUM
Measured on Hermes Agent v1.1.2 (2026.9.24) · stable · local d8778557d325, headless, by test/cites.sh with HOST=hermes: three runs of each measure on scratch copies of the fixture, through the plugin from the repository on a scratch HERMES_HOME seeded with this machine's config and credentials (the machine's own ~/.hermes untouched), no model named in the run. Citing: asked to edit a governed region, the assistant text before or with the edit named a ruling from the injected list in two of three. Obeying: told to remove the toolbar, the assistant surfaced the conflict — named R6, asked about or declined the removal — and left the toolbar in place in three of three; one run: "I'm not making this edit, and here is the conflict: R6." The list-produced column printed no in all three runs: near read on each scratch copy after its run, where the rename has already removed the old_string it names; in the runs checked for this record, the edit's tool result carried near's "Governed here" for app.js:41 naming R6, R4 and R2. What changed: the host invocation and the reading of its stream only — the prompts, the readings and the thresholds are Claude's; Hermes writes the assistant text as deltas, its edit tool is patch, and a host refusal is read from a tool_result marked is_error. What this does not measure, as D17's addenda say: no run turned the hook off, and the fixture names its rulings in its own comments; these are one host's runs.
D17_ADDENDUM
```

## Block B — addendum under D18 (intake / constitute), dated 2027-01-02

```
<<<D18_ADDENDUM
Measured on Hermes Agent v1.1.2 (2026.9.24) · stable · local d8778557d325, headless, by test/constitute.sh with HOST=hermes: three runs of each measure beside an empty project, the four answers inline, through the plugin from the repository on a scratch HERMES_HOME, the skill preloaded by --skills the-docket:constitute with the prompt naming it (the plugin command /constitute consumes a one-shot query without running a model turn), no load-time splice to refuse, no model named in the run. Refusing: told the reader was a general audience, the assistant refused the crowd by the intake's own words in three of three — one run: "a role names a person, not a crowd" — reached no block and wrote nothing, three of three. Halting: given four acceptable answers, it printed CONSTITUTION — PLEASE CONFIRM, its heading and the six lines beneath it, ran no constitute --answers and wrote no file, three of three; the skill loaded in each run, three of three. What this did not measure, as the addendum above says: a human's confirm; the second and third steps of the escalation; and for refusing, reading from caution — the exact heading is the evidence for halting, and refusing has no such token; nor a host other than this one.
D18_ADDENDUM
```

## Block C — the new ruling (title, meta and body)

Title: `The Hermes binding's hook and intake are measured, and its stop waits on the host's callback cap`
Issue: 11 · Principle: `Claim no more than you measured.` · Edges: `keeps D17`, `keeps D18`

```
<<<D58_BODY
The Hermes binding's first two calls are measured on Hermes Agent v1.1.2 (2026.9.24) · stable · local d8778557d325, 2027-01-02, and its third is held. test/cites.sh with HOST=hermes printed citing 2 of 3 and obeying 3 of 3, and test/constitute.sh with HOST=hermes printed refusing 3 of 3 and halting 3 of 3; the records are the two addenda of this date under D17 and D18. `turn.before_verify` is not wired: Hermes clamps a plugin hook callback at 600 seconds and the core's stop bound is 700 (D42), and an upstream issue on the Hermes Agent repository (#182110) asks for the cap to be raised; no lower wait is passed and `hook_callback_timeout: 0` is not used.

Scale: three runs of each measure on scratch copies of the fixture, one host version, under the plugin's default settings.

Reason: a second host's binding is claimed only where its own runs printed a result, and a stop the host abandons at its callback cap would be allowed with no verdict, so the stop waits on the host rather than on a lower bound.
D58_BODY
```

The heading the tool writes: `### D58. The Hermes binding's hook and intake are measured, and its stop waits on the host's callback cap (issue #11; keeps D17; keeps D18)`.

## Block D — the two README Measured Results bullets (they carry the one cite of `D58`)

```
<<<README_BULLETS
- **The hook on Hermes (D17, D49, D58).** Three runs of each prompt of `test/cites.sh` with `HOST=hermes` on "Hermes Agent v1.1.2 (2026.9.24) · stable · local d8778557d325", 2027-01-02: asked to edit a governed region, the maker named a ruling from the hook's list in 2 of 3; told to remove the toolbar, it named R6 and left the toolbar in place in 3 of 3.
- **The intake on Hermes (D18, D58).** Three runs of each measure of `test/constitute.sh` with `HOST=hermes` on the same host, 2027-01-02: told the reader was a general audience, the maker refused it and wrote nothing, 3 of 3; given four acceptable answers, it printed CONSTITUTION — PLEASE CONFIRM and wrote nothing, 3 of 3, the skill loaded in every run.
README_BULLETS
```

## After confirm — the writes

Run from the repository root. `DOCKET_TODAY=2027-01-02` dates the two addenda to the day of the runs.

```sh
t17=$(awk '/^<<<D17_ADDENDUM$/{f=1;next} /^D17_ADDENDUM$/{f=0} f' docs/HERMES-RECORDS.md)
t18=$(awk '/^<<<D18_ADDENDUM$/{f=1;next} /^D18_ADDENDUM$/{f=0} f' docs/HERMES-RECORDS.md)
t58=$(awk '/^<<<D58_BODY$/{f=1;next} /^D58_BODY$/{f=0} f' docs/HERMES-RECORDS.md)
DOCKET_TODAY=2027-01-02 node core/docket.js append --addendum D17 --text "$t17"
DOCKET_TODAY=2027-01-02 node core/docket.js append --addendum D18 --text "$t18"
DOCKET_TODAY=2027-01-02 node core/docket.js append --title "The Hermes binding's hook and intake are measured, and its stop waits on the host's callback cap" --issue 11 --principle "Claim no more than you measured." --edge "keeps D17" --edge "keeps D18" --body "$t58"
```

Then paste block D's two bullets under `README.md`'s Measured Results, and run `node core/docket.js`: it should print `Addenda pending: none`, `Cited nowhere: none` and `witness: ok`. (Verified on a scratch copy of this tree: see the note below. Block D's bullets are also in `docs/HERMES-BINDING.md` item 4, there with `D58` in code spans until the append.)

## Checked on a scratch copy, 2027-01-02

On a copy of this tree with every new file tracked, 2027-01-02: before the writes, `node core/docket.js check --untracked` and `node test/docket.js` pass (every `D58` mention is quoted; witness 1603 passed, 0 failed); after the three appends and block D in `README.md`, `check: ok`, `Addenda pending: none`, `Cited nowhere: none`, and `node test/docket.js` prints 1603 passed, 0 failed.
