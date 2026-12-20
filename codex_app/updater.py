"""Keeping Codex App and the Codex engine up to date.

Two things update:

1. The app itself. The app folder is a git clone of the app's GitHub repository. Updating means
   downloading the new commits from GitHub (git fetch) and moving to them (git pull --ff-only).
   If requirements.txt changed, the packages are installed again.
2. The Codex engine: OpenAI's `openai-codex` package from PyPI, which brings the Codex program.
   requirements.txt says which engine versions this app accepts; the newest accepted one is
   installed, checked, and rolled back if it doesn't start.

Your settings (environment variables) and saved conversations (~/.codex-app) are outside the app
folder, so an update never touches them. An app update is refused while you have uncommitted changes
to the app's own files, so nothing you edited is overwritten."""

import importlib.metadata
import json
import logging
import re
import subprocess
import sys
import threading
import time
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Optional

from . import __version__

logger = logging.getLogger(__name__)

APP_DIR = Path(__file__).resolve().parents[1]
CHECK_EVERY = 24 * 3600  # seconds between automatic checks
_VERSION = re.compile(r'__version__\s*=\s*["\']([^"\']+)["\']')

ENGINE_PACKAGE = "openai-codex"
PYPI_URL = f"https://pypi.org/pypi/{ENGINE_PACKAGE}/json"


@dataclass
class UpdateStatus:
    ok: bool                       # False if the check itself could not be done
    message: str = ""
    current: str = __version__
    latest: str = ""
    behind: int = 0                # new commits on GitHub that this copy doesn't have
    ahead: int = 0                 # local commits that aren't on GitHub
    notes: list = field(default_factory=list)  # commit subjects of the new commits

    @property
    def available(self) -> bool:
        return self.ok and self.behind > 0


def _git(app_dir: Path, *args, timeout: int = 30) -> subprocess.CompletedProcess:
    # stdin=DEVNULL: the background update check runs while the app reads your typing; on Windows a git
    # that inherits that input can hang at start.
    return subprocess.run(["git", *args], cwd=app_dir, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=timeout, stdin=subprocess.DEVNULL)


def _version_in(text: str) -> str:
    match = _VERSION.search(text or "")
    return match.group(1) if match else ""


def local_version(app_dir: Path = APP_DIR) -> str:
    try:
        return _version_in((app_dir / "codex_app" / "__init__.py").read_text(encoding="utf-8")) or __version__
    except OSError:
        return __version__


_SECTION = re.compile(r"^## +(\S+)[^\n]*\n(.*?)(?=^## |\Z)", re.MULTILINE | re.DOTALL)


def changelog_section(text: str, version: str) -> str:
    """The CHANGELOG.md text under "## <version> ...", without its heading, or ""."""
    for found, body in _SECTION.findall(text or ""):
        if found == version:
            return body.strip()
    return ""


def changelog_between(text: str, current: str, latest: str) -> list[str]:
    """The CHANGELOG.md entries of the versions after `current` up to `latest`, newest first, one line each
    ("1.7.0: --json: one task ..."). Wrapped lines are joined; markdown emphasis is dropped."""
    from packaging.version import InvalidVersion, Version
    try:
        low, high = Version(current), Version(latest)
    except InvalidVersion:
        return []
    notes = []
    for found, body in _SECTION.findall(text or ""):
        try:
            version = Version(found)
        except InvalidVersion:
            continue  # "Unreleased" and the like
        if not low < version <= high:
            continue
        for entry in re.split(r"^- ", body, flags=re.MULTILINE)[1:]:
            line = " ".join(entry.split()).replace("**", "")
            notes.append(f"{found}: {line}")
    return notes


