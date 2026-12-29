"""Cloud providers (C1): `[[cloud.providers]]`, inheritance, a key per provider, AD-15 hosts."""

from __future__ import annotations

import json
import re
import threading
from pathlib import Path

import pytest
from pydantic import SecretStr, ValidationError

from harness_lab import config
from harness_lab.messages import render

SHIPPED = Path(__file__).parent / "fixtures" / "cloud_models_effective_v2_2_0.json"
PROVIDERS = ["groq", "mistral", "google", "anthropic", "openai", "openrouter", "scaleway"]


def _load(settings: dict | None = None) -> config.Config:
    if settings is not None:
        config.settings_path().parent.mkdir(parents=True, exist_ok=True)
        config.settings_path().write_text(json.dumps(settings), encoding="utf-8")
    return config.load_config()


def _write_keys(keys: dict) -> None:
    config.api_keys_path().parent.mkdir(parents=True, exist_ok=True)
    config.api_keys_path().write_text(json.dumps(keys), encoding="utf-8")


# ---------- the shipped configuration ----------


def test_shipped_config_declares_seven_providers_and_recommended_models():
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
        # I15 trial (2026-12-20): only Mistral Small 3.2 is recommended.
        ("scaleway_mistral_small", "scaleway", True),
        ("scaleway_gpt_oss", "scaleway", False),
        ("scaleway_gemma", "scaleway", False),
        ("scaleway_qwen", "scaleway", False),
    ]


def test_shipped_models_keep_their_effective_fields_after_inheritance():
    """The 7 models as `CloudModel`s before C1 (v2.2.0, frozen in the fixture): unchanged,
    but for the prices read again since."""
    expected = json.loads(SHIPPED.read_text(encoding="utf-8"))
    models, _ = _load().cloud_models

    # E3: the notes now spread over the data policy's fields, checked below.
    moved = {"provider_id", "recommended", "from_catalog", "notes_text", *config.POLICY_FIELDS}
    # I15: the Scaleway presets came after v2.2.0 (they are not in the fixture).
    got = [m.model_dump(mode="json", exclude=moved) for m in models if m.provider_id != "scaleway"]

    assert got == [{k: v for k, v in m.items() if k != "notes_text"} for m in expected]


def test_shipped_notes_keep_every_date_and_variable_in_the_new_fields():
    """E3: no fact lost when `notes_text` was split: each date and each variable name of a
    v2.2.0 note is in one of the model's text fields now; so is each number (« 30 jours »,
    « 429 »), each « quoted » name and each menu path (« Admin Console > Privacy »)."""
    expected = {m["id"]: m["notes_text"] for m in json.loads(SHIPPED.read_text(encoding="utf-8"))}
    models = {m.id: m for m in _load().cloud_models[0]}

    for model_id, notes in expected.items():
        facts = re.findall(
            r"\d{4}-\d{2}-\d{2}|\b[A-Z][A-Z0-9]*_[A-Z0-9_]+\b|\d+(?:\.\d+)?|« [^»]+ »"
            r"|[A-Z]\w*(?: [A-Z]\w*)* > [A-Z]\w*",
            notes,
        )
        model = models[model_id]
        now = " ".join(
            str(getattr(model, name) or "") for name in ("notes_text", *config.POLICY_FIELDS)
        )
        for fact in facts:
            assert fact in now, (model_id, fact)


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
    assert "entraînement" in provider.retention_text and "hébergeur" in provider.retention_text
    assert "OpenRouter" in provider.notes_text and "openrouter.ai" in provider.notes_text
    assert provider.training_note_text == "" and provider.terms_checked is None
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
        "scaleway": ("openai", True),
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
    assert "groq, mistral, google, anthropic, openai, openrouter, scaleway" in errors[0]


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


_POLICY = {
    "training_note_text": "sauf accord écrit",
    "retention_text": "30 jours",
    "offer_text": "Quotas en console",
    "region_text": "Clause EEE",
    "key_note_text": "Clé partagée",
    "before_text": "Activez un plan",
    "terms_checked": "2026-12-01",
}


