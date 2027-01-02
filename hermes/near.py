"""Call 1 of the binding (docs/PROTOCOL-BINDING.md): Hermes' pre-edit window.

Hermes' own edit tools (``patch``, ``write_file``) are translated into the core's
``near`` input (Edit / Write shape, with ``cwd`` and ``session_id``), run against
``core/docket.js`` on ``tool.before_call``, held per ``tool_call_id``, and
prepended to that call's result in ``tool.transform_result``. Silent when nothing
governs, never denies (D1).

Only stdlib at import time: the Hermes SDK is imported inside ``register`` (and
``ReplaceResult`` lazily), so the translation and stash can be checked without
a Hermes process.
"""

from __future__ import annotations

import json
import os
import subprocess
import threading
import time
from pathlib import Path

# D14's addendum: the pre-edit call has five seconds; Hermes' hook waits on us.
TIMEOUT_SECS = 5.0
_STASH_TTL = 900.0
_STASH_MAX = 512
_EDIT_TOOLS = ("patch", "write_file")
_MAX_V4A_INPUTS = 64

# tool_call_id -> (tool_name, near text, monotonic time)
_stash: dict = {}
_lock = threading.Lock()


# ─── translation: Hermes edit args -> core near input ────────────────────────

def _file_path(args):
    p = args.get("path")
    if not isinstance(p, str) or not p:
        p = args.get("file_path")
    if not isinstance(p, str) or not p or "\0" in p:
        return None
    if p.startswith("~"):
        p = os.path.expanduser(p)
    return p


def _wrap(tool_name, tool_input, cwd, session_id):
    obj = {"tool_name": tool_name, "tool_input": tool_input}
    if isinstance(cwd, str) and cwd and "\0" not in cwd:
        obj["cwd"] = cwd
    if isinstance(session_id, str) and session_id:
        obj["session_id"] = session_id
    return obj


def _edit_input(file_path, old_string, replace_all, cwd, session_id):
    return _wrap("Edit", {
        "file_path": file_path,
        "old_string": old_string,
        "replace_all": replace_all is True,
    }, cwd, session_id)


def _write_input(file_path, content, cwd, session_id):
    return _wrap("Write", {
        "file_path": file_path,
        "content": content if isinstance(content, str) else "",
    }, cwd, session_id)


_V4A_MARKERS = (
    ("move", "Move File:"),
    ("update", "Update File:"),
    ("add", "Add File:"),
    ("delete", "Delete File:"),
)


def _v4a_marker(line):
    """Read one V4A op header, as Hermes' own patch parser does (leading spaces allowed after ***)."""
    s = line
    if not s.startswith("***"):
        return None
    rest = s[3:].lstrip()
    for kind, word in _V4A_MARKERS:
        if rest.startswith(word):
            return kind, rest[len(word):].strip()
    return None


def _v4a_inputs(body, cwd, session_id):
    """One near input per Update/Move hunk (context and '-' lines are its old_string);
    Add/Delete/Move-without-hunks read as a whole-file Write. Best effort, never a block."""
    lines = [ln.removesuffix("\r") for ln in body.split("\n")]
    start, end = 0, len(lines)
    for i, ln in enumerate(lines):
        t = ln.strip()
        if t.startswith("***") and t[3:].lstrip().lower().startswith("begin patch"):
            start = i + 1
        elif t.startswith("***") and t[3:].lstrip().lower().startswith("end patch"):
            end = i
            break
    ops = []
    cur = None
    for ln in lines[start:end]:
        hit = _v4a_marker(ln)
        if hit is not None:
            kind, rest = hit
            if kind == "move" and "->" in rest:
                old, _, new = rest.partition("->")
                cur = {"kind": "move", "path": old.strip(), "new": new.strip(), "hunks": [], "hunk": None}
            else:
                cur = {"kind": kind, "path": rest, "new": None, "hunks": [], "hunk": None}
            ops.append(cur)
            continue
        if cur is None:
            continue
        if ln.startswith("@@"):
            cur["hunk"] = None
            continue
        if ln[:1] in (" ", "-", "+"):
            if cur["hunk"] is None:
                cur["hunk"] = []
                cur["hunks"].append(cur["hunk"])
            cur["hunk"].append(ln)

    out, seen = [], set()

    def add(obj):
        key = json.dumps(obj, sort_keys=True)
        if key not in seen and len(out) < _MAX_V4A_INPUTS:
            seen.add(key)
            out.append(obj)

    for op in ops:
        kind, path = op["kind"], op["path"]
        if not path or "\0" in path:
            continue
        if path.startswith("~"):
            path = os.path.expanduser(path)
        if kind in ("add", "delete"):
            add(_write_input(path, "", cwd, session_id))
            continue
        hunks = 0
        for hunk in op["hunks"]:
            old = "\n".join(ln[1:] for ln in hunk if ln[:1] in (" ", "-"))
            if old:
                add(_edit_input(path, old, False, cwd, session_id))
                hunks += 1
        if not hunks:
            add(_write_input(path, "", cwd, session_id))
    return out


