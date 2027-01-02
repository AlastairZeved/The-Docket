#!/usr/bin/env python3
"""Self-check for hermes/judge.py — call 3 (the stop), held under Hermes' 600 s hook cap.

    python3 hermes/test_judge.py

No Hermes process: a stub hermes_sdk supplies the hook targets and the two actions, a fake plugin
records subscriptions, and a runner stands in for the core's stop. One check runs the real core
in an ungoverned directory (gate SKIP -> allow) and one runs 'docket transcript' over the JSONL
the recorder wrote.
"""

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import types
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
CORE = ROOT / "core" / "docket.js"


@dataclass
class ContinueTurn:
    message: str


@dataclass
class ToolBlock:
    message: str


class _Hook:
    def __init__(self, name):
        self.name = name


def install_sdk_stub():
    pkg = types.ModuleType("hermes_sdk")
    pkg.__path__ = []
    hooks = types.ModuleType("hermes_sdk.hooks")
    hooks.tool = SimpleNamespace(
        before_call=_Hook("pre_tool_call"),
        transform_result=_Hook("transform_tool_result"),
    )
    hooks.turn = SimpleNamespace(
        before_start=_Hook("pre_llm_call"),
        before_verify=_Hook("pre_verify"),
    )
    hooks.ToolBlock = ToolBlock
    hooks.ContinueTurn = ContinueTurn
    actions = types.ModuleType("hermes_sdk.actions")
    actions.ContinueTurn = ContinueTurn
    actions.ToolBlock = ToolBlock
    pkg.hooks = hooks
    pkg.actions = actions
    pkg.ContinueTurn = ContinueTurn
    pkg.ToolBlock = ToolBlock
    sys.modules["hermes_sdk"] = pkg
    sys.modules["hermes_sdk.hooks"] = hooks
    sys.modules["hermes_sdk.actions"] = actions


