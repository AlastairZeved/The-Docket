"""Call 3 of the Hermes binding (docs/PROTOCOL-BINDING.md): the stop at "done".

turn.before_verify builds the core's stop input from this binding's own per-session JSONL
transcript, runs

    node core/docket.js stop --permission "node *docket.js*" --judge "hermes chat --query-file - -Q --max-turns 60 --toolsets terminal,file --source tool"

and answers a block with ContinueTurn(message=reason). The core waits on its judge up to its
default 700 seconds (D42) and starts it with DOCKET_JUDGE set; in that judge session the
tool.before_call guard here denies every write tool and every terminal command but the one
permission, while read_file and search_files stay allowed (D37). stop_hook_active is true only
after this binding's own block in the same turn, never from VerifyStop.attempt (Hermes' own
verify nudges raise it too, D11); a new turn.before_start clears it.

HELD under a lower cap: Hermes v1.1.2 clamps a plugin hook callback at 600 s, below the
700 s stop bound plus the 30 s slack the host's hook timeout leaves it (hooks/hooks.json uses
730). The recorder and turn.before_verify are subscribed only when the host can wait out the
stop: the shipped ceiling is >= 730 s (HOST_HOOK_CALLBACK_CAP_SECONDS raised to match; the
profile must then set plugins.hook_callback_timeout to >= 730 s), or the serving profile sets
plugins.hook_callback_timeout to 0 (Hermes' synchronous uncapped path, the owner's explicit
setting). The profile config (<HERMES_HOME>/config.yaml) is read directly and clamped to the
host ceiling named in HOST_HOOK_CALLBACK_CAP_SECONDS; no private host module is imported (the
SDK allows public imports only). Under the 600 s ceiling with any positive profile timeout the
stop stays held: the manifest keeps its three hooks and the guard stays subscribed (it is
inert unless DOCKET_JUDGE is set).
When Hermes ships a raised cap: raise HOST_HOOK_CALLBACK_CAP_SECONDS to the new shipped
ceiling and add pre_verify to hermes/plugin.yaml provides_hooks (docs/HERMES-BINDING.md); the
serving profile must also set plugins.hook_callback_timeout to >= 730 (or 0), or the stop
hook skips the stop rather than run one Hermes would abandon early and fail open.

Entry point: register(plugin), called from hermes/__init__.py.
"""

from __future__ import annotations

import json
import logging
import os
import re
import subprocess
import tempfile
import threading
from pathlib import Path

logger = logging.getLogger("the_docket")

# The core's stop bound (D42: STOP_WAIT = 700) and the 30 s slack the host hook timeout leaves
# past it (hooks/hooks.json: 730; D37's addendum). The callback must outlast both (D14).
STOP_WAIT_SECONDS = 700
HOOK_SLACK_SECONDS = 30
REQUIRED_HOOK_TIMEOUT_SECONDS = STOP_WAIT_SECONDS + HOOK_SLACK_SECONDS
STOP_SUBPROCESS_TIMEOUT_SECONDS = STOP_WAIT_SECONDS + 5.0

# Hermes' own hook-callback ceiling and default, verified on the installed v1.1.2 tree
# (hermes_cli/plugins_dispatch.py: _MAX_HOOK_CALLBACK_TIMEOUT_SECS = 600.0,
# _HOOK_CALLBACK_TIMEOUT_SECS = 30.0; config_defaults.py documents Max 600, 0 = no cap sync).
# A profile's plugins.hook_callback_timeout is clamped to this ceiling as Hermes clamps it.
HOST_HOOK_CALLBACK_CAP_SECONDS = 600.0
HOST_HOOK_DEFAULT_TIMEOUT_SECONDS = 30.0

# The judge is a headless Hermes session of its own, prompt on stdin, no model named (D43), and
# the one permission the pattern grants it (docs/HERMES-BINDING.md).
JUDGE_COMMAND = (
    "hermes chat --query-file - -Q --max-turns 60 --toolsets terminal,file --source tool"
)
PERMISSION = "node *docket.js*"

# In a judge session these read-only tools stay; every other tool is denied.
READ_TOOLS = frozenset(("read_file", "search_files"))

_SAFE_SESSION = re.compile(r"[^A-Za-z0-9._-]+")
_SHELL_BREAKS = set(";&|\x60<>\n")

