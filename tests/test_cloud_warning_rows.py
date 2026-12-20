"""E3: the cloud warning's provider point as rows (the windows' table), its plain text and
the disclosure's lines; the shipped gemma entry and an operator entry with `notes_text` only."""

from __future__ import annotations

import pytest

from harness_lab import config
from harness_lab.cloud import (
    ROW_KEYS,
    active_model,
    disclosure,
    load_cloud_content,
    policy_rows,
    warning_fr,
)

GEMMA_TRAINING = (
    "Non — règles de l'offre payante pour l'EEE, la Suisse et le Royaume-Uni, quota gratuit compris"
)


def _entry(**kw) -> config.CloudModel:
    fields = {
        "id": "acme",
        "provider": "Acme",
        "base_url": "https://api.acme.example/v1",
        "model": "acme-1",
        "context": 1000,
        "hosting_text": "Acme, Mars",
        "training": "no",
    }
    return config.CloudModel.model_validate({**fields, **kw})


def _rows(warning: dict) -> dict[str, tuple[str, str, str]]:
    return {
        r["key"]: (r["icon"], r["label_text"], r["value_text"]) for r in warning["provider_rows"]
    }


def test_gemma_shows_its_facts_as_rows_without_an_empty_one():
    gemma = config.load_config().cloud_model("gemma")
    warning = warning_fr(gemma, load_cloud_content("fr"))
    rows = _rows(warning)

    assert list(rows) == ["training", "offer", "region", "key", "notes", "terms_checked"]
    assert rows["training"] == ("cap", "Entraînement", GEMMA_TRAINING)
    assert rows["offer"] == (
        "card",
        "Offre",
        "Modèle ouvert servi seulement sur l'offre gratuite de Google AI Studio (aucun prix,"
        " aucun quota publié). Offre d'essai : pas conçue pour un usage durable.",
    )
    assert rows["region"][1] == "Europe" and "usage personnel" in rows["region"][2]
    assert rows["key"][1:] == (
        "Clé",
        "Même clé que Gemini : à saisir aussi sur cette ligne, ou GEMINI_API_KEY.",
    )
    assert rows["notes"][1] == "À savoir" and rows["notes"][2].startswith("Hors EEE")
    assert rows["terms_checked"] == ("calendar", "Conditions relues le", "2026-09-30")
    assert all(value for _, _, value in rows.values())
    assert warning["icons"] == {"sent": "send", "provider": "building", "unseen": "eye-off"}
    assert warning["provider_heading_text"] == "Ce qu'en fait le fournisseur"
    assert (
        "{fournisseur}" not in warning["sent_text"] and "Google AI Studio" in warning["sent_text"]
    )


def test_the_plain_provider_text_is_one_line_per_row():
    gemma = config.load_config().cloud_model("gemma")
    lines = warning_fr(gemma, load_cloud_content("fr"))["provider_text"].split("\n")

    assert lines[0] == "Ce qu'en fait le fournisseur"
    assert lines[1] == f"Entraînement : {GEMMA_TRAINING}."
    assert lines[-1] == "Conditions relues le 2026-09-30."
    assert len(lines) == 7 and all(line.endswith(".") for line in lines[1:])


def test_an_operator_entry_with_notes_only_shows_training_and_its_notes():
    """The `harness-lab.toml` of an operator, before E3: its `notes_text` in « À savoir »."""
    entry = _entry(notes_fr="Quotas en console. Données gardées 30 jours.", trial=True)
    warning = warning_fr(entry, load_cloud_content("fr"))

    assert [(r["key"], r["value_text"]) for r in warning["provider_rows"]] == [
        ("training", "Non"),
        ("offer", "Offre d'essai : pas conçue pour un usage durable."),
        ("notes", "Quotas en console. Données gardées 30 jours."),
    ]
    assert warning["provider_text"] == (
        "Ce qu'en fait le fournisseur\n"
        "Entraînement : Non.\n"
        "Offre : Offre d'essai : pas conçue pour un usage durable.\n"
        "À savoir : Quotas en console. Données gardées 30 jours."
    )


def test_a_bare_entry_keeps_its_training_row_alone():
    rows = warning_fr(_entry(training="unknown"), load_cloud_content("fr"))["provider_rows"]

    assert rows == [
        {
            "key": "training",
            "icon": "cap",
            "label_text": "Entraînement",
            "value_text": "Inconnu, selon l'hébergeur vers lequel la requête est relayée",
        }
    ]


def test_a_training_note_is_never_shown_with_another_training():
    """An aggregator's card is shown `unknown`: its provider's note on `training` stays out."""
    provider = config.CloudProvider.model_validate(
        {
            "id": "relay",
            "provider": "Relay",
            "base_url": "https://relay.example/v1",
            "api": "openai_chat",
            "hosting_text": "Relay",
            "training": "no",
            "training_note_text": "jamais sur l'offre payante",
            "catalog": "openrouter",
        }
    )
    content = load_cloud_content("fr")

    assert "—" not in policy_rows(provider, "unknown", False, content)[0]["value_text"]
    assert policy_rows(provider, "no", False, content)[0]["value_text"].endswith(
        "— jamais sur l'offre payante"
    )


@pytest.mark.parametrize(
    ("lang", "heading", "offer", "terms"),
    [
        ("en", "What the provider does with it", "Offer", "Terms checked on 2026-12-01."),
        ("de", "Was der Anbieter damit macht", "Angebot", "Bedingungen geprüft am 2026-12-01."),
    ],
)
def test_labels_are_translated_and_values_stay_the_operators(lang, heading, offer, terms):
    entry = _entry(offer_text="Quotas en console", terms_checked="2026-12-01")
    warning = warning_fr(entry, load_cloud_content(lang))
    rows = _rows(warning)

    assert warning["provider_heading_text"] == heading
    assert rows["offer"][1:] == (offer, "Quotas en console")
    assert warning["provider_text"].split("\n")[-1] == terms
    assert set(rows) <= set(ROW_KEYS)


def test_disclosure_carries_the_fields_and_their_lines_or_the_fields_alone():
    entry = _entry(retention_text="30 jours.", notes_text="Rien", terms_checked="2026-12-01")
    content = load_cloud_content("fr")

    shown = disclosure(entry, content)
    bare = disclosure(entry, None)

    assert shown["lines_text"] == [
        "Entraînement : Non.",
        "Conservation : 30 jours.",
        "À savoir : Rien.",
        "Conditions relues le 2026-12-01.",
    ]
    assert bare["lines_text"] is None
    assert (bare["retention_text"], bare["notes_text"], bare["terms_checked"]) == (
        "30 jours.",
        "Rien",
        "2026-12-01",
    )
    assert {name: bare[name] for name in config.POLICY_FIELDS} == {
        name: getattr(entry, name) for name in config.POLICY_FIELDS
    }
    model = active_model(entry, "fr")
    assert model["disclosure"] == shown
    assert "Conservation : 30 jours." in model["warning_text"]
