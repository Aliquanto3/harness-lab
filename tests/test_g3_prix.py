"""G3: Claude Haiku 5.5 and its long-prompt tier, the price age alert of the diagnostic, the
Mistral hosting text, and EcoLogits 0.12 knowing Haiku 5.5."""

from __future__ import annotations

import json
from datetime import date, timedelta

import pytest
from pydantic import ValidationError

from harness_lab import config, greenops
from harness_lab.cloud import PRICE_MAX_AGE_DAYS, price_line_fr, stale_price_alerts
from harness_lab.models.cloud_base import call_cost, cost_ring
from harness_lab.session.diagnostic import DiagnosticSession, Refused


def _haiku():
    return config.load_config().cloud_model("claude_haiku")


def test_the_haiku_preset_is_haiku_5_5_with_the_2026_12_20_prices():
    entry = _haiku()
    pricing = entry.pricing
    assert entry.model == "claude-haiku-5-5"
    assert (entry.impacts.provider, entry.impacts.model) == ("anthropic", "claude-haiku-5-5")
    assert pricing.checked == date(2026, 12, 20)
    assert (pricing.input_usd_per_mtok, pricing.output_usd_per_mtok) == (0.10, 0.50)
    assert (pricing.cache_read_usd_per_mtok, pricing.cache_write_usd_per_mtok) == (0.01, 0.125)
    assert pricing.cache_write_1h_usd_per_mtok == 0.20
    tier = pricing.long_prompt
    assert tier.above_tokens == 100_000
    assert (tier.input_usd_per_mtok, tier.output_usd_per_mtok) == (0.50, 2.50)
    assert (tier.cache_read_usd_per_mtok, tier.cache_write_usd_per_mtok) == (0.05, 0.625)
    assert tier.cache_write_1h_usd_per_mtok == 1.0


def test_a_prompt_of_120000_tokens_pays_the_long_tier_and_90000_the_base():
    pricing = _haiku().pricing
    long = call_cost(pricing, 120_000, 1_000, "api")
    assert long.input_usd == pytest.approx(120_000 * 0.50 / 1e6)
    assert long.output_usd == pytest.approx(1_000 * 2.50 / 1e6)
    base = call_cost(pricing, 90_000, 1_000, "api")
    assert base.input_usd == pytest.approx(90_000 * 0.10 / 1e6)
    assert base.output_usd == pytest.approx(1_000 * 0.50 / 1e6)


def test_the_tier_starts_strictly_above_100000_tokens():
    pricing = _haiku().pricing
    assert call_cost(pricing, 100_000, 0, "api").input_usd == pytest.approx(100_000 * 0.10 / 1e6)
    assert call_cost(pricing, 100_001, 0, "api").input_usd == pytest.approx(100_001 * 0.50 / 1e6)


def test_the_tier_counts_the_cached_tokens_and_prices_them_at_the_long_cache_prices():
    pricing = _haiku().pricing
    # 120 000 prompt tokens: 80 000 read, 30 000 written (5 min, of which 10 000 for 1 h),
    # 10 000 plain: the whole request is above 100 000, every part at the long tier.
    cost = call_cost(
        pricing, 120_000, 0, "api", cached_read=80_000, cached_write=30_000, cached_write_1h=10_000
    )
    expected = (10_000 * 0.50 + 80_000 * 0.05 + 20_000 * 0.625 + 10_000 * 1.0) / 1e6
    assert cost.input_usd == pytest.approx(expected)
    ring = cost_ring(pricing, 80_000, 30_000, 120_000, cost, cached_write_1h=10_000)
    assert sum(ring.values()) == pytest.approx(cost.input_usd + cost.output_usd)
    assert ring["read"] == pytest.approx(80_000 * 0.05 / 1e6)
    # The same cache at 90 000 prompt tokens stays at the base tier.
    base = call_cost(pricing, 90_000, 0, "api", cached_read=80_000)
    assert base.input_usd == pytest.approx((10_000 * 0.10 + 80_000 * 0.01) / 1e6)


def test_a_price_without_tier_is_unchanged_whatever_the_prompt_size():
    pricing = config.load_config().cloud_model("claude_sonnet").pricing
    assert pricing.long_prompt is None
    assert call_cost(pricing, 500_000, 0, "api").input_usd == pytest.approx(500_000 * 2.0 / 1e6)