_continued = set()          # session ids whose last docket answer was a block in this turn
_lock = threading.Lock()

_UNSET = object()


# ─── the host's hook-callback ceiling ───────────────────────────────────────

def _strip_comment(line):
    quote = None
    out = []
    for ch in line:
        if quote:
            out.append(ch)
            if ch == quote:
                quote = None
        elif ch in "'\"":
            quote = ch
            out.append(ch)
        elif ch == "#":
            break
        else:
            out.append(ch)
    return "".join(out).rstrip()


def config_hook_timeout(home=None):
    """plugins.hook_callback_timeout as the serving profile's config.yaml sets it, or None."""
    base = home or os.environ.get("HERMES_HOME") or str(Path.home() / ".hermes")
    try:
        lines = (Path(base) / "config.yaml").read_text(encoding="utf-8").splitlines()
    except OSError:
        return None
    in_plugins = False
    for raw in lines:
        line = _strip_comment(raw)
        if not line.strip():
            continue
        indent = len(line) - len(line.lstrip())
        stripped = line.strip()
        if indent == 0:
            key, _, rest = stripped.partition(":")
            in_plugins = key.strip() == "plugins"
            if in_plugins and "hook_callback_timeout" in rest:
                match = re.search(r"hook_callback_timeout\s*:\s*([-+0-9.eE]+)", rest)
                if match:
                    try:
                        return float(match.group(1))
                    except ValueError:
                        return None
            continue
        if not in_plugins:
            continue
        key, _, value = stripped.partition(":")
        if key.strip() == "hook_callback_timeout":
            try:
                return float(value.strip().strip("'\""))
            except ValueError:
                return None
    return None


def host_hook_timeout(home=None):
    """The serving profile's effective plugins.hook_callback_timeout in seconds, as Hermes
    resolves it: default 30 s, clamped to the host ceiling; 0 is the synchronous uncapped path.
    Read from <HERMES_HOME>/config.yaml (public profile config) with no private host import."""
    configured = config_hook_timeout(home)
    if configured is None or configured != configured or configured < 0:
        return HOST_HOOK_DEFAULT_TIMEOUT_SECONDS
    if configured == 0:
        return 0.0
    return min(configured, HOST_HOOK_CALLBACK_CAP_SECONDS)


def stop_enabled(hook_timeout):
    """Whether a host timeout lets the whole stop run: >= 700 s + 30 s slack, or uncapped (<= 0)."""
    if hook_timeout is None:
        return False
    try:
        value = float(hook_timeout)
    except (TypeError, ValueError):
        return False
    if value <= 0:
        return True
    return value >= REQUIRED_HOOK_TIMEOUT_SECONDS


def wire_stop(home=None, cap=None, hook_timeout=_UNSET):
    """Whether register() subscribes the stop on this host.

    Wired when the host's ceiling itself can outlast the stop (a Hermes release whose cap is
    >= 730 s: HOST_HOOK_CALLBACK_CAP_SECONDS raised to match, so the manifest probe and a real
    profile agree), or when the serving profile sets its own plugins.hook_callback_timeout to 0
    (Hermes' synchronous uncapped path, the owner's explicit choice). Under the 600 s ceiling
    and any positive profile timeout the stop stays held.
    """
    if hook_timeout is not _UNSET:
        return stop_enabled(hook_timeout)
    ceiling = HOST_HOOK_CALLBACK_CAP_SECONDS if cap is None else cap
    if ceiling >= REQUIRED_HOOK_TIMEOUT_SECONDS:
        return True
    configured = config_hook_timeout(home)
    return configured is not None and configured == 0


# ─── session, transcript, core ──────────────────────────────────────────────

def _read(obj, name):
    try:
        value = getattr(obj, name)
    except Exception:
        return ""
    return "" if value is None else str(value)


def session_facts(ctx, event):
    """The session's id and working directory, from the event and its bound session."""
    sid = _read(event, "session_id")
    try:
        session = ctx.session
    except Exception:
        session = None
    if session is None:
        return sid, os.getcwd()
    if not sid:
        sid = _read(session, "session_id")
    cwd = _read(session, "cwd") or os.getcwd()
    return sid, cwd


