"""Tests for hermes/session.py: call 2 of the Hermes binding (the docket at a session's start).

Run from the repository root:  python3 test/hermes_session.py
The module is loaded by path so the tests run without the Hermes host installed; where the real
core runs, it is the repository's own core/docket.js on a copy of test/fixture in a git repo.
"""

import dataclasses
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

REPO = Path(__file__).resolve().parent.parent


def load_session():
    spec = importlib.util.spec_from_file_location("docket_hermes_session", REPO / "hermes" / "session.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


session = load_session()


@dataclasses.dataclass
class FakeAddContext:
    text: str


class FakeTurn:
    before_start = "turn.before_start"


def fake_sdk():
    sdk = types.ModuleType("hermes_sdk")
    hooks = types.ModuleType("hermes_sdk.hooks")
    hooks.AddContext = FakeAddContext
    actions = types.ModuleType("hermes_sdk.actions")
    actions.AddContext = FakeAddContext
    sdk.hooks = hooks
    sdk.actions = actions
    sdk.turn = FakeTurn
    return sdk


def commit_all(repo):
    subprocess.run(["git", "init", "-q", "."], cwd=repo, check=True)
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
    subprocess.run(
        ["git", "-c", "user.email=t@example.com", "-c", "user.name=t", "commit", "-q", "-m", "init"],
        cwd=repo, check=True,
    )
    return subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo, check=True, capture_output=True, text=True).stdout.strip()


def copy_fixture(dest):
    src = REPO / "test" / "fixture"
    for item in src.iterdir():
        target = dest / item.name
        if item.is_dir():
            shutil.copytree(item, target)
        else:
            shutil.copy2(item, target)