@pytest.mark.parametrize(
    ("lang", "said"),
    [
        ("fr", "au-delà de 100 000 tokens de prompt (cache compris), 0,50 $ / 2,50 $"),
        ("en", "above 100,000 prompt tokens (cache included), $0.50 / $2.50"),
        ("de", "über 100.000 Prompt-Tokens (Cache inbegriffen): 0,50 $ / 2,50 $"),
    ],
)
def test_the_price_line_names_the_long_tier(lang, said):
    assert price_line_fr(_haiku(), lang).endswith(said)
    sonnet = config.load_config().cloud_model("claude_sonnet")
    assert said.split(" ")[0] not in price_line_fr(sonnet, lang)  # no tier, no mention


# ---------- the age alert ----------


def test_a_price_older_than_60_days_is_named_in_an_alert():
    models, _ = config.load_config().cloud_models
    alerts = stale_price_alerts(models, date(2026, 12, 20))
    by_id = {a["id"]: a for a in alerts}
    assert "gemini" in by_id
    gemini = by_id["gemini"]
    assert gemini["provider"] == "Google AI Studio"
    assert gemini["model"] == "gemini-3.5-flash-lite"
    assert gemini["checked"] == "2026-09-29" and gemini["age_days"] == 82
    assert "Google AI Studio" in gemini["text"] and "gemini-3.5-flash-lite" in gemini["text"]
    assert "29/09/2026" in gemini["text"]
    # The prices read on 2026-12-20 raise nothing.
    assert "claude_haiku" not in by_id and "mistral" not in by_id


def test_the_alert_threshold_is_more_than_60_days():
    entry = config.load_config().cloud_model("gemini")
    checked = entry.pricing.checked
    assert PRICE_MAX_AGE_DAYS == 60
    assert stale_price_alerts([entry], checked + timedelta(days=60)) == []
    (alert,) = stale_price_alerts([entry], checked + timedelta(days=61))
    assert alert["age_days"] == 61


def test_no_alert_for_a_price_read_less_than_60_days_ago():
    models, _ = config.load_config().cloud_models
    assert stale_price_alerts(models, date(2026, 11, 27)) == []  # 59 days after 2026-09-29


def test_the_alert_text_follows_the_language():
    entry = config.load_config().cloud_model("gemini")
    today = date(2026, 12, 20)
    assert "29.09.2026" in stale_price_alerts([entry], today, "de")[0]["text"]
    assert "noted on 29/09/2026, 82 days ago" in stale_price_alerts([entry], today, "en")[0]["text"]
    assert "29/09/2026" in stale_price_alerts([entry], today, "en")[0]["text"]


def test_the_diagnostic_carries_the_alerts_with_an_injected_date():
    session = DiagnosticSession(config.load_config(), port=8421, today=lambda: date(2026, 12, 20))
    alerts = session.cloud_rows()["price_alerts"]
    # Oldest first; the other prices were not read again on 2026-12-20 (Gemini, Sonnet).
    assert [a["id"] for a in alerts] == ["gemini", "claude_sonnet"]
    fresh = DiagnosticSession(config.load_config(), port=8421, today=lambda: date(2026, 9, 30))
    assert fresh.cloud_rows()["price_alerts"] == []


# ---------- Mistral and EcoLogits ----------


def test_the_mistral_hosting_does_not_promise_the_eu_on_the_global_endpoint():
    entry = config.load_config().cloud_model("mistral")
    text = entry.hosting_text
    assert entry.base_url.startswith("https://api.mistral.ai")
    assert "plausible" not in text
    assert "aucun hébergement dans l'UE garanti" in text
    assert "api.eu.mistral.ai" in text and "10 %" in text
    assert entry.pricing.checked == date(2026, 12, 20)
    assert (entry.pricing.input_usd_per_mtok, entry.pricing.output_usd_per_mtok) == (0.15, 0.60)


def test_ecologits_0_12_knows_haiku_5_5_and_estimates_its_footprint():
    from importlib.metadata import version

    from ecologits.model_repository import models

    assert version("ecologits").startswith("0.12.")
    assert models.find_model("anthropic", "claude-haiku-5-5") is not None
    impact = greenops.cloud_impacts(_haiku(), 1000, 5.0)
    assert impact.estimated and impact.energy_wh_min > 0


