"""The Docket for Hermes — the core bound to a second host in three calls and no more.

D13 (docs/DECISIONS.md): the core (core/docket.js, packs/, intake/, templates/, judge/) names
no host, model or vendor; this package is Hermes' side of docs/PROTOCOL-BINDING.md and holds
no rule, threshold or template of the core's. Each call is one part module beside this file,
registered through ``register(plugin)`` when it ships in this tree:

* ``near``    — before an edit: ``tool.before_call`` runs ``near``, ``tool.transform_result``
                prepends its stdout to the tool result; silent when nothing governs, never denies.
* ``session`` — at session start: ``turn.before_start`` on a session's first turn runs
                ``status --session-start`` and returns its output as AddContext.
* ``intakes`` — skills rule, constitute, docket and commands /rule, /constitute, /docket.
* ``judge``   — at "done": ``turn.before_verify`` runs ``stop`` (held: Hermes 1.0.6 clamps
                plugin hook callbacks at 600 s, against the core's 700 s stop bound).
"""

from __future__ import annotations

import importlib
import os
import subprocess
from pathlib import Path

from hermes_sdk import Plugin

plugin = Plugin()

PACKAGE_DIR = Path(__file__).resolve().parent
# The checkout's root: hermes/ lies at its root, beside core/, packs/, intake/ and judge/.
PLUGIN_ROOT = PACKAGE_DIR.parent
CORE = PLUGIN_ROOT / "core" / "docket.js"


def core_path(cwd: str | os.PathLike[str] | None = None) -> Path | None:
    """The core to run for *cwd*.

    A checkout (this repository, and the measures, which copy it whole) carries core/ beside
    hermes/. An install of only the hermes/ subdirectory does not: then the governed project's
    own checkout or the crumb the core leaves there (`.docket/core`, D20) names it, and
    ``DOCKET_PLUGIN_ROOT`` may point at a checkout explicitly.
    """
    candidates: list[Path] = []
    explicit = os.environ.get("DOCKET_PLUGIN_ROOT")
    if explicit:
        candidates.append(Path(explicit) / "core" / "docket.js")
    candidates += [PLUGIN_ROOT / "core" / "docket.js", PACKAGE_DIR / "core" / "docket.js"]
    if cwd:
        project = Path(cwd)
        candidates.append(project / "core" / "docket.js")
        crumb = project / ".docket" / "core"
        try:
            named = Path(crumb.read_text(encoding="utf-8").strip())
        except OSError:
            named = None
        if named is not None and named.is_file():
            candidates.append(named)
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


def run_core(
    core: Path,
    args: list[str],
    *,
    stdin: str | None = None,
    cwd: str | os.PathLike[str] | None = None,
    timeout: float | None = None,
    env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    """Run ``node <core> <args>`` with the checkout holding *core* named to the core as
    ``DOCKET_PLUGIN_ROOT`` (the hook's plugin root, PROTOCOL-BINDING), stdin and output as text."""
    checkout = core.resolve().parent.parent
    full_env = dict(os.environ)
    full_env["DOCKET_PLUGIN_ROOT"] = str(checkout)
    if env:
        full_env.update(env)
    return subprocess.run(
        ["node", str(core), *args],
        input=stdin,
        cwd=str(cwd) if cwd else None,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        env=full_env,
    )


# The parts, in registration order: near (call 1), session (call 2), intakes, judge (call 3,
# held). Each exports ``register(plugin)`` and subscribes its own hooks, skills and commands.
PARTS = ("near", "session", "intakes", "judge")


def _wire(name: str) -> bool:
    try:
        module = importlib.import_module(f".{name}", __name__)
    except ModuleNotFoundError as exc:
        if exc.name != f"{__name__}.{name}":
            raise
        return False
    register = getattr(module, "register", None)
    if register is None:
        raise TypeError(f"hermes.{name} exports no register(plugin)")
    register(plugin)
    return True


WIRED = tuple(name for name in PARTS if _wire(name))
