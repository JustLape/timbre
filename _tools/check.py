"""Run every check of the project. Exit 0 when all of them pass.

    python _tools/check.py

Needs the development tools: `pip install -e ".[dev]"`.
"""

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HANDED_IN = "docs/1-etapas-projektavimo-dokumentas.md docs/2-uzduotis-prototipas.md"

# What must be true and the command that finds out.
CHECKS = {
    "tests pass": "python -m coverage run -m pytest -q",
    "tests run 95% of src": "python -m coverage report",
    "no mistakes or unused code": "python -m ruff check",
    "code is formatted": "python -m ruff format --check",
    "types fit together": "python -m mypy",
    "code is English": "python _tools/check_language.py",
    "links lead somewhere": "python -I _tools/links.py --skip reports --skip research_notes",
    "documents name code that exists": "python _tools/check_docs.py",
    "handed-in documents are untouched": f"git diff --exit-code --stat etapas-2 -- {HANDED_IN}",
}


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # the messages of a check may be Lithuanian
    environment = {**os.environ, "PYTHONUTF8": "1"}
    failed = 0
    for statement, command in CHECKS.items():
        program, *arguments = command.split()
        done = subprocess.run(
            [sys.executable if program == "python" else program, *arguments],
            cwd=ROOT,
            env=environment,
            capture_output=True,
            encoding="utf-8",
        )
        print(f"{'FAIL' if done.returncode else 'ok':4}  {statement}", flush=True)
        if done.returncode:
            failed += 1
            print(f"      {command}\n{done.stdout}{done.stderr}", flush=True)
    print(f"{failed} of {len(CHECKS)} checks fail" if failed else "all checks pass")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