def test_the_groq_price_is_the_one_of_its_page():
    pricing = config.load_config().cloud_model("groq").pricing
    assert (pricing.input_usd_per_mtok, pricing.output_usd_per_mtok) == (0.33, 0.71)
    assert pricing.cache_read_usd_per_mtok == 0.17 and pricing.checked == date(2026, 12, 29)


# ---------- S21: a price read again on this workstation ----------

TODAY = date(2026, 12, 20)
OK_DATE = {"checked": "2026-12-20"}


def _settings(value) -> None:
    config.settings_path().parent.mkdir(parents=True, exist_ok=True)
    text = value if isinstance(value, str) else json.dumps(value)  # json.dumps writes Infinity
    config.settings_path().write_text(text, encoding="utf-8")


def _saved() -> dict:
    return json.loads(config.settings_path().read_text(encoding="utf-8"))


def _local(**changes) -> dict:
    return {"model": "gemini-3.5-flash-lite", "input": 0.33, "output": 0.71} | {
        "checked": "2026-12-20",
        **changes,
    }


def _prices(cfg=None) -> tuple:
    pricing = (cfg or config.load_config()).cloud_model("gemini").pricing
    return pricing.input_usd_per_mtok, pricing.output_usd_per_mtok, pricing.checked.isoformat()


DECLARED = (0.30, 2.50, "2026-09-29")


def _session(today: date = TODAY) -> DiagnosticSession:
    return DiagnosticSession(config.load_config(), port=8421, today=lambda: today)


def test_the_same_price_61_days_later_is_dated_today_and_leaves_the_list_for_good():
    day = date(2026, 11, 29)  # 61 days after 2026-09-29
    session = _session(day)
    assert "gemini" in [a["id"] for a in session.cloud_rows()["price_alerts"]]
    answer = session.set_cloud_price("gemini", None)
    assert answer["message_text"] == (
        "gemini-3.5-flash-lite : prix confirmé, relevé daté d'aujourd'hui."
    )
    assert "gemini" not in [a["id"] for a in session.cloud_rows()["price_alerts"]]
    assert _saved()["cloud_prices"] == {
        "gemini": {
            "model": "gemini-3.5-flash-lite",
            "input": 0.3,
            "output": 2.5,
            "checked": "2026-11-29",
        }
    }
    relaunched = _session(day)
    assert "gemini" not in [a["id"] for a in relaunched.cloud_rows()["price_alerts"]]
    assert _prices(relaunched.cfg) == (0.30, 2.50, "2026-11-29")


def test_a_corrected_price_reaches_the_entry_already_held_and_the_next_launch():
    session = _session()
    held = session.cfg.cloud_model("gemini")  # what an engine and the session keep
    answer = session.set_cloud_price("gemini", {"input": " 0,33 ", "output": "0.71"})
    assert held.pricing.input_usd_per_mtok == 0.33 and held.pricing.output_usd_per_mtok == 0.71
    assert "0,33 $ / 0,71 $" in answer["price"]["price_text"]
    assert "20/12/2026" in answer["price"]["price_text"]
    assert _prices() == (0.33, 0.71, "2026-12-20")


def test_a_correction_keeps_the_other_settings_and_the_other_prices():
    _settings({"language": "de", "cloud_prices": {"gemini": _local()}})
    session = _session()
    session.set_cloud_price("mistral", {"input": "0.4", "output": "3"})
    assert _saved()["language"] == "de"
    assert _saved()["cloud_prices"]["gemini"] == _local()
    assert _saved()["cloud_prices"]["mistral"]["input"] == 0.4


def test_the_cache_and_long_prompt_prices_are_corrected_when_declared():
    session = _session()
    fields = {f["key"]: f for f in session._price_row("claude_haiku")["fields"]}
    assert list(fields) == [
        *("input", "output", "cache_read", "cache_write", "cache_write_1h"),
        *("long_input", "long_output", "long_cache_read"),
        *("long_cache_write", "long_cache_write_1h"),
    ]
    assert fields["long_input"]["label_text"] == "Entrée, au-delà de 100\u202f000 tokens de prompt"
    typed = {key: str(f["value"] * 2) for key, f in fields.items()}
    session.set_cloud_price("claude_haiku", typed)
    for pricing in (session.cfg.cloud_model("claude_haiku").pricing, _haiku().pricing):
        assert pricing.input_usd_per_mtok == 0.20 and pricing.cache_read_usd_per_mtok == 0.02
        assert pricing.cache_write_1h_usd_per_mtok == 0.40
        assert pricing.long_prompt.above_tokens == 100_000
        assert pricing.long_prompt.output_usd_per_mtok == 5.0
        assert pricing.long_prompt.cache_write_usd_per_mtok == 1.25