def test_the_data_policy_is_inherited_field_by_field_and_an_empty_value_blocks_it():
    """E3: each field as `notes_text`; `""` declared keeps the field empty."""
    entry = {"id": "acme_one", "provider_id": "acme", "model": "one", "context": 1000}
    model = config.CloudModel.model_validate(config._with_provider(entry, _provider(**_POLICY)))

    assert {name: getattr(model, name) for name in config.POLICY_FIELDS} == _POLICY

    own = {**entry, "offer_text": "", "region_text": "Ailleurs", "terms_checked": "2026-12-02"}
    model = config.CloudModel.model_validate(config._with_provider(own, _provider(**_POLICY)))
    assert (model.offer_text, model.region_text, model.terms_checked) == (
        "",
        "Ailleurs",
        "2026-12-02",
    )
    assert (model.retention_text, model.key_note_text) == ("30 jours", "Clé partagée")


def test_the_training_note_goes_with_the_training_only():
    """E3: a model that declares its own `training`, or an aggregator's, gets no note."""
    entry = {"id": "acme_one", "provider_id": "acme", "model": "one", "context": 1000}
    own = config.CloudModel.model_validate(
        config._with_provider({**entry, "training": "yes"}, _provider(**_POLICY))
    )
    relayed = config.CloudModel.model_validate(
        config._with_provider(entry, _provider(catalog="openrouter", **_POLICY))
    )

    assert (own.training, own.training_note_text, own.retention_text) == ("yes", "", "30 jours")
    assert (relayed.training, relayed.training_note_text) == ("unknown", "")
    assert relayed.offer_text == "Quotas en console"


@pytest.mark.parametrize("date", ["2026-1-01", "01/12/2026", "2026-12-01T00:00", "hier"])
def test_terms_checked_is_a_yyyy_mm_dd_date(date):
    with pytest.raises(ValidationError, match="terms_checked"):
        _provider(terms_checked=date)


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
        "scaleway_mistral_small",
        "scaleway_gpt_oss",
        "scaleway_gemma",
        "scaleway_qwen",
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
        "api.scaleway.ai",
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


# ---------- C3: from a provider's list to a `CloudModel` ----------

FETCHED = "2026-12-18T09:12:00+00:00"


def seed_catalog(provider_id: str, models: list[dict], fetched_at: str = FETCHED) -> None:
    """A provider's list as `read_catalog` saves it (`data_dir()/cloud_catalog/<id>.json`)."""
    rows = [
        {
            "label": m["id"],
            "context": None,
            "tools": None,
            "reasoning": None,
            "input_usd_per_mtok": None,
            "output_usd_per_mtok": None,
            "kind": "text",
            "upstream": None,
            **m,
        }
        for m in models
    ]
    path = config.data_dir() / "cloud_catalog" / f"{provider_id}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    body = {"fetched_at": fetched_at, "other_count": 0, "models": rows}
    path.write_text(json.dumps(body), encoding="utf-8")


@pytest.fixture
def no_network(monkeypatch):
    """C3 reads the saved list only: any client opened for a list is a failure (AD-15)."""
    from harness_lab.models import cloud_catalog

    def refuse(*args, **kwargs):
        raise AssertionError("aucun appel réseau attendu")

    monkeypatch.setattr(cloud_catalog, "create_client", refuse)


TRICKY_IDS = [
    "a/b",
    "a_b",
    "A_b",
    "a-b",
    "a.b",
    "a__b",
    "a_b_",
    "_a_b",
    "openai/gpt-4o",
    "openai/gpt-4o:free",
    "openai/gpt-4o:beta",
    "openai_gpt_4o",
    "mistral-small-latest",
    "mistral_small_latest",
    "Mistral-Small-Latest",
    "models/gemini-2.5-flash",
    "é",
    "è",
    "",
]


def test_catalog_model_id_is_injective_and_matches_the_id_pattern():
    ids = [config.catalog_model_id("openrouter", m) for m in TRICKY_IDS]

    assert len(set(ids)) == len(TRICKY_IDS)
    for model_id in ids:
        assert re.fullmatch(r"[a-z0-9_]+", model_id)
        assert model_id.startswith("openrouter__")


