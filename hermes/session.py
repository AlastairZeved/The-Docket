"""Call 2 of the Hermes binding (docs/PROTOCOL-BINDING.md): the docket at a session's start.

On a session's first `turn.before_start`, run `node core/docket.js status --session-start` with
the session's id, working directory and source on stdin and the plugin root in
`DOCKET_PLUGIN_ROOT`, then hand its stdout to the model as `AddContext`. The core prints the
docket, records the commit the session's diff runs from (D40) and leaves its own path in
`.docket/core` for a judge run by hand (D20). An ungoverned project prints nothing, so the hook
returns nothing; it never blocks a turn. In a judge session (`DOCKET_JUDGE` set) it is silent:
the judge runs the core itself and records no base (D37).

The hook is registered by `register(plugin)`, called from `hermes/__init__.py`.
"""

import json
import logging
import os
import shutil
import subprocess
import threading
from pathlib import Path

logger = logging.getLogger("the_docket")

# The session-start hook's five seconds (D14's addendum): the core reads the tree within 3.5 s
# of its own start and prints the rest within the same bound. A run that outlasts them is a run
# the turn does without; the plugin's own hook timeout (30 s by default) is never in play.
SESSION_START_TIMEOUT_SECS = 5.0

# Sessions this process has already shown the docket to: one call per session, on its first
# turn.before_start (TurnInput.is_first_turn names it; this mark keeps a drifting flag from
# running it twice and lets a reopened session in a new process be shown the docket once more).
# The input's source is the host's own label, never "startup", so the core keeps the base it
# recorded rather than moving it to a later HEAD (D40).
_seen = set()
_seen_lock = threading.Lock()


def _find_core(cwd=None, plugin_file=None):
    """Return (plugin_root, core_path) for the tree holding core/docket.js, else (None, None).

    Checked in order: DOCKET_PLUGIN_ROOT; the checkout the package names (PLUGIN_ROOT/CORE);
    the plugin package's directory and its parents (hermes/ sits in the docket checkout); the
    session's directory and its parents, then the crumb the core leaves there (.docket/core,
    D20). None, None when no core is beside the plugin or in the project.
    """
    bases = []
    env = os.environ.get("DOCKET_PLUGIN_ROOT", "")
    if env:
        bases.append(Path(env))
    here = Path(plugin_file or __file__).resolve().parent
    try:
        package = __import__(__package__ or "hermes")
    except Exception:
        package = None
    if package is not None:
        root, core = getattr(package, "PLUGIN_ROOT", None), getattr(package, "CORE", None)
        if root is not None and core is not None:
            try:
                if Path(core).is_file():
                    return Path(root), Path(core)
            except OSError:
                pass
    bases.append(here)
    if isinstance(cwd, str) and cwd:
        bases.append(Path(cwd))
    seen = set()
    for base in bases:
        try:
            resolved = base.resolve()
        except OSError:
            continue
        for candidate in (resolved, *resolved.parents):
            if candidate in seen:
                continue
            seen.add(candidate)
            try:
                core = candidate / "core" / "docket.js"
                if core.is_file():
                    return candidate, core
            except OSError:
                break
    if isinstance(cwd, str) and cwd:
        try:
            named = Path((Path(cwd) / ".docket" / "core").read_text(encoding="utf-8").strip())
            if named.is_file():
                return named.parent.parent, named
        except OSError:
            pass
    return None, None


def _read(obj, name):
    try:
        value = getattr(obj, name)
    except Exception:
        return ""
    return "" if value is None else str(value)


def _session_facts(ctx, event):
    """The session's id, working directory and source, from the event and its session."""
    sid = str(getattr(event, "session_id", None) or "")
    try:
        session = ctx.session
    except Exception:
        session = None
    if session is None:
        return sid, os.getcwd(), ""
    if not sid:
        sid = _read(session, "session_id")
    cwd = _read(session, "cwd") or os.getcwd()
    return sid, cwd, _read(session, "source")


def _add_context(text):
    from hermes_sdk.actions import AddContext
    return AddContext(text)


def on_turn_before_start(ctx, event):
    """Answer the session's first `turn.before_start` with the docket, or with nothing."""
    if os.environ.get("DOCKET_JUDGE"):
        return None                                                    # a judge session (D37)
    try:
        return _start(ctx, event)
    except Exception as exc:                                           # a hook never breaks a turn
        logger.debug("the-docket: session start skipped (%s)", exc)
        return None


def _start(ctx, event):
    sid, cwd, source = _session_facts(ctx, event)
    if not sid or not cwd:
        return None
    with _seen_lock:
        if sid in _seen:
            return None
        _seen.add(sid)
    root, core = _find_core(cwd)
    if root is None:
        return None
    env = os.environ.copy()
    env["DOCKET_PLUGIN_ROOT"] = str(root)
    payload = json.dumps({"session_id": sid, "cwd": cwd, "source": source})
    node = shutil.which("node") or "node"
    try:
        done = subprocess.run(
            [node, str(core), "status", "--session-start"],
            input=payload, cwd=cwd, env=env, capture_output=True,
            encoding="utf-8", errors="replace", timeout=SESSION_START_TIMEOUT_SECS, check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        logger.debug("the-docket: session start did not run (%s)", exc)
        return None
    if done.returncode != 0 or not (done.stdout or "").strip():
        return None
    return _add_context(done.stdout)


def register(plugin):
    """Wire call 2 onto a `hermes_sdk.Plugin`."""
    from hermes_sdk import turn
    plugin.on(turn.before_start)(on_turn_before_start)
