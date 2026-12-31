"""Cloud providers' cards, back end (C5a): the key per provider, `cloud.providers[]` of
`/api/diagnostic`, the `cloud_catalog_refresh` and `set_provider_key` intentions and
`GET /api/cloud/catalog/{provider}`; the key never leaves for anything but its provider."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from harness_lab import config
from harness_lab.models import cloud_catalog, discovery
from harness_lab.models.cloud_catalog import CatalogModel
from harness_lab.session.diagnostic import DiagnosticSession
from harness_lab.trace.journal import get_journal
from harness_lab.web.app import create_app

FIXTURES = Path(__file__).parent / "fixtures" / "cloud_catalog"
# Its last four characters are letters: digits also come up in a date's microseconds.
KEY = "sk-test-PROVIDERKEY-012345WXYZ"
PROVIDERS = ["groq", "mistral", "google", "anthropic", "openai", "openrouter", "scaleway"]
MISTRAL_HOST = "api.mistral.ai"
MISTRAL_TEXT = ["codestral-mamba", "mistral-small-2506", "mistral-small-latest"]


def _write_keys(keys: dict) -> None:
    config.api_keys_path().parent.mkdir(parents=True, exist_ok=True)
    config.api_keys_path().write_text(json.dumps(keys), encoding="utf-8")


def _provider(provider_id: str) -> config.CloudProvider:
    provider = config.load_config().cloud_provider(provider_id)
    assert provider is not None
    return provider


class Server:
    """A fake provider: records the requests, answers `status` with `payload`."""

    def __init__(self, payload: object, status: int = 200) -> None:
        self.requests: list[httpx.Request] = []
        self.transport = httpx.MockTransport(self._handle)
        self.payload, self.status = payload, status

    def _handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        return httpx.Response(self.status, json=self.payload)


def _mistral_list() -> dict:
    return json.loads((FIXTURES / "mistral.json").read_text(encoding="utf-8"))


@pytest.fixture
def env_free(monkeypatch):
    """No provider key from the environment of the machine running the tests."""
    for provider in config.load_config().cloud_providers:
        if provider.key_env:
            monkeypatch.delenv(provider.key_env, raising=False)


@pytest.fixture
def app(monkeypatch, tmp_path, env_free):
    monkeypatch.setenv("OLLAMA_MODELS", str(tmp_path / "no-ollama"))
    monkeypatch.setenv("HF_HUB_CACHE", str(tmp_path / "no-hf-cache"))
    monkeypatch.setattr(discovery, "_lm_studio_dirs", lambda: [tmp_path / "no-lmstudio"])
    monkeypatch.setattr(discovery, "_server_candidates", lambda cfg: [])
    session = DiagnosticSession(config.load_config(), port=8421)
    client = TestClient(
        create_app(session, port=8421, version="test"),
        base_url="http://127.0.0.1:8421",
        headers={"origin": "http://127.0.0.1:8421"},
    )
    return session, client


def _cards(client: TestClient) -> dict[str, dict]:
    response = client.get("/api/diagnostic")
    assert response.status_code == 200
    return {card["id"]: card for card in response.json()["cloud"]["providers"]}


def _no_key_anywhere(*texts: str) -> None:
    for text in texts:
        assert KEY not in text and KEY[:4] not in text and KEY[-4:] not in text


# ---------- the key of a provider (2a) ----------


def test_provider_key_reads_its_slot_then_a_declared_model_slot_then_the_variable(
    env_free, monkeypatch
):
    provider = _provider("mistral")
    assert config.provider_key(provider) is None
    assert config.provider_key_source(provider) is None

    monkeypatch.setenv("MISTRAL_API_KEY", "env-key")
    assert config.provider_key(provider).get_secret_value() == "env-key"
    assert config.provider_key_source(provider) == "env"

    # « mistral » is the id of the declared model of this provider: its former slot.
    _write_keys({"mistral": {"host": MISTRAL_HOST, "key": "model-key"}})
    assert config.provider_key(provider).get_secret_value() == "model-key"
    assert config.provider_key_source(provider) == "file"

    _write_keys(
        {
            "mistral": {"host": MISTRAL_HOST, "key": "model-key"},
            "provider:mistral": {"host": MISTRAL_HOST, "key": "provider-key"},
        }
    )
    assert config.provider_key(provider).get_secret_value() == "provider-key"
    assert config.provider_key_source(provider) == "provider"


def test_a_former_model_key_for_another_host_is_not_the_providers(env_free):
    provider = _provider("mistral")
    _write_keys({"mistral": {"host": "evil.example", "key": "model-key"}})

    assert config.provider_key(provider) is None
    assert config.provider_key_host_changed(provider) is True


def test_a_key_saved_under_an_undeclared_id_is_never_the_providers(env_free):
    """Same host, but not a declared model of this provider: not its key."""
    provider = _provider("mistral")
    _write_keys({"someone_else": {"host": MISTRAL_HOST, "key": "other-key"}})

    assert config.provider_key(provider) is None
    assert config.provider_key_host_changed(provider) is False


def test_a_catalog_model_uses_a_former_key_of_a_declared_sibling(env_free):
    provider = _provider("mistral")
    row = CatalogModel("mistral-small-2506", "x", 131072, True, None, None, None, "text", None)
    entry = config.catalog_cloud_model(provider, row, None)
    _write_keys({"mistral": {"host": MISTRAL_HOST, "key": "model-key"}})

    assert config.cloud_key(entry).get_secret_value() == "model-key"
    assert config.cloud_key_source(entry) == "file"


# ---------- cloud.providers[] of /api/diagnostic (2d) ----------


def test_diagnostic_lists_one_card_per_provider_without_any_call_nor_key(app):
    session, client = app
    server = Server(_mistral_list())
    session.catalog_transport = server.transport
    _write_keys({"provider:mistral": {"host": MISTRAL_HOST, "key": KEY}})

    response = client.get("/api/diagnostic")
    cards = {c["id"]: c for c in response.json()["cloud"]["providers"]}

    assert list(cards) == PROVIDERS
    assert server.requests == []
    _no_key_anywhere(response.text)
    mistral = cards["mistral"]
    assert mistral == {
        "id": "mistral",
        "name": "Mistral AI",
        "logo": "mistral.png",
        "initials": "MA",
        "host": MISTRAL_HOST,
        "aggregator": False,
        "key_required": True,
        "key_state": "stored",
        "key_source": "provider",
        "key_env": "MISTRAL_API_KEY",
        "hosting_text": mistral["hosting_text"],
        "training": _provider("mistral").training,
        "training_text": mistral["training_text"],
        "notes_text": "",
        "training_note_text": (
            "sur le plan gratuit, les prompts servent à l'entraînement par défaut : décochez"
            " l'option dans Admin Console > Privacy"
        ),
        "retention_text": "",
        "offer_text": _provider("mistral").offer_text,
        "region_text": "",
        "key_note_text": "",
        "before_text": _provider("mistral").before_text,
        "terms_checked": None,
        "policy_rows": mistral["policy_rows"],
        "count": None,
        "fetched_at": None,
        "stale": True,
        "error_text": None,
        "last_model": None,
    }
    # E3: the card's list, the warning's rows (no trial on a provider), « Entraînement » first.
    assert [(r["key"], r["label_text"]) for r in mistral["policy_rows"]] == [
        ("training", "Entraînement"),
        ("offer", "Offre"),
        ("before", "Avant le premier appel"),
    ]
    assert mistral["policy_rows"][0]["value_text"].startswith(
        "Oui par défaut, désactivable dans la console du fournisseur — sur le plan gratuit"
    )
    assert [r["key"] for r in cards["openrouter"]["policy_rows"]] == [
        "training",
        "retention",
        "notes",
    ]
    assert cards["google"]["policy_rows"][-1]["value_text"] == "2026-09-30"
    assert cards["groq"]["key_state"] == "absent" and cards["groq"]["logo"] == "groq.png"
    assert cards["openrouter"]["logo"] == "openrouter.png"
    assert cards["groq"]["initials"] == "G"
    assert cards["openrouter"]["initials"] == "OR"
    assert cards["openrouter"]["training"] == "unknown"
    assert cards["openrouter"]["key_required"] is False


def test_key_states_env_and_reenter(app, monkeypatch):
    _, client = app
    monkeypatch.setenv("GROQ_API_KEY", KEY)
    _write_keys({"provider:mistral": {"host": "evil.example", "key": KEY}})

    response = client.get("/api/diagnostic")
    cards = {c["id"]: c for c in response.json()["cloud"]["providers"]}

    assert (cards["groq"]["key_state"], cards["groq"]["key_source"]) == ("env", "env")
    assert (cards["mistral"]["key_state"], cards["mistral"]["key_source"]) == ("reenter", None)
    _no_key_anywhere(response.text)


def test_last_model_comes_from_the_settings_file(app):
    _, client = app
    config.save_setting("cloud_last_models", {"mistral": "codestral-mamba"})

    assert _cards(client)["mistral"]["last_model"] == "codestral-mamba"


def test_the_count_follows_the_saved_list_without_a_session_reading(app):
    _, client = app
    provider = _provider("mistral")
    cloud_catalog.read_catalog(
        provider, SecretStr(KEY), transport=Server(_mistral_list()).transport
    )

    card = _cards(client)["mistral"]
    assert card["count"] == 3
    assert card["stale"] is False and card["error_text"] is None
    assert cloud_catalog.cached_summary("mistral")[1] == 3

    shorter = _mistral_list()
    shorter["data"] = [m for m in shorter["data"] if m.get("id") != "codestral-mamba"]
    cloud_catalog.read_catalog(
        provider, SecretStr(KEY), force=True, transport=Server(shorter).transport
    )
    assert _cards(client)["mistral"]["count"] == 2


def test_an_old_saved_list_is_stale_on_the_card(app):
    _, client = app
    cloud_catalog.read_catalog(
        _provider("mistral"),
        SecretStr(KEY),
        now=datetime(2020, 1, 1, tzinfo=UTC),
        transport=Server(_mistral_list()).transport,
    )

    card = _cards(client)["mistral"]
    assert (card["count"], card["stale"]) == (3, True)
    assert card["fetched_at"] == "2020-01-01T00:00:00+00:00"


def test_cached_summary_without_a_list_is_none():
    assert cloud_catalog.cached_summary("mistral") is None


# ---------- cloud_catalog_refresh (2b, 2c) ----------


def test_refresh_without_the_required_key_makes_no_call_and_says_why(app):
    session, client = app
    server = Server(_mistral_list())
    session.catalog_transport = server.transport
    before = get_journal().last_seq()

    response = client.post(
        "/api/intentions/cloud_catalog_refresh", json={"provider": "mistral", "force": False}
    )

    assert response.status_code == 200
    card = response.json()["provider"]
    assert server.requests == []
    assert card["key_state"] == "absent"
    assert card["error_text"] == (
        "Clé absente : la liste des modèles de Mistral AI ne se lit qu'avec une clé."
    )
    assert (card["count"], card["stale"]) == (None, True)
    assert not [e for e in get_journal().events_since(before) if e.kind == "cloud_catalog_updated"]
    # Kept by the session: the next diagnostic says it too.
    assert _cards(client)["mistral"]["error_text"] == card["error_text"]


def test_refresh_without_the_key_keeps_the_saved_list(app):
    session, client = app
    cloud_catalog.read_catalog(
        _provider("mistral"), SecretStr(KEY), transport=Server(_mistral_list()).transport
    )
    session.catalog_transport = Server(_mistral_list()).transport

    card = client.post(
        "/api/intentions/cloud_catalog_refresh", json={"provider": "mistral", "force": True}
    ).json()["provider"]

    assert (card["count"], card["stale"]) == (3, True)
    assert card["error_text"].startswith("Clé absente")


def test_refresh_reads_the_list_with_the_providers_key(app):
    session, client = app
    server = Server(_mistral_list())
    session.catalog_transport = server.transport
    _write_keys({"provider:mistral": {"host": MISTRAL_HOST, "key": KEY}})
    before = get_journal().last_seq()

    response = client.post(
        "/api/intentions/cloud_catalog_refresh", json={"provider": "mistral", "force": False}
    )

    card = response.json()["provider"]
    assert len(server.requests) == 1
    request = server.requests[0]
    assert request.url.host == MISTRAL_HOST
    assert request.headers["Authorization"] == f"Bearer {KEY}"
    assert (card["count"], card["stale"], card["error_text"]) == (3, False, None)
    assert card["key_state"] == "stored"
    events = [e for e in get_journal().events_since(before) if e.kind == "cloud_catalog_updated"]
    assert [e.payload["count"] for e in events] == [3]
    _no_key_anywhere(response.text, json.dumps([e.payload for e in events]))

    # Within the TTL and without `force`: no second call.
    client.post("/api/intentions/cloud_catalog_refresh", json={"provider": "mistral"})
    assert len(server.requests) == 1
    client.post(
        "/api/intentions/cloud_catalog_refresh", json={"provider": "mistral", "force": True}
    )
    assert len(server.requests) == 2


def test_a_refused_key_shows_on_the_card_without_the_key(app):
    session, client = app
    server = Server({"message": f"invalid key {KEY}"}, status=401)
    session.catalog_transport = server.transport
    _write_keys({"provider:mistral": {"host": MISTRAL_HOST, "key": KEY}})
    before = get_journal().last_seq()

    response = client.post(
        "/api/intentions/cloud_catalog_refresh", json={"provider": "mistral", "force": True}
    )

    card = response.json()["provider"]
    assert card["key_state"] == "refused"
    assert card["key_source"] == "provider"
    assert card["error_text"] == (
        "Clé refusée par Mistral AI (HTTP 401) : la liste des modèles n'a pas été lue."
    )
    diagnostic = client.get("/api/diagnostic")
    assert {c["id"]: c for c in diagnostic.json()["cloud"]["providers"]}["mistral"][
        "key_state"
    ] == "refused"
    events = get_journal().events_since(before)
    _no_key_anywhere(response.text, diagnostic.text, json.dumps([e.payload for e in events]))


def test_a_public_list_is_read_without_the_key(app):
    session, client = app
    payload = json.loads((FIXTURES / "openrouter.json").read_text(encoding="utf-8"))
    server = Server(payload)
    session.catalog_transport = server.transport
    _write_keys({"provider:openrouter": {"host": "openrouter.ai", "key": KEY}})

    card = client.post(
        "/api/intentions/cloud_catalog_refresh", json={"provider": "openrouter"}
    ).json()["provider"]

    assert len(server.requests) == 1
    assert "Authorization" not in server.requests[0].headers
    _no_key_anywhere(str(server.requests[0].headers), str(server.requests[0].url))
    assert card["error_text"] is None and card["count"] > 0


def test_a_failed_reading_is_shown_in_the_session_language(app):
    session, client = app
    session.catalog_transport = Server({}, status=500).transport
    _write_keys({"provider:mistral": {"host": MISTRAL_HOST, "key": KEY}})
    session.language = lambda: "en"

    card = client.post(
        "/api/intentions/cloud_catalog_refresh", json={"provider": "mistral", "force": True}
    ).json()["provider"]

    assert card["key_state"] == "stored"
    assert "HTTP 500" in card["error_text"] and "liste" not in card["error_text"]


# ---------- the provider is the configuration's (AD-15) ----------


@pytest.mark.parametrize("name", ["inconnu", "https://evil.example", "MISTRAL"])
def test_an_unknown_provider_is_404_everywhere(app, name):
    _, client = app

    assert client.get(f"/api/cloud/catalog/{name}").status_code == 404
    refresh = client.post("/api/intentions/cloud_catalog_refresh", json={"provider": name})
    key = client.post("/api/intentions/set_provider_key", json={"provider": name, "key": KEY})

    assert refresh.status_code == 404
    assert key.status_code == 404
    assert refresh.json()["detail"] == "Fournisseur cloud inconnu ou désactivé."
    _no_key_anywhere(key.text)
    assert not config.api_keys_path().exists()


def test_a_disabled_provider_is_404(app, monkeypatch):
    config.save_setting("cloud", {"providers": [{"id": "groq", "enabled": False}]})
    session = DiagnosticSession(config.load_config(), port=8421)
    client = TestClient(
        create_app(session, port=8421, version="test"),
        base_url="http://127.0.0.1:8421",
        headers={"origin": "http://127.0.0.1:8421"},
    )

    assert client.get("/api/cloud/catalog/groq").status_code == 404
    assert "groq" not in _cards(client)


# ---------- GET /api/cloud/catalog/{provider} (2e) ----------


def _read_mistral() -> None:
    cloud_catalog.read_catalog(
        _provider("mistral"), SecretStr(KEY), transport=Server(_mistral_list()).transport
    )


def test_catalog_lists_the_recommended_then_the_others(app):
    _, client = app
    _read_mistral()

    body = client.get("/api/cloud/catalog/mistral").json()

    assert body["provider"] == "mistral" and body["count"] == 3
    assert [o["id"] for o in body["recommended"]] == ["mistral-small-latest"]
    recommended = body["recommended"][0]
    assert (recommended["ref"], recommended["declared"], recommended["gone"]) == (
        "mistral",
        True,
        False,
    )
    # The declared model wins over the list's of the same name: one option only.
    assert [o["id"] for o in body["others"]] == ["codestral-mamba", "mistral-small-2506"]
    other = body["others"][1]
    assert other["ref"] == config.catalog_model_id("mistral", "mistral-small-2506")
    assert other["window"] == 131072 and other["price"] is None and other["declared"] is False
    assert body["preselected"] == "mistral-small-latest"
    assert (body["saved"], body["last_model"]) == (None, None)


def test_catalog_marks_a_remembered_model_gone_and_preselects_the_last(app):
    _, client = app
    _read_mistral()
    config.save_setting("cloud_last_models", {"mistral": "mistral-large-2407"})

    body = client.get("/api/cloud/catalog/mistral").json()
    gone = body["others"][-1]
    assert (gone["id"], gone["gone"], gone["ref"]) == ("mistral-large-2407", True, None)
    assert gone["gone_text"] == "mistral-large-2407 n'est plus proposé par Mistral AI."
    assert body["preselected"] == "mistral-small-latest"

    config.save_setting("cloud_last_models", {"mistral": "codestral-mamba"})
    body = client.get("/api/cloud/catalog/mistral").json()
    assert body["preselected"] == "codestral-mamba"
    assert not any(o["gone"] for o in body["others"])


def test_catalog_never_read_lists_the_declared_only(app):
    _, client = app
    config.save_setting("cloud_last_models", {"mistral": "codestral-mamba"})

    body = client.get("/api/cloud/catalog/mistral").json()

    assert (body["count"], body["fetched_at"]) == (None, None)
    assert [o["id"] for o in body["recommended"]] == ["mistral-small-latest"]
    assert body["others"] == []  # not « gone »: the list was never read
    assert body["preselected"] == "mistral-small-latest"


def test_catalog_hides_a_disabled_declaration(app):
    _read_mistral()
    config.save_setting(
        "cloud",
        {
            "models": [
                {
                    "id": "mistral_off",
                    "provider_id": "mistral",
                    "model": "codestral-mamba",
                    "context": 8192,
                    "enabled": False,
                }
            ]
        },
    )
    session = DiagnosticSession(config.load_config(), port=8421)

    body = session.provider_catalog("mistral")

    assert [o["id"] for o in body["others"]] == ["mistral-small-2506"]


def test_catalog_model_detail_with_an_unknown_price_warns(app):
    _, client = app
    _read_mistral()

    response = client.get("/api/cloud/catalog/mistral", params={"model": "mistral-small-2506"})

    detail = response.json()["model"]
    assert detail["ref"] == config.catalog_model_id("mistral", "mistral-small-2506")
    assert (detail["from_catalog"], detail["price_unknown"], detail["price_text"]) == (
        True,
        True,
        None,
    )
    assert detail["warning"]["catalog_text"] == (
        "Réglages par défaut : certaines briques peuvent ne pas s'appliquer. "
        "Prix inconnu : le plafond de dépense ne peut pas le compter, ses appels sont "
        "« non comptés » dans la dépense."
    )
    assert detail["warning"]["confirm_text"]
    assert detail["key_set"] is False and detail["disabled_text"]


def test_catalog_model_detail_of_a_declared_model_has_its_price(app):
    _, client = app

    detail = client.get("/api/cloud/catalog/mistral", params={"model": "mistral-small-latest"})
    model = detail.json()["model"]

    assert (model["ref"], model["recommended"], model["from_catalog"]) == ("mistral", True, False)
    assert model["warning"]["catalog_text"] is None
    assert model["price_unknown"] is (_provider_model("mistral").pricing is None)


def _provider_model(model_id: str) -> config.CloudModel:
    entry = config.load_config().cloud_model(model_id)
    assert entry is not None
    return entry


def test_catalog_model_detail_of_a_withdrawn_model_says_why(app):
    _, client = app
    _read_mistral()

    detail = client.get("/api/cloud/catalog/mistral", params={"model": "gone-model"}).json()

    assert detail["model"]["ref"] is None
    assert "n'est plus proposé" in detail["model"]["disabled_text"]


# ---------- set_provider_key (2f) ----------


def test_set_provider_key_saves_it_reads_the_list_and_never_repeats_it(app):
    session, client = app
    server = Server(_mistral_list())
    session.catalog_transport = server.transport
    before = get_journal().last_seq()

    response = client.post(
        "/api/intentions/set_provider_key", json={"provider": "mistral", "key": f"  {KEY} "}
    )

    assert response.status_code == 200
    body = response.json()
    assert body["key_set"] is True
    assert body["message_text"].startswith("Clé enregistrée pour Mistral AI")
    assert body["provider"]["key_state"] == "stored" and body["provider"]["count"] == 3
    saved = json.loads(config.api_keys_path().read_text(encoding="utf-8"))
    assert saved == {"provider:mistral": {"host": MISTRAL_HOST, "key": KEY}}
    assert [r.headers["Authorization"] for r in server.requests] == [f"Bearer {KEY}"]
    events = get_journal().events_since(before)
    applied = [e.payload for e in events if e.kind == "effect_applied"]
    assert applied == [{"effect": "api_key_set", "id": "provider:mistral", "key_set": True}]
    diagnostic = client.get("/api/diagnostic")
    card = {c["id"]: c for c in diagnostic.json()["cloud"]["providers"]}["mistral"]
    assert (card["key_state"], card["key_source"]) == ("stored", "provider")
    _no_key_anywhere(
        response.text, diagnostic.text, json.dumps([e.payload for e in events], default=str)
    )
    # The declared model of this provider takes it too (provider slot first).
    assert config.cloud_key(_provider_model("mistral")).get_secret_value() == KEY


def test_set_provider_key_clears_a_former_refusal(app):
    session, client = app
    _write_keys({"provider:mistral": {"host": MISTRAL_HOST, "key": "old-key"}})
    session.catalog_transport = Server({}, status=401).transport
    client.post(
        "/api/intentions/cloud_catalog_refresh", json={"provider": "mistral", "force": True}
    )
    assert _cards(client)["mistral"]["key_state"] == "refused"
    session.catalog_transport = Server(_mistral_list()).transport

    card = client.post(
        "/api/intentions/set_provider_key", json={"provider": "mistral", "key": KEY}
    ).json()["provider"]

    assert (card["key_state"], card["error_text"]) == ("stored", None)


def test_set_provider_key_refuses_an_empty_key(app):
    _, client = app

    response = client.post(
        "/api/intentions/set_provider_key", json={"provider": "mistral", "key": "   "}
    )

    assert response.status_code == 409
    assert "Clé vide" in response.json()["detail"]
    assert not config.api_keys_path().exists()


def test_an_invalid_set_provider_key_never_echoes_the_key(app):
    _, client = app

    response = client.post("/api/intentions/set_provider_key", json={"key": KEY})

    assert response.status_code == 422
    _no_key_anywhere(response.text)
    assert response.json()["errors"] == [{"loc": ["body", "provider"], "type": "missing"}]


def test_set_api_key_of_a_model_still_works(app):
    """The former contract (`set_api_key{id}`) stays until C5b."""
    _, client = app

    response = client.post("/api/intentions/set_api_key", json={"id": "mistral", "key": KEY})

    assert response.status_code == 200
    saved = json.loads(config.api_keys_path().read_text(encoding="utf-8"))
    assert saved == {"mistral": {"host": MISTRAL_HOST, "key": KEY}}
    assert _cards(client)["mistral"]["key_state"] == "stored"
    assert _cards(client)["mistral"]["key_source"] == "file"


def test_a_declared_model_uses_a_former_key_of_its_sibling_not_of_another_provider(env_free):
    """Gemini and Gemma (provider google) share a key typed for either before C5."""
    host = _provider_model("gemini").host
    _write_keys({"gemini": {"host": host, "key": "gemini-key"}})

    assert config.cloud_key(_provider_model("gemma")).get_secret_value() == "gemini-key"
    assert config.cloud_key(_provider_model("mistral")) is None


# ---------- review C5a ----------


def test_a_siblings_former_key_comes_before_the_variable(env_free, monkeypatch):
    """C5a order: a key typed for a sibling (same provider, same host) passes before key_env."""
    gemma = _provider_model("gemma")
    monkeypatch.setenv(gemma.key_env, "env-key")
    assert config.cloud_key(gemma).get_secret_value() == "env-key"

    _write_keys({"gemini": {"host": gemma.host, "key": "gemini-key"}})

    assert config.cloud_key(gemma).get_secret_value() == "gemini-key"
    assert config.cloud_key_source(gemma) == "file"


def test_a_reading_with_the_former_key_never_overwrites_the_new_keys_state(app):
    """A slow reading begun with the former key (refused) ends after the new key is saved and
    read: the card keeps the new key's reading."""
    session, client = app
    _write_keys({"provider:mistral": {"host": MISTRAL_HOST, "key": "old-key"}})
    nested: list[dict] = []

    def handle(request: httpx.Request) -> httpx.Response:
        if request.headers["Authorization"] == "Bearer old-key":
            nested.append(session.set_provider_key("mistral", SecretStr(KEY)))
            return httpx.Response(401, json={"message": "invalid"})
        return httpx.Response(200, json=_mistral_list())

    session.catalog_transport = httpx.MockTransport(handle)

    card = client.post(
        "/api/intentions/cloud_catalog_refresh", json={"provider": "mistral", "force": True}
    ).json()["provider"]

    assert nested and nested[0]["provider"]["key_state"] == "stored"
    assert (card["key_state"], card["error_text"], card["count"]) == ("stored", None, 3)
    assert _cards(client)["mistral"]["key_state"] == "stored"