def test_catalog_model_id_keeps_a_clean_id_and_hashes_any_lossy_one():
    assert config.catalog_model_id("groq", "llama_3_70b") == "groq__llama_3_70b"
    lossy = config.catalog_model_id("openrouter", "openai/gpt-4o:free")
    base, _, digest = lossy.removeprefix("openrouter__").rpartition("__")
    assert base == "openai_gpt_4o_free" and len(digest) == 10
    assert all(c in "0123456789abcdef" for c in digest)
    # the same model always gets the same id (the saved choice depends on it)
    assert lossy == config.catalog_model_id("openrouter", "openai/gpt-4o:free")
    assert config.catalog_model_id("x", "a__b") != config.catalog_model_id("x", "a_b")


def test_a_declared_model_is_recognised_by_provider_and_model_even_never_listed(no_network):
    cfg = _load()

    entry = cfg.cloud_model_for("mistral", "mistral-small-latest")

    assert entry is cfg.cloud_model("mistral")  # the declared entry, as it is: no duplicate
    assert entry.recommended is True and entry.from_catalog is False
    assert cfg.cloud_ref("mistral", "mistral-small-latest") == "mistral"


def test_a_catalog_model_is_built_with_prudent_defaults(no_network):
    seed_catalog("mistral", [{"id": "open-mistral-nemo", "context": 131072, "tools": True}])
    cfg = _load()

    entry = cfg.cloud_model_for("mistral", "open-mistral-nemo")

    assert entry.id == config.catalog_model_id("mistral", "open-mistral-nemo")
    assert (entry.provider_id, entry.model, entry.provider) == (
        "mistral",
        "open-mistral-nemo",
        "Mistral AI",
    )
    assert (entry.base_url, entry.key_env, entry.training) == (
        "https://api.mistral.ai/v1",
        "MISTRAL_API_KEY",
        "opt_out",
    )
    assert (entry.context, entry.tools, entry.reasoning) == (131072, True, None)
    assert (entry.pricing, entry.recommended, entry.from_catalog) == (None, False, True)
    # not passed on to a model not tuned by hand: the provider's sampling and stream_usage
    assert (entry.sampling, entry.stream_usage) == ([], False)
    assert entry.min_interval_s == 1  # the provider's pace is kept
    assert entry.max_tokens_field == "max_tokens"


def test_a_catalog_model_without_window_nor_tools_gets_8192_and_no_tools(no_network):
    seed_catalog("groq", [{"id": "some-model"}])

    entry = _load().cloud_model_for("groq", "some-model")

    assert (entry.context, entry.tools) == (config.DEFAULT_CATALOG_CONTEXT, False)
    assert config.DEFAULT_CATALOG_CONTEXT == 8192


def test_an_openai_catalog_model_names_its_output_limit_for_the_responses_api(no_network):
    seed_catalog("openai", [{"id": "gpt-4.1-mini"}])

    entry = _load().cloud_model_for("openai", "gpt-4.1-mini")

    assert entry.api == "openai_responses" and entry.max_tokens_field == "max_output_tokens"


def test_an_openrouter_model_takes_the_list_prices_and_an_unknown_training(no_network):
    seed_catalog(
        "openrouter",
        [
            {
                "id": "mistralai/mistral-small-3.2-24b-instruct",
                "context": 32768,
                "tools": True,
                "input_usd_per_mtok": 0.1,
                "output_usd_per_mtok": 0.3,
            },
            {"id": "acme/free-model:free", "input_usd_per_mtok": 0.0, "output_usd_per_mtok": 0.0},
            {"id": "acme/half-priced", "input_usd_per_mtok": 1.0},
        ],
    )
    cfg = _load()

    priced = cfg.cloud_model_for("openrouter", "mistralai/mistral-small-3.2-24b-instruct")
    free = cfg.cloud_model_for("openrouter", "acme/free-model:free")
    half = cfg.cloud_model_for("openrouter", "acme/half-priced")

    assert priced.pricing is not None
    assert (priced.pricing.input_usd_per_mtok, priced.pricing.output_usd_per_mtok) == (0.1, 0.3)
    assert priced.pricing.checked.isoformat() == "2026-12-18"
    assert priced.training == "unknown" and priced.sampling == []
    assert free.pricing is not None and free.pricing.output_usd_per_mtok == 0
    assert half.pricing is None  # one price missing: unknown, never half counted