def check(app_dir: Path = APP_DIR, fetch: bool = True, timeout: int = 30) -> UpdateStatus:
    """Ask GitHub whether a newer version exists. Never changes any file."""
    current = local_version(app_dir)
    if not (app_dir / ".git").exists():
        return UpdateStatus(False, "This copy of the app isn't a git clone, so it can't update itself. "
                                   "Install it with 'git clone' (see README.md).", current)
    try:
        upstream = _git(app_dir, "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}", timeout=timeout)
        if upstream.returncode != 0:
            return UpdateStatus(False, "This copy has no GitHub branch to update from. "
                                       "Run: git push -u origin main", current)
        if fetch:
            fetched = _git(app_dir, "fetch", "--quiet", timeout=timeout)
            if fetched.returncode != 0:
                return UpdateStatus(False, "Could not reach GitHub to check for updates: "
                                           + (fetched.stderr.strip().splitlines() or ["unknown error"])[-1], current)
        counts = _git(app_dir, "rev-list", "--left-right", "--count", "HEAD...@{u}", timeout=timeout)
        ahead, behind = (int(n) for n in counts.stdout.split())
        latest = _version_in(_git(app_dir, "show", "@{u}:codex_app/__init__.py", timeout=timeout).stdout) or current
        notes = []
        if behind:
            # What's new, from GitHub's CHANGELOG.md; the commit titles if it says nothing about these versions.
            changelog = _git(app_dir, "show", "@{u}:CHANGELOG.md", timeout=timeout)
            notes = changelog_between(changelog.stdout, current, latest) if changelog.returncode == 0 else []
            notes = notes or _git(app_dir, "log", "--format=%s", "-n", "20", "HEAD..@{u}",
                                  timeout=timeout).stdout.splitlines()
    except FileNotFoundError:
        return UpdateStatus(False, "Git is not installed, so the app can't update itself.", current)
    except subprocess.TimeoutExpired:
        return UpdateStatus(False, "Checking for updates took too long; try again later.", current)
    except ValueError:
        return UpdateStatus(False, "Could not read the update information from git.", current)

    if behind == 0:
        message = f"Codex App {current} is up to date."
    else:
        message = f"Update available: {current} -> {latest} ({behind} new change{'s' if behind > 1 else ''})."
    return UpdateStatus(True, message, current, latest, behind, ahead, notes)


def apply(app_dir: Path = APP_DIR, install_packages: bool = True,
          status: Optional[UpdateStatus] = None) -> tuple[bool, str]:
    """Download and install the update. Returns (updated, message for the user)."""
    status = status or check(app_dir)
    if not status.ok:
        return False, status.message
    if not status.available:
        return False, status.message

    # Each line is "XY path"; the status letters can start with a space, so don't strip the output.
    changed = [line for line in _git(app_dir, "status", "--porcelain", "--untracked-files=no").stdout.splitlines()
               if line.strip()]
    if changed:
        files = ", ".join(line[3:] for line in changed[:5])
        return False, (f"Not updated: these app files have changes that aren't committed: {files}. "
                       "Commit them (or undo them with 'git restore <file>') and try again.")
    if status.ahead:
        return False, (f"Not updated: this copy has {status.ahead} commit(s) that aren't on GitHub. "
                       "Push them first (git push), then update.")

    old_requirements = _git(app_dir, "rev-parse", "HEAD:requirements.txt").stdout.strip()
    pulled = _git(app_dir, "pull", "--ff-only", "--quiet", timeout=120)
    if pulled.returncode != 0:
        return False, "The update failed: " + (pulled.stderr.strip() or pulled.stdout.strip() or "unknown git error")

    lines = [f"Updated Codex App {status.current} -> {local_version(app_dir)}."]
    lines += [f"  - {note}" for note in status.notes]

    new_requirements = _git(app_dir, "rev-parse", "HEAD:requirements.txt").stdout.strip()
    if install_packages and new_requirements != old_requirements:
        installed = subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-r",
                                    str(app_dir / "requirements.txt")], capture_output=True, text=True,
                                   stdin=subprocess.DEVNULL)
        if installed.returncode == 0:
            lines.append("The required packages were updated too.")
        else:
            lines.append("The packages could not be updated. Run: py -m pip install -r requirements.txt")
    lines.append("Restart the app to use the new version.")
    return True, "\n".join(lines)


# --- the Codex engine (openai-codex on PyPI) ------------------------------------------------------

@dataclass
class EngineStatus:
    ok: bool               # False if the check itself could not be done
    message: str = ""
    current: str = ""      # installed version ("" if not installed)
    latest: str = ""       # newest version this app accepts
    newest: str = ""       # newest version on PyPI, accepted or not

    @property
    def available(self) -> bool:
        return self.ok and bool(self.latest) and self.latest != self.current


def engine_requirement(app_dir: Path = APP_DIR) -> str:
    """The openai-codex line of requirements.txt, for example 'openai-codex>=0.171,<1'."""
    try:
        for line in (app_dir / "requirements.txt").read_text(encoding="utf-8").splitlines():
            line = line.split("#")[0].strip()
            if re.match(rf"{re.escape(ENGINE_PACKAGE)}\b", line, re.IGNORECASE):
                return line
    except OSError:
        pass
    return ENGINE_PACKAGE


def engine_version() -> str:
    try:
        return importlib.metadata.version(ENGINE_PACKAGE)
    except importlib.metadata.PackageNotFoundError:
        return ""


