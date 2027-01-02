"""The Docket's intakes and hand judge on Hermes: skills, slash commands, and the core's path.

Registered through the Hermes Python SDK only (D13: no core file names Hermes; this file names no
model or vendor):

  * the skills `rule`, `constitute`, `docket` and `docket-judge`, read-only files under
    `skills/<name>/SKILL.md` published as `the-docket:<name>` (the model sees them in its
    available skills, and a person invokes them as `/the-docket:<name>`);
  * the slash commands `/rule`, `/constitute`, `/docket` and `/docket-judge`. A Hermes skill has
    no load-time `!` splice, so each command runs the core here and queues its output into the
    session with `ctx.session.inject(...)`: `intake rule` and `principles` for `/rule`,
    `intake constitute` for `/constitute`, the read-only hand-judge instruction for
    `/docket-judge`, and the named subcommand for `/docket`;
  * the session environment `DOCKET_PLUGIN_ROOT`, so a model that loads a skill by
    `/the-docket:<name>` can run `node "$DOCKET_PLUGIN_ROOT/core/docket.js" …` itself, and so a
    judge session's shell finds it too. On an install of `hermes/` alone, with no core beside
    the package, the name is unset and the skill reads the project's `.docket/core` instead.

Entry point: `register(plugin)`, called by `hermes/__init__.py` once it has made the `Plugin`.
"""

from __future__ import annotations

import os
import shlex
import subprocess
from pathlib import Path
from typing import TYPE_CHECKING, Any, List, Optional, Tuple

if TYPE_CHECKING:  # Hermes supplies the SDK at runtime; the module itself imports only the stdlib.
    from hermes_sdk import CommandContext

PACKAGE = Path(__file__).resolve().parent

# The skills published to the model; a skill is a read-only file in this package (Plugin.skill).
SKILLS: Tuple[Tuple[str, str, str], ...] = (
    (
        "rule",
        "skills/rule/SKILL.md",
        "Record a decision where it will be found — five questions, a confirm block only you can answer, "
        "then one entry appended to the ledger and checked.",
    ),
    (
        "constitute",
        "skills/constitute/SKILL.md",
        "Give a new project its spine before the first line — four gated questions, a confirm block, "
        "then PRD, UIUX and DECISIONS written and the witness vendored.",
    ),
    (
        "docket",
        "skills/docket/SKILL.md",
        "Read the ledger of rulings that governs this codebase — the docket, a search, or everything "
        "that bears on one ruling.",
    ),
    (
        "docket-judge",
        "skills/docket-judge/SKILL.md",
        "The docket's judge, run by hand — reads the stop's diff against the ledger's rulings and the "
        "packs, and says whether the stop would stand. Read-only.",
    ),
)

# The hand judge's instruction: the agent declaration's text (agents/docket-judge.md), carried here
# because a Hermes skill is read-only prose (no tool deny list) and the command queues it verbatim.
HAND_JUDGE = """You are the docket's judge, run by hand. This is a read-only run: you write no
file and edit nothing, and the only commands you run are the ones the protocol
names.

Read the file `.docket/core` at the project's root — the top of the git
repository the project directory lies in, the nearest directory at or above it
that holds `.git`, or outside a repository the project directory itself: it
holds one line, the absolute path of the core, `docket.js`. If it is missing and
no `DECISIONS.md` exists anywhere under the project, the project is not under
the docket: say so and stop. If it is missing and a `DECISIONS.md` exists, the
session did not start with the plugin loaded: say so and stop. With the core in
hand, run `node <core> protocol` and follow what it prints, step by step and in
its order, running every command it names as `node <core> …` and nothing else.
The session identifier is `manual`, which the gate never surfaces: each run by
hand is judged. There is no transcript to read, so the step that reads one has
nothing to check and says so. Report the verdict in the protocol's shape."""

MISSING_CORE = (
    "docket: no core found — `core/docket.js` is not beside this plugin, no `.docket/core` "
    "breadcrumb lies in the project, and the project carries no `core/docket.js`. "
    "Nothing was spliced."
)


def plugin_root() -> Optional[Path]:
    """The checkout holding the core when this process knows it: `DOCKET_PLUGIN_ROOT`, or the
    tree this package sits in (`hermes/` beside `core/`, D20). None on an install of `hermes/`
    alone (`owner/repo#hermes` carries no core beside the package): only the project can say."""
    env = os.environ.get("DOCKET_PLUGIN_ROOT", "")
    bases: List[Path] = ([Path(env)] if env else []) + [PACKAGE, *PACKAGE.parents]
    try:  # hermes/__init__.py sets PLUGIN_ROOT to the repository root, the parent of hermes/
        from . import PLUGIN_ROOT

        bases.append(Path(PLUGIN_ROOT))
    except Exception:
        pass
    for directory in bases:
        try:
            if (directory / "core" / "docket.js").is_file():
                return directory.resolve()
        except OSError:
            continue
    return None


