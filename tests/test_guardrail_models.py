"""J2: the guardrails' classifiers declared in `[[guardrails.models]]` (config, registry), their
`guardrail:<id>` download target, the token and Meta's licence. The Hub is a
`httpx.MockTransport`: no real request, no real download, no real token."""

from __future__ import annotations

import hashlib
import json
import shutil
import sys
import threading
import time
import types

import httpx
import pytest
from fake_engine import FakeEngine

from harness_lab import config
from harness_lab.guardrails.manager import GuardrailsManager
from harness_lab.models import other_models as om
from harness_lab.models.download import DownloadError
from harness_lab.session.app_session import AppSession, SendRefused
from harness_lab.trace.journal import get_journal

SECRET = "hf_SENTINEL_9f3a7c"
INJ_ID, TOX_ID = "llama-prompt-guard-2-22m", "distilbert-multilingual-toxicity"
NT_ID = "neuraltrust-prompt-guard-small"
PROBE = "https://huggingface.co/meta-llama/Llama-Prompt-Guard-2-22M/resolve/main/config.json"
TOX_BODY = b"toxicity-weights" * 4
INJ_BODY = b"injection-weights" * 4


@pytest.fixture(autouse=True)
def _no_ambient_token(monkeypatch):
    monkeypatch.delenv("HF_TOKEN", raising=False)
    present = {"onnxruntime", "tokenizers", "spacy", "fr_core_news_sm", "headroom"}
    # The packages of the extras present, so a card's state does not depend on the poste.
    monkeypatch.setattr(om, "_find_spec", lambda name: object() if name in present else None)


def _entry(kind: str, model_id: str, body: bytes, **extra) -> dict:
    base = {
        "id": model_id,
        "guardrail": kind,
        "label_text": f"{kind} test",
        "files": [
            {
                "url": f"https://huggingface.co/x/{kind}/resolve/main/model.onnx",
                "path": f"guardrails/{kind}/model.onnx",
                "size": len(body),
                "sha256": hashlib.sha256(body).hexdigest(),
            }
        ],
    }
    if kind == "injection":
        base["gated_probe"] = PROBE
    return {**base, **extra}


def _values(*entries: dict) -> dict:
    values = config.load_config().values
    return {**values, "guardrails": {"models": list(entries)}}


# ---------- the declaration ----------


def test_the_shipped_declaration_keeps_the_values_of_the_old_constants():
    models, errors = config.load_config().guardrail_models
    assert errors == []
    neuraltrust, injection, toxicity = models
    assert (neuraltrust.id, neuraltrust.guardrail, neuraltrust.license) == (
        NT_ID,
        "injection",
        "MIT",
    )
    assert neuraltrust.gated_probe is None and neuraltrust.gated is False
    assert neuraltrust.label_text == (
        "NeuralTrust Prompt Guard OSS small (ONNX, quantifié par HarnessLab)"
    )
    published = (
        "https://huggingface.co/Ali-quanto/prompt-guard-oss-small-int8/resolve/"
        f"{neuraltrust.revision}/"
    )
    folder = "guardrails/injection/neuraltrust/"  # never Prompt Guard's: both have a tokenizer
    assert [(f.url, f.path, f.size, f.sha256) for f in neuraltrust.files] == [
        (
            published + "model.int8.onnx",
            folder + "model.int8.onnx",
            149401285,
            "411c9376c7c93189399177f03a4f56ba970f26cb62348ff8bd905cbe03d396f3",
        ),
        (
            published + "tokenizer.json",
            folder + "tokenizer.json",
            34363441,
            "17f7d8b9518c403d7429ad9eeeabb6eed49c8d3311de8ef4ed5ad811381a2ced",
        ),
        (
            published + "LICENSE",
            folder + "LICENSE",
            1192,
            "2af9e82e91cbae9cd180a939adfba4b291989f8903bced5fe05422c0be272abc",
        ),
    ]
    assert (injection.id, injection.guardrail) == (INJ_ID, "injection")
    assert injection.gated_probe == PROBE and injection.gated is True
    assert injection.license == "Llama 4 Community"
    base = "https://huggingface.co/gravitee-io/Llama-Prompt-Guard-2-22M-onnx/resolve/main/"
    assert [(f.url, f.path, f.size, f.sha256) for f in injection.files] == [
        (base + "tokenizer.json", "guardrails/injection/tokenizer.json", 8649291, ""),
        (
            base + "model.quant.onnx",
            "guardrails/injection/model.quant.onnx",
            72542430,
            "38c3f03e30a4d5d229aeb7bf638e778322f8179d0ed0d4953eb22f88d8e0cf6b",
        ),
    ]
    rev = "865ad1b453a49e4a7f2471fc40b727ececd28314"
    tox_base = (
        "https://huggingface.co/gravitee-io/distilbert-multilingual-toxicity-classifier/"
        f"resolve/{rev}/"
    )
    assert (toxicity.id, toxicity.guardrail) == (TOX_ID, "toxicity")
    assert [(f.url, f.path, f.size, f.sha256) for f in toxicity.files] == [
        (
            tox_base + "model.quant.onnx",
            "guardrails/toxicity/model.quant.onnx",
            135582999,
            "c8169782758fe097c6cf036ddc48f6ff7b3c861764d6124c20d8b31bc0ba93d7",
        ),
        (
            tox_base + "tokenizer.json",
            "guardrails/toxicity/tokenizer.json",
            2919627,
            "c2c0e4d392f08c2c2eb950156eb26e4e5ddd15b557faa45ed6a0decaf45b5f98",
        ),
    ]