def load():
    os.environ.pop("DOCKET_PLUGIN_ROOT", None)
    os.environ.pop("DOCKET_JUDGE", None)
    install_sdk_stub()
    spec = importlib.util.spec_from_file_location("docket_hermes_judge", HERE / "judge.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class FakePlugin:
    def __init__(self):
        self.subs = []

    def on(self, hook):
        def declare(fn):
            self.subs.append((hook.name, fn))
            return fn

        return declare

    def names(self):
        return [name for name, _fn in self.subs]


class FakeSession:
    def __init__(self, cwd, session_id="s1"):
        self.cwd = cwd
        self.session_id = session_id


class FakeServices:
    def __init__(self, data_dir):
        self.data_dir = data_dir


class FakeCtx:
    def __init__(self, data_dir, cwd, session_id="s1"):
        self.services = FakeServices(data_dir)
        self.session = FakeSession(cwd, session_id)


class Runner:
    def __init__(self, out="", code=0):
        self.out = out
        self.code = code
        self.calls = []

    def __call__(self, core, args, stdin, cwd, timeout):
        self.calls.append((core, args, stdin, cwd, timeout))
        return SimpleNamespace(returncode=self.code, stdout=self.out, stderr="")


def verify_event(session_id="s1", attempt=0, final_response="Done.", changed=None):
    return SimpleNamespace(
        session_id=session_id, platform="", model="", coding=True, attempt=attempt,
        final_response=final_response, changed_paths=list(changed or ["core/docket.js"]),
    )


def check_held():
    judge = load()
    # 30 s default and the 600 s ceiling both hold the stop; 730 s and 0 (sync, uncapped) wire it.
    assert judge.REQUIRED_HOOK_TIMEOUT_SECONDS == 730
    assert judge.stop_enabled(None) is False
    assert judge.stop_enabled(30) is False
    assert judge.stop_enabled(600) is False
    assert judge.stop_enabled(729) is False
    assert judge.stop_enabled(730) is True
    assert judge.stop_enabled(0) is True

    held = FakePlugin()
    assert judge.register(held, hook_timeout=600) is False
    assert held.names() == ["pre_tool_call"], held.names()          # no pre_verify, no recorder

    wired = FakePlugin()
    assert judge.register(wired, hook_timeout=730) is True
    assert wired.names() == [
        "pre_tool_call", "pre_tool_call", "transform_tool_result", "pre_llm_call", "pre_verify",
    ], wired.names()

    # Effective timeout from the profile's public config.yaml, clamped to the v1.1.2 600 s cap.
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        assert judge.host_hook_timeout(tmp) == 30, "no config: default 30 s"
        def configured(value):
            (tmp / "config.yaml").write_text(
                "model: x\nplugins:\n  clone_timeout_seconds: 300\n  hook_callback_timeout: %s\n" % value,
                encoding="utf-8",
            )
            return judge.host_hook_timeout(tmp)
        assert configured("730") == 600, "profile asks 730 under the 600 s cap"
        assert judge.stop_enabled(configured("730")) is False
        assert configured("600") == 600 and judge.stop_enabled(600) is False
        assert configured("0") == 0 and judge.stop_enabled(0) is True
        assert configured("-5") == 30
        # Wiring: the 600 s ceiling holds the stop; the owner's 0 (sync uncapped) wires it; a
        # raised shipped ceiling wires it regardless of the probe profile (manifest agrees).
        assert judge.wire_stop(home=tmp) is False, "negative profile value: default 30 s, held"
        (tmp / "config.yaml").write_text("plugins:\n  hook_callback_timeout: 0\n", encoding="utf-8")
        assert judge.wire_stop(home=tmp) is True, "profile 0: synchronous uncapped"
        (tmp / "config.yaml").write_text("plugins:\n  hook_callback_timeout: 730\n", encoding="utf-8")
        assert judge.wire_stop(home=tmp) is False, "730 under the 600 s ceiling stays held"
        (tmp / "config.yaml").unlink()
        assert judge.wire_stop(home=tmp) is False
        assert judge.wire_stop(home=tmp, cap=800) is True, "raised host ceiling wires the stop"
        (tmp / "config.yaml").write_text("plugins: {hook_callback_timeout: 730}\n", encoding="utf-8")
        assert judge.host_hook_timeout(tmp) == 600
        (tmp / "config.yaml").write_text("plugins:\n  # hook_callback_timeout: 730\n", encoding="utf-8")
        assert judge.host_hook_timeout(tmp) == 30, "commented out"
    with tempfile.TemporaryDirectory() as empty:
        saved = os.environ.get("HERMES_HOME")
        os.environ["HERMES_HOME"] = empty
        try:
            assert judge.register(FakePlugin()) is False            # no profile timeout: default 30 s -> held
            assert judge.register(FakePlugin(), hook_timeout=0) is True
            (Path(empty) / "config.yaml").write_text(
                "plugins:\n  hook_callback_timeout: 0\n", encoding="utf-8")
            assert judge.register(FakePlugin()) is True             # owner's uncapped profile wires it
        finally:
            if saved is None:
                os.environ.pop("HERMES_HOME", None)
            else:
                os.environ["HERMES_HOME"] = saved
    print("held: ok (600 s host -> no pre_verify; profile 730 clamps to 600; 0 sync -> wired)")


def check_guard():
    judge = load()
    ctx = FakeCtx("/tmp", "/tmp")
    os.environ["DOCKET_JUDGE"] = "judge-session"
    try:
        for name, args in [
            ("write_file", {"path": "core/docket.js", "content": "x"}),
            ("patch", {"path": "core/docket.js", "old_string": "a", "new_string": "b"}),
            ("process_manage", {"action": "start"}),
            ("terminal", {"command": "echo hi"}),
            ("terminal", {"command": "node core/docket.js verdict && rm -rf x"}),
            ("terminal", {"command": "node tools/x.js"}),
            ("terminal", {"command": "node core/docket.js verdict; cat x"}),
        ]:
            got = judge.before_call(ctx, SimpleNamespace(tool_name=name, args=args))
            assert isinstance(got, ToolBlock) and got.message, (name, args, got)
        for name, args in [
            ("read_file", {"path": "core/docket.js"}),
            ("search_files", {"pattern": "D37"}),
            ("terminal", {"command": "node /abs/core/docket.js protocol"}),
            ("terminal", {"command": 'node "/abs/core/docket.js" verdict --json'}),
            ("terminal", {"command": "node -e 'x' /abs/core/docket.js"}),
        ]:
            assert judge.before_call(ctx, SimpleNamespace(tool_name=name, args=args)) is None, (name, args)
    finally:
        os.environ.pop("DOCKET_JUDGE", None)
    # A maker session: the guard never blocks (D1).
    assert judge.before_call(ctx, SimpleNamespace(tool_name="write_file", args={"path": "x"})) is None
    assert judge.before_call(ctx, SimpleNamespace(tool_name="terminal", args={"command": "rm -rf x"})) is None
    print("guard: ok (judge denies writes and non-core terminal; maker never blocked)")


def check_transcript_and_stop():
    judge = load()
    judge._continued.clear()
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        proj = tmp / "proj"
        proj.mkdir()
        ctx = FakeCtx(tmp / "data", str(proj), "sess-1")

        assert judge.turn_before_start(ctx, SimpleNamespace(
            session_id="sess-1", turn_id="t1", is_first_turn=True, user_message="fix the ledger",
        )) is None
        assert judge.before_call_record(ctx, SimpleNamespace(
            session_id="sess-1", tool_name="terminal", tool_call_id="c1",
            args={"command": "node core/docket.js check"},
        )) is None
        assert judge.transform_result(ctx, SimpleNamespace(
            session_id="sess-1", tool_name="terminal", tool_call_id="c1",
            result="exit 0\nnear: what governs",
        )) is None
        assert judge.before_call_record(ctx, SimpleNamespace(
            session_id="sess-1", tool_name="patch", tool_call_id="c2",
            args={"path": "/p/core/docket.js", "old_string": "a", "new_string": "b", "replace_all": False},
        )) is None
        assert judge.transform_result(ctx, SimpleNamespace(
            session_id="sess-1", tool_name="patch", tool_call_id="c2", result="patched",
        )) is None

        runner = Runner(out="")
        assert judge.turn_before_verify(ctx, verify_event("sess-1", attempt=0), runner=runner) is None
        assert len(runner.calls) == 1
        core, args, stdin, cwd, timeout = runner.calls[0]
        assert Path(core) == CORE, core
        assert args == [
            "stop",
            "--permission", "node *docket.js*",
            "--judge", "hermes chat --query-file - -Q --max-turns 60 --toolsets terminal,file --source tool",
        ], args
        assert "--wait" not in args
        assert timeout == 705.0, timeout
        assert cwd == str(proj)
        payload = json.loads(stdin)
        assert payload == {
            "session_id": "sess-1",
            "cwd": str(proj),
            "transcript_path": str(tmp / "data" / "transcripts" / "sess-1.jsonl"),
            "stop_hook_active": False,
        }, payload
        tpath = Path(payload["transcript_path"])
        assert tpath.is_file()
        lines = [json.loads(line) for line in tpath.read_text(encoding="utf-8").splitlines() if line.strip()]
        assert [line["type"] for line in lines] == ["user", "assistant", "user", "assistant", "user", "assistant"]

        done = subprocess.run(
            ["node", str(CORE), "transcript", str(tpath)],
            capture_output=True, text=True, encoding="utf-8", cwd=str(ROOT),
        )
        assert done.returncode == 0, done.stderr
        text = done.stdout
        for piece in ("fix the ledger", "[terminal] node core/docket.js check",
                      "[result] exit 0", "[patch] /p/core/docket.js", "[result] patched", "Done."):
            assert piece in text, (piece, text)

        # The subscribed wrapper skips the stop when the profile timeout cannot outlast it.
        empty_home = tmp / "home"
        empty_home.mkdir()
        saved = os.environ.get("HERMES_HOME")
        os.environ["HERMES_HOME"] = str(empty_home)
        try:
            before = tpath.read_text(encoding="utf-8")
            assert judge.on_turn_before_verify(ctx, verify_event("sess-1", final_response="SKIPPED")) is None
            assert tpath.read_text(encoding="utf-8") == before, "skipped stop wrote nothing"
        finally:
            if saved is None:
                os.environ.pop("HERMES_HOME", None)
            else:
                os.environ["HERMES_HOME"] = saved
        print("transcript + stop: ok (JSONL read by core transcript; stop args, input, 705 s guard)")


def check_block_and_reentry():
    judge = load()
    judge._continued.clear()
    block = json.dumps({
        "decision": "block",
        "reason": "The docket's judge recorded FAIL for this stop's diff (core/docket.js), 1 located failure:\n"
                  "D7 broke\nThe route is an addendum through /rule, not a rewrite. This stop cannot stand; "
                  "the stop that follows this block in the same turn is allowed.",
    })
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        ctx = FakeCtx(tmp / "data", str(tmp), "sess-b")

        # attempt > 0 alone is not a docket re-entry (Hermes' own verify nudges raise attempt).
        runner = Runner(out=block)
        got = judge.turn_before_verify(ctx, verify_event("sess-b", attempt=2), runner=runner)
        assert isinstance(got, ContinueTurn) and got.message == json.loads(block)["reason"], got
        assert json.loads(runner.calls[0][2])["stop_hook_active"] is False

        # The next stop in the same turn is a re-entry: stop_hook_active true, allowed once.
        runner2 = Runner(out="")
        assert judge.turn_before_verify(ctx, verify_event("sess-b", attempt=3), runner=runner2) is None
        assert json.loads(runner2.calls[0][2])["stop_hook_active"] is True
        runner3 = Runner(out="")
        assert judge.turn_before_verify(ctx, verify_event("sess-b", attempt=4), runner=runner3) is None
        assert json.loads(runner3.calls[0][2])["stop_hook_active"] is False

        # A block does not leak into the next turn: turn.before_start clears it.
        runner4 = Runner(out=block)
        assert isinstance(judge.turn_before_verify(ctx, verify_event("sess-b", attempt=5), runner=runner4), ContinueTurn)
        judge.turn_before_start(ctx, SimpleNamespace(
            session_id="sess-b", turn_id="t2", is_first_turn=False, user_message="next question",
        ))
        runner5 = Runner(out="")
        assert judge.turn_before_verify(ctx, verify_event("sess-b", attempt=0), runner=runner5) is None
        assert json.loads(runner5.calls[0][2])["stop_hook_active"] is False

        # A judge session skips the stop and the recorder; a non-zero exit allows the stop.
        os.environ["DOCKET_JUDGE"] = "sess-b"
        try:
            before = (tmp / "data" / "transcripts" / "sess-b.jsonl").read_text(encoding="utf-8")
            runner6 = Runner(out=block)
            assert judge.turn_before_verify(ctx, verify_event("sess-b", attempt=0), runner=runner6) is None
            assert runner6.calls == []
            judge.turn_before_start(ctx, SimpleNamespace(
                session_id="sess-b", turn_id="t3", is_first_turn=False, user_message="ignored",
            ))
            judge.before_call_record(ctx, SimpleNamespace(
                session_id="sess-b", tool_name="terminal", tool_call_id="c9", args={"command": "echo hi"},
            ))
            judge.transform_result(ctx, SimpleNamespace(
                session_id="sess-b", tool_name="terminal", tool_call_id="c9", result="hi",
            ))
            after = (tmp / "data" / "transcripts" / "sess-b.jsonl").read_text(encoding="utf-8")
            assert before == after
        finally:
            os.environ.pop("DOCKET_JUDGE", None)

        runner7 = Runner(out=block, code=2)
        assert judge.turn_before_verify(ctx, verify_event("sess-b", attempt=0), runner=runner7) is None
        assert judge.parse_block("") is None and judge.parse_block("{}") is None
    print("block + re-entry: ok (ContinueTurn on block; own-continuation only; judge session skipped)")


def check_real_core_allow():
    judge = load()
    judge._continued.clear()
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        ctx = FakeCtx(tmp / "data", str(tmp), "sess-ungov")
        got = judge.turn_before_verify(ctx, verify_event("sess-ungov", attempt=0), runner=None)
        assert got is None, got                                   # no ledger: gate SKIP -> allowed
        tpath = tmp / "data" / "transcripts" / "sess-ungov.jsonl"
        assert tpath.is_file() and "Done." in tpath.read_text(encoding="utf-8")
    print("real core: ok (ungoverned stop allowed, transcript written)")


def check_real_core_block():
    """A governed stop through the real core: judge records nothing -> block -> ContinueTurn;
    the stop that follows it in the same turn is allowed (stop_hook_active true)."""
    judge = load()
    judge._continued.clear()
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        proj = tmp / "gov"
        shutil.copytree(ROOT / "test" / "fixture", proj)
        for argv in (["git", "init", "-q", "."], ["git", "config", "user.email", "t@t"],
                     ["git", "config", "user.name", "t"], ["git", "add", "-A"],
                     ["git", "commit", "-qm", "base"]):
            subprocess.run(argv, cwd=str(proj), check=True, capture_output=True)
        with open(proj / "app.js", "a", encoding="utf-8") as fh:
            fh.write("\n// touched\n")
        env = os.environ.copy()
        env["DOCKET_PLUGIN_ROOT"] = str(ROOT)
        env.pop("DOCKET_JUDGE", None)
        start = subprocess.run(
            ["node", str(CORE), "status", "--session-start"],
            input=json.dumps({"session_id": "s-gov", "cwd": str(proj), "source": "cli"}),
            cwd=str(proj), env=env, capture_output=True, text=True, encoding="utf-8",
        )
        assert start.returncode == 0, start.stderr
        ctx = FakeCtx(tmp / "data", str(proj), "s-gov")

        def runner(core, args, stdin, cwd, timeout):
            args2 = list(args)
            args2[args2.index("--judge") + 1] = "true"      # a judge that ends with no record
            return subprocess.run(
                ["node", str(core), *args2], input=stdin, cwd=cwd, env=env,
                capture_output=True, text=True, encoding="utf-8", errors="replace",
                timeout=timeout,
            )

        got = judge.turn_before_verify(ctx, verify_event("s-gov", attempt=0, changed=["app.js"]), runner=runner)
        assert isinstance(got, ContinueTurn), got
        assert "no verdict" in got.message and "app.js" in got.message, got.message
        got2 = judge.turn_before_verify(ctx, verify_event("s-gov", attempt=1, changed=["app.js"]), runner=runner)
        assert got2 is None, got2
        assert "s-gov" not in judge._continued
    print("real core block: ok (no-verdict block -> ContinueTurn; re-entry allowed)")


def check():
    check_held()
    check_guard()
    check_transcript_and_stop()
    check_block_and_reentry()
    check_real_core_allow()
    check_real_core_block()
    print("judge: ok (held under 600 s; wired and checked at 730 s)")


if __name__ == "__main__":
    check()
