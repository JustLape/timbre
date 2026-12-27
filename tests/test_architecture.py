"""The structure of the code itself: what each folder may use."""

import ast
from pathlib import Path

import pytest

import timbre

PACKAGE = Path(timbre.__file__).parent

# From the inside to the outside. Only `cli.py` may use everything.
MAY_IMPORT_FROM = {
    "domain": set(),
    "ports": {"domain"},
    "app": {"domain", "ports"},
    "adapters": {"domain", "ports"},
}

# None of these can reach a file, the network, the clock or random numbers.
DOMAIN_MAY_USE = {"collections", "dataclasses", "enum", "math", "re", "typing", "unicodedata"}


def modules_in(*folders: str) -> list:
    return [
        pytest.param(folder, path, id=f"{folder}/{path.name}")
        for folder in folders
        for path in sorted((PACKAGE / folder).glob("*.py"))
    ]


def imports_of(path: Path) -> tuple[set[str], set[str]]:
    """The other folders of the package that a file uses, and the libraries.

    `from ..domain.models import Track` gives the folder "domain", `import math` the library "math".
    """
    folders, libraries = set(), set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            libraries |= {alias.name.split(".")[0] for alias in node.names}
        elif isinstance(node, ast.ImportFrom) and node.level == 0:
            libraries.add(node.module.split(".")[0])
        elif isinstance(node, ast.ImportFrom) and node.level == 2:
            folders.add(str(node.module).split(".")[0])
    return folders, libraries


@pytest.mark.parametrize(("folder", "path"), modules_in(*MAY_IMPORT_FROM))
def test_imports_point_inwards(folder, path):
    # Act
    folders, libraries = imports_of(path)

    # Assert: "from timbre.domain.models import Track" would hide the folder, so it is not allowed
    assert folders <= MAY_IMPORT_FROM[folder]
    assert "timbre" not in libraries


@pytest.mark.parametrize(("folder", "path"), modules_in("domain"))
def test_domain_only_calculates(folder, path):
    # Act
    _, libraries = imports_of(path)

    # Assert: the words must not be even in comments. Then anyone can check this rule by searching
    # the folder for them, without running Python.
    assert libraries <= DOMAIN_MAY_USE
    text = path.read_text(encoding="utf-8")
    forbidden = ("sqlite3", "argparse", "json", "open", "print(")
    assert [word for word in forbidden if word in text] == []
