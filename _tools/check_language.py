"""Check that the code is English and that Lithuanian texts stand only where users read them.

    python _tools/check_language.py            list every Lithuanian letter out of place
    python _tools/check_language.py --names    print every name in the code, for a person to read

Names, comments and docstrings are English everywhere. Lithuanian texts belong to `cli.py`, to
`messages.py` and to the test data. The check looks for letters, so it cannot see a Lithuanian word
that has none, such as `kas`; `--names` exists for those.
"""

import ast
import io
import sys
import tokenize
from collections.abc import Iterator
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FOLDERS = ("src", "scripts", "tests", "_tools")
LITHUANIAN_LETTERS = set("ąčęėįšųūžĄČĘĖĮŠŲŪŽ„“")
TEXTS_ALLOWED_IN = (
    "src/timbre/cli.py",
    "src/timbre/domain/messages.py",
    "tests/",
    "_tools/check_language.py",  # the letters above
)
TOKENS = {tokenize.NAME: "name", tokenize.COMMENT: "comment"}


def python_files() -> list[Path]:
    return sorted(path for folder in FOLDERS for path in (ROOT / folder).rglob("*.py"))


def docstring_nodes(tree: ast.Module) -> Iterator[ast.expr]:
    for node in ast.walk(tree):
        if isinstance(node, ast.Module | ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef):
            first = node.body[0] if node.body else None
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant):
                yield first.value


def misplaced(path: Path) -> Iterator[tuple[int, str, str]]:
    """Yield the line, the kind and the text of everything that breaks the rule."""
    source = path.read_text("utf-8")
    for token in tokenize.generate_tokens(io.StringIO(source).readline):
        if token.type in TOKENS and LITHUANIAN_LETTERS & set(token.string):
            yield token.start[0], TOKENS[token.type], token.string

    texts_allowed = path.relative_to(ROOT).as_posix().startswith(TEXTS_ALLOWED_IN)
    tree = ast.parse(source)
    docstrings = {id(node) for node in docstring_nodes(tree)}
    for node in ast.walk(tree):
        if not (isinstance(node, ast.Constant) and isinstance(node.value, str)):
            continue
        if LITHUANIAN_LETTERS & set(node.value):
            if id(node) in docstrings:
                yield node.lineno, "docstring", node.value
            elif not texts_allowed:
                yield node.lineno, "text", node.value


def defined_names(path: Path) -> set[str]:
    names = set()
    for node in ast.walk(ast.parse(path.read_text("utf-8"))):
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
            names.add(node.name)
        elif isinstance(node, ast.arg):
            names.add(node.arg)
        elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
            names.add(node.id)
        elif isinstance(node, ast.Attribute) and isinstance(node.ctx, ast.Store):
            names.add(node.attr)
    return names


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    files = python_files()
    if "--names" in sys.argv[1:]:
        for path in files:
            print(f"{path.relative_to(ROOT).as_posix()}: {', '.join(sorted(defined_names(path)))}")
        return 0

    found = 0
    for path in files:
        for line, kind, text in sorted(misplaced(path)):
            found += 1
            print(f"{path.relative_to(ROOT).as_posix()}:{line}: {kind}: {text.strip()[:70]!r}")
    print(f"{len(files)} files, {found} Lithuanian texts out of place")
    return 1 if found else 0


if __name__ == "__main__":
    raise SystemExit(main())
