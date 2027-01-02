"""J1 (lot J): the registry of the models that are no chat model, `models/other_models.py`."""

from __future__ import annotations

import json
import socket

import pytest
from gguf_writer import write_gguf

from harness_lab import config
from harness_lab.models import other_models as om

TEMPLATE = "{{ messages }}"


@pytest.fixture
def cfg(monkeypatch, tmp_path):
    monkeypatch.setenv("HARNESS_LAB_DATA_DIR", str(tmp_path / "data"))
    return config.load_config()


@pytest.fixture
def packages(monkeypatch):
    """The packages of every extra present, so a state does not depend on the poste."""
    present = {"onnxruntime", "tokenizers", "spacy", "fr_core_news_sm", "headroom"}
    monkeypatch.setattr(om, "_find_spec", lambda name: object() if name in present else None)
    return present


def _read(cfg, lang="fr", **kw):
    kw.setdefault("openrouter_key", False)
    kw.setdefault("decision_installed", True)
    return om.other_models(cfg, lang, **kw)


def _by_key(registry):
    return {m["key"]: m for m in registry["models"]}


# ---------- a poste with no model downloaded ----------


def test_a_new_poste_lists_the_inventory_in_five_categories(cfg, packages):
    registry = _read(cfg)
    assert [c["id"] for c in registry["categories"]] == [
        "embedding",
        "reranking",
        "decision",
        "guardrail",
        "compression",
    ]
    assert [c["count"] for c in registry["categories"]] == [6, 2, 2, 4, 3]
    assert [c["label_text"] for c in registry["categories"]] == [
        "Embedding",
        "Reranking",
        "Décision",
        "Garde-fous",
        "Compression",
    ]
    # Models 1 to 3 and 5 to 10 of the inventory (n° 4, fastembed, only when set).
    assert [m["key"] for m in registry["models"]] == [
        "embedding:granite-embedding-107m-multilingual-q8_0",
        "embedding:multilingual-e5-small",
        "embedding:qwen3-embedding-0.6b",
        # J9: the cloud embeddings of the configuration.
        "embedding:mistral_embed",
        "embedding:gemini_embedding_001",
        "embedding:text_embedding_3_small",
        "reranking:bge-reranker-v2-m3-q4_k_m",
        "reranking:qwen3-reranker-0.6b",
        "decision:deberta-v3-xsmall-zeroshot",
        "decision:openrouter",
        "guardrail:neuraltrust-prompt-guard-small",
        "guardrail:llama-prompt-guard-2-22m",
        "guardrail:distilbert-multilingual-toxicity",
        "guardrail:spacy-fr-core-news-sm",
        "compression:rules",
        "compression:surprisal",
        "compression:abstractive",
    ]
    assert registry["undeclared"] == []


def test_each_model_to_download_says_its_size_and_its_target(cfg, packages):
    models = _by_key(_read(cfg))
    expected = {
        "embedding:granite-embedding-107m-multilingual-q8_0": (121, "rag_embedding", "target"),
        "embedding:multilingual-e5-small": (132, "rag_lab_embedding:multilingual-e5-small", "dev"),
        "embedding:qwen3-embedding-0.6b": (639, "rag_lab_embedding:qwen3-embedding-0.6b", "dev"),
        "reranking:bge-reranker-v2-m3-q4_k_m": (438, "rag_reranker", "target"),
        "reranking:qwen3-reranker-0.6b": (639, "rag_lab_reranker:qwen3-reranker-0.6b", "dev"),
        "decision:deberta-v3-xsmall-zeroshot": (
            96,
            "rag_lab_decision:deberta-v3-xsmall-zeroshot",
            "dev",
        ),
    }
    for key, (size, target, ram_source) in expected.items():
        card = models[key]
        assert card["state"] == "to_download", key
        assert card["reason_text"] == f"À télécharger : {size} Mo.", key
        assert card["files_mb"] == size, key
        assert card["download_target"] == target, key
        assert card["ram_source"] == ram_source, key
        assert card["hosting"] == "local" and card["activable"] is False, key
        assert card["declared"] is True and card["provider_text"] is None, key
    granite = models["embedding:granite-embedding-107m-multilingual-q8_0"]
    assert granite["ram_mb"] == 430 and granite["license"] == "Apache-2.0"
    assert granite["publisher_text"] == "IBM"
    assert granite["name_text"] == "Granite Embedding 107M multilingue (IBM, GGUF Q8_0)"
    assert models["reranking:bge-reranker-v2-m3-q4_k_m"]["ram_mb"] == 740
    assert models["decision:deberta-v3-xsmall-zeroshot"]["ram_mb"] == 351
    assert [u["where"] for u in granite["used_by"]] == ["brick", "rag_lab"]
    assert granite["used_by"][0]["label_text"] == "Brique RAG (recherche)"


