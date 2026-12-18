"""Cloud providers (C1): `[[cloud.providers]]`, inheritance, a key per provider, AD-15 hosts."""

from __future__ import annotations

import json
import threading
from pathlib import Path

import pytest
from pydantic import SecretStr, ValidationError

from harness_lab import config

SHIPPED = Path(__file__).parent / "fixtures" / "cloud_models_effective_v2_2_0.json"
PROVIDERS = ["groq", "mistral", "google", "anthropic", "openai", "openrouter"]


def _load(settings: dict | None = None) -> config.Config:
    if settings is not None:
        config.settings_path().parent.mkdir(parents=True, exist_ok=True)
        config.settings_path().write_text(json.dumps(settings), encoding="utf-8")
    return config.load_config()


def _write_keys(keys: dict) -> None:
    config.api_keys_path().parent.mkdir(parents=True, exist_ok=True)
    config.api_keys_path().write_text(json.dumps(keys), encoding="utf-8")


# ---------- the shipped configuration ----------


def test_shipped_config_declares_six_providers_and_seven_recommended_models():
    cfg = _load()
    models, errors = cfg.cloud_models

    assert errors == []
    assert [p.id for p in cfg.cloud_providers] == PROVIDERS
    assert [(m.id, m.provider_id, m.recommended) for m in models] == [
        ("groq", "groq", True),
        ("mistral", "mistral", True),
        ("gemini", "google", True),
        ("gemma", "google", True),
        ("claude_haiku", "anthropic", True),
        ("claude_sonnet", "anthropic", True),
        ("openai_luna", "openai", True),
    ]


def test_shipped_models_keep_their_effective_fields_after_inheritance():
    """The 7 models as `CloudModel`s before C1 (v2.2.0, frozen in the fixture): unchanged."""
    expected = json.loads(SHIPPED.read_text(encoding="utf-8"))
    models, _ = _load().cloud_models

    got = [m.model_dump(mode="json", exclude={"provider_id", "recommended"}) for m in models]

    assert got == expected


def test_openrouter_is_declared_as_a_keyless_catalog_without_attribution_headers():
    provider = _load().cloud_provider("openrouter")

    assert provider is not None
    assert provider.base_url == "https://openrouter.ai/api/v1"
    assert (provider.api, provider.catalog, provider.catalog_path) == (
        "openai_chat",
        "openrouter",
        "/models",
    )
    assert provider.key_required_for_catalog is False
    assert provider.key_env == "OPENROUTER_API_KEY"
    assert provider.extra_headers == {}
    assert provider.hosting_text == "Relais OpenRouter (États-Unis) puis l'hébergeur du modèle"
    assert provider.training == "unknown" and provider.aggregator
    assert "OpenRouter" in provider.notes_text and "entraînement" in provider.notes_text
    models, _ = _load().cloud_models
    assert not [m for m in models if m.provider_id == "openrouter"]


def test_shipped_catalog_formats_and_keys():
    cfg = _load()
    formats = {p.id: (p.catalog, p.key_required_for_catalog) for p in cfg.cloud_providers}

    assert formats == {
        "groq": ("openai", True),
        "mistral": ("openai", True),
        "google": ("gemini", True),
        "anthropic": ("anthropic", True),
        "openai": ("openai", True),
        "openrouter": ("openrouter", False),
    }
    google = cfg.cloud_provider("google")
    assert google.base_url + google.catalog_path == (
        "https://generativelanguage.googleapis.com/v1beta/openai/models"
    )
    assert cfg.cloud_provider("anthropic").auth_header.name == "x-api-key"


# ---------- settings.json: merge by id, unknown provider ----------


def test_a_partial_provider_in_settings_merges_by_id_and_keeps_the_others():
    cfg = _load({"cloud": {"providers": [{"id": "mistral", "hosting_text": "Ailleurs"}]}})

    assert [p.id for p in cfg.cloud_providers] == PROVIDERS
    mistral = cfg.cloud_provider("mistral")
    assert mistral.hosting_text == "Ailleurs"
    assert mistral.key_env == "MISTRAL_API_KEY" and mistral.base_url == "https://api.mistral.ai/v1"
    assert cfg.cloud_model("mistral").hosting_text == "Ailleurs"  # inherited
    assert cfg.cloud_model("groq").hosting_text == "États-Unis (Groq)"


