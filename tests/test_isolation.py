"""Tests never touch your own ~/.codex-app: a task run through the app writes only to a test folder."""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import openai_codex as sdk  # noqa: E402

from codex_app import browser, config, costs, export, memory, plugins, prefs, schedule, sessions  # noqa: E402
from codex_app.config import Settings  # noqa: E402
from test_app import FakeCodex, answer  # noqa: E402

REAL_HOME = Path.home()  # read before any test can patch it


def snapshot(folder: Path) -> dict:
    """Every file under `folder` with its size and change time; {} when the folder is not there."""
    if not folder.exists():
        return {}
    return {str(p.relative_to(folder)): (p.stat().st_size, p.stat().st_mtime_ns)
            for p in folder.rglob("*") if p.is_file()}


def test_every_app_data_path_is_in_the_test_folder(tmp_path):
    import main
    home = tmp_path / "codex-app-home"
    assert config.APP_HOME == sessions.APP_HOME == main.APP_HOME == home
    assert os.environ["CODEX_APP_HOME"] == str(home)  # programs a test starts get it too
    for path in (costs._log_file(), costs._prices_file(), prefs._file(), memory._file(), schedule._file(),
                 plugins._recorded_file(), browser.log_file(), export.default_path(tmp_path), sessions.sessions_dir()):
        assert path.is_relative_to(home), path


def test_a_task_through_the_app_leaves_the_real_home_alone(tmp_path, monkeypatch):
    import main
    real_app_home = REAL_HOME / ".codex-app"
    before = snapshot(real_app_home)
    fake_home = tmp_path / "user-home"
    fake_home.mkdir()
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: fake_home))  # anything that asks for ~ at run time

    project = tmp_path / "project"
    project.mkdir()
    app = main.App(FakeCodex({1: [answer("done")]}), sdk, project, Settings(), "single")
    app.run_task("hello")
    app.command("/exit")

    written = snapshot(config.APP_HOME)
    assert "usage.jsonl" in written and any(k.startswith("sessions") for k in written)  # the task did save things
    assert list(fake_home.iterdir()) == []  # nothing under a home folder
    assert snapshot(real_app_home) == before  # and the real ~/.codex-app is exactly as it was
