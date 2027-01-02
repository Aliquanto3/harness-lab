"""E1: the models that are no chat model (embedding, reranking, other encoders), read in
their GGUF header before any load: specialised (J3: out of the LLM tab), never usable, with
what they are for; and the clarified refusals of the ones that stay « non utilisables »."""

from __future__ import annotations

import pytest
from gguf_writer import write_gguf

from harness_lab import config
from harness_lab.messages import Message
from harness_lab.models import catalog as model_catalog
from harness_lab.models.capabilities import capabilities_for
from harness_lab.models.discovery import ModelCandidate
from harness_lab.models.engine import specialized_role
from harness_lab.session import diagnostic as diagnostic_module

TEMPLATE = "<|im_start|>{{ messages }}<|im_end|>"


@pytest.mark.parametrize(
    ("architecture", "pooling", "role"),
    [
        ("qwen3", None, None),
        ("qwen3", 0, None),  # llama.cpp's « none »: a generative model
        ("qwen3", 1, "embedding"),
        ("qwen3", 3, "embedding"),
        ("qwen3", 4, "reranking"),
        ("bert", 4, "reranking"),
        ("bert", None, "encoder"),
        ("modern-bert", None, "encoder"),
        ("Nomic-BERT", None, "encoder"),
        ("xlm-roberta", None, "encoder"),
        (None, None, None),
        ("llama", None, None),
    ],
)
def test_specialized_role(architecture, pooling, role):
    assert specialized_role(architecture, pooling) == role


def _gguf(tmp_path, name, metadata):
    return str(write_gguf(tmp_path / name, metadata))


@pytest.fixture
def cfg(monkeypatch, tmp_path):
    monkeypatch.setenv("HARNESS_LAB_DATA_DIR", str(tmp_path / "data"))
    return config.load_config()


def _entry(cfg, path, lang="fr", status="found"):
    candidate = ModelCandidate(source="models_dir", status=status, path=path)
    [entry] = model_catalog.local_entries([candidate], cfg, lang=lang)
    return entry


def test_an_embedding_model_is_specialized_not_unusable(cfg, tmp_path):
    path = _gguf(
        tmp_path,
        "embed.gguf",
        {
            "general.architecture": "qwen3",
            "qwen3.pooling_type": 1,
            "tokenizer.chat_template": TEMPLATE,
        },
    )
    entry = _entry(cfg, path)
    assert (entry.usable, entry.specialized) == (False, "embedding")
    assert entry.disabled_text == (
        "Modèle d'embedding : il transforme un texte en vecteur pour la recherche par "
        "similarité, il ne converse pas. Il pourrait servir à un RAG, mais l'atelier RAG de "
        "HarnessLab n'utilise que les modèles déclarés dans sa configuration et rangés sous "
        "models/embedding/, pas les modèles trouvés ici."
    )


def test_a_reranking_model_is_specialized(cfg, tmp_path):
    path = _gguf(tmp_path, "rank.gguf", {"general.architecture": "bert", "bert.pooling_type": 4})
    entry = _entry(cfg, path, lang="en")
    assert (entry.usable, entry.specialized) == (False, "reranking")
    assert entry.disabled_text.startswith("Reranking model: it scores how relevant an excerpt")
    assert "models/reranker/" in entry.disabled_text


def test_an_encoder_llama_cpp_refuses_is_specialized_too(cfg, tmp_path):
    """Laya Multilingual: `modern-bert`, a classifier's pooling, no chat template; the probe
    refused it (the candidate is `incompatible`): still « spécialisé », by its header."""
    path = _gguf(
        tmp_path,
        "laya.gguf",
        {
            "general.architecture": "modern-bert",
            "general.name": "Laya Multilingual",
            "modern-bert.classifier.pooling_type": 1,
        },
    )
    entry = _entry(cfg, path, status="incompatible")
    assert (entry.usable, entry.specialized) == (False, "encoder")
    assert entry.disabled_text.startswith("Encodeur (architecture « modern-bert ») : il classe")
    german = _entry(cfg, path, lang="de", status="incompatible")
    assert german.disabled_text.startswith("Encoder (Architektur „modern-bert“)")


def test_a_chat_model_is_not_specialized(cfg, tmp_path):
    path = _gguf(
        tmp_path,
        "chat.gguf",
        {"general.architecture": "qwen3", "tokenizer.chat_template": TEMPLATE},
    )
    entry = _entry(cfg, path)
    assert (entry.usable, entry.specialized, entry.disabled_text) == (True, None, None)


def test_a_model_without_template_stays_unusable_with_what_to_do(cfg, tmp_path):
    path = _gguf(tmp_path, "base.gguf", {"general.architecture": "llama"})
    entry = _entry(cfg, path)
    assert (entry.usable, entry.specialized) == (False, None)
    assert "il n'est pas fait pour la conversation" in entry.disabled_text
    assert "un GGUF qui contient son gabarit" in entry.disabled_text


def test_an_encoder_with_a_template_is_never_a_chat_model(tmp_path):
    path = _gguf(
        tmp_path, "bert.gguf", {"general.architecture": "bert", "tokenizer.chat_template": TEMPLATE}
    )
    meta = model_catalog.header_metadata(path)[0]
    assert capabilities_for(meta).incompatible_reason == Message("models.capabilities.encoder")


def test_the_diagnostic_recognises_an_encoder_before_the_probe(tmp_path):
    path = _gguf(tmp_path, "laya.gguf", {"general.architecture": "modern-bert"})
    assert diagnostic_module._specialized_role(path) == "encoder"


def test_the_architecture_refusal_names_llama_server_and_its_guide():
    from harness_lab.messages import render
    from harness_lab.models import probe

    text = render(probe.incompatible_fr("lfm3"), "fr")
    assert "Servez-le avec llama-server dans une version récente de llama.cpp" in text
    assert "docs/modeles.md, section « Utiliser un serveur déjà lancé »" in text
    assert "Serve it with llama-server" in render(probe.incompatible_fr("lfm3"), "en")