def transcript_path(ctx, session_id):
    """One JSONL file per session, in the plugin's profile data directory (outside the governed
    tree). Falls back to HERMES_HOME or the temporary directory when no services are bound."""
    base = None
    try:
        base = Path(ctx.services.data_dir)
    except Exception:
        base = None
    if base is None:
        home = os.environ.get("HERMES_HOME")
        base = Path(home) / "plugin-data" / "the-docket" if home else Path(tempfile.gettempdir()) / "the-docket"
    directory = base / "transcripts"
    directory.mkdir(parents=True, exist_ok=True)
    name = _SAFE_SESSION.sub("_", session_id or "default").strip("._")[:120] or "default"
    return directory / (name + ".jsonl")


def append_line(path, obj):
    with _lock:
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(obj, ensure_ascii=False) + "\n")


def _text_of(value):
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        parts = []
        for item in value:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict) and isinstance(item.get("text"), str):
                parts.append(item["text"])
        return "\n".join(parts)
    if isinstance(value, dict):
        for key in ("text", "content", "message"):
            if isinstance(value.get(key), str):
                return value[key]
    if value is None:
        return ""
    try:
        return json.dumps(value, ensure_ascii=False)
    except Exception:
        return str(value)


def result_text(result):
    """The tool result's text, as the model saw it (near's prefix included by transform order)."""
    if isinstance(result, str):
        return result
    if isinstance(result, dict):
        for key in ("content", "text", "output", "result", "message"):
            if isinstance(result.get(key), str) and result[key]:
                return result[key]
    if isinstance(result, list):
        joined = _text_of(result)
        if joined:
            return joined
    if result is None:
        return ""
    try:
        return json.dumps(result, ensure_ascii=False)
    except Exception:
        return str(result)


def _translate_input(tool_name, args):
    """The args the core's transcript reads, keeping the ledger's file name whole (D51):
    terminal keeps command; patch/write_file (and other file tools) name file_path from path."""
    out = {}
    if not isinstance(args, dict):
        return out
    command = args.get("command")
    if isinstance(command, str):
        out["command"] = command
    path = args.get("path")
    if not (isinstance(path, str) and path):
        path = args.get("file_path")
    if isinstance(path, str) and path:
        out["file_path"] = path
    for key in ("notebook_path", "pattern", "prompt"):
        if isinstance(args.get(key), str) and args[key]:
            out[key] = args[key]
    for key, value in args.items():
        if key in out or key in ("path", "content", "patch", "old_string", "new_string", "command"):
            continue
        if isinstance(value, (str, int, float, bool)) or value is None:
            if not isinstance(value, str) or len(value) <= 200:
                out[key] = value
    return out


def _core_fallback(cwd):
    explicit = os.environ.get("DOCKET_PLUGIN_ROOT", "")
    here = Path(__file__).resolve().parent.parent / "core" / "docket.js"
    candidates = []
    if explicit:
        candidates.append(Path(explicit) / "core" / "docket.js")
    candidates.append(here)
    if isinstance(cwd, str) and cwd:
        base = Path(cwd)
        try:
            resolved = base.resolve()
        except OSError:
            resolved = base
        for parent in (resolved, *resolved.parents):
            candidates.append(parent / "core" / "docket.js")
        try:
            crumb = (resolved / ".docket" / "core").read_text(encoding="utf-8").strip()
            if crumb:
                candidates.append(Path(crumb))
        except OSError:
            pass
    for candidate in candidates:
        try:
            if candidate.is_file():
                return candidate
        except OSError:
            continue
    return None


def core_for(cwd):
    """The core to run for cwd: the package's shared resolver when loaded as hermes.judge."""
    if __package__:
        try:
            import importlib
            package = importlib.import_module(__package__)
            resolver = getattr(package, "core_path", None)
            if callable(resolver):
                found = resolver(cwd)
                if found is not None:
                    return Path(found)
        except Exception:
            pass
    return _core_fallback(cwd)


def _run_core(core, args, stdin, cwd, timeout):
    if __package__:
        try:
            import importlib
            package = importlib.import_module(__package__)
            runner = getattr(package, "run_core", None)
            if callable(runner):
                return runner(core, args, stdin=stdin, cwd=cwd, timeout=timeout)
        except Exception:
            pass
    env = os.environ.copy()
    env["DOCKET_PLUGIN_ROOT"] = str(Path(core).resolve().parent.parent)
    return subprocess.run(
        ["node", str(core), *args], input=stdin, cwd=cwd, env=env,
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        timeout=timeout,
    )


