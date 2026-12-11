"""Shared test helpers.

Git is slow to start on Windows (about half a second per command on some PCs), and many tests need
the same throwaway repositories. `git_template` builds each kind once per test run, and every test
gets its own copy, which is only a file copy. Remotes are relative paths ("../github.git"), so a
copied clone pushes to its own copied "GitHub", never to the template or anywhere real."""

import os
import shutil
import sys
import subprocess
from pathlib import Path

import pytest


def run_git(cwd, *args):
    done = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, stdin=subprocess.DEVNULL)
    assert done.returncode == 0, done.stderr
    return done.stdout


def _ignore_vanished(src, names):
    # git may write and remove a temporary file while we copy; skip whatever is already gone
    return [n for n in names if not os.path.exists(os.path.join(src, n))]


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))  # main.py lives at the top of the repository


@pytest.fixture(autouse=True)
def _app_home_in_tmp(tmp_path, monkeypatch):
    """No test ever reads or writes the real ~/.codex-app (CODEX_APP_HOME).

    config.APP_HOME is read when the app starts, and two modules copied it at import time (main.py and
    sessions.py), so all three are pointed at a per-test folder. The other modules (costs, prefs, memory,
    schedule, plugins, browser, export) read config.APP_HOME each time. CODEX_APP_HOME is set too, for any
    program a test starts. A test may still point them somewhere else with its own monkeypatch."""
    import main
    from codex_app import config, sessions
    home = tmp_path / "codex-app-home"
    for module in (config, sessions, main):
        monkeypatch.setattr(module, "APP_HOME", home)
    monkeypatch.setenv("CODEX_APP_HOME", str(home))
    return home


@pytest.fixture(scope="session")
def git_template(tmp_path_factory):
    """git_template(name, build) -> a fresh copy of the folder `build(folder)` made, built once per run."""
    built = {}

    def copy(name: str, build, into: Path) -> Path:
        if name not in built:
            folder = tmp_path_factory.mktemp(f"template-{name}")
            build(folder)
            built[name] = folder
        target = into / name
        shutil.copytree(built[name], target, ignore=_ignore_vanished)
        return target
    return copy
