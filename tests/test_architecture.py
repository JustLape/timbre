"""The structure of the code itself: which part may know about which."""

import ast
from pathlib import Path

import pytest

import timbre

PACKAGE = Path(timbre.__file__).parent

# From the inside to the outside. Only `cli.py` may know everything.
MAY_IMPORT_FROM = {
    "domain": set(),
    "ports": {"domain"},
    "app": {"domain", "ports"},
    "adapters": {"domain", "ports"},
}


def modules_in(*folders: str) -> list:
    return [
        pytest.param(folder, path, id=f"{folder}/{path.name}")
        for folder in folders
        for path in sorted((PACKAGE / folder).glob("*.py"))
    ]


@pytest.mark.parametrize(("folder", "path"), modules_in("domain"))
def test_domain_does_not_even_mention_files_or_arguments(folder, path):
    # Assert: comments count too, so that a simple text search can check the same
    text = path.read_text(encoding="utf-8")
    assert [word for word in ("sqlite3", "argparse", "json", "open") if word in text] == []


@pytest.mark.parametrize(("folder", "path"), modules_in(*MAY_IMPORT_FROM))
def test_imports_point_inwards(folder, path):
    # Arrange: "from ..domain.models import Track" is level 2 and starts with "domain"
    tree = ast.parse(path.read_text(encoding="utf-8"))
    imports = [node for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)]

    # Act
    other_folders = {str(node.module).split(".")[0] for node in imports if node.level == 2}

    # Assert
    assert other_folders <= MAY_IMPORT_FROM[folder]