# ─── the judge's guard (tool.before_call) ───────────────────────────────────

def core_command_allowed(command):
    """Whether a terminal command is the judge's one permission, node *docket.js*: one simple
    command whose first word is node and whose arguments name a docket.js."""
    if not isinstance(command, str):
        return False
    text = command.strip()
    if not re.match(r"node(?:\s|$)", text):
        return False
    rest = text[4:].strip()
    if not rest or "docket.js" not in rest:
        return False
    quote = None
    i = 0
    while i < len(rest):
        ch = rest[i]
        if quote == "'":
            if ch == "'":
                quote = None
            i += 1
            continue
        if quote == '"':
            if ch == '"':
                quote = None
            i += 1
            continue
        if ch in "'\"":
            quote = ch
            i += 1
            continue
        if ch == "\\":
            i += 2
            continue
        if ch in _SHELL_BREAKS or (ch == "$" and i + 1 < len(rest) and rest[i + 1] == "("):
            return False
        i += 1
    return quote is None


def guard_message(tool_name, args):
    """None to allow the call in a judge session, else the ToolBlock message."""
    if tool_name == "terminal":
        command = args.get("command") if isinstance(args, dict) else ""
        if core_command_allowed(command):
            return None
        return (
            "The docket's judge runs one command, node *docket.js* (the core): "
            "node <path>/docket.js <subcommand>, and nothing else. Terminal command denied."
        )
    if tool_name in READ_TOOLS:
        return None
    return (
        "The docket's judge writes nothing (D37): "
        + str(tool_name or "this tool") + " is denied. Run the core and record the verdict."
    )


def _event_args(event):
    args = getattr(event, "args", None)
    if args is None:
        return {}
    if isinstance(args, dict):
        return args
    try:
        return dict(args)
    except Exception:
        return {}


def _tool_block(message):
    from hermes_sdk.hooks import ToolBlock
    return ToolBlock(message=message)


def before_call(ctx, event):
    """tool.before_call: in a judge session enforce the one permission; otherwise do nothing."""
    try:
        if os.environ.get("DOCKET_JUDGE"):
            message = guard_message(getattr(event, "tool_name", None), _event_args(event))
            return _tool_block(message) if message else None
        return None
    except Exception:
        return None


def before_call_record(ctx, event):
    """tool.before_call (recorder): append the call as a tool_use line. Never blocks."""
    try:
        if os.environ.get("DOCKET_JUDGE"):
            return None
        sid, _cwd = session_facts(ctx, event)
        if not sid:
            return None
        name = _read(event, "tool_name")
        if not name:
            return None
        path = transcript_path(ctx, sid)
        append_line(path, {
            "type": "assistant",
            "message": {
                "role": "assistant",
                "content": [{
                    "type": "tool_use",
                    "id": _read(event, "tool_call_id"),
                    "name": name,
                    "input": _translate_input(name, _event_args(event)),
                }],
            },
        })
    except Exception as exc:
        logger.debug("the-docket: tool call not recorded (%s)", exc)
    return None


def transform_result(ctx, event):
    """tool.transform_result (recorder): append the result the model receives. Returns None."""
    try:
        if os.environ.get("DOCKET_JUDGE"):
            return None
        sid, _cwd = session_facts(ctx, event)
        if not sid:
            return None
        path = transcript_path(ctx, sid)
        text = result_text(getattr(event, "result", None))
        append_line(path, {
            "type": "user",
            "message": {
                "role": "user",
                "content": [{
                    "type": "tool_result",
                    "tool_use_id": _read(event, "tool_call_id"),
                    "content": text,
                }],
            },
        })
    except Exception as exc:
        logger.debug("the-docket: tool result not recorded (%s)", exc)
    return None


def turn_before_start(ctx, event):
    """turn.before_start (recorder): a new turn clears our continuation mark and logs the user's
    message."""
    try:
        sid, _cwd = session_facts(ctx, event)
        if not sid:
            return None
        with _lock:
            _continued.discard(sid)
        if os.environ.get("DOCKET_JUDGE"):
            return None
        text = _text_of(getattr(event, "user_message", None))
        if text.strip():
            append_line(transcript_path(ctx, sid), {
                "type": "user",
                "message": {"role": "user", "content": [{"type": "text", "text": text}]},
            })
    except Exception as exc:
        logger.debug("the-docket: user message not recorded (%s)", exc)
    return None