def test_an_unknown_provider_id_is_a_listed_error_never_ignored():
    cfg = _load({"cloud": {"models": [{"id": "mistral", "provider_id": "nowhere"}]}})
    models, errors = cfg.cloud_models

    assert "mistral" not in [m.id for m in models]
    assert len(errors) == 1
    assert "« mistral »" in errors[0] and "« nowhere »" in errors[0]
    assert "groq, mistral, google, anthropic, openai, openrouter" in errors[0]


def test_an_invalid_provider_is_left_out_with_its_models():
    cfg = _load({"cloud": {"providers": [{"id": "groq", "base_url": "http://api.groq.com/v1"}]}})
    models, errors = cfg.cloud_models

    assert "groq" not in [p.id for p in cfg.cloud_providers]
    assert "groq" not in [m.id for m in models]
    assert len(errors) == 2
    assert "Fournisseur cloud « groq » écarté" in errors[0] and "base_url" in errors[0]
    assert "Modèle cloud « groq » écarté" in errors[1]


def test_an_entry_without_provider_id_stays_valid_as_it_is():
    entry = {
        "id": "nvidia",
        "provider": "NVIDIA",
        "base_url": "https://integrate.api.nvidia.com/v1",
        "model": "meta/llama-3.3-70b-instruct",
        "context": 131072,
        "hosting_text": "NVIDIA",
        "training": "yes",
    }
    cfg = _load({"cloud": {"models": [entry]}})
    nvidia = cfg.cloud_model("nvidia")

    assert nvidia is not None and nvidia.provider_id is None and nvidia.recommended is False
    assert (nvidia.key_env, nvidia.notes_text, nvidia.sampling) == (None, "", [])
    assert "integrate.api.nvidia.com" in cfg.allowed_hosts


# ---------- inheritance ----------


def _provider(**kw) -> config.CloudProvider:
    fields = {
        "id": "acme",
        "provider": "Acme",
        "base_url": "https://api.acme.example/v1",
        "catalog": "openai",
        "key_env": "ACME_API_KEY",
        "hosting_text": "Acme, Mars",
        "training": "opt_out",
        "notes_text": "Notes Acme",
        "auth_header": {"name": "x-acme-key", "scheme": ""},
        "extra_headers": {"Acme-Version": "1"},
        "defaults": {"stream_usage": True, "min_interval_s": 2, "sampling": ["top_p"]},
    }
    return config.CloudProvider.model_validate({**fields, **kw})


def test_a_model_inherits_what_it_does_not_declare_and_keeps_what_it_does():
    entry = {"id": "acme_one", "provider_id": "acme", "model": "one", "context": 1000}
    model = config.CloudModel.model_validate(config._with_provider(entry, _provider()))

    assert (model.provider, model.base_url, model.api) == (
        "Acme",
        "https://api.acme.example/v1",
        "openai_chat",
    )
    assert (model.key_env, model.hosting_text, model.training, model.notes_text) == (
        "ACME_API_KEY",
        "Acme, Mars",
        "opt_out",
        "Notes Acme",
    )
    assert model.auth_header == config.AuthHeader(name="x-acme-key", scheme="")
    assert model.extra_headers == {"Acme-Version": "1"}
    assert (model.stream_usage, model.min_interval_s, model.sampling) == (True, 2, ["top_p"])
    assert (model.model, model.context, model.pricing, model.impacts) == ("one", 1000, None, None)

    own = {
        **entry,
        "provider": "Acme Pro",
        "hosting_fr": "Acme, Lune",  # a former `_fr` name counts as declared
        "training": "no",
        "sampling": [],
        "stream_usage": False,
        "extra_headers": {"acme-version": "2", "X-Other": "a"},
    }
    model = config.CloudModel.model_validate(config._with_provider(own, _provider()))

    assert (model.provider, model.hosting_text, model.training) == ("Acme Pro", "Acme, Lune", "no")
    assert (model.sampling, model.stream_usage) == ([], False)
    assert model.extra_headers == {"acme-version": "2", "X-Other": "a"}