def _pypi_releases(timeout: int = 10) -> dict:
    request = urllib.request.Request(PYPI_URL, headers={"User-Agent": "codex-app-updater"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8")).get("releases", {})


def engine_check(app_dir: Path = APP_DIR, releases: Optional[Callable[[], dict]] = None,
                 current: Optional[str] = None) -> EngineStatus:
    """Ask PyPI for the newest Codex engine this app accepts. Never changes anything."""
    from packaging.requirements import Requirement
    from packaging.version import InvalidVersion, Version

    current = engine_version() if current is None else current
    spec = Requirement(engine_requirement(app_dir)).specifier
    try:
        found = (releases or _pypi_releases)()
    except Exception as e:
        return EngineStatus(False, f"Could not reach PyPI to check the Codex engine: {e}", current)

    usable = []
    for text, files in found.items():
        try:
            version = Version(text)
        except InvalidVersion:
            continue
        if version.is_prerelease or not files or all(f.get("yanked") for f in files):
            continue
        usable.append(version)
    if not usable:
        return EngineStatus(False, "PyPI listed no usable Codex engine versions.", current)

    newest = max(usable)
    accepted = [v for v in usable if spec.contains(v)]
    latest = str(max(accepted)) if accepted else ""
    newer = bool(latest) and (not current or Version(latest) > Version(current))
    if newer:
        message = f"Codex engine update available: {current or 'not installed'} -> {latest}."
    elif not current:
        # Nothing installed and nothing to install: a problem, not "up to date".
        return EngineStatus(False, f"The Codex engine is not installed, and PyPI has no version this app "
                                   f"accepts ('{spec}'). Newest on PyPI: {newest}.", current, "", str(newest))
    else:
        message = f"Codex engine {current} is up to date."
        if newest not in accepted and (not current or newest > Version(current)):
            message += f" (Version {newest} exists, but this app version accepts only '{spec}'.)"
    return EngineStatus(True, message, current, latest if newer else current, str(newest))


def _engine_starts() -> bool:
    """Check the newly installed Codex engine in a separate process: the app's self-test (selftest.py),
    which tries everything the app uses without a model turn. Without the app's main.py (an unusual
    install), only that the engine starts."""
    main = APP_DIR / "main.py"
    if main.is_file():
        cmd = [sys.executable, str(main), "--selftest", "--quiet"]
    else:
        cmd = [sys.executable, "-c", "import openai_codex as s\nwith s.Codex() as c:\n    c.metadata\n"]
    try:
        return subprocess.run(cmd, capture_output=True, timeout=300, cwd=str(APP_DIR),
                              stdin=subprocess.DEVNULL).returncode == 0
    except subprocess.TimeoutExpired:
        return False


def engine_apply(app_dir: Path = APP_DIR, status: Optional[EngineStatus] = None,
                 run: Callable = subprocess.run, starts: Callable[[], bool] = _engine_starts) -> tuple[bool, str]:
    """Install the newest accepted Codex engine. Goes back to the old one if the new one doesn't pass the
    app's self-test (`starts`).
    Run this while Codex is NOT running (the app does it in --update, before starting Codex)."""
    status = status or engine_check(app_dir)
    if not status.ok or not status.available:
        return False, status.message
    pip = [sys.executable, "-m", "pip", "install", "-q"]
    done = run(pip + [f"{ENGINE_PACKAGE}=={status.latest}"], capture_output=True, text=True)
    if done.returncode != 0:
        return False, ("The Codex engine could not be updated: "
                       + ((done.stderr or "").strip().splitlines() or ["pip failed"])[-1])
    if starts():
        return True, f"Updated the Codex engine {status.current} -> {status.latest}."
    if status.current:
        run(pip + [f"{ENGINE_PACKAGE}=={status.current}"], capture_output=True, text=True)
        return False, (f"Codex engine {status.latest} did not pass the self-test (it didn't start, or something "
                       f"Codex App uses changed), so version {status.current} was put back. Nothing changed.")
    return False, f"Codex engine {status.latest} was installed but did not pass the self-test (py main.py --selftest)."


def update_everything(app_dir: Path = APP_DIR, engine_releases: Optional[Callable[[], dict]] = None,
                      run: Callable = subprocess.run,
                      starts: Callable[[], bool] = _engine_starts) -> tuple[bool, str, bool]:
    """What `py main.py --update` does: the app first, then the engine.
    Returns (anything updated, message, something failed). A part that is already up to date is not a failure;
    a check that could not be done, or an update that was refused or did not work, is."""
    app_status = check(app_dir)
    app_updated, app_message = apply(app_dir, status=app_status)
    app_failed = not app_updated and (not app_status.ok or app_status.available)
    # After an app update, requirements.txt may accept a newer engine, so the engine is checked afterwards.
    engine_status = engine_check(app_dir, releases=engine_releases)
    engine_updated, engine_message = engine_apply(app_dir, engine_status, run=run, starts=starts)
    engine_failed = not engine_updated and (not engine_status.ok or engine_status.available)
    return app_updated or engine_updated, f"{app_message}\n{engine_message}", app_failed or engine_failed


def check_both(app_dir: Path = APP_DIR, engine: Optional[Callable[[], EngineStatus]] = None,
               timeout: int = 30) -> tuple[Optional[UpdateStatus], Optional[EngineStatus]]:
    """Ask GitHub (about the app) and PyPI (about the engine) at the same time, so the wait is the
    slower of the two instead of both added up. A check that raised comes back as None.

    Plain daemon threads, not a thread pool: Python waits for pool threads when it exits, and quitting
    the app must never wait for a slow network."""
    results: list = [None, None]

    def run(index, fn):
        try:
            results[index] = fn()
        except Exception:
            logger.debug("Background update check failed.", exc_info=True)
            results[index] = None

    threads = [threading.Thread(target=run, args=(0, lambda: check(app_dir, timeout=timeout)), daemon=True),
               threading.Thread(target=run, args=(1, engine or (lambda: engine_check(app_dir))), daemon=True)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    return results[0], results[1]


def _stamp(home: Path) -> Path:
    return home / "update-check.json"


def check_is_due(home: Path, now: Optional[float] = None) -> bool:
    now = time.time() if now is None else now
    try:
        last = json.loads(_stamp(home).read_text(encoding="utf-8")).get("checked", 0)
    except (OSError, ValueError, AttributeError):
        last = 0
    return now - last >= CHECK_EVERY


def record_check(home: Path, now: Optional[float] = None) -> None:
    try:
        home.mkdir(parents=True, exist_ok=True)
        _stamp(home).write_text(json.dumps({"checked": time.time() if now is None else now}), encoding="utf-8")
    except OSError:
        logger.debug("Could not record the update-check timestamp.", exc_info=True)


def gather_notice(app_dir: Path, engine: Optional[Callable[[], EngineStatus]] = None) -> tuple[Optional[str], bool]:
    """(the 'update available' lines or None, whether GitHub or PyPI could be reached)."""
    status, engine_status = check_both(
        app_dir, engine or (lambda: engine_check(app_dir, releases=lambda: _pypi_releases(timeout=8))), timeout=8)
    lines, reached = [], False
    if status is not None:
        reached = reached or status.ok
        if status.available:
            lines.append(f"{status.message} Type /update to install it.")
            for note in status.notes[:3]:  # what's new, from the CHANGELOG
                lines.append(f"  - {note[:110]}{'...' if len(note) > 110 else ''}")
            if len(status.notes) > 3:
                lines.append(f"  ... and {len(status.notes) - 3} more (/version lists them)")
    if engine_status is not None:
        reached = reached or engine_status.ok
        if engine_status.available:
            lines.append(f"{engine_status.message} Type /exit, then run: py main.py --update")
    return ("\n".join(lines) or None), reached


class BackgroundNotice:
    """The daily update check on a background thread, so the app starts without waiting for GitHub and PyPI.

    take() gives the notice once it is ready (None until then, and after it was given). The check is only
    recorded as done when take() has delivered its result, so if you quit before it finished, the next start
    checks again instead of losing the notice for a day."""

    def __init__(self, app_dir: Path, home: Path, now: Optional[float] = None,
                 engine: Optional[Callable[[], EngineStatus]] = None, start: bool = True):
        self.home, self.now = home, now
        self._result: tuple[Optional[str], bool] = (None, False)
        self._done = threading.Event()
        self._taken = False
        if not check_is_due(home, now):
            self._taken = True  # checked today already: nothing to do
            self._done.set()
            return
        self._thread = threading.Thread(target=self._run, args=(app_dir, engine), daemon=True)
        if start:
            self._thread.start()

    def _run(self, app_dir, engine) -> None:
        try:
            self._result = gather_notice(app_dir, engine)
        except Exception:
            logger.debug("Background update notice failed.", exc_info=True)
            self._result = (None, False)
        finally:
            self._done.set()

    def take(self, wait: float = 0) -> Optional[str]:
        if self._taken or not self._done.wait(wait):
            return None
        self._taken = True
        notice, reached = self._result
        if reached:
            record_check(self.home, self.now)  # offline: not recorded, so the next start tries again
        return notice


def due_notice(app_dir: Path, home: Path, now: Optional[float] = None,
               engine: Callable[[], EngineStatus] = None) -> Optional[str]:
    """A short 'update available' line, checked at most once a day, waiting for the answer. Never raises."""
    if not check_is_due(home, now):
        return None
    notice, reached = gather_notice(app_dir, engine)
    if reached:
        record_check(home, now)  # offline (or both checks failed): try again at the next start, not tomorrow
    return notice