def translate(tool_name, args, cwd=None, session_id=None):
    """Hermes tool call -> list of core near input objects (empty when not an edit we read)."""
    if not isinstance(args, dict) or not hasattr(args, "get"):
        try:
            args = dict(args)
        except Exception:
            return []
    if tool_name == "write_file":
        path = _file_path(args)
        if not path:
            return []
        return [_write_input(path, args.get("content"), cwd, session_id)]
    if tool_name != "patch":
        return []
    body = args.get("patch")
    v4a = isinstance(body, str) and bool(body) and not body.isspace()
    replace = bool(args.get("path")) or bool(args.get("old_string"))
    if v4a and not replace:
        return _v4a_inputs(body, cwd, session_id)
    if replace and not v4a:
        path = _file_path(args)
        old = args.get("old_string")
        if not path or not isinstance(old, str) or not old:
            return []
        return [_edit_input(path, old, args.get("replace_all"), cwd, session_id)]
    if v4a and replace:
        mode = args.get("mode")
        if mode == "patch":
            return _v4a_inputs(body, cwd, session_id)
        if mode == "replace":
            path = _file_path(args)
            old = args.get("old_string")
            if not path or not isinstance(old, str) or not old:
                return []
            return [_edit_input(path, old, args.get("replace_all"), cwd, session_id)]
    return []


# ─── running the core ────────────────────────────────────────────────────────

def find_core(cwd=None, plugin_file=None):
    """The checkout that holds core/docket.js, and its root (passed as DOCKET_PLUGIN_ROOT).

    Checked in order: DOCKET_PLUGIN_ROOT, the plugin package's directory and its
    parents (hermes/ sits in the docket checkout), then the session directory and
    its parents. None, None when no core is beside the plugin or the project.
    """
    here = Path(plugin_file or __file__).resolve()
    bases = []
    env = os.environ.get("DOCKET_PLUGIN_ROOT")
    if env:
        bases.append(Path(env))
    bases.append(here.parent)
    if isinstance(cwd, str) and cwd:
        bases.append(Path(cwd))
    seen = set()
    for base in bases:
        try:
            resolved = base.resolve()
        except OSError:
            continue
        for cand in (resolved, *resolved.parents):
            if cand in seen:
                continue
            seen.add(cand)
            try:
                core = cand / "core" / "docket.js"
                if core.is_file():
                    return core, cand
            except OSError:
                break
    return None, None


def _run_one(core, root, obj, cwd, timeout):
    env = dict(os.environ)
    env["DOCKET_PLUGIN_ROOT"] = str(root)
    run_cwd = cwd if isinstance(cwd, str) and cwd and os.path.isdir(cwd) else None
    try:
        proc = subprocess.run(
            ["node", str(core), "near"],
            input=json.dumps(obj),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            cwd=run_cwd,
            env=env,
            timeout=max(0.05, timeout),
        )
    except Exception:
        return ""
    if proc.returncode != 0:
        return ""
    return (proc.stdout or "").rstrip("\n")