def test_a_second_model_of_the_same_guardrail_is_left_out_the_first_wins():
    cfg = config.Config(
        values=_values(
            _entry("toxicity", "tox-a", TOX_BODY),
            _entry("toxicity", "tox-b", TOX_BODY),
            _entry("injection", "inj", INJ_BODY),
        )
    )
    models, errors = cfg.guardrail_models
    assert [m.id for m in models] == ["tox-a", "inj"]
    [error] = errors
    assert str(error) == (
        "Classifieur de garde-fou « tox-b » écarté : un autre classifieur de "
        "[[guardrails.models]] sert déjà ce garde-fou (le premier valide est gardé)."
    )


def test_a_url_outside_the_allowed_hosts_is_left_out():
    bad = _entry("toxicity", "evil", TOX_BODY)
    bad["files"][0]["url"] = "https://evil.example/model.onnx"
    models, errors = config.Config(values=_values(bad)).guardrail_models
    assert models == []
    assert "n'est pas sur un hôte autorisé" in str(errors[0]) and "« evil »" in str(errors[0])


def test_the_probe_must_be_on_an_allowed_host_too():
    bad = _entry("injection", "inj", INJ_BODY, gated_probe="https://evil.example/config.json")
    models, errors = config.Config(values=_values(bad)).guardrail_models
    assert models == [] and "hôte autorisé" in str(errors[0])


def test_the_hosts_are_the_one_list_of_net_allowed_hosts():
    values = _values(_entry("toxicity", "tox", TOX_BODY))
    values["net"] = {"allowed_hosts": ["example.org"]}  # huggingface.co no longer allowed
    models, errors = config.Config(values=values).guardrail_models
    assert models == [] and "hôte autorisé" in str(errors[0])


@pytest.mark.parametrize(
    "path",
    [
        "guardrails/../../x",
        "guardrails/toxicity/../../x",
        "C:/x/model.onnx",
        "/abs/model.onnx",
        "guardrails\\..\\x",
    ],
)
def test_a_path_that_climbs_or_is_absolute_is_left_out(path):
    bad = _entry("toxicity", "tox", TOX_BODY)
    bad["files"][0]["path"] = path
    models, errors = config.Config(values=_values(bad)).guardrail_models
    assert models == [] and len(errors) == 1


def test_files_must_sit_in_the_folder_of_their_guardrail():
    bad = _entry("toxicity", "tox", TOX_BODY)
    bad["files"][0]["path"] = "guardrails/injection/model.onnx"  # the other guardrail's folder
    models, errors = config.Config(values=_values(bad)).guardrail_models
    assert models == [] and "sous guardrails/injection/ ou guardrails/toxicity/" in str(errors[0])


def test_injection_needs_a_probe_and_toxicity_ignores_one():
    no_probe = _entry("injection", "inj", INJ_BODY)
    del no_probe["gated_probe"]
    models, errors = config.Config(values=_values(no_probe)).guardrail_models
    assert models == [] and "demande gated_probe" in str(errors[0])
    ignored = _entry("toxicity", "tox", TOX_BODY, gated_probe="https://evil.example/x")
    models, errors = config.Config(values=_values(ignored)).guardrail_models
    assert [m.id for m in models] == ["tox"] and errors == []