def test_an_unknown_provider_is_404_even_while_the_session_is_busy(app):
    from harness_lab.session.app_session import AppSession

    session, _ = app
    app_session = AppSession(session.cfg)
    client = TestClient(
        create_app(session, port=8421, version="test", app_session=app_session),
        base_url="http://127.0.0.1:8421",
        headers={"origin": "http://127.0.0.1:8421"},
    )
    app_session.state = "turn"

    unknown = client.post("/api/intentions/set_provider_key", json={"provider": "x", "key": KEY})
    known = client.post(
        "/api/intentions/set_provider_key", json={"provider": "mistral", "key": KEY}
    )

    assert (unknown.status_code, known.status_code) == (404, 409)
    assert not config.api_keys_path().exists()


def test_a_refused_key_never_reaches_the_logs(app, caplog):
    session, client = app
    session.catalog_transport = Server({"message": f"invalid key {KEY}"}, status=401).transport
    _write_keys({"provider:mistral": {"host": MISTRAL_HOST, "key": KEY}})

    with caplog.at_level("DEBUG"):
        client.post(
            "/api/intentions/cloud_catalog_refresh", json={"provider": "mistral", "force": True}
        )
        client.get("/api/diagnostic")

    _no_key_anywhere(caplog.text)


# ---------- T10: names that are not text models ----------