def near_text(tool_name, args, cwd=None, session_id=None, timeout=TIMEOUT_SECS):
    """The governed list(s) for this edit as one string, or "" when nothing governs."""
    inputs = translate(tool_name, args, cwd=cwd, session_id=session_id)
    if not inputs:
        return ""
    core, root = find_core(cwd)
    if core is None:
        return ""
    deadline = time.monotonic() + max(0.0, float(timeout))
    out, seen = [], set()
    for obj in inputs:
        left = deadline - time.monotonic()
        if left <= 0:
            break
        text = _run_one(core, root, obj, cwd, left)
        if text and text not in seen:
            seen.add(text)
            out.append(text)
    return "\n".join(out)


# ─── the per-call stash ──────────────────────────────────────────────────────

def _prune_locked(now):
    if len(_stash) > _STASH_MAX:
        ordered = sorted(_stash.items(), key=lambda kv: kv[1][2])
        for key, _ in ordered[: len(_stash) - _STASH_MAX]:
            _stash.pop(key, None)
    stale = [k for k, v in _stash.items() if now - v[2] > _STASH_TTL]
    for key in stale:
        _stash.pop(key, None)


def stash_set(tool_call_id, tool_name, text):
    if not isinstance(tool_call_id, str) or not tool_call_id:
        return
    now = time.monotonic()
    with _lock:
        if text:
            _stash[tool_call_id] = (tool_name, text, now)
        else:
            _stash.pop(tool_call_id, None)
        _prune_locked(now)


def stash_take(tool_call_id, tool_name=None):
    if not isinstance(tool_call_id, str) or not tool_call_id:
        return ""
    with _lock:
        item = _stash.pop(tool_call_id, None)
    if item is None:
        return ""
    name, text, _ = item
    if tool_name is not None and name != tool_name:
        return ""
    return text


def stash_clear():
    with _lock:
        _stash.clear()


# ─── event helpers and the two hook handlers ─────────────────────────────────

def _session_cwd(ctx):
    try:
        cwd = ctx.session.cwd
        if isinstance(cwd, str) and cwd:
            return cwd
    except Exception:
        pass
    return None


def _session_id(ctx, event):
    sid = getattr(event, "session_id", None)
    if isinstance(sid, str) and sid:
        return sid
    try:
        sid = ctx.session.session_id
        if isinstance(sid, str) and sid:
            return sid
    except Exception:
        pass
    return None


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


def before_call(ctx, event):
    """``tool.before_call``: run near now, hold its stdout for this call. Always None (D1)."""
    try:
        tool_name = getattr(event, "tool_name", None)
        if tool_name not in _EDIT_TOOLS:
            return None
        args = _event_args(event)
        cwd = _session_cwd(ctx)
        sid = _session_id(ctx, event)
        text = near_text(tool_name, args, cwd=cwd, session_id=sid)
        stash_set(getattr(event, "tool_call_id", None), tool_name, text)
    except Exception:
        pass
    return None


def transform_result(ctx, event, replace_cls=None):
    """``tool.transform_result``: prepend the held near text to this call's result."""
    try:
        tool_name = getattr(event, "tool_name", None)
        if tool_name not in _EDIT_TOOLS:
            return None
        text = stash_take(getattr(event, "tool_call_id", None), tool_name)
        if not text:
            return None
        result = getattr(event, "result", None)
        if isinstance(result, str):
            merged = text + ("\n\n" + result if result else "")
        elif result is None:
            merged = text
        else:
            try:
                merged = text + "\n\n" + json.dumps(result, ensure_ascii=False)
            except Exception:
                merged = text
        if replace_cls is None:
            from hermes_sdk.hooks import ReplaceResult as replace_cls
        return replace_cls(merged)
    except Exception:
        return None


def register(plugin):
    """Subscribe call 1 on a hermes_sdk Plugin: before_call and transform_result."""
    from hermes_sdk.hooks import tool

    @plugin.on(tool.before_call)
    def _docket_near_before_call(ctx, event):
        return before_call(ctx, event)

    @plugin.on(tool.transform_result)
    def _docket_near_transform_result(ctx, event):
        return transform_result(ctx, event)

    return plugin
