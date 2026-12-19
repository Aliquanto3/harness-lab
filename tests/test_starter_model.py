"""A3 (Mo-01): the model the « Modèles » page marks « pour débuter » comes from
`harness-lab.toml` (`[models] starter`), matched in Python (`catalog.mark_starter`)."""

from __future__ import annotations

import tomllib

import pytest
import yaml
from test_model_cards import QWEN3, _file, _gguf

from harness_lab import config
from harness_lab.models import catalog

GEMMA = {
    "general__architecture": "gemma3",
    "general__basename": "Gemma 3",
    "general__size_label": "1B",
    "general__name": "Gemma 3 1B It",
}


@pytest.fixture(autouse=True)
def _fresh_publishers():
    catalog.load_publishers.cache_clear()
    yield
    catalog.load_publishers.cache_clear()


def _starters(tmp_path, starter: str | None) -> list[str]:
    """The names of the cards marked, for a Qwen3 4B file and a Gemma file."""
    qwen = _file(_gguf(tmp_path / "q" / "Qwen3-4B.gguf", **QWEN3))
    gemma = _file(_gguf(tmp_path / "g" / "gemma-3-1b.gguf", **GEMMA))
    values: dict = {"cloud": {"models": []}}
    if starter is not None:
        values["models"] = {"starter": starter}
    payload = catalog.models_payload([qwen, gemma], config.Config(values=values))
    return [c["name"] for g in payload["groups"] for c in g["cards"] if c["starter"]]


def test_the_shipped_configuration_names_a_starter():
    shipped = tomllib.loads((config.repo_root() / "harness-lab.toml").read_text("utf-8"))
    assert shipped["models"]["starter"] == "qwen3-4b"
    assert config.Config(values=shipped).starter_model == "qwen3-4b"


def test_the_mark_follows_the_configuration(tmp_path):
    assert _starters(tmp_path, "qwen3-4b") == ["Qwen3 4B Instruct 2507"]
    assert _starters(tmp_path, "Gemma 3") == ["Gemma 3 1B It"]


def test_no_starter_when_unset_empty_or_unknown(tmp_path):
    assert _starters(tmp_path, None) == []
    assert _starters(tmp_path, "  ") == []
    assert _starters(tmp_path, "mistral") == []


def test_a_starter_that_is_not_text_is_ignored():
    assert config.Config(values={"models": {"starter": 4}}).starter_model == ""


def test_the_key_ignores_case_and_punctuation():
    assert config.starter_key("Qwen3:4B-Instruct") == "qwen34binstruct"


def test_the_starter_texts_exist_in_the_three_languages():
    for path in (
        config.repo_root() / "content" / "ui.yaml",
        config.repo_root() / "content" / "i18n" / "en" / "ui.yaml",
        config.repo_root() / "content" / "i18n" / "de" / "ui.yaml",
    ):
        section = yaml.safe_load(path.read_text("utf-8"))["diagnostic"]
        for key in (
            "welcome_line1",
            "welcome_line2",
            "welcome_line2_none",
            "welcome_starter_mark",
            "welcome_harness_button",
            "welcome_harness_reason_none",
            "welcome_harness_reason_ready",
            "welcome_filters_title",
        ):
            assert section[key].strip(), (path, key)


def test_an_unusable_source_never_marks_the_card(tmp_path):
    """Review A3: a source's own name marks the card only if that source is usable."""
    qwen = _file(_gguf(tmp_path / "q" / "Qwen3-4B.gguf", **QWEN3))
    gemma = _file(_gguf(tmp_path / "g" / "gemma-3-1b.gguf", **GEMMA))
    cfg = config.Config(values={"cloud": {"models": []}})
    local = catalog.local_entries([qwen, gemma], cfg)
    catalog.group_sources(local)
    groups = catalog.group_models(local)
    qwen_group = next(g for g in groups if any("Qwen3" in c.name for c in g.cards))
    gemma_group = next(g for g in groups if any("Gemma" in c.name for c in g.cards))
    qwen_entry = qwen_group.models[0]
    qwen_group.models.remove(qwen_entry)
    qwen_group.cards[0].source_values.clear()
    qwen_entry.usable = False
    gemma_group.models.append(qwen_entry)  # the Gemma card, its unusable « Qwen3-4B » source
    gemma_group.cards[0].source_values.append(qwen_entry.value)
    catalog.mark_starter(groups, "qwen3-4b")
    assert not any(c.starter for g in groups for c in g.cards)
    qwen_entry.usable = True
    catalog.mark_starter(groups, "qwen3-4b")
    assert gemma_group.cards[0].starter