def _read_google(names: list[str]) -> None:
    payload = {"data": [{"id": f"models/{name}"} for name in names]}
    cloud_catalog.read_catalog(
        _provider("google"), SecretStr(KEY), transport=Server(payload).transport
    )


def test_a_remembered_model_now_left_out_says_it_is_not_a_text_model(app):
    _, client = app
    _read_google(["gemini-3.5-flash-lite", "genie-4"])
    config.save_setting("cloud_last_models", {"google": "genie-4"})

    body = client.get("/api/cloud/catalog/google").json()

    gone = body["others"][-1]
    name = _provider("google").provider
    assert (gone["id"], gone["gone"], gone["ref"]) == ("genie-4", True, None)
    assert gone["gone_text"] == f"genie-4 de {name} n'est pas proposé comme modèle de texte."
    assert body["preselected"] != "genie-4"


def test_a_saved_choice_now_left_out_does_not_break_the_launch(app):
    _read_google(["gemini-3.5-flash-lite"])
    config.save_setting(
        "selected_model", {"kind": "cloud", "provider": "google", "model": "genie-4"}
    )
    session = DiagnosticSession(config.load_config(), port=8421)

    result = session.check_model()

    assert result.cloud_model is None


def test_a_model_declared_by_hand_under_a_left_out_name_is_usable_with_a_warning(app):
    config.save_setting(
        "cloud",
        {
            "models": [
                {"id": "musique", "provider_id": "google", "model": "lyria-4", "context": 8192}
            ]
        },
    )
    _, client = app
    session = DiagnosticSession(config.load_config(), port=8421)
    client = TestClient(
        create_app(session, port=8421, version="test"),
        base_url="http://127.0.0.1:8421",
        headers={"origin": "http://127.0.0.1:8421"},
    )

    detail = client.get("/api/cloud/catalog/google?model=lyria-4").json()["model"]

    assert detail["ref"] == "musique"
    assert detail["warning"]["catalog_text"] == (
        "Ce nom désigne d'habitude un modèle qui n'est pas un modèle de texte : les appels "
        "peuvent échouer."
    )
    cards = client.get("/api/diagnostic").json()["cloud"]["models"]
    warnings = {c["id"]: c["warning"] for c in cards}
    assert warnings["musique"]["catalog_text"] == detail["warning"]["catalog_text"]
    assert "catalog_text" not in warnings["mistral"]


def test_both_pages_show_the_notice_in_their_cloud_warning():
    """T10: the workshop's own dialog (`openCloudWarning`) left it out."""
    static = Path(config.__file__).parent / "web" / "static"
    for page, opener in (("app.js", "openCloudWarning"), ("diagnostic.html", "openWarning")):
        body = (static / page).read_text(encoding="utf-8").split(f"function {opener}(", 1)[1]
        assert "catalog_text" in body.split("showModal()", 1)[0], page