def test_a_model_absent_from_the_last_list_is_refused_with_the_reason(no_network):
    seed_catalog("mistral", [{"id": "open-mistral-nemo"}])
    cfg = _load()

    with pytest.raises(config.CloudChoiceRefused) as refused:
        cfg.cloud_model_for("mistral", "mistral-tiny-2023")

    assert refused.value.message.key == "config.cloud.choice_withdrawn"
    text = render(refused.value.message, "fr")
    assert "« mistral-tiny-2023 » n'est plus proposé par le fournisseur Mistral AI" in text
    assert cfg.cloud_model(config.catalog_model_id("mistral", "mistral-tiny-2023")) is None
    # the recommended one stays choosable whatever the list says (CA4)
    assert cfg.cloud_model_for("mistral", "mistral-small-latest").id == "mistral"


def test_a_list_never_read_accepts_the_recommended_only(no_network):
    cfg = _load()

    with pytest.raises(config.CloudChoiceRefused) as refused:
        cfg.cloud_model_for("mistral", "open-mistral-nemo")

    assert refused.value.message.key == "config.cloud.choice_never_read"
    assert "seuls ses modèles recommandés" in render(refused.value.message, "fr")
    assert cfg.cloud_model_for("google", "gemma-4-26b-a4b-it").id == "gemma"


@pytest.mark.parametrize("provider_id", ["nope", "openrouter"])
def test_an_unknown_or_disabled_provider_is_refused(no_network, provider_id):
    seed_catalog("openrouter", [{"id": "acme/model"}])
    settings = {"cloud": {"providers": [{"id": "openrouter", "enabled": False}]}}
    cfg = _load(settings)

    with pytest.raises(config.CloudChoiceRefused) as refused:
        cfg.cloud_model_for(provider_id, "acme/model")

    assert refused.value.message.key == "config.cloud.choice_no_provider"
    assert cfg.cloud_model(config.catalog_model_id(provider_id, "acme/model")) is None


def test_cloud_model_finds_a_catalog_model_by_its_derived_id_until_it_leaves_the_list(no_network):
    seed_catalog("openrouter", [{"id": "acme/model:free"}])
    model_id = config.catalog_model_id("openrouter", "acme/model:free")

    found = _load().cloud_model(model_id)
    seed_catalog("openrouter", [{"id": "acme/other"}])

    assert found is not None and (found.id, found.model) == (model_id, "acme/model:free")
    assert _load().cloud_model(model_id) is None


def test_selected_model_reads_the_new_form_and_still_the_old_one():
    seed_catalog("openrouter", [{"id": "acme/model:free"}])
    derived = config.catalog_model_id("openrouter", "acme/model:free")

    catalog = _load(
        {"selected_model": {"kind": "cloud", "provider": "openrouter", "model": "acme/model:free"}}
    )
    recommended = _load(
        {
            "selected_model": {
                "kind": "cloud",
                "provider": "mistral",
                "model": "mistral-small-latest",
            }
        }
    )
    old = _load({"selected_model": {"kind": "cloud", "ref": "groq"}})
    broken = _load({"selected_model": {"kind": "cloud", "provider": "", "model": "x"}})

    assert catalog.selected_model == {
        "kind": "cloud",
        "ref": derived,
        "provider": "openrouter",
        "model": "acme/model:free",
    }
    assert recommended.selected_model is not None
    assert recommended.selected_model["ref"] == "mistral"
    assert old.selected_model == {"kind": "cloud", "ref": "groq"}
    assert broken.selected_model == {"kind": "cloud", "ref": ""}