@pytest.mark.parametrize(
    ("typed", "said"),
    [
        ("", "« Entrée » est vide : saisissez un prix."),
        ("   ", "« Entrée » est vide : saisissez un prix."),
        ("-0,15", "« Entrée » est négatif : un prix ne peut pas l'être."),
        ("0", "« Entrée » vaut zéro : le plafond de dépense ne compterait plus ces tokens."),
        ("0,00001", "« Entrée » est hors limites : entre 0,0001 et 10\u202f000 dollars"),
        ("10001", "« Entrée » est hors limites : entre 0,0001 et 10\u202f000 dollars"),
        *(
            (text, "« Entrée » n'est pas un nombre : écrivez par exemple 0,15, sans symbole.")
            for text in ("inf", "nan", "1e3", "0,15 $", "1,234.5", "9" * 400, "abc")
        ),
    ],
)
def test_an_invalid_price_is_refused_with_its_reason_and_nothing_changes(typed, said):
    session = _session()
    with pytest.raises(Refused) as refused:
        session.set_cloud_price("gemini", {"input": typed, "output": "0.6"})
    assert said in refused.value.reason_text
    assert _prices(session.cfg) == DECLARED
    assert not config.settings_path().exists()


def test_a_missing_field_a_model_without_price_and_an_unknown_one_are_refused():
    session = _session()
    with pytest.raises(Refused, match="« Sortie » est vide"):
        session.set_cloud_price("gemini", {"input": "1"})
    for model_id in ("gemma", "nobody"):
        with pytest.raises(Refused, match=f"« {model_id} » n'est pas déclaré ou n'a pas de prix"):
            session.set_cloud_price(model_id, None)


def test_a_clock_before_the_declared_reading_is_refused():
    session = _session(date(2026, 9, 28))
    with pytest.raises(Refused, match="Réglez l'horloge"):
        session.set_cloud_price("gemini", None)
    assert not config.settings_path().exists()


def test_an_unreadable_settings_file_starts_says_so_and_is_never_rewritten():
    _settings("{broken")
    session = _session()
    assert _prices(session.cfg) == DECLARED
    assert session.cloud_rows()["price_notes"] == [
        "settings.json est illisible : les prix saisis sur ce poste ne sont pas lus. "
        "HarnessLab emploie les prix déclarés."
    ]
    with pytest.raises(Refused, match="L'ancien prix reste"):
        session.set_cloud_price("gemini", {"input": "0.33", "output": "0.71"})
    assert _prices(session.cfg) == DECLARED
    assert config.settings_path().read_text(encoding="utf-8") == "{broken"


def test_the_most_recent_reading_wins_and_the_saved_one_at_the_same_date():
    for checked, expected in (
        ("2026-09-28", DECLARED),
        ("2026-09-29", (0.33, 0.71, "2026-09-29")),
        ("2026-09-30", (0.33, 0.71, "2026-09-30")),
    ):
        _settings({"cloud_prices": {"gemini": _local(checked=checked)}})
        cfg = config.load_config()
        assert _prices(cfg) == expected
        assert cfg.cloud_price_notes == []


