#!/usr/bin/env python3
"""Check hermes/near.py (call 1 of the Hermes binding) without a Hermes process.

    python3 test/hermes-near.py

Runs the real core over a scratch copy of test/fixture: translation of the
Hermes patch/write_file shapes, the governed list, the per-tool_call_id stash
and prepend, silence when nothing governs or no core is found, never denies,
and register(plugin) plus hermes/__init__.py wiring near's two hooks.
"""

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
from types import SimpleNamespace as NS

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load_near():
    path = os.path.join(REPO, "hermes", "near.py")
    spec = importlib.util.spec_from_file_location("docket_hermes_near", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def sdk_stub():
    """A stand-in for hermes_sdk: hook targets, actions, and a recording Plugin."""
    import types

    pkg = types.ModuleType("hermes_sdk")
    hooks = types.ModuleType("hermes_sdk.hooks")
    actions = types.ModuleType("hermes_sdk.actions")
    tool = NS(
        before_call="tool.before_call",
        transform_result="tool.transform_result",
        edit_args="tool.edit_args",
        observe_call="tool.observe_call",
        started="tool.started",
        finished="tool.finished",
    )
    turn = NS(before_start="turn.before_start", before_verify="turn.before_verify")
    hooks.tool = tool
    hooks.turn = turn
    hooks.ToolBlock = type("ToolBlock", (), {"__init__": lambda self, reason="": setattr(self, "reason", reason)})
    hooks.ContinueTurn = type("ContinueTurn", (), {"__init__": lambda self, message="": setattr(self, "message", message)})
    actions.AddContext = type("AddContext", (), {"__init__": lambda self, text="": setattr(self, "text", text)})
    actions.ReplaceResult = type("ReplaceResult", (), {"__init__": lambda self, text="": setattr(self, "text", text)})
    pkg.hooks = hooks
    pkg.actions = actions
    pkg.tool = tool
    pkg.turn = turn

    class Plugin:
        def __init__(self):
            self.subs = []
            self.skills = []
            self.commands = []
            self.env = []

        def on(self, event):
            def subscribe(fn):
                self.subs.append((event, fn))
                return fn

            return subscribe

        def skill(self, name, path, description):
            self.skills.append(name)

        def command(self, name, **kwargs):
            def declare(fn):
                self.commands.append(name)
                return fn

            return declare

        def session_env(self, keys, fn):
            self.env.append(tuple(keys))

    pkg.Plugin = Plugin
    return pkg, hooks, actions, tool, turn


def patched_sdk(pkg, hooks, actions):
    """Install the stub hermes_sdk modules and return the names to restore afterwards."""
    names = ("hermes_sdk", "hermes_sdk.hooks", "hermes_sdk.actions")
    saved = {name: sys.modules.get(name) for name in names}
    sys.modules["hermes_sdk"] = pkg
    sys.modules["hermes_sdk.hooks"] = hooks
    sys.modules["hermes_sdk.actions"] = actions
    return saved


def restore_sdk(saved, extra=()):
    for name in extra:
        sys.modules.pop(name, None)
    for name, module in saved.items():
        if module is None:
            sys.modules.pop(name, None)
        else:
            sys.modules[name] = module


def check_register(near):
    """near.register(plugin) subscribes both tool hooks, and the callbacks reach the near path."""
    pkg, hooks, actions, tool, turn = sdk_stub()
    saved = patched_sdk(pkg, hooks, actions)
    try:
        plugin = pkg.Plugin()
        assert near.register(plugin) is plugin
        assert plugin.subs == [
            (tool.before_call, plugin.subs[0][1]),
            (tool.transform_result, plugin.subs[1][1]),
        ], plugin.subs
        assert plugin.subs[0][1].__name__ == "_docket_near_before_call"
        assert plugin.subs[1][1].__name__ == "_docket_near_transform_result"
        # a non-edit call is never denied and its result is untouched
        ctx = NS(session=NS(cwd=None, session_id="s1"))
        assert plugin.subs[0][1](ctx, NS(tool_name="read_file", args={"path": "a"}, tool_call_id="t1", session_id="s1")) is None
        assert plugin.subs[1][1](ctx, NS(tool_name="read_file", result="r", tool_call_id="t1", session_id="s1")) is None
    finally:
        restore_sdk(saved)


def check_package_wiring():
    """hermes/__init__.py, loaded as Hermes loads a plugin package, wires near's two hooks."""
    pkg, hooks, actions, tool, turn = sdk_stub()
    saved = patched_sdk(pkg, hooks, actions)
    name = "docket_hermes_package"
    extra = [name]
    try:
        init = os.path.join(REPO, "hermes", "__init__.py")
        spec = importlib.util.spec_from_file_location(
            name, init, submodule_search_locations=[os.path.dirname(init)]
        )
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        extra += [name + "." + part for part in ("near", "session", "intakes", "judge")]
        spec.loader.exec_module(module)
        assert "near" in module.WIRED, module.WIRED
        assert isinstance(module.plugin, pkg.Plugin)
        subs = [(event, fn.__name__) for event, fn in module.plugin.subs]
        assert (tool.before_call, "_docket_near_before_call") in subs, subs
        assert (tool.transform_result, "_docket_near_transform_result") in subs, subs
    finally:
        restore_sdk(saved, extra)


class Replaced:
    def __init__(self, text):
        self.text = text


def main():
    near = load_near()
    tmp = tempfile.mkdtemp(prefix="hermes-near-")
    try:
        proj = os.path.join(tmp, "proj")
        shutil.copytree(os.path.join(REPO, "test", "fixture"), proj)
        subprocess.run(["git", "init", "-q"], cwd=proj, check=True)
        subprocess.run(["git", "add", "-A"], cwd=proj, check=True)
        subprocess.run(["git", "-c", "user.email=t@example.com", "-c", "user.name=t", "commit", "-qm", "init"], cwd=proj, check=True)
        plain = os.path.join(tmp, "plain")
        os.makedirs(plain)
        open(os.path.join(plain, "a.js"), "w").write("x\n")

        # translation: write_file -> Write; patch replace -> Edit; cwd + session_id carried
        w = near.translate("write_file", {"path": "app.js", "content": "x"}, cwd=proj, session_id="s1")
        assert w == [{"tool_name": "Write", "tool_input": {"file_path": "app.js", "content": "x"}, "cwd": proj, "session_id": "s1"}], w
        e = near.translate("patch", {"path": "app.js", "old_string": "abc", "new_string": "d", "replace_all": True}, cwd=proj, session_id="s1")
        assert e == [{"tool_name": "Edit", "tool_input": {"file_path": "app.js", "old_string": "abc", "replace_all": True}, "cwd": proj, "session_id": "s1"}], e
        assert near.translate("patch", {"path": "app.js", "old_string": "", "new_string": "d"}, cwd=proj, session_id="s1") == []
        assert near.translate("read_file", {"path": "app.js"}, cwd=proj, session_id="s1") == []
        assert near.translate("write_file", {"path": "a\x00b", "content": ""}, cwd=proj, session_id="s1") == []
        # V4A body: Update hunk -> Edit with context and '-' lines; Add/Delete -> whole-file Write
        body = ("*** Begin Patch\n*** Update File: app.js\n@@ hunk @@\n ctx\n-old\n+new\n"
                "*** Move File: a.js -> b.js\n-old2\n+new2\n*** Add File: no.js\n+z\n"
                "*** Delete File: gone.js\n-z\n*** End Patch")
        v = near.translate("patch", {"patch": body}, cwd=proj, session_id="s1")
        assert [x["tool_name"] for x in v] == ["Edit", "Edit", "Write", "Write"], v
        assert v[0]["tool_input"]["old_string"] == "ctx\nold", v[0]
        assert v[1]["tool_input"]["file_path"] == "a.js", v[1]
        assert near.translate("patch", {"path": "x", "old_string": "o", "new_string": "n", "patch": body, "mode": "patch"}, cwd=proj, session_id="s1") == v
        assert len(near.translate("patch", {"path": "x", "old_string": "o", "new_string": "n", "patch": body, "mode": "replace"}, cwd=proj, session_id="s1")) == 1

        # the real core over the fixture: governed list for an edit near R1, core recorded
        old = "const CAPTURE_AT_ONCE = true; // R1: capture before shape"
        text = near.near_text("patch", {"path": "app.js", "old_string": old, "new_string": "y"}, cwd=proj, session_id="s1")
        assert "Governed here" in text and "R1" in text and "R2" in text, text
        with open(os.path.join(proj, ".docket", "core")) as fh:
            assert os.path.realpath(fh.read().strip()) == os.path.realpath(os.path.join(REPO, "core", "docket.js"))
        whole = near.near_text("write_file", {"path": "app.js", "content": "x"}, cwd=proj, session_id="s1")
        assert "whole file app.js" in whole, whole
        # silent when nothing governs
        assert near.near_text("patch", {"path": "app.js", "old_string": "not-there-at-all"}, cwd=proj, session_id="s1") == ""
        assert near.near_text("patch", {"path": "missing.js", "old_string": "x"}, cwd=proj, session_id="s1") == ""
        assert near.near_text("write_file", {"path": "new.js", "content": "x"}, cwd=proj, session_id="s1") == ""
        assert near.near_text("patch", {"path": "app.js", "old_string": "const", "new_string": "x"}, cwd=proj, session_id="s1") == ""
        assert near.near_text("patch", {"path": "app.js", "old_string": "const", "new_string": "x", "replace_all": True}, cwd=proj, session_id="s1") != ""
        assert near.near_text("patch", {"path": os.path.join(plain, "a.js"), "old_string": "x"}, cwd=plain, session_id="s1") == ""
        # no core found -> silent (never raises)
        real_find = near.find_core
        near.find_core = lambda cwd=None, plugin_file=None: (None, None)
        try:
            assert near.near_text("patch", {"path": "app.js", "old_string": old}, cwd=proj, session_id="s1") == ""
        finally:
            near.find_core = real_find

        # hooks: before_call always None; stdout held per tool_call_id; transform prepends once
        def ctx():
            return NS(session=NS(cwd=proj, session_id="s1"))
        near.stash_clear()
        ev = NS(tool_name="patch", args={"path": "app.js", "old_string": old, "new_string": "y"}, tool_call_id="tc-1", session_id="s1")
        assert near.before_call(ctx(), ev) is None
        out = near.transform_result(ctx(), NS(tool_name="patch", result='{"ok": true}', tool_call_id="tc-1"), Replaced)
        assert isinstance(out, Replaced) and out.text.startswith("Governed here") and out.text.endswith('{"ok": true}'), out
        assert near.transform_result(ctx(), NS(tool_name="patch", result='{"ok": true}', tool_call_id="tc-1"), Replaced) is None
        assert near.transform_result(ctx(), NS(tool_name="patch", result="x", tool_call_id="tc-other"), Replaced) is None
        # silent near -> nothing held, result untouched
        assert near.before_call(ctx(), NS(tool_name="patch", args={"path": "missing.js", "old_string": "x"}, tool_call_id="tc-2", session_id="s1")) is None
        assert near.transform_result(ctx(), NS(tool_name="patch", result="orig", tool_call_id="tc-2"), Replaced) is None
        # non-edit tools are untouched
        assert near.before_call(ctx(), NS(tool_name="read_file", args={"path": "app.js"}, tool_call_id="tc-3", session_id="s1")) is None
        assert near.transform_result(ctx(), NS(tool_name="read_file", result="orig", tool_call_id="tc-3"), Replaced) is None
        # wrong tool name for the held id drops the stash
        near.before_call(ctx(), NS(tool_name="patch", args={"path": "app.js", "old_string": old}, tool_call_id="tc-4", session_id="s1"))
        assert near.transform_result(ctx(), NS(tool_name="write_file", result="orig", tool_call_id="tc-4"), Replaced) is None
        # no tool_call_id -> no crash, no replacement
        assert near.before_call(ctx(), NS(tool_name="patch", args={"path": "app.js", "old_string": old}, tool_call_id=None, session_id="s1")) is None
        assert near.transform_result(ctx(), NS(tool_name="patch", result="orig", tool_call_id=None), Replaced) is None
        # a None result still gets the governed list
        near.before_call(ctx(), NS(tool_name="patch", args={"path": "app.js", "old_string": old}, tool_call_id="tc-5", session_id="s1"))
        out5 = near.transform_result(ctx(), NS(tool_name="patch", result=None, tool_call_id="tc-5"), Replaced)
        assert out5 is not None and out5.text.startswith("Governed here")
        # a context with no session bound never raises
        class NoSession:
            @property
            def session(self):
                raise RuntimeError("no session")
        assert near.before_call(NoSession(), NS(tool_name="patch", args={"path": "missing.js", "old_string": "x"}, tool_call_id="tc-6", session_id=None)) is None
        check_register(near)
        check_package_wiring()
        print("hermes near checks passed")
        return 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