# ─── the stop (turn.before_verify) ──────────────────────────────────────────

def stop_args():
    """The core's stop arguments: the judge command and the one permission; --wait is not
    passed (the core's default 700 s bound, D42)."""
    return ["stop", "--permission", PERMISSION, "--judge", JUDGE_COMMAND]


def stop_payload(sid, cwd, path, active):
    payload = {"session_id": sid, "cwd": cwd, "stop_hook_active": bool(active)}
    if path is not None:
        payload["transcript_path"] = str(path)
    return payload


def parse_block(stdout):
    """The block's reason from the core's stdout (its only output on a block), else None."""
    text = (stdout or "").strip()
    if not text:
        return None
    for candidate in [text] + list(reversed(text.splitlines())):
        candidate = candidate.strip()
        if not candidate.startswith("{"):
            continue
        try:
            obj = json.loads(candidate)
        except Exception:
            obj = None
        if isinstance(obj, dict) and obj.get("decision") == "block":
            reason = obj.get("reason")
            if isinstance(reason, str) and reason.strip():
                return reason
    return None


def on_turn_before_verify(ctx, event):
    """turn.before_verify subscriber: skip the stop when the profile's timeout would let Hermes
    abandon the callback early (positive value under 730 s), else run it."""
    try:
        effective = host_hook_timeout()
        if 0 < effective < REQUIRED_HOOK_TIMEOUT_SECONDS:
            logger.debug(
                "the-docket: stop skipped, plugins.hook_callback_timeout=%gs cannot outlast the stop",
                effective,
            )
            return None
    except Exception:
        return None
    return turn_before_verify(ctx, event)


def turn_before_verify(ctx, event, runner=None):
    """turn.before_verify: run the core's stop and answer a block with ContinueTurn."""
    if os.environ.get("DOCKET_JUDGE"):
        return None
    sid, cwd = session_facts(ctx, event)
    if not sid or not cwd:
        return None
    path = None
    try:
        path = transcript_path(ctx, sid)
        final = _text_of(getattr(event, "final_response", None))
        if final.strip():
            append_line(path, {
                "type": "assistant",
                "message": {"role": "assistant", "content": [{"type": "text", "text": final}]},
            })
    except Exception as exc:
        logger.debug("the-docket: transcript not written (%s)", exc)
        path = None
    with _lock:
        active = sid in _continued
        _continued.discard(sid)
    core = core_for(cwd)
    if core is None:
        return None
    payload = stop_payload(sid, cwd, path, active)
    stdin = json.dumps(payload)
    args = stop_args()
    timeout = STOP_SUBPROCESS_TIMEOUT_SECONDS
    try:
        done = runner(core, args, stdin, cwd, timeout) if runner is not None \
            else _run_core(core, args, stdin, cwd, timeout)
    except Exception as exc:
        logger.debug("the-docket: stop did not run (%s)", exc)
        return None
    if getattr(done, "returncode", 1) != 0:
        logger.debug("the-docket: stop exited %s", getattr(done, "returncode", None))
        return None
    reason = parse_block(getattr(done, "stdout", ""))
    if not reason:
        return None
    with _lock:
        _continued.add(sid)
    from hermes_sdk.hooks import ContinueTurn
    return ContinueTurn(message=reason)


# ─── registration ───────────────────────────────────────────────────────────

def register(plugin, *, hook_timeout=_UNSET):
    """Wire call 3 onto a hermes_sdk.Plugin. Returns whether the stop is wired.

    The judge guard is always subscribed (inert unless DOCKET_JUDGE is set). The transcript
    recorder and turn.before_verify are subscribed only when the host's hook timeout allows the
    whole stop; under a lower ceiling the stop stays held and provides_hooks keeps no pre_verify.
    """
    from hermes_sdk.hooks import tool, turn

    plugin.on(tool.before_call)(before_call)
    if not wire_stop(hook_timeout=hook_timeout):
        return False
    plugin.on(tool.before_call)(before_call_record)
    plugin.on(tool.transform_result)(transform_result)
    plugin.on(turn.before_start)(turn_before_start)
    plugin.on(turn.before_verify)(on_turn_before_verify)
    return True
