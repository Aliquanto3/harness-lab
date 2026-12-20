"""K-01: no development note in a learner-visible text. Every text value of `content/` and of its
translations (`content/i18n/{en,de}/`), YAML, JSON, Markdown and plain text, is scanned. YAML
comments (#) and keys are not text values and stay free.

Refused: story numbers (« story 12 », « Stories 10 à 14 », « Story {story} », « next story »), the
identifiers AD-n, CAP-n, NFR-n, FR-n, the folders of internal tools (`tools/`, `scripts/`, `_bmad`,
`.claude/`) and the developer commands (`uv run`, `uv add`, `pytest`, `ruff`).

Exceptions, on purpose:
- `tools/list` and `tools/call` are MCP protocol methods, taught by the MCP lab.
- `uv sync` is not refused by this test, but since story B5b no content text names it: the
  installation command of an optional extra lives in the code (`harness_lab.extras`) and shows in
  the « Pour l'installateur » detail (tests/test_b5b_install_command.py).
- HTML comments of the Markdown files (`<!-- … -->`) are comments, like YAML ones: not scanned.
- « story » has no legitimate use in the content today (no English text tells a « story »): no
  exception. A future English text that needs the word (« success story ») will have to be listed
  here as an exception, not silenced by loosening the pattern.
- The demo corpus (`content/corpus/` and its translations) is not scanned: these are fictitious
  documents of the demonstration set, whose exact text drives the retrieval rankings and the
  attack and erasure demos (tests/test_rag_erasure.py, tests/test_rag_attack.py); a « story »
  there describes the fictitious project, and rewording them moves the rankings.
- Paths under `content/` stay allowed: the error messages name the file the trainer must fix.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
import yaml

CONTENT = Path(__file__).resolve().parent.parent / "content"

FORBIDDEN = re.compile(
    r"\bstor(?:y|ies|ys)\b"
    r"|\bstorys?\s*\{"
    r"|\b(?:AD|CAP|NFR|FR)-\d"
    r"|\btools/(?!list\b|call\b)"
    r"|\bscripts/"
    r"|_bmad"
    r"|\.claude/"
    r"|\buv\s+(?:run|add)\b"
    r"|\bpytest\b"
    r"|\bruff\b",
    re.IGNORECASE,
)


def _strings(node, path=""):
    if isinstance(node, dict):
        for key, value in node.items():
            yield from _strings(value, f"{path}.{key}")
    elif isinstance(node, list):
        for i, value in enumerate(node):
            yield from _strings(value, f"{path}[{i}]")
    elif isinstance(node, str):
        yield path, node


def _texts(file: Path):
    if file.suffix == ".yaml":
        yield from _strings(yaml.safe_load(file.read_text(encoding="utf-8")))
    elif file.suffix == ".json":
        yield from _strings(json.loads(file.read_text(encoding="utf-8")))
    else:
        yield "", re.sub(r"<!--.*?-->", "", file.read_text(encoding="utf-8"), flags=re.S)


def _hits(file: Path) -> list[str]:
    return [
        f"{file.relative_to(CONTENT).as_posix()}{where}: {m.group(0)!r}"
        for where, text in _texts(file)
        # A source link (G4 fiches) is an address, not a note: its path may hold "tools/".
        if not re.fullmatch(r"https://\S+", text.strip())
        for m in FORBIDDEN.finditer(text)
    ]


def _is_corpus(file: Path) -> bool:
    return "corpus" in file.relative_to(CONTENT).parts


FILES = sorted(
    p
    for p in CONTENT.rglob("*")
    if p.suffix in (".yaml", ".md", ".json", ".txt") and not _is_corpus(p)
)


def test_the_scan_covers_the_translations():
    names = {p.relative_to(CONTENT).parts[:2] for p in FILES}
    assert ("i18n", "en") in names and ("i18n", "de") in names and len(FILES) > 50


@pytest.mark.parametrize(
    "sample",
    [
        "voir la story suivante",
        "Story 12",
        "(AD-8)",
        "CAP-6",
        "NFR-1",
        "see tools/eval/x.py",
        "dans _bmad/config",
        "dans .claude/agents",
        "lancez uv run python x.py",
        "uv add rich",
        "lancez pytest",
        "story {story}",
        "scripts/build_rag_index.py",
        "Stories 10 bis 14",
    ],
)
def test_the_pattern_refuses_development_notes(sample):
    assert FORBIDDEN.search(sample), sample


@pytest.mark.parametrize(
    "sample",
    [
        "tools/list",
        "tools/call",
        "La capacité de l'outil",
        "historique",
        "MCP : tools/list et tools/call",
    ],
)
def test_the_pattern_keeps_legitimate_texts(sample):
    assert FORBIDDEN.search(sample) is None, sample


@pytest.mark.parametrize("file", FILES, ids=lambda p: p.relative_to(CONTENT).as_posix())
def test_no_development_note_in_visible_texts(file):
    assert _hits(file) == []