@pytest.mark.parametrize(
    ("saved", "said"),
    [
        (_local(input=-1), "« Entrée » est négatif"),
        (_local(input=0), "« Entrée » vaut zéro"),
        (_local(output=0.0), "« Sortie » vaut zéro"),
        (_local(input=float("inf")), "« Entrée » n'est pas un nombre"),
        (_local(input=float("nan")), "« Entrée » n'est pas un nombre"),
        (_local(input="0.33"), "« Entrée » n'est pas un nombre"),
        (_local(input=True), "« Entrée » n'est pas un nombre"),
        (_local(input=None), "« Entrée » n'est pas un nombre"),
        (_local(input=10**400), "« Entrée » est hors limites"),
        (_local(input=[1]), "« Entrée » n'est pas un nombre"),
        ({"input": 0.33, "checked": "2026-12-20"}, "il manque le prix d'entrée ou de sortie"),
        (_local(cache_read=0.01), "ne déclare pas ces prix : cache_read"),
        (_local(long_prompt={"input": 1}), "ne déclare pas ces prix : long_input"),
        (_local(long_prompt=3), "sa forme est invalide"),
        (_local(model="gemini-9"), "pour un autre modèle, gemini-9"),
        (_local(checked="hier"), "sa date de relevé manque ou est illisible"),
        (_local(checked=20261220), "sa date de relevé manque ou est illisible"),
        (_local(checked="2099-01-01"), "sa date de relevé est dans le futur (2099-01-01)"),
        (None, "sa forme est invalide"),
        ("0.33", "sa forme est invalide"),
    ],
)
def test_an_invalid_saved_price_is_ignored_whole_and_said(saved, said):
    _settings({"cloud_prices": {"gemini": saved, "mistral": {"input": 1, "output": 2} | OK_DATE}})
    session = _session()
    assert _prices(session.cfg) == DECLARED
    (note,) = session.cloud_rows()["price_notes"]
    assert note.startswith("Prix saisi sur ce poste ignoré pour gemini-3.5-flash-lite : ")
    assert said in note and note.endswith("HarnessLab emploie le prix déclaré.")
    assert session.cfg.cloud_models[1] == [note]  # said among the workstation's checks too
    # The other saved price holds, and a new correction clears the note.
    assert session.cfg.cloud_model("mistral").pricing.input_usd_per_mtok == 1
    session.set_cloud_price("gemini", {"input": "0.33", "output": "0.71"})
    assert session.cloud_rows()["price_notes"] == [] and _prices()[0] == 0.33


def test_a_price_for_an_unknown_model_or_one_without_price_is_said():
    _settings({"cloud_prices": {"nobody": _local(), "gemma": _local()}})
    cfg = config.load_config()
    unknown, unpriced = cfg.cloud_price_notes
    assert "aucun modèle cloud déclaré ne s'appelle « nobody »" in unknown
    assert "ce modèle n'a pas de prix déclaré" in unpriced
    assert cfg.cloud_model("gemma").pricing is None


@pytest.mark.parametrize("value", [[], "x", 3, None])
def test_prices_that_are_no_object_are_ignored_said_and_replaced(value):
    _settings({"cloud_prices": value, "language": "fr"})
    session = _session()
    (note,) = session.cloud_rows()["price_notes"]
    assert "n'est pas un objet JSON" in note and _prices(session.cfg) == DECLARED
    session.set_cloud_price("gemini", None)
    assert session.cloud_rows()["price_notes"] == []
    assert list(_saved()["cloud_prices"]) == ["gemini"]


def test_each_provider_declares_an_https_page_of_prices():
    cfg = config.load_config()
    assert {p.id: p.pricing_url for p in cfg.cloud_providers} == {
        "groq": "https://console.groq.com/docs/models",
        "mistral": "https://docs.mistral.ai/inference/pricing",
        "google": "https://aistudio.google.com/docs/pricing",
        "anthropic": "https://platform.claude.com/docs/en/about-claude/pricing",
        "openai": "https://developers.openai.com/api/docs/pricing",
        "openrouter": "https://openrouter.ai/models",
        "scaleway": "https://www.scaleway.com/en/pricing/model-as-a-service/",
    }
    alerts = {a["id"]: a for a in _session().cloud_rows()["price_alerts"]}
    assert alerts["gemini"]["pricing_url"] == "https://aistudio.google.com/docs/pricing"
    provider = cfg.cloud_provider("groq").model_dump()
    for bad in ("http://groq.com/pricing", "javascript:alert(1)", "https://", "https://a@b.fr/"):
        with pytest.raises(ValidationError, match="pricing_url"):
            config.CloudProvider.model_validate(provider | {"pricing_url": bad})
    without = config.CloudProvider.model_validate(provider | {"pricing_url": None})
    assert without.pricing_url is None


