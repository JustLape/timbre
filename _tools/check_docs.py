"""Check that the documents name things that exist. Exit 1 if one of them does not.

    python _tools/check_docs.py

`links.py` checks files only. Two other kinds of names go stale just as quietly:

- code, written as `domain/scoring.py` or `domain/scoring.py:cosine`;
- headings, linked as [text](file.md#heading).

A plan may name code that is not written yet, if one of its steps lists the file under `Outputs`.
The two documents handed in to the teacher are skipped: they describe the code of their time.
"""

import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CODE_FOLDERS = ("src", "tests", "scripts", "_tools")
PRIVATE_FOLDERS = {"reports", "research_notes"}
HANDED_IN = {"1-etapas-projektavimo-dokumentas.md", "2-uzduotis-prototipas.md"}

CODE_NAME = re.compile(r"`([\w/]+\.py)(?::(\w+))?`")
HEADING_LINK = re.compile(r"\]\((?!http)([^)#\s]*)#([^)\s]+)\)")
HEADING = re.compile(r"^#{1,6} +(.+?) *$", re.MULTILINE)
OUTPUTS = re.compile(r"^#+ Outputs$(.*?)^#", re.MULTILINE | re.DOTALL)
FENCED_BLOCK = re.compile(r"^```.*?^```", re.MULTILINE | re.DOTALL)


def documents() -> list[Path]:
    return [
        path
        for path in sorted(ROOT.rglob("*.md"))
        if path.name not in HANDED_IN
        and not any(
            part in PRIVATE_FOLDERS or part.startswith(".") for part in path.relative_to(ROOT).parts
        )
    ]


def code_files() -> dict[str, str]:
    """Every Python file: its path with a leading slash and its text."""
    return {
        "/" + path.relative_to(ROOT).as_posix(): path.read_text("utf-8")
        for folder in CODE_FOLDERS
        for path in (ROOT / folder).rglob("*.py")
    }


def defines(source: str, name: str) -> bool:
    """Tell whether the source has a function, class, constant or field with this name."""
    return bool(re.search(rf"^\s*(?:def |class )?{name}\b\s*[(:=]", source, re.MULTILINE))


def anchors(markdown: str) -> set[str]:
    """Return the #anchors that GitHub gives to the headings."""
    found = set()
    seen: Counter[str] = Counter()
    for heading in HEADING.findall(FENCED_BLOCK.sub("", markdown)):
        text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", heading).lower()
        slug = re.sub(r"[^\w\- ]", "", text).replace(" ", "-")
        found.add(f"{slug}-{seen[slug]}" if seen[slug] else slug)
        seen[slug] += 1
    return found


def problems(document: Path, code: dict[str, str]) -> list[str]:
    text = document.read_text("utf-8")
    planned = {
        Path(file).name for step in OUTPUTS.findall(text) for file, _ in CODE_NAME.findall(step)
    }
    found = []
    for path, name in CODE_NAME.findall(text):
        # `domain/scoring.py` is enough for src/timbre/domain/scoring.py.
        sources = [source for file, source in code.items() if file.endswith("/" + path)]
        if not sources:
            if Path(path).name not in planned:
                found.append(f"no file {path}")
        elif name and not any(defines(source, name) for source in sources):
            found.append(f"no {name} in {path}")
    for file, anchor in HEADING_LINK.findall(text):
        target = document.parent / file if file else document
        if not target.is_file() or anchor not in anchors(target.read_text("utf-8")):
            found.append(f"no heading #{anchor} in {file or document.name}")
    return found


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    code = code_files()
    checked = documents()
    count = 0
    for document in checked:
        for problem in problems(document, code):
            print(f"{document.relative_to(ROOT).as_posix()}: {problem}")
            count += 1
    print(f"{len(checked)} documents, {count} names that do not exist")
    return 1 if count else 0


if __name__ == "__main__":
    raise SystemExit(main())