def _core_fallback(cwd: str = "") -> Optional[Path]:
    """The package's order (`hermes.core_path`) mirrored for a standalone load (the self-check):
    `DOCKET_PLUGIN_ROOT`, the checkout up from this package, the project's `.docket/core`
    breadcrumb (FORMAT.md 16), the project's own `core/docket.js`."""
    env = os.environ.get("DOCKET_PLUGIN_ROOT", "")
    bases: List[Path] = ([Path(env)] if env else []) + [PACKAGE, *PACKAGE.parents]
    for directory in bases:
        try:
            hit = directory / "core" / "docket.js"
            if hit.is_file():
                return hit
        except OSError:
            continue
    for base in (cwd, os.getcwd()):
        if not base:
            continue
        here = Path(base).resolve()
        for directory in (here, *here.parents):
            breadcrumb = directory / ".docket" / "core"
            try:
                line = breadcrumb.read_text(encoding="utf-8").strip()
            except OSError:
                line = ""
            if line and Path(line).is_file():
                return Path(line)
        for directory in (here, *here.parents):
            hit = directory / "core" / "docket.js"
            try:
                if hit.is_file():
                    return hit
            except OSError:
                continue
    return None


def find_core(cwd: str = "") -> Optional[Path]:
    """The core to run: the package's shared resolver when loaded as `hermes.intakes`, else its
    order mirrored. A project's own `core/docket.js` answers when the breadcrumb is not written
    yet (a fresh install's first command, before the session-start call)."""
    if __package__:
        try:
            import importlib

            package = importlib.import_module(__package__)
            resolver = getattr(package, "core_path", None)
            if callable(resolver):
                found = resolver(cwd or None)
                if found is not None:
                    return Path(found)
        except Exception:
            pass
    return _core_fallback(cwd)


def run_core(core: Path, args: List[str], cwd: str = "") -> Tuple[int, str]:
    """Run `node <core> <args...>` and return its exit code and printed output (D37: the core only)."""
    env = dict(os.environ)
    env["DOCKET_PLUGIN_ROOT"] = str(core.parent.parent)
    try:
        done = subprocess.run(
            ["node", str(core)] + list(args),
            cwd=cwd or None,
            env=env,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=60,
        )
    except FileNotFoundError:
        return 127, "docket: node is not on PATH"
    except (OSError, subprocess.SubprocessError) as exc:
        return 1, "docket: could not run %s: %s" % (core, exc)
    text = done.stdout or ""
    if done.returncode != 0 and done.stderr:
        if text and not text.endswith("\n"):
            text += "\n"
        text += done.stderr
    return done.returncode, text


def _session_cwd(ctx: Any) -> str:
    try:
        cwd = ctx.session.cwd
    except Exception:
        cwd = ""
    return cwd or os.getcwd()


def _inject(ctx: Any, message: str) -> bool:
    """Queue `message` as the session's next user message; False where the host refused or cannot."""
    try:
        return bool(ctx.session.inject(message))
    except Exception:
        return False


def _not_queued(message: str) -> str:
    return (
        "The host did not queue this for the model on this surface (in a messaging gateway, set "
        "`plugins.entries.the-docket.allow_gateway_injection: true`). The text below is the intake:"
        "\n\n" + message
    )