def test_the_guardrail_classifiers_are_to_download_with_their_target(cfg, packages, monkeypatch):
    monkeypatch.delenv("HF_TOKEN", raising=False)
    models = _by_key(_read(cfg))
    injection = models["guardrail:llama-prompt-guard-2-22m"]
    toxicity = models["guardrail:distilbert-multilingual-toxicity"]
    assert injection["state"] == toxicity["state"] == "to_download"
    assert injection["download_target"] == "guardrail:llama-prompt-guard-2-22m"
    assert toxicity["download_target"] == "guardrail:distilbert-multilingual-toxicity"
    assert injection["files_mb"] == 81 and toxicity["files_mb"] == 139
    assert injection["license"] == "Llama 4 Community" and toxicity["license"] is None
    assert injection["reason_text"] == (
        "À télécharger : 81 Mo. Demande un jeton Hugging Face (brique Garde-fous) "
        "et la licence de Meta acceptée."
    )
    assert toxicity["reason_text"] == "À télécharger : 139 Mo."
    assert injection["ram_mb"] is injection["ram_source"] is None
    assert (injection["publisher_text"], toxicity["publisher_text"]) == ("Meta", "gravitee-io")
    # S15: no token asked, whatever is saved here.
    free = models["guardrail:neuraltrust-prompt-guard-small"]
    assert (free["state"], free["reason_text"]) == ("to_download", "À télécharger : 184 Mo.")
    assert free["download_target"] == "guardrail:neuraltrust-prompt-guard-small"
    assert (free["license"], free["publisher_text"]) == ("MIT", "NeuralTrust")
    assert free["name_text"] == (
        "NeuralTrust Prompt Guard OSS small (ONNX, quantifié par HarnessLab)"
    )
    assert (free["ram_mb"], free["ram_source"]) == (290, "dev")


def test_a_guardrail_without_its_declaration_is_greyed_with_the_reason(packages):
    cfg = config.Config(values={})
    models = _by_key(_read(cfg))
    for key in ("guardrail:injection", "guardrail:toxicity"):  # no declared id: the kind
        card = models[key]
        assert card["state"] == "unavailable" and card["download_target"] is None
        assert card["license"] is None
        assert "la section [[guardrails.models]] manque" in card["reason_text"]


def test_spacy_is_available_without_any_download_when_the_extra_is_installed(cfg, packages):
    spacy = _by_key(_read(cfg))["guardrail:spacy-fr-core-news-sm"]
    assert spacy["state"] == "available" and spacy["reason_text"] is None
    assert spacy["download_target"] is None and spacy["files_mb"] == 15


def test_the_compression_by_rules_card_is_active_and_has_no_model(cfg, packages):
    card = _by_key(_read(cfg))["compression:rules"]
    assert card["state"] == "active" and card["reason_text"] is None
    assert card["name_text"] == "Compression par règles, sans modèle"
    assert card["files_mb"] is card["ram_mb"] is card["download_target"] is None


def test_the_openrouter_decision_api_is_a_cloud_card_greyed_without_a_key(cfg, packages):
    card = _by_key(_read(cfg))["decision:openrouter"]
    assert card["hosting"] == "cloud" and card["provider_text"] == "OpenRouter"
    assert card["state"] == "unavailable"
    assert card["reason_text"] == (
        "Demande une clé OpenRouter : saisissez-la ici ou dans l'onglet LLM, ou placez-la dans la"
        " variable d'environnement OPENROUTER_API_KEY de ce poste."
    )
    assert card["download_target"] is None and card["files_mb"] is None
    with_key = _by_key(_read(cfg, openrouter_key=True))["decision:openrouter"]
    assert with_key["state"] == "available" and with_key["activable"] is False
    # J5: nothing in the brick serves a decision model, and the card says so.
    assert with_key["reason_text"] == (
        "Aucun tour du Harnais ne passe par un modèle de décision pour l'instant."
    )