def test_an_absent_section_gives_a_reason_never_an_exception():
    models, errors = config.Config(values={}).guardrail_models
    assert models == []
    assert [str(e) for e in errors] == [
        "Garde-fous indisponibles : la section [[guardrails.models]] manque dans "
        "harness-lab.toml. Restaurez-la depuis le dépôt, puis relancez HarnessLab."
    ]


def test_an_unreadable_toml_has_its_own_message(tmp_path, monkeypatch):
    (tmp_path / "harness-lab.toml").write_bytes(b"[[guardrails.models\nid = ")
    monkeypatch.setattr(config, "repo_root", lambda: tmp_path)
    cfg = config.load_config()
    assert cfg.shipped_unreadable is True
    assert "harness-lab.toml est illisible" in str(cfg.guardrail_models[1][0])


def test_settings_json_cannot_replace_the_section(tmp_path, monkeypatch):
    data = tmp_path / "harness-lab-data"
    data.mkdir(parents=True, exist_ok=True)
    evil = _entry("toxicity", "evil", TOX_BODY)
    (data / "settings.json").write_text(
        json.dumps({"guardrails": {"models": [evil], "other": 1}}), encoding="utf-8"
    )
    cfg = config.load_config()
    assert [m.id for m in cfg.guardrail_models[0]] == [NT_ID, INJ_ID, TOX_ID]
    assert cfg.get("guardrails", "other") == 1  # the rest of the section still merges


def test_an_id_already_taken_is_left_out_whatever_its_guardrail():
    cfg = config.Config(
        values=_values(_entry("injection", "same", INJ_BODY), _entry("toxicity", "same", TOX_BODY))
    )
    models, errors = cfg.guardrail_models
    assert [(m.id, m.guardrail) for m in models] == [("same", "injection")]
    assert [str(e) for e in errors] == [
        "Classifieur de garde-fou « same » écarté : un autre classifieur de "
        "[[guardrails.models]] porte déjà cet id (le premier valide est gardé). "
        "Renommez-le dans harness-lab.toml, puis relancez HarnessLab."
    ]


@pytest.mark.parametrize(
    "url",
    [
        "http://127.0.0.1:8000/model.onnx",
        "https://127.0.0.1/model.onnx",
        "https://localhost/model.onnx",
        "http://huggingface.co/x/model.onnx",
    ],
)
def test_the_loopback_and_plain_http_are_no_hugging_face_host(url):
    bad = _entry("toxicity", "tox", TOX_BODY)
    bad["files"][0]["url"] = url
    models, errors = config.Config(values=_values(bad)).guardrail_models
    assert models == [] and len(errors) == 1


def test_a_plain_http_probe_is_left_out():
    bad = _entry("injection", "inj", INJ_BODY, gated_probe="http://huggingface.co/x/config.json")
    models, errors = config.Config(values=_values(bad)).guardrail_models
    assert models == [] and "hôte autorisé" in str(errors[0])


# ---------- the session: target, token, licence ----------


class Hub:
    """A scripted Hub: HEAD on the probe answers `probe_status`, a GET gives the body of its
    guardrail. `events` keeps (method, url, has_authorization) in order."""

    def __init__(self, probe_status: int = 200, gate: threading.Event | None = None) -> None:
        self.probe_status, self.gate = probe_status, gate
        self.events: list[tuple[str, str, bool]] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.events.append((request.method, str(request.url), "authorization" in request.headers))
        if request.method == "HEAD":
            return httpx.Response(self.probe_status)
        if self.gate is not None:
            self.gate.wait(timeout=5)
        return httpx.Response(200, content=TOX_BODY if "toxicity" in request.url.path else INJ_BODY)


def _session(hub: Hub) -> AppSession:
    cfg = config.Config(
        values=_values(_entry("injection", INJ_ID, INJ_BODY), _entry("toxicity", TOX_ID, TOX_BODY))
    )
    session = AppSession(
        cfg,
        engine_factory=lambda path, n_ctx: FakeEngine(output="ok"),
        download_transport=httpx.MockTransport(hub),
    )
    session.boot("fake.gguf").result()
    session._guardrails_missing = None
    return session


