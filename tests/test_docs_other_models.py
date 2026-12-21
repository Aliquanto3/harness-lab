"""The « Autres modèles » section of docs/modeles.md matches the page and the configuration.

Static checks (J12): the section exists, names every category of the tab, and every quoted
button or text exists in the interface texts; every `[table]` or `key` it cites exists in
`harness-lab.toml`.
"""

from __future__ import annotations

import re
import tomllib

import yaml

from harness_lab import config

ROOT = config.repo_root()
DOC = ROOT / "docs" / "modeles.md"


def _section() -> str:
    text = DOC.read_text(encoding="utf-8")
    match = re.search(r"^## Autres modèles\n(.*?)(?=^## |\Z)", text, re.MULTILINE | re.DOTALL)
    assert match, "docs/modeles.md has no « Autres modèles » section"
    return match.group(1)


def _strings(node) -> list[str]:
    if isinstance(node, str):
        return [node]
    if isinstance(node, dict):
        return [s for v in node.values() for s in _strings(v)]
    if isinstance(node, list):
        return [s for v in node for s in _strings(v)]
    return []


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def test_section_names_every_category() -> None:
    from harness_lab.messages import msg
    from harness_lab.models.other_models import CATEGORIES

    section = _section()
    for category in CATEGORIES:
        label = msg(f"other_models.categories.{category}", "fr")
        assert f"**{label}**" in section, f"category {category} ({label}) not named"


def test_quoted_names_exist_in_the_interface_texts() -> None:
    corpus = []
    for name in ("ui.yaml", "messages.yaml"):
        corpus += [
            _norm(s)
            for s in _strings(yaml.safe_load((ROOT / "content" / name).read_text(encoding="utf-8")))
        ]
    quotes = [_norm(q).rstrip(".") for q in re.findall(r"«\s*([^»]+?)\s*»", _section())]
    assert "Rendre actif" in quotes
    assert "Voir dans Autres modèles" in quotes
    whole = {s.rstrip(".") for s in corpus}  # a whole text or label, not a fragment of one
    missing = [q for q in quotes if q not in whole]
    assert not missing, f"quoted but absent from content/ui.yaml and messages.yaml: {missing}"


def test_cited_toml_tables_exist() -> None:
    cfg = tomllib.loads((ROOT / "harness-lab.toml").read_text(encoding="utf-8"))
    cited = re.findall(r"`\[{1,2}([a-z_.]+)\]{1,2}`", _section())
    assert "rag.reranker" in cited
    assert "rag_lab.rerankers" in cited
    for table in cited:
        node = cfg
        for part in table.split("."):
            assert part in node, (
                f"[{table}] is cited in docs/modeles.md but absent from harness-lab.toml"
            )
            node = node[part]