def test_a_missing_extra_makes_its_models_unavailable_with_the_command(cfg, monkeypatch):
    monkeypatch.setattr(om, "_find_spec", lambda name: None)
    models = _by_key(_read(cfg, decision_installed=False))
    decision = models["decision:deberta-v3-xsmall-zeroshot"]
    assert decision["state"] == "unavailable"
    assert "installez-le depuis" in decision["reason_text"]  # S13: no command
    assert "uv sync" not in decision["reason_text"]
    for key in (
        "guardrail:neuraltrust-prompt-guard-small",
        "guardrail:llama-prompt-guard-2-22m",
        "guardrail:distilbert-multilingual-toxicity",
        "guardrail:spacy-fr-core-news-sm",
    ):
        assert models[key]["state"] == "unavailable", key
        assert "uv sync" not in models[key]["reason_text"], key
    assert models["compression:rules"]["state"] == "unavailable"
    assert "uv sync" not in models["compression:rules"]["reason_text"]
    # The GGUF models need no extra: still to download.
    assert models["reranking:bge-reranker-v2-m3-q4_k_m"]["state"] == "to_download"


def test_a_model_whose_files_are_all_there_is_available(cfg, packages):
    spec, _ = cfg.rag_reranker
    for f in spec.files:
        path = config.models_dir() / f.path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"x" * f.size)
    card = _by_key(_read(cfg))["reranking:bge-reranker-v2-m3-q4_k_m"]
    # J5: the toml's reranker serves the brick until another is made active.
    assert card["state"] == "active" and card["reason_text"] is None
    assert card["activable"] is False


def test_the_model_being_downloaded_says_so(cfg, packages):
    models = _by_key(_read(cfg, download_target="rag_reranker"))
    assert models["reranking:bge-reranker-v2-m3-q4_k_m"]["state"] == "downloading"
    assert models["reranking:bge-reranker-v2-m3-q4_k_m"]["reason_text"] == (
        "Téléchargement en cours."
    )
    assert models["embedding:granite-embedding-107m-multilingual-q8_0"]["state"] == "to_download"


# ---------- fastembed, only when settings.json sets it ----------


def _with_fastembed(cfg):
    cfg.values.setdefault("rag_lab", {})["fastembed"] = {
        "model_name": "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
        "dims": 384,
        "label_text": "MiniLM multilingue (fastembed)",
    }
    return cfg


def test_fastembed_appears_only_when_settings_declare_it(cfg, packages):
    assert "embedding:fastembed" not in _by_key(_read(cfg))
    registry = _read(_with_fastembed(config.load_config()))
    card = _by_key(registry)["embedding:fastembed"]
    assert card["name_text"] == "MiniLM multilingue (fastembed)"
    assert card["download_target"] is None and card["files_mb"] is None
    assert [c["count"] for c in registry["categories"]][0] == 7


def test_fastembed_states(cfg, packages, monkeypatch):
    cfg = _with_fastembed(cfg)
    card = _by_key(_read(cfg))["embedding:fastembed"]
    assert card["state"] == "unavailable"  # the package is not one of the installed ones
    assert "fastembed n'est pas installé" in card["reason_text"]
    packages.add("fastembed")
    card = _by_key(_read(cfg))["embedding:fastembed"]
    assert card["state"] == "unavailable"
    assert "models/fastembed/models--sentence-transformers--paraphrase" in card["reason_text"]
    folder = config.models_dir() / "fastembed" / cfg.rag_lab_fastembed[0].folder_name
    folder.mkdir(parents=True)
    card = _by_key(_read(cfg))["embedding:fastembed"]
    assert card["state"] == "available" and card["reason_text"] is None


# ---------- the files found on the disk (E1) ----------


def _gguf(name, metadata, sub="embedding"):
    folder = config.models_dir() / sub
    folder.mkdir(parents=True, exist_ok=True)
    return write_gguf(folder / name, metadata)


def test_an_undeclared_embedding_gguf_is_listed_with_its_role_from_the_header(cfg, packages):
    path = _gguf(
        "my-embed.gguf",
        {"general.architecture": "bert", "bert.pooling_type": 1, "tokenizer.chat_template": ""},
    )
    registry = _read(cfg)
    assert registry["undeclared"] == [
        {
            "path": "models/embedding/my-embed.gguf",
            "role": "embedding",
            "role_text": "Embedding (lu dans l'en-tête du fichier)",
            "size_mb": max(1, round(path.stat().st_size / 1_000_000)),
        }
    ]
    assert len(registry["models"]) == 17  # it adds no card


def test_roles_read_in_the_header_cover_reranking_and_encoder_but_not_chat(cfg, packages):
    _gguf("rank.gguf", {"general.architecture": "bert", "bert.pooling_type": 4}, "reranker")
    _gguf("enc.gguf", {"general.architecture": "modern-bert"}, "other")
    _gguf("chat.gguf", {"general.architecture": "llama", "tokenizer.chat_template": TEMPLATE}, ".")
    (config.models_dir() / "junk.gguf").write_bytes(b"not a gguf")
    found = {u["path"]: u["role"] for u in _read(cfg)["undeclared"]}
    assert found == {
        "models/other/enc.gguf": "encoder",
        "models/reranker/rank.gguf": "reranking",
    }


