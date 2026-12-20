"""Run dependency-free source checks used before the test suite."""

import ast
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SKIP = {".git", ".pytest_cache", "__pycache__", ".venv", "build", "dist"}


def source_files():
    return sorted(path for path in ROOT.rglob("*.py")
                  if not SKIP.intersection(path.relative_to(ROOT).parts))


def main() -> int:
    failures = []
    files = source_files()
    for path in files:
        try:
            ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        except (OSError, SyntaxError, UnicodeError) as exc:
            failures.append(f"{path.relative_to(ROOT)}: {exc}")
    if failures:
        print("Source check failed:")
        print("\n".join(f"- {failure}" for failure in failures))
        return 1
    print(f"Source check passed: {len(files)} Python files parsed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