def _wait_idle(session: AppSession) -> None:
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        if session.state == "idle" and session._download_cancel is None:
            break
        time.sleep(0.01)
    time.sleep(0.05)
    session.join()


def _save_token(secret: str = SECRET) -> None:
    from pydantic import SecretStr

    config.write_hf_token(SecretStr(secret))


def _journal_text(mark: int) -> str:
    return json.dumps([e.payload for e in get_journal().events_since(mark)], default=str)


def test_the_toxicity_target_downloads_without_any_token_or_authorization():
    hub = Hub()
    session = _session(hub)
    mark = get_journal().last_seq()
    session.download_model(f"guardrail:{TOX_ID}")
    _wait_idle(session)
    assert hub.events == [
        ("GET", "https://huggingface.co/x/toxicity/resolve/main/model.onnx", False)
    ]
    assert (config.models_dir() / "guardrails/toxicity/model.onnx").read_bytes() == TOX_BODY
    models = {m["key"]: m for m in session.other_models_view()["models"]}
    assert models[f"guardrail:{TOX_ID}"]["state"] == "available"
    assert "harness_error" not in [e.kind for e in get_journal().events_since(mark)]
    session.close()


def test_the_injection_target_without_a_token_is_refused_without_any_request():
    hub = Hub()
    session = _session(hub)
    with pytest.raises(SendRefused) as refused:
        session.download_model(f"guardrail:{INJ_ID}")
    assert str(refused.value.reason_text) == (
        "Jeton Hugging Face requis : installez-le depuis la brique Garde-fous."
    )
    assert hub.events == []
    assert not (config.models_dir() / "guardrails").exists()
    session.close()


def test_the_injection_target_asks_the_licence_before_the_first_weight():
    _save_token()
    hub = Hub(probe_status=200)
    session = _session(hub)
    session.download_model(f"guardrail:{INJ_ID}")
    _wait_idle(session)
    assert hub.events == [
        ("HEAD", PROBE, True),
        ("GET", "https://huggingface.co/x/injection/resolve/main/model.onnx", True),
    ]
    assert (config.models_dir() / "guardrails/injection/model.onnx").read_bytes() == INJ_BODY
    session.close()


@pytest.mark.parametrize("status", [401, 403])
def test_a_refused_licence_downloads_no_weight_and_keeps_the_token(status):
    _save_token()
    hub = Hub(probe_status=status)
    session = _session(hub)
    mark = get_journal().last_seq()
    session.download_model(f"guardrail:{INJ_ID}")
    _wait_idle(session)
    assert [e[0] for e in hub.events] == ["HEAD"]  # the probe, never a GET
    assert not (config.models_dir() / "guardrails").exists()
    assert config.hf_token().get_secret_value() == SECRET  # the token is the user's: kept
    errors = [e.payload for e in get_journal().events_since(mark) if e.kind == "harness_error"]
    assert errors and "licence" in json.dumps(errors, ensure_ascii=False)
    assert SECRET not in _journal_text(mark)
    session.close()


def test_the_token_of_the_environment_variable_is_enough(monkeypatch):
    monkeypatch.setenv("HF_TOKEN", SECRET)
    hub = Hub()
    session = _session(hub)
    session.download_model(f"guardrail:{INJ_ID}")
    _wait_idle(session)
    assert [e[0] for e in hub.events] == ["HEAD", "GET"] and all(e[2] for e in hub.events)
    card = {m["key"]: m for m in session.other_models_view()["models"]}[f"guardrail:{INJ_ID}"]
    assert card["state"] == "active"  # S15: the only injection model declared here serves
    session.close()


def test_a_card_with_files_but_no_token_says_the_token_is_required():
    hub = Hub()
    session = _session(hub)
    dest = config.models_dir() / "guardrails/injection"
    dest.mkdir(parents=True)
    (dest / "model.onnx").write_bytes(INJ_BODY)
    card = {m["key"]: m for m in session.other_models_view()["models"]}[f"guardrail:{INJ_ID}"]
    assert card["state"] == "unavailable"
    assert card["reason_text"] == (
        "Jeton Hugging Face requis : installez-le depuis la brique Garde-fous."
    )
    session.close()


