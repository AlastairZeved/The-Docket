#!/usr/bin/env python3
"""Self-check for hermes/plugin.yaml and hermes/__init__.py — the plugin skeleton, without Hermes.

    python3 hermes/test_plugin.py

Checks the manifest the SDK reads (name, the verified requires_hermes floor, the three hooks it
declares against the hooks the package registers, no privileged capabilities), that the package
wires its four parts, the core resolver's order from docs/HERMES-BINDING.md, and that run_core
names the checkout holding the core as DOCKET_PLUGIN_ROOT.
"""

import importlib.util
import os
import re
import shutil
import subprocess
import sys
import tempfile
import types
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


class FakeHookSet:
    def __init__(self):
        self.tool = types.SimpleNamespace(before_call="pre_tool_call", transform_result="transform_tool_result")
        self.turn = types.SimpleNamespace(before_start="pre_llm_call", before_verify="pre_verify")


class FakePlugin:
    """The Plugin methods the parts call, recording every declaration."""

    def __init__(self):
        self.hooks = []
        self.skills = []
        self.commands = []
        self.env = []

    def on(self, hook):
        def register(fn):
            self.hooks.append(hook)
            return fn

        return register

    def skill(self, name, path, description=""):
        self.skills.append(name)

    def command(self, name, description="", **kwargs):
        def declare(fn):
            self.commands.append(name)
            return fn

        return declare

    def session_env(self, names, resolver):
        self.env.append((tuple(names), resolver))


def load():
    """Import the package as `hermes` against a stub SDK and a scratch HERMES_HOME (30 s default)."""
    hooks = FakeHookSet()
    sdk = types.ModuleType("hermes_sdk")
    sdk.Plugin = FakePlugin
    hooks_module = types.ModuleType("hermes_sdk.hooks")
    hooks_module.tool = hooks.tool
    hooks_module.turn = hooks.turn
    sdk.hooks = hooks_module
    sdk.turn = hooks.turn
    home = tempfile.mkdtemp(prefix="docket-plugin-home-")
    os.environ["HERMES_HOME"] = home
    os.environ.pop("DOCKET_PLUGIN_ROOT", None)
    sys.modules["hermes_sdk"] = sdk
    sys.modules["hermes_sdk.hooks"] = hooks_module
    spec = importlib.util.spec_from_file_location(
        "hermes", HERE / "__init__.py", submodule_search_locations=[str(HERE)]
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules["hermes"] = module
    spec.loader.exec_module(module)
    return module, home


def touch_core(directory):
    path = Path(directory) / "core" / "docket.js"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("// stub core\n", encoding="utf-8")
    return path.resolve()


def check():
    module, home = load()
    tmp = Path(tempfile.mkdtemp(prefix="docket-plugin-"))
    try:
        # The manifest: name, verified floor, three generated hooks, no privileged capability.
        text = (HERE / "plugin.yaml").read_text(encoding="utf-8")
        assert re.search(r"^name:\s*the-docket$", text, re.M), text
        assert re.search(r'^requires_hermes:\s*"?>=1\.1\.0"?$', text, re.M), text
        assert re.search(r"^python_dependencies:\s*\[\]$", text, re.M), text
        assert not re.search(r"^capabilities:", text, re.M), text
        declared = set(re.findall(r"^\s+-\s+(\S+)$", text, re.M))
        assert declared == {"pre_llm_call", "pre_tool_call", "transform_tool_result"}, declared

        # The skeleton wires the four parts, and the hooks registered are the hooks declared.
        assert module.WIRED == ("near", "session", "intakes", "judge"), module.WIRED
        assert set(module.plugin.hooks) == declared, set(module.plugin.hooks)
        assert module.plugin.skills == ["rule", "constitute", "docket", "docket-judge"]
        assert module.plugin.commands == ["rule", "constitute", "docket", "docket-judge"]
        assert [names for names, _ in module.plugin.env] == [("DOCKET_PLUGIN_ROOT",)]
        assert module.plugin.env[0][1]("s").get("DOCKET_PLUGIN_ROOT") == str(ROOT)

        # The core resolver, in the order docs/HERMES-BINDING.md names.
        package = tmp / "repo" / "plugins" / "hermes"
        package.mkdir(parents=True)
        saved_package = module.PACKAGE_DIR
        module.PACKAGE_DIR = package
        try:
            explicit = touch_core(tmp / "explicit")
            os.environ["DOCKET_PLUGIN_ROOT"] = str(tmp / "explicit")
            assert module.core_path(cwd=tmp) == explicit, "DOCKET_PLUGIN_ROOT comes first"
            os.environ.pop("DOCKET_PLUGIN_ROOT", None)

            checkout = touch_core(tmp / "repo")
            assert module.core_path() == checkout, "the checkout up from the package dir"
            checkout.unlink()

            project = tmp / "proj"
            project.mkdir()
            own = touch_core(project)
            named_core = touch_core(tmp / "named")
            crumb = project / ".docket" / "core"
            crumb.parent.mkdir()
            crumb.write_text(str(named_core) + "\n", encoding="utf-8")
            assert module.core_path(cwd=project) == named_core, "the .docket/core breadcrumb before the project's own core"
            crumb.unlink()
            assert module.core_path(cwd=project) == own, "the project's own core/docket.js"
            sub = project / "src" / "deep"
            sub.mkdir(parents=True)
            assert module.core_path(cwd=sub) == own, "the project's core up from a subdirectory"

            empty = tmp / "empty"
            empty.mkdir()
            assert module.core_path(cwd=empty) is None, "no core anywhere resolves to None"
        finally:
            module.PACKAGE_DIR = saved_package

        # run_core hands the checkout holding core/ as DOCKET_PLUGIN_ROOT.
        chk = tmp / "run" / "checkout"
        core = chk / "core" / "docket.js"
        core.parent.mkdir(parents=True)
        core.write_text('process.stdout.write(process.env.DOCKET_PLUGIN_ROOT || "");\n', encoding="utf-8")
        done = module.run_core(core, [])
        assert done.returncode == 0, done.stderr
        assert done.stdout == str(chk.resolve()), done.stdout
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        shutil.rmtree(home, ignore_errors=True)

    print("plugin: ok (manifest hooks match registrations, core resolver order, run_core root)")


if __name__ == "__main__":
    check()