def test_selected_model_value_writes_a_catalog_model_by_provider_and_model(no_network):
    seed_catalog("openrouter", [{"id": "acme/model:free"}])
    cfg = _load()
    catalog = cfg.cloud_model_for("openrouter", "acme/model:free")
    declared = cfg.cloud_model("groq")

    assert config.selected_model_value("cloud", catalog.id, catalog) == {
        "kind": "cloud",
        "provider": "openrouter",
        "model": "acme/model:free",
    }
    assert config.selected_model_value("cloud", "groq", declared) == {
        "kind": "cloud",
        "ref": "groq",
    }
    assert config.selected_model_value("file", "C:/m.gguf") == {"kind": "file", "ref": "C:/m.gguf"}


def test_the_last_model_chosen_by_provider_is_kept_for_each_provider(no_network):
    from harness_lab.session.effects import apply_setting, model_choice_writes

    seed_catalog("openrouter", [{"id": "acme/model:free"}])
    cfg = _load()
    for entry in (cfg.cloud_model("groq"), cfg.cloud_model_for("openrouter", "acme/model:free")):
        for write in model_choice_writes("cloud", entry.id, entry):
            apply_setting(write)

    settings = config.read_settings()
    assert settings["cloud_last_models"] == {
        "groq": "openai/gpt-oss-120b",
        "openrouter": "acme/model:free",
    }
    assert config.load_config().cloud_last_models == settings["cloud_last_models"]
    assert settings["selected_model"] == {
        "kind": "cloud",
        "provider": "openrouter",
        "model": "acme/model:free",
    }
    assert _load({"cloud_last_models": ["x"]}).cloud_last_models == {}


# ---------- C3, revue (passe 1) ----------


def test_a_disabled_declaration_keeps_the_model_out_of_the_list_choice(no_network):
    seed_catalog("mistral", [{"id": "mistral-small-latest"}, {"id": "open-mistral-nemo"}])
    cfg = _load({"cloud": {"models": [{"id": "mistral", "enabled": False}]}})

    with pytest.raises(config.CloudChoiceRefused) as refused:
        cfg.cloud_model_for("mistral", "mistral-small-latest")

    assert refused.value.message.key == "config.cloud.choice_disabled"
    assert "est désactivé" in render(refused.value.message, "fr")
    derived = config.catalog_model_id("mistral", "mistral-small-latest")
    assert cfg.cloud_model("mistral") is None and cfg.cloud_model(derived) is None
    # the other models of the list stay choosable
    assert cfg.cloud_model_for("mistral", "open-mistral-nemo").from_catalog is True


def test_a_forged_id_names_only_its_own_provider_list(no_network):
    seed_catalog("openrouter", [{"id": "acme/model"}])
    cfg = _load()
    forged = config.catalog_model_id("mistral", "acme/model")

    assert cfg.cloud_model(forged) is None
    assert cfg.cloud_model(config.catalog_model_id("openrouter", "acme/model")) is not None
    with pytest.raises(config.CloudChoiceRefused) as refused:
        cfg.cloud_model_for("mistral", "acme/model")
    assert refused.value.message.key == "config.cloud.choice_never_read"


def test_a_declared_id_of_the_derived_form_is_rejected(no_network):
    seed_catalog("openrouter", [{"id": "acme_model"}])
    derived = config.catalog_model_id("openrouter", "acme_model")
    declared = {
        "id": derived,
        "provider_id": "openrouter",
        "model": "acme/other",
        "context": 4096,
    }
    cfg = _load({"cloud": {"models": [declared]}})

    models, errors = cfg.cloud_models
    assert all(m.id != derived for m in models)
    assert any(f"« {derived} » écarté" in render(e, "fr") for e in errors)
    found = cfg.cloud_model(derived)  # the list's model, not masked by the declaration
    assert found is not None and found.model == "acme_model" and found.from_catalog


def test_concurrent_choices_keep_each_provider_last_model():
    from harness_lab.session.effects import SettingWrite, apply_setting

    providers = [f"p{n}" for n in range(8)]

    def choose(provider_id: str) -> None:
        for i in range(5):
            apply_setting(
                SettingWrite(key="cloud_last_models", value={provider_id: f"m{i}"}, merge=True)
            )

    threads = [threading.Thread(target=choose, args=(p,)) for p in providers]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert config.read_settings()["cloud_last_models"] == dict.fromkeys(providers, "m4")
