#!/usr/bin/env python3
"""Self-check for hermes/intakes.py — the skills, the commands and their splice, without Hermes.

    python3 hermes/test_intakes.py

Checks what the SDK will read from this module against a stub of the SDK's own rules: skill names
and package-relative paths, slash-command callbacks taking (ctx, raw_args), the DOCKET_PLUGIN_ROOT
resolver, and what each command queues with ctx.session.inject — the core's own intake text, the
principles list and the absolute path of this checkout's core.
"""

import importlib.util
import inspect
import os
import re
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def load():
    os.environ.pop("DOCKET_PLUGIN_ROOT", None)
    spec = importlib.util.spec_from_file_location("docket_hermes_intakes", HERE / "intakes.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class FakePlugin:
    """The three Plugin methods intakes.py uses, with the validations the Hermes SDK applies."""

    def __init__(self):
        self.skills = {}
        self.commands = {}
        self.env = []

    def skill(self, name, path, description=""):
        if not re.fullmatch(r"[a-zA-Z0-9_-]+", name):
            raise ValueError("Invalid skill name: %r" % name)
        resolved = (HERE / path).resolve()
        if not resolved.is_relative_to(HERE.resolve()) or not resolved.is_file():
            raise ValueError("Expected a skill file inside the package: %s" % path)
        self.skills[name] = (resolved, description)

    def command(self, name, description="", *, args_hint="", **kwargs):
        if not all(word.replace("-", "_").isidentifier() for word in [name]):
            raise ValueError("Invalid extension name: %r" % name)

        def declare(fn):
            inspect.signature(fn).bind(None, "")  # the SDK's declaration(fn).bind(None, "") check
            self.commands[name] = (fn, description, args_hint)
            return fn

        return declare

    def session_env(self, names, resolver):
        if not callable(resolver):
            raise TypeError("session env resolver must be callable")
        self.env.append((tuple(names), resolver))


class FakeSession:
    def __init__(self, cwd, accept=True):
        self.cwd = cwd
        self.accept = accept
        self.injected = []

    def inject(self, text):
        if not self.accept:
            return False
        self.injected.append(text)
        return True


class FakeCtx:
    def __init__(self, cwd, accept=True):
        self.session = FakeSession(cwd, accept)


def check():
    intakes = load()
    plugin = FakePlugin()
    intakes.register(plugin)

    # Declarations: four skills, four slash commands, DOCKET_PLUGIN_ROOT for the session's shell.
    assert set(plugin.skills) == {"rule", "constitute", "docket", "docket-judge"}, plugin.skills
    assert set(plugin.commands) == {"rule", "constitute", "docket", "docket-judge"}, plugin.commands
    assert plugin.env == [
        (("DOCKET_PLUGIN_ROOT",), plugin.env[0][1])
    ]
    assert plugin.env[0][1]("any-session") == {"DOCKET_PLUGIN_ROOT": str(ROOT)}
    for name, (path, description) in plugin.skills.items():
        assert description, name
        text = path.read_text(encoding="utf-8")
        assert text.startswith("---\nname: %s\n" % name), path
        if name == "docket-judge":
            assert ".docket/core" in text and "protocol" in text, path
        else:
            assert 'DOCKET_PLUGIN_ROOT/core/docket.js' in text, path

    # /rule queues the intake and the principles list, with the core's absolute path.
    ctx = FakeCtx(str(ROOT))
    receipt = plugin.commands["rule"][0](ctx, '--addendum D12 "why"')
    assert receipt and "spliced" in receipt, receipt
    assert len(ctx.session.injected) == 1
    message = ctx.session.injected[0]
    assert "# The /rule intake" in message, message[:200]
    assert "The principles to choose from" in message
    assert 'The arguments given: `--addendum D12 "why"`' in message
    assert 'node "%s" <subcommand>' % (ROOT / "core" / "docket.js") in message

    # /constitute queues the constitute intake; no arguments named: "none".
    ctx = FakeCtx(str(ROOT))
    assert plugin.commands["constitute"][0](ctx, "")
    message = ctx.session.injected[0]
    assert "# The /constitute intake" in message and "AGENTS.md" in message
    assert 'node "%s" constitute --answers' % (ROOT / "core" / "docket.js") in message

    # /docket runs the named subcommand and returns the core's output as printed, queueing nothing.
    ctx = FakeCtx(str(ROOT))
    out = plugin.commands["docket"][0](ctx, "query witness")
    assert out.strip(), out
    assert ctx.session.injected == []
    ctx = FakeCtx(str(ROOT))
    status = plugin.commands["docket"][0](ctx, "")
    assert status.strip() and "witness" in status.lower(), status
    ctx = FakeCtx(str(ROOT))
    refused = plugin.commands["docket"][0](ctx, "nonsense")
    assert "unknown subcommand" in refused, refused

    # /docket-judge queues the read-only hand judge.
    ctx = FakeCtx(str(ROOT))
    assert plugin.commands["docket-judge"][0](ctx, "")
    assert ".docket/core" in ctx.session.injected[0]
    assert "manual" in ctx.session.injected[0]

    # A host that refuses the queue (a messaging gateway without allow_gateway_injection): /rule
    # returns the whole splice so the intake is not lost.
    ctx = FakeCtx(str(ROOT), accept=False)
    out = plugin.commands["rule"][0](ctx, "")
    assert "allow_gateway_injection" in out and "# The /rule intake" in out, out[:200]

    # An install of `hermes/` alone (owner/repo#hermes): the package has no core beside it, so
    # the core is the project's own core/docket.js (before any breadcrumb exists) or the
    # project's .docket/core; with neither, the command says so and splices nothing; and
    # DOCKET_PLUGIN_ROOT is unset for the model's shell rather than pointing at a coreless dir.
    saved_package = intakes.PACKAGE
    tmp = Path(tempfile.mkdtemp(prefix="docket-intakes-"))
    try:
        intakes.PACKAGE = tmp / "plugins" / "the-docket"
        intakes.PACKAGE.mkdir(parents=True)
        fake_core = 'process.stdout.write("CORE " + process.argv.slice(2).join(" ") + "\\n");\n'

        # nothing anywhere: /docket and /rule refuse cleanly and queue nothing (run outside the
        # checkout, so neither the cwd nor its parents carry this repository's core)
        empty = tmp / "empty"
        empty.mkdir()
        old_cwd = os.getcwd()
        os.chdir(empty)
        ctx = FakeCtx(str(empty))
        assert "no core found" in plugin.commands["docket"][0](ctx, ""), ctx.session.injected
        assert "no core found" in plugin.commands["rule"][0](ctx, "")
        assert ctx.session.injected == [], ctx.session.injected
        os.chdir(old_cwd)

        # the project's own core/docket.js answers before .docket/core is written
        project = tmp / "project"
        (project / "core").mkdir(parents=True)
        (project / "core" / "docket.js").write_text(fake_core, encoding="utf-8")
        ctx = FakeCtx(str(project))
        assert plugin.commands["docket"][0](ctx, "status") == "CORE status"
        ctx = FakeCtx(str(project))
        assert plugin.commands["rule"][0](ctx, ""), "spliced from the project's own core"
        assert "CORE intake rule" in ctx.session.injected[0]
        assert "CORE principles" in ctx.session.injected[0]
        assert 'node "%s" <subcommand>' % (project / "core" / "docket.js") in ctx.session.injected[0]

        # the breadcrumb wins once the session-start call has written it (FORMAT.md 16)
        named = tmp / "named" / "core" / "docket.js"
        named.parent.mkdir(parents=True)
        named.write_text(fake_core, encoding="utf-8")
        (project / ".docket").mkdir()
        (project / ".docket" / "core").write_text(str(named) + "\n", encoding="utf-8")
        ctx = FakeCtx(str(project))
        assert plugin.commands["docket"][0](ctx, "status") == "CORE status"
        assert intakes.find_core(str(project)) == named.resolve(), intakes.find_core(str(project))

        # the session env: no core beside this package -> DOCKET_PLUGIN_ROOT is unset (None)
        bare = FakePlugin()
        intakes.register(bare)
        assert bare.env[0][1]("any-session") == {"DOCKET_PLUGIN_ROOT": None}, bare.env[0][1]("any-session")
    finally:
        intakes.PACKAGE = saved_package
        shutil.rmtree(tmp, ignore_errors=True)

    print("intakes: ok (4 skills, 4 commands, splice, hand judge, fresh-install core order checked)")


if __name__ == "__main__":
    check()