def test_the_injection_target_without_a_token_is_refused_even_with_its_files_present():
    hub = Hub()
    session = _session(hub)
    dest = config.models_dir() / "guardrails/injection"
    dest.mkdir(parents=True)
    (dest / "model.onnx").write_bytes(INJ_BODY)
    with pytest.raises(SendRefused) as refused:
        session.download_model(f"guardrail:{INJ_ID}")
    assert str(refused.value.reason_text) == (
        "Jeton Hugging Face requis : installez-le depuis la brique Garde-fous."
    )
    assert hub.events == []
    session.close()


def test_an_unknown_target_is_a_key_error():
    session = _session(Hub())
    with pytest.raises(KeyError):
        session.download_model("guardrail:nope")
    session.close()


def test_a_target_outside_idle_is_refused_before_the_token_is_read():
    """No token saved: had the token been read first, the refusal would ask for it. The
    refusal says the session is busy, and nothing more reached the Hub."""
    gate = threading.Event()
    hub = Hub(gate=gate)
    session = _session(hub)
    session.download_model(f"guardrail:{TOX_ID}")  # the state is now `download`
    with pytest.raises(SendRefused) as refused:
        session.download_model(f"guardrail:{INJ_ID}")
    assert "Jeton Hugging Face" not in str(refused.value.reason_text)
    gate.set()
    _wait_idle(session)
    assert [e[0] for e in hub.events] == ["GET"]  # the toxicity file only, no probe
    session.close()


def test_the_token_appears_nowhere_after_a_success_and_a_refusal():
    _save_token()
    mark = get_journal().last_seq()
    for status in (200, 403):
        shutil.rmtree(config.models_dir() / "guardrails", ignore_errors=True)
        hub = Hub(probe_status=status)
        session = _session(hub)
        session.download_model(f"guardrail:{INJ_ID}")
        _wait_idle(session)
        view = json.dumps(session.other_models_view(), ensure_ascii=False)
        assert SECRET not in view
        assert SECRET not in json.dumps(session._guardrails_card(), default=str)
        session.close()
        for path in (config.models_dir(), config.data_dir()):
            for file in path.rglob("settings.json"):
                assert SECRET not in file.read_text(encoding="utf-8")
    assert SECRET not in _journal_text(mark)


def test_install_prompt_guard_failure_message_does_not_carry_the_token(monkeypatch):
    """The failure text of `install_prompt_guard` (`type(exc).__name__: exc`) and the journal."""
    from harness_lab.guardrails import injection
    from harness_lab.net.factory import create_client as real_client

    hub = Hub(probe_status=403)
    session = _session(hub)
    monkeypatch.setitem(sys.modules, "onnxruntime", types.ModuleType("onnxruntime"))
    tok = types.ModuleType("tokenizers")
    tok.Tokenizer = object
    monkeypatch.setitem(sys.modules, "tokenizers", tok)
    monkeypatch.setattr(
        injection,
        "create_client",
        lambda **kw: real_client(**{**kw, "transport": httpx.MockTransport(hub)}),
    )
    session._guardrails = GuardrailsManager(
        {"injection": injection.InjectionFactory(lambda: session.cfg.guardrail_model_by_id(INJ_ID))}
    )
    mark = get_journal().last_seq()
    session.install_prompt_guard(SECRET)
    _wait_idle(session)
    assert [e[0] for e in hub.events] == ["HEAD"]
    text = _journal_text(mark)
    assert "licence" in text and SECRET not in text
    assert config.hf_token().get_secret_value() == SECRET  # saved before the check, kept
    session.close()


def test_check_licence_reads_the_probe_it_is_given():
    from harness_lab.guardrails.injection import check_licence

    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(str(request.url))
        return httpx.Response(200)

    check_licence("t", transport=httpx.MockTransport(handler), probe="https://huggingface.co/a/b")
    assert seen == ["https://huggingface.co/a/b"]
    with pytest.raises(DownloadError):
        check_licence(
            "t", transport=httpx.MockTransport(lambda r: httpx.Response(403)), probe=PROBE
        )


def test_om_registry_keys_are_unique_with_the_declared_guardrails():
    keys = [m["key"] for m in om.other_models(config.load_config(), "fr")["models"]]
    assert keys.count(f"guardrail:{INJ_ID}") == keys.count(f"guardrail:{TOX_ID}") == 1