def _splice(kind: str, core: Path, cwd: str, raw_args: str) -> Tuple[bool, str]:
    """The message a skill would splice at load: the core's intake, the principles (for /rule) and
    the commands in the core's own absolute path."""
    core_cmd = 'node "%s"' % core
    if kind == "rule":
        code, intake = run_core(core, ["intake", "rule"], cwd)
        if code != 0:
            return False, intake.strip() or "docket: intake rule failed (exit %d)" % code
        code, principles = run_core(core, ["principles"], cwd)
        if code != 0:  # an ungoverned project: the refusal prints in the list's place, as a splice would
            principles = principles.strip() or "docket: principles failed (exit %d)" % code
        given = "`%s`" % raw_args.strip() if raw_args.strip() else "none"
        message = (
            "The person ran /rule. Follow the intake below to the letter: the five questions, the refusal\n"
            "rules, the escalation, the confirm block. It is `intake/RULE.md`, spliced here\n"
            "at load through the core, the one command this skill may run:\n\n"
            + intake.rstrip("\n")
            + "\n\nThe principles to choose from, spliced now from the ledger's own reading:\n\n"
            + principles.rstrip("\n")
            + "\n\nThe arguments given: "
            + given
            + ". None: a new ruling, from the five questions. `--addendum <id> \"<why>\"`: an\n"
            "addendum, from the intake's last section — the route a judge's STALE verdict gives, put\n"
            "to the person behind its own confirm block.\n\n"
            "Run every command the intake names as\n"
            "`" + core_cmd + " <subcommand> …`. Stop at the confirm block and wait for the person.\n"
            "On their `confirm`, run `append` and report its output as printed."
        )
        return True, message
    code, intake = run_core(core, ["intake", kind], cwd)
    if code != 0:
        return False, intake.strip() or "docket: intake %s failed (exit %d)" % (kind, code)
    message = (
        "The person ran /constitute. Follow the intake below to the letter: the four gated questions, their\n"
        "refusal rules, the escalation, the confirm block. It is `intake/CONSTITUTE.md`,\n"
        "spliced here at load through the core, the one command this skill may run:\n\n"
        + intake.rstrip("\n")
        + "\n\nStop at the block and wait for the person. On their `confirm`, write the answers to\n"
        "a temporary JSON file and run\n\n"
        "    " + core_cmd + " constitute --answers <file>\n\n"
        "from the project's root. Report its output as printed. It ends with a section\n"
        "for the repository's agent-instructions file — here, `AGENTS.md`, the file a\n"
        "Hermes project keeps its instructions in — which you offer to add, and do not\n"
        "add unasked."
    )
    return True, message


def _intake_command(ctx: Any, kind: str, raw_args: str, receipt: str) -> str:
    cwd = _session_cwd(ctx)
    core = find_core(cwd)
    if core is None:
        return MISSING_CORE
    ok, message = _splice(kind, core, cwd, raw_args)
    if not ok:
        return message
    if _inject(ctx, message):
        return receipt
    return _not_queued(message)


def _docket_command(ctx: Any, raw_args: str) -> str:
    cwd = _session_cwd(ctx)
    core = find_core(cwd)
    if core is None:
        return MISSING_CORE
    try:
        args = shlex.split(raw_args)
    except ValueError:
        args = raw_args.split()
    if not args:
        args = ["status"]
    _code, text = run_core(core, args, cwd)
    return text.rstrip("\n")


def register(plugin: Any) -> None:
    """Declare the skills, the slash commands and `DOCKET_PLUGIN_ROOT` on `plugin`."""
    root = plugin_root()

    # The model's own shell and the judge's: `node "$DOCKET_PLUGIN_ROOT/core/docket.js" …`.
    # On an install of `hermes/` alone no core sits beside the package: unset the name (None),
    # so the skill's own fallback — the project's `.docket/core` breadcrumb — names the core
    # instead of a directory that holds none.
    plugin.session_env(
        ("DOCKET_PLUGIN_ROOT",),
        lambda session_id: {"DOCKET_PLUGIN_ROOT": str(root) if root is not None else None},
    )

    for name, path, description in SKILLS:
        plugin.skill(name, path, description)

    @plugin.command(
        "rule",
        description="Record a decision where it will be found — five questions, a confirm block only "
        "the person answers, then one entry appended to the ledger and checked.",
        args_hint='[--addendum <id> "<why>"]',
    )
    def rule_command(ctx: "CommandContext", raw_args: str) -> str:
        return _intake_command(
            ctx,
            "rule",
            raw_args,
            "The /rule intake and the principles list are spliced into this session; "
            "the model follows the five questions now.",
        )

    @plugin.command(
        "constitute",
        description="Give a new project its spine before the first line — four gated questions, a "
        "confirm block, then PRD, UIUX and DECISIONS written and the witness vendored.",
        args_hint="[name]",
    )
    def constitute_command(ctx: "CommandContext", raw_args: str) -> str:
        return _intake_command(
            ctx,
            "constitute",
            raw_args,
            "The /constitute intake is spliced into this session; "
            "the model follows the four gated questions now.",
        )

    @plugin.command(
        "docket",
        description="Read the ledger of rulings that governs this codebase — the docket, a search, "
        "or everything that bears on one ruling.",
        args_hint="[query <terms> | governs <id> | diff <a> <b>]",
    )
    def docket_command(ctx: "CommandContext", raw_args: str) -> str:
        return _docket_command(ctx, raw_args)

    @plugin.command(
        "docket-judge",
        description="The docket's judge, run by hand — reads the stop's diff against the ledger's "
        "rulings and the packs, and says whether the stop would stand. Read-only.",
    )
    def docket_judge_command(ctx: "CommandContext", raw_args: str) -> str:
        if _inject(ctx, HAND_JUDGE):
            return (
                "The docket's judge (run by hand) is loaded; it reads `.docket/core`, runs "
                "`protocol`, and reports the verdict in the protocol's shape."
            )
        return _not_queued(HAND_JUDGE)