def test_an_extra_header_may_not_replace_the_inherited_key_header():
    entry = {
        "id": "acme_one",
        "provider_id": "acme",
        "model": "one",
        "context": 1000,
        "extra_headers": {"X-Acme-Key": "nope"},
    }
    with pytest.raises(ValidationError, match="authentification"):
        config.CloudModel.model_validate(config._with_provider(entry, _provider()))


def test_an_aggregator_passes_on_neither_its_training_nor_its_sampling():
    aggregator = _provider(catalog="openrouter", training="no")
    entry = {"id": "acme_one", "provider_id": "acme", "model": "one", "context": 1000}
    model = config.CloudModel.model_validate(config._with_provider(entry, aggregator))

    assert (model.training, model.sampling) == ("unknown", [])
    assert model.stream_usage is True  # the other defaults still apply

    declared = {**entry, "training": "no", "sampling": ["temperature"]}
    model = config.CloudModel.model_validate(config._with_provider(declared, aggregator))
    assert (model.training, model.sampling) == ("no", ["temperature"])


def test_a_disabled_provider_leaves_its_models_out_silently():
    cfg = _load({"cloud": {"providers": [{"id": "google", "enabled": False}]}})
    models, errors = cfg.cloud_models

    assert errors == []
    assert [m.id for m in models] == [
        "groq",
        "mistral",
        "claude_haiku",
        "claude_sonnet",
        "openai_luna",
    ]
    assert cfg.cloud_provider("google") is None


@pytest.mark.parametrize(
    "path",
    [
        "models",
        "/a?b=1",
        "/a#b",
        "/a\\b",
        "//evil.example/models",
        "/v1//models",
        "/../models",
        "/v1/./models",
        "/%2e%2e/models",
        "/%2F%2Fevil.example",
    ],
)
def test_a_catalog_path_that_could_leave_the_host_is_refused(path):
    with pytest.raises(ValidationError, match="catalog_path"):
        _provider(catalog_path=path)


def test_a_provider_base_url_must_be_https_without_query():
    with pytest.raises(ValidationError, match="https"):
        _provider(base_url="http://api.acme.example/v1")
    with pytest.raises(ValidationError, match="query"):
        _provider(base_url="https://api.acme.example/v1?k=1")
    assert _provider(base_url="https://api.acme.example/v1/").base_url == (
        "https://api.acme.example/v1"
    )


# ---------- a key per provider (AD-20) ----------


def test_key_order_provider_slot_then_model_slot_then_key_env(monkeypatch):
    monkeypatch.setenv("MISTRAL_API_KEY", "from-env")
    entry = _load().cloud_model("mistral")
    host = "api.mistral.ai"

    _write_keys(
        {
            "mistral": {"host": host, "key": "per-model"},
            "provider:mistral": {"host": host, "key": "per-provider"},
        }
    )
    assert config.cloud_key(entry).get_secret_value() == "per-provider"
    assert config.cloud_key_source(entry) == "provider"

    _write_keys({"mistral": {"host": host, "key": "per-model"}})
    assert config.cloud_key(entry).get_secret_value() == "per-model"
    assert config.cloud_key_source(entry) == "file"

    _write_keys({})
    assert config.cloud_key(entry).get_secret_value() == "from-env"
    assert config.cloud_key_source(entry) == "env"

    monkeypatch.delenv("MISTRAL_API_KEY")
    assert config.cloud_key(entry) is None and config.cloud_key_source(entry) is None