class SessionStartTest(unittest.TestCase):
    def setUp(self):
        session._seen.clear()
        self.addCleanup(session._seen.clear)
        sdk = fake_sdk()
        patcher = mock.patch.dict(sys.modules, {"hermes_sdk": sdk, "hermes_sdk.hooks": sdk.hooks, "hermes_sdk.actions": sdk.actions})
        patcher.start()
        self.addCleanup(patcher.stop)

    def temp_dir(self):
        d = Path(tempfile.mkdtemp(prefix="docket-session-"))
        self.addCleanup(shutil.rmtree, d, True)
        return d

    def fake_node(self, tmp):
        """A node stub in tmp/bin that records each call and prints FAKE_OUT."""
        bindir = tmp / "bin"
        bindir.mkdir()
        node = bindir / "node"
        node.write_text(
            "#!/bin/sh\n"
            "n=$(cat \"$FAKE_COUNT\" 2>/dev/null || echo 0); n=$((n+1)); echo \"$n\" > \"$FAKE_COUNT\"\n"
            "cat > \"$FAKE_DIR/stdin.$n\"\n"
            "printf '%s\\n' \"$@\" > \"$FAKE_DIR/args.$n\"\n"
            "printf '%s\\n' \"$PWD\" > \"$FAKE_DIR/cwd.$n\"\n"
            "printf '%s\\n' \"$DOCKET_PLUGIN_ROOT\" > \"$FAKE_DIR/root.$n\"\n"
            "printf '%s' \"$FAKE_OUT\"\n"
            "exit \"$FAKE_EXIT\"\n",
            encoding="utf-8",
        )
        node.chmod(0o755)
        root = tmp / "plugin"
        (root / "core").mkdir(parents=True)
        (root / "core" / "docket.js").write_text("", encoding="utf-8")
        env = {
            "PATH": str(bindir) + os.pathsep + os.environ.get("PATH", ""),
            "FAKE_COUNT": str(tmp / "count"),
            "FAKE_DIR": str(tmp),
            "FAKE_OUT": "Docket — fake ledger\n",
            "FAKE_EXIT": "0",
            "DOCKET_PLUGIN_ROOT": str(root),
        }
        return root, env

    def ctx(self, sid="sess-1", cwd="/tmp", source="cli"):
        return SimpleNamespace(session=SimpleNamespace(session_id=sid, cwd=cwd, source=source))

    def event(self, sid="sess-1", first=True):
        return SimpleNamespace(session_id=sid, is_first_turn=first)

    def test_first_turn_runs_core_and_returns_add_context(self):
        tmp = self.temp_dir()
        root, env = self.fake_node(tmp)
        cwd = str(tmp / "work")
        Path(cwd).mkdir()
        with mock.patch.dict(os.environ, env, clear=False):
            os.environ.pop("DOCKET_JUDGE", None)
            answer = session.on_turn_before_start(self.ctx(cwd=cwd), self.event())
        self.assertEqual(answer, FakeAddContext("Docket — fake ledger\n"))
        self.assertEqual((tmp / "args.1").read_text(encoding="utf-8").splitlines(),
                         [str(root / "core" / "docket.js"), "status", "--session-start"])
        self.assertEqual(json.loads((tmp / "stdin.1").read_text(encoding="utf-8")),
                         {"session_id": "sess-1", "cwd": cwd, "source": "cli"})
        self.assertEqual((tmp / "cwd.1").read_text(encoding="utf-8").strip(), cwd)
        self.assertEqual((tmp / "root.1").read_text(encoding="utf-8").strip(), str(root))

    def test_second_turn_in_a_session_is_silent_and_a_new_session_runs(self):
        tmp = self.temp_dir()
        root, env = self.fake_node(tmp)
        with mock.patch.dict(os.environ, env, clear=False):
            os.environ.pop("DOCKET_JUDGE", None)
            self.assertIsNotNone(session.on_turn_before_start(self.ctx(), self.event()))
            self.assertIsNone(session.on_turn_before_start(self.ctx(), self.event(first=False)))
            self.assertEqual((tmp / "count").read_text(encoding="utf-8").strip(), "1")
            second = session.on_turn_before_start(self.ctx(sid="sess-2", source="tool"), self.event(sid="sess-2"))
            self.assertIsNotNone(second)
            self.assertEqual((tmp / "count").read_text(encoding="utf-8").strip(), "2")
            self.assertEqual(json.loads((tmp / "stdin.2").read_text(encoding="utf-8"))["source"], "tool")

    def test_judge_session_is_silent(self):
        tmp = self.temp_dir()
        root, env = self.fake_node(tmp)
        with mock.patch.dict(os.environ, {**env, "DOCKET_JUDGE": "sess-1"}, clear=False):
            self.assertIsNone(session.on_turn_before_start(self.ctx(), self.event()))
        self.assertFalse((tmp / "count").exists())

    def test_nonzero_exit_is_silent(self):
        tmp = self.temp_dir()
        root, env = self.fake_node(tmp)
        with mock.patch.dict(os.environ, {**env, "FAKE_EXIT": "2"}, clear=False):
            os.environ.pop("DOCKET_JUDGE", None)
            self.assertIsNone(session.on_turn_before_start(self.ctx(), self.event()))

    def test_missing_node_is_silent(self):
        tmp = self.temp_dir()
        root, env = self.fake_node(tmp)
        empty = tmp / "empty-bin"
        empty.mkdir()
        with mock.patch.dict(os.environ, {**env, "PATH": str(empty)}, clear=False):
            os.environ.pop("DOCKET_JUDGE", None)
            self.assertIsNone(session.on_turn_before_start(self.ctx(), self.event()))

    def test_unbound_session_falls_back_to_event_id_and_cwd(self):
        tmp = self.temp_dir()
        root, env = self.fake_node(tmp)

        class NoSession:
            @property
            def session(self):
                raise RuntimeError("No session bound to this invocation")

        with mock.patch.dict(os.environ, env, clear=False):
            os.environ.pop("DOCKET_JUDGE", None)
            answer = session.on_turn_before_start(NoSession(), self.event(sid="sess-9"))
        self.assertIsNotNone(answer)
        payload = json.loads((tmp / "stdin.1").read_text(encoding="utf-8"))
        self.assertEqual(payload["session_id"], "sess-9")
        self.assertEqual(payload["cwd"], os.getcwd())

    def test_register_subscribes_turn_before_start(self):
        seen = {}

        class Plugin:
            def on(self, event):
                seen["event"] = event
                return lambda fn: seen.setdefault("fn", fn)

        session.register(Plugin())
        self.assertEqual(seen["event"], "turn.before_start")
        self.assertIs(seen["fn"], session.on_turn_before_start)

    def test_real_core_prints_docket_records_base_and_writes_core_path(self):
        if not shutil.which("node") or not shutil.which("git"):
            self.skipTest("node and git are needed for the real core")
        tmp = self.temp_dir()
        copy_fixture(tmp)
        head = commit_all(tmp)
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("DOCKET_JUDGE", None)
            os.environ.pop("DOCKET_PLUGIN_ROOT", None)
            answer = session.on_turn_before_start(self.ctx(cwd=str(tmp)), self.event())
        self.assertIsNotNone(answer)
        self.assertIn("Docket — DECISIONS.md", answer.text)
        core_record = (tmp / ".docket" / "core").read_text(encoding="utf-8").strip()
        self.assertEqual(core_record, str((REPO / "core" / "docket.js").resolve()))
        state = json.loads((tmp / ".docket" / "verdict.json").read_text(encoding="utf-8"))
        self.assertEqual(state["sessions"]["sess-1"]["base"], head)

    def test_finds_core_in_session_cwd_and_in_the_crumb(self):
        tmp = self.temp_dir()
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("DOCKET_PLUGIN_ROOT", None)
            plugin_file = tmp / "installed" / "session.py"
            plugin_file.parent.mkdir()
            plugin_file.write_text("", encoding="utf-8")
            self.assertEqual(session._find_core(plugin_file=str(plugin_file)), (None, None))

            project = tmp / "project"
            (project / "core").mkdir(parents=True)
            core = project / "core" / "docket.js"
            core.write_text("", encoding="utf-8")
            self.assertEqual(session._find_core(cwd=str(project), plugin_file=str(plugin_file)),
                             (project, core))

            other = tmp / "other"
            (other / ".docket").mkdir(parents=True)
            (other / ".docket" / "core").write_text(str(core) + "\n", encoding="utf-8")
            self.assertEqual(session._find_core(cwd=str(other), plugin_file=str(plugin_file)),
                             (project, core))

    def test_ungoverned_tree_prints_nothing(self):
        if not shutil.which("node") or not shutil.which("git"):
            self.skipTest("node and git are needed for the real core")
        tmp = self.temp_dir()
        (tmp / "README.md").write_text("plain tree", encoding="utf-8")
        commit_all(tmp)
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("DOCKET_JUDGE", None)
            os.environ.pop("DOCKET_PLUGIN_ROOT", None)
            self.assertIsNone(session.on_turn_before_start(self.ctx(cwd=str(tmp)), self.event()))
        self.assertFalse((tmp / ".docket").exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
