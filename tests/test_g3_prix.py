"""G3: Claude Haiku 5.5 and its long-prompt tier, the price age alert of the diagnostic, the
Mistral hosting text, and EcoLogits 0.12 knowing Haiku 5.5."""

from __future__ import annotations

from datetime import date, timedelta

import pytest

from harness_lab import config, greenops
from harness_lab.cloud import PRICE_MAX_AGE_DAYS, price_line_fr, stale_price_alerts
from harness_lab.models.cloud_base import call_cost, cost_ring
from harness_lab.session.diagnostic import DiagnosticSession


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
    assert "groq" in by_id
    groq = by_id["groq"]
    assert groq["provider"] == "Groq" and groq["model"] == "openai/gpt-oss-120b"
    assert groq["checked"] == "2026-09-29" and groq["age_days"] == 82
    assert "Groq" in groq["text"] and "openai/gpt-oss-120b" in groq["text"]
    assert "29/09/2026" in groq["text"]
    # The prices read on 2026-12-20 raise nothing.
    assert "claude_haiku" not in by_id and "mistral" not in by_id


def test_the_alert_threshold_is_more_than_60_days():
    entry = config.load_config().cloud_model("groq")
    checked = entry.pricing.checked
    assert PRICE_MAX_AGE_DAYS == 60
    assert stale_price_alerts([entry], checked + timedelta(days=60)) == []
    (alert,) = stale_price_alerts([entry], checked + timedelta(days=61))
    assert alert["age_days"] == 61


def test_no_alert_for_a_price_read_less_than_60_days_ago():
    models, _ = config.load_config().cloud_models
    assert stale_price_alerts(models, date(2026, 11, 27)) == []  # 59 days after 2026-09-29


def test_the_alert_text_follows_the_language():
    entry = config.load_config().cloud_model("groq")
    today = date(2026, 12, 20)
    assert "29.09.2026" in stale_price_alerts([entry], today, "de")[0]["text"]
    assert "Price to recheck" in stale_price_alerts([entry], today, "en")[0]["text"]
    assert "29/09/2026" in stale_price_alerts([entry], today, "en")[0]["text"]


def test_the_diagnostic_carries_the_alerts_with_an_injected_date():
    session = DiagnosticSession(config.load_config(), port=8421, today=lambda: date(2026, 12, 20))
    alerts = session.cloud_rows()["price_alerts"]
    # Oldest first; the other prices were not read again on 2026-12-20 (Gemini, Sonnet, OpenAI).
    assert [a["id"] for a in alerts] == ["gemini", "groq", "claude_sonnet", "openai_luna"]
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