def test_a_provider_key_serves_every_model_of_the_provider(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    cfg = _load()
    config.write_api_key(
        config.provider_key_slot("google"),
        "generativelanguage.googleapis.com",
        SecretStr("g-key"),
    )

    for model_id in ("gemini", "gemma"):
        assert config.cloud_key(cfg.cloud_model(model_id)).get_secret_value() == "g-key"
    assert config.cloud_key(cfg.cloud_model("groq")) is None


def test_a_provider_key_for_another_host_falls_back_and_asks_again(monkeypatch):
    monkeypatch.delenv("MISTRAL_API_KEY", raising=False)
    entry = _load().cloud_model("mistral")

    _write_keys(
        {
            "provider:mistral": {"host": "old.mistral.example", "key": "stale"},
            "mistral": {"host": "api.mistral.ai", "key": "per-model"},
        }
    )
    assert config.cloud_key(entry).get_secret_value() == "per-model"
    assert config.api_key_host_changed(entry) is False

    _write_keys({"provider:mistral": {"host": "old.mistral.example", "key": "stale"}})
    assert config.cloud_key(entry) is None
    assert config.api_key_host_changed(entry) is True

    _write_keys({"mistral": {"host": "old.mistral.example", "key": "stale"}})
    assert config.api_key_host_changed(entry) is True

    _write_keys({})
    assert config.api_key_host_changed(entry) is False


def test_delete_api_key_removes_one_slot_only():
    config.write_api_key("mistral", "api.mistral.ai", SecretStr("a"))
    config.write_api_key("provider:mistral", "api.mistral.ai", SecretStr("b"))

    assert config.delete_api_key("provider:mistral") is True
    assert config.delete_api_key("provider:mistral") is False
    saved = json.loads(config.api_keys_path().read_text(encoding="utf-8"))
    assert saved == {"mistral": {"host": "api.mistral.ai", "key": "a"}}


@pytest.mark.parametrize("content", ["{not json", "[1, 2]"])
def test_an_unreadable_key_file_is_never_rewritten_from_scratch(content):
    path = config.api_keys_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")

    with pytest.raises(OSError, match="api_keys.json"):
        config.write_api_key("provider:groq", "api.groq.com", SecretStr("k"))
    with pytest.raises(OSError, match="api_keys.json"):
        config.delete_api_key("provider:groq")
    assert path.read_text(encoding="utf-8") == content


def test_delete_api_key_without_a_file_is_false():
    assert config.delete_api_key("provider:groq") is False
    assert not config.api_keys_path().exists()


def test_concurrent_writes_keep_every_slot():
    def write(n: int) -> None:
        config.write_api_key(f"provider:p{n}", "api.example.com", SecretStr(f"k{n}"))

    threads = [threading.Thread(target=write, args=(n,)) for n in range(12)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    saved = json.loads(config.api_keys_path().read_text(encoding="utf-8"))
    assert sorted(saved) == sorted(f"provider:p{n}" for n in range(12))


# ---------- AD-15 hosts, OTLP guard ----------


def test_allowed_hosts_follow_the_enabled_providers():
    cfg = _load({"net": {"allowed_hosts": []}})
    hosts = cfg.allowed_hosts

    assert "openrouter.ai" in hosts  # a provider without any model
    assert len(hosts) == len(set(hosts))
    assert sorted(hosts) == [
        "api.anthropic.com",
        "api.groq.com",
        "api.mistral.ai",
        "api.openai.com",
        "generativelanguage.googleapis.com",
        "openrouter.ai",
    ]

    cfg = _load(
        {
            "net": {"allowed_hosts": []},
            "cloud": {"providers": [{"id": "openrouter", "enabled": False}]},
        }
    )
    assert "openrouter.ai" not in cfg.allowed_hosts


def test_a_provider_host_stays_allowed_when_its_models_are_disabled():
    cfg = _load(
        {"net": {"allowed_hosts": []}, "cloud": {"models": [{"id": "mistral", "enabled": False}]}}
    )

    assert cfg.cloud_model("mistral") is None
    assert "api.mistral.ai" in cfg.allowed_hosts


def test_a_provider_key_env_is_refused_as_otlp_auth_env():
    settings = {
        "otel": {"auth_env": "ACME_SECRET"},
        "cloud": {
            "providers": [
                {
                    "id": "acme",
                    "provider": "Acme",
                    "base_url": "https://api.acme.example/v1",
                    "catalog": "openai",
                    "key_env": "ACME_SECRET",
                    "hosting_text": "Acme",
                    "training": "no",
                }
            ]
        },
    }
    assert _load(settings).otel_auth_env is None

    settings["otel"]["auth_env"] = "LANGFUSE_AUTH"
    assert _load(settings).otel_auth_env == "LANGFUSE_AUTH"