def test_a_price_ten_times_away_waits_for_a_confirmation_that_shows_both():
    session = _session()
    for typed, said in (
        ({"input": "0,003", "output": "2,5"}, ["Entrée : 0,30 $ → 0,003 $"]),
        ({"input": "0,03", "output": "2,5"}, ["Entrée : 0,30 $ → 0,03 $"]),  # exactly ten times
        ({"input": "3", "output": "25"}, ["Entrée : 0,30 $ → 3,00 $", "Sortie : 2,50 $ → 25,00 $"]),
    ):
        assert session.set_cloud_price("gemini", typed) == {"confirm_texts": said}
    assert _prices(session.cfg) == DECLARED and not config.settings_path().exists()
    session.set_cloud_price("gemini", {"input": "0,003", "output": "2,5"}, confirmed=True)
    assert _prices(session.cfg) == _prices() == (0.003, 2.5, "2026-12-20")
    # The former price is the one in use: the way back is far too.
    assert session.set_cloud_price("gemini", {"input": "0,3", "output": "2,5"}) == {
        "confirm_texts": ["Entrée : 0,003 $ → 0,30 $"]
    }


def test_a_price_less_than_ten_times_away_or_unchanged_is_saved_at_once():
    session = _session()
    session.set_cloud_price("gemini", {"input": "0,031", "output": "24,9"})
    assert _prices(session.cfg) == (0.031, 24.9, "2026-12-20")
    session.set_cloud_price("gemini", None)
    assert _prices(session.cfg) == (0.031, 24.9, "2026-12-20")


def test_a_corrected_price_stays_listed_until_the_shipped_one_is_back():
    session = _session()
    assert session.cloud_rows()["price_corrected"] == []
    session.set_cloud_price("mistral", None)  # confirmed, not corrected
    session.set_cloud_price("gemini", {"input": "0,33", "output": "0,71"})
    relaunched = _session()
    rows = relaunched.cloud_rows()
    assert [row["id"] for row in rows["price_corrected"]] == ["gemini"]
    assert "gemini" not in [a["id"] for a in rows["price_alerts"]]
    held = relaunched.cfg.cloud_model("gemini")
    answer = relaunched.reset_cloud_price("gemini")
    assert answer["message_text"] == (
        "gemini-3.5-flash-lite : prix livré repris, employé dès le prochain appel."
    )
    assert answer["price"]["corrected"] is False
    assert (held.pricing.input_usd_per_mtok, held.pricing.output_usd_per_mtok) == (0.30, 2.50)
    rows = relaunched.cloud_rows()
    assert rows["price_corrected"] == [] and "gemini" in [a["id"] for a in rows["price_alerts"]]
    assert list(_saved()["cloud_prices"]) == ["mistral"] and _prices() == DECLARED


def test_back_to_the_shipped_price_never_rewrites_an_unreadable_file():
    session = _session()
    session.set_cloud_price("gemini", {"input": "0,33", "output": "0,71"})
    _settings("{broken")
    with pytest.raises(Refused, match="L'ancien prix reste"):
        session.reset_cloud_price("gemini")
    assert _prices(session.cfg) == (0.33, 0.71, "2026-12-20")
    assert config.settings_path().read_text(encoding="utf-8") == "{broken"


@pytest.mark.parametrize("reset", [False, True])
def test_a_settings_file_that_is_no_json_is_said_so_and_kept(reset):
    session = _session()
    path = config.settings_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("{secret-content", encoding="utf-8")
    with pytest.raises(Refused) as refused:
        if reset:
            session.reset_cloud_price("gemini")
        else:
            session.set_cloud_price("gemini", None)
    assert str(refused.value) == (
        "Le prix n'a pas été enregistré : le fichier de réglages settings.json n'est pas un objet"
        " JSON lisible ; il est laissé tel quel. L'ancien prix reste."
    )
    assert path.read_text(encoding="utf-8") == "{secret-content"


@pytest.mark.parametrize("reset", [False, True])
def test_a_settings_file_that_cannot_be_read_is_said_so_without_its_path(reset):
    session = _session()
    config.settings_path().mkdir(parents=True)  # a folder in its place: the read fails
    with pytest.raises(Refused) as refused:
        if reset:
            session.reset_cloud_price("gemini")
        else:
            session.set_cloud_price("gemini", None)
    said = str(refused.value)
    assert said.startswith(
        "Le prix n'a pas été enregistré : le fichier de réglages settings.json"
        " ne peut pas être lu ("
    )
    assert said.endswith("). L'ancien prix reste.")
    assert str(config.settings_path().parent) not in said
    assert _prices(session.cfg) == DECLARED