def test_a_declared_gguf_on_the_disk_is_not_undeclared_whatever_its_size(cfg, packages):
    spec, _ = cfg.rag_embedding
    # The declared path, a file that is another size: still fused with its card, by path.
    declared = _gguf(
        spec.load_path.split("/")[-1],
        {"general.architecture": "bert", "bert.pooling_type": 2},
    )
    assert declared == config.models_dir() / spec.load_path
    registry = _read(cfg)
    assert registry["undeclared"] == []
    card = _by_key(registry)[f"embedding:{spec.id}"]
    assert card["state"] == "to_download"  # not its declared size: « Télécharger » replaces it


# ---------- the registry and the declarations ----------


def test_each_declared_model_has_exactly_one_entry(cfg, packages):
    cfg = _with_fastembed(cfg)
    declared = [
        f"embedding:{cfg.rag_embedding[0].id}",
        *(f"embedding:{m.id}" for m in cfg.rag_lab_embeddings[0]),
        "embedding:fastembed",
        f"reranking:{cfg.rag_reranker[0].id}",
        *(f"reranking:{m.id}" for m in cfg.rag_lab_rerankers[0]),
        f"decision:{cfg.rag_lab_decision_classifier[0].id}",
    ]
    keys = [m["key"] for m in _read(cfg)["models"]]
    assert len(keys) == len(set(keys))
    for key in declared:
        assert keys.count(key) == 1, key


def test_the_texts_follow_the_language(cfg, packages):
    en = _read(cfg, "en")
    de = _read(cfg, "de")
    assert [c["label_text"] for c in en["categories"]][2:4] == ["Decision", "Guardrails"]
    assert [c["label_text"] for c in de["categories"]][2:4] == ["Entscheidung", "Leitplanken"]
    assert _by_key(en)["reranking:bge-reranker-v2-m3-q4_k_m"]["reason_text"] == (
        "To download: 438 MB."
    )
    assert _by_key(de)["reranking:bge-reranker-v2-m3-q4_k_m"]["reason_text"] == (
        "Herunterzuladen: 438 MB."
    )
    assert _by_key(en)["compression:rules"]["name_text"] == "Rule-based compression, no model"
    assert _by_key(de)["decision:openrouter"]["reason_text"].startswith("Braucht einen OpenRouter")
    assert _by_key(en)["embedding:multilingual-e5-small"]["used_by"][0]["label_text"] == (
        "RAG workshop (Embedding stage)"
    )


def test_reading_the_registry_goes_nowhere_on_the_network(cfg, packages, monkeypatch):
    def refuse(*_args, **_kwargs):
        raise AssertionError("the registry must not touch the network")

    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(socket, "getaddrinfo", refuse)
    assert len(_read(cfg)["models"]) == 17


# ---------- through the session: `AppSession.other_models_view` ----------


def _card_of(view, target):
    return next(m for m in view["models"] if m["download_target"] == target)


def test_the_session_view_follows_a_download_to_its_end_and_never_shows_the_key(tmp_path):
    """The card of the target in flight says `downloading`, then no longer once it ends; a
    later `download` job of another kind (the guardrails' install) names no target; the
    OpenRouter key's value never appears in the answer."""
    import threading

    from test_rag import build, rag_config
    from test_rag_download import Server, download_session, wait_download

    index = tmp_path / "rag_index.sqlite"
    build(index)
    gate = threading.Event()
    session, _ = download_session(rag_config(index), Server(gate=gate))
    secret = "sk-or-v1-never-shown-0123456789"
    session._decision_key = lambda: secret
    try:
        session.download_model("rag_embedding")
        view = session.other_models_view()
        assert _card_of(view, "rag_embedding")["state"] == "downloading"
        assert secret not in json.dumps(view)
        assert _by_key(view)["decision:openrouter"]["state"] == "available"
        gate.set()
        wait_download(session)
        view = session.other_models_view()
        # J6: the brick's embedding, on the disk now, is the active one.
        assert _card_of(view, "rag_embedding")["state"] == "active"
        assert session._downloading_target is None
        # Another `download` job (install_guardrails_extra, install_prompt_guard): no card
        # takes it for the last `download_model` target.
        previous = session._enter_rag_job("download", "Installation…", None)
        try:
            states = [m["state"] for m in session.other_models_view()["models"]]
            assert "downloading" not in states
        finally:
            session._set_state("idle", previous)
    finally:
        gate.set()
        session.close()
