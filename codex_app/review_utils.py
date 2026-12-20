"""Pure helpers used by dual and team mode reviews."""

import re


_VERDICT = re.compile(r"VERDICT:\s*(APPROVED|CHANGES_NEEDED)", re.IGNORECASE)
REVIEW_DIFF_LIMIT = 40_000
VERDICT_SCHEMA = {
    "type": "object",
    "properties": {
        "verdict": {"type": "string", "enum": ["APPROVED", "CHANGES_NEEDED"]},
        "summary": {"type": "string", "description": "What you checked and what you found, briefly."},
        "fixes": {"type": "array", "items": {"type": "string"},
                  "description": "The concrete fixes the worker must make; empty when approved."},
    },
    "required": ["verdict", "summary", "fixes"],
    "additionalProperties": False,
}
TEST_COMMAND = re.compile(
    r"\b(pytest|py\.test|unittest|tox|nox|(npm|pnpm|yarn|bun)( run)? test|jest|vitest|mocha|go test|cargo test|"
    r"mvnw?\S* test|gradlew?\S* test|dotnet test|rspec|phpunit|ctest|make (test|check))\b", re.IGNORECASE)
TEST_OUTPUT_LIMIT = 6_000
RUN_THE_TESTS = """\
You didn't run the project's tests. Run them now, with the commands the project uses (the plan names them),
fix anything they show is broken, and report the commands you ran and what they showed. If the project has
no tests, say so."""
FIX_THE_TESTS = """\
The last test run failed. Find out why, fix what your change broke (or say why the failure isn't caused by it),
run the tests again, and report the commands you ran and what they showed."""


def changes_for_review(diff: str, limit: int = REVIEW_DIFF_LIMIT) -> str:
    """Format a worker diff for a planner, preserving a bounded prompt size."""
    diff = (diff or "").strip()
    if not diff:
        return "THE WORKER'S CHANGES: Codex recorded no file changes in this turn."
    if len(diff) > limit:
        cut = diff[:limit].rsplit("\n", 1)[0]
        return (f"THE WORKER'S CHANGES (cut short at {limit:,} of {len(diff):,} characters; read the files for "
                f"the rest):\n```diff\n{cut}\n```")
    return f"THE WORKER'S CHANGES:\n```diff\n{diff}\n```"


_SHELL_WRAPPER = re.compile(
    r'''^\s*(?:"[^"]*?(?:pwsh|powershell)(?:\.exe)?"|\S*?(?:pwsh|powershell)(?:\.exe)?)\s+(?:-\w+\s+)*?-(?:Command|c)\s+(.*)$'''
    r'''|^\s*\S*?(?:bash|zsh|sh)\s+-l?c\s+(.*)$''', re.IGNORECASE | re.DOTALL)


def inner_command(command) -> str:
    command = str(command or "").strip()
    found = _SHELL_WRAPPER.match(command)
    if not found:
        return command
    inner = (found.group(1) or found.group(2) or "").strip()
    if len(inner) >= 2 and inner[0] == inner[-1] and inner[0] in "'\"":
        inner = inner[1:-1]
    return inner.strip() or command


def short_command(command, limit: int = 60) -> str:
    command = " ".join(inner_command(command).split())
    return command if len(command) <= limit else command[:limit - 3] + "..."


def test_runs(commands) -> list:
    """Return recorded commands that look like project test runs."""
    return [c for c in commands or [] if TEST_COMMAND.search(str(c.get("command", "")))]


def tests_passed(commands) -> bool:
    runs = test_runs(commands)
    return bool(runs) and runs[-1].get("exit_code") == 0


def changed_lines(diff: str) -> int:
    return sum(1 for line in (diff or "").splitlines()
               if line[:1] in "+-" and not line.startswith(("+++", "---")))


def test_report(commands, title: str = "THE WORKER'S TEST RUNS") -> str:
    """Format recent test commands and their output for a planner review."""
    runs = test_runs(commands)
    if not runs:
        return f"{title}: Codex recorded no test command. Run the tests yourself if the project has them."
    shown, left = [], TEST_OUTPUT_LIMIT
    for command in reversed(runs[-4:]):
        out = str(command.get("output", ""))[-left:] if left > 0 else ""
        left -= len(out)
        shown.append(f"$ {inner_command(command.get('command', ''))}\nexit code {command.get('exit_code')}"
                     + (f"\n{out}" if out else ""))
    return (f"{title} (the commands Codex recorded, their exit codes and the end of their output):\n```text\n"
            + "\n\n".join(reversed(shown)) + "\n```")


def parse_verdict(review: str):
    found = _VERDICT.findall(review or "")
    return found[-1].upper() if found else None


def format_verdict(data: dict) -> str:
    lines = [str(data.get("summary", "")).strip()]
    fixes = [str(f).strip() for f in data.get("fixes") or [] if str(f).strip()]
    lines += [f"- {fix}" for fix in fixes]
    lines.append(f"VERDICT: {data['verdict']}")
    return "\n".join(line for line in lines if line)
