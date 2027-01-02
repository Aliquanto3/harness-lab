"""Texts of the cloud models (AD-19, `content/cloud.yaml` and its translations) and what the session
builds from a declaration: the warning, the disclosure, `active_model` (AD-12, AD-20)."""

from __future__ import annotations

import re
from datetime import date
from functools import cache
from typing import TYPE_CHECKING, Any

import yaml
from pydantic import BaseModel, field_validator

from harness_lab import config
from harness_lab.config import CloudEmbedding, CloudModel
from harness_lab.messages import msg, number, plural_form, small_number
from harness_lab.models.engine import Sampling

if TYPE_CHECKING:
    from harness_lab.models.cloud_embedding import CorpusFigures

# E3: the rows of the warning's provider point, in their order; `training` is always shown,
# the others only with a value.
ROW_KEYS = ("training", "retention", "offer", "region", "key", "before", "notes", "terms_checked")
_ROW_FIELDS = {
    "retention": "retention_text",
    "region": "region_text",
    "key": "key_note_text",
    "before": "before_text",
    "notes": "notes_text",
    "terms_checked": "terms_checked",
}


class WarningRow(BaseModel):
    icon: str
    label_text: str
    row_text: str | None = None  # its plain line, when `warning.row_text` does not suit it


class WarningIcons(BaseModel):
    sent: str
    provider: str
    unseen: str


class WarningText(BaseModel):
    title_text: str
    sent_text: str
    provider_text: str  # E3: the provider point's heading; its facts are `rows`
    unseen_text: str
    confirm_text: str
    cancel_text: str
    row_text: str  # E3: « {libelle} : {valeur}. », one line of the plain text
    icons: WarningIcons
    rows: dict[str, WarningRow]

    @field_validator("rows")
    @classmethod
    def _every_row(cls, value: dict[str, WarningRow]) -> dict[str, WarningRow]:
        if set(value) != set(ROW_KEYS):
            raise ValueError(f"warning.rows must hold exactly {', '.join(ROW_KEYS)}")
        return value


class FigureRowText(BaseModel):
    icon: str
    label_text: str
    value_text: str
    value_one_text: str | None = None  # `value_text` for a single excerpt


class EmbeddingWarningText(BaseModel):
    """J9: what a cloud embedding's warning says instead of the chat model's."""

    title_text: str
    sent_text: str
    unseen_text: str
    build_confirm_text: str
    rows: dict[str, FigureRowText]  # J10: `FIGURE_KEYS`
    undated_text: str


class CloudTestTool(BaseModel):
    name: str
    description: str


class CloudTestText(BaseModel):
    prompt: str
    tool: CloudTestTool
    tool_reply: str


class CloudContent(BaseModel):
    warning: WarningText
    embedding_warning: EmbeddingWarningText
    training_text: dict[str, str]
    trial_text: str
    key_hint_text: str
    no_key_text: str
    host_changed_text: str
    test_hint_text: str
    banner_text: str
    provider_segment_text: str
    uncertain_text: str
    test: CloudTestText


@cache
def load_cloud_content(lang: str = config.DEFAULT_LANGUAGE) -> CloudContent:
    """Read `content/cloud.yaml` in `lang` (languages 3/5: the session's, never
    `settings.json`'s; one cache entry per language). Raises on an invalid file (the caller
    traces it)."""
    path = config.content_file("cloud.yaml", lang)
    return CloudContent.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))


def fill(text: str, entry: CloudModel, content: CloudContent) -> str:
    return text.format(
        fournisseur=entry.provider,
        hebergement=entry.hosting_text,
        entrainement=content.training_text.get(entry.training, entry.training),
        essai=content.trial_text if entry.trial else "",
        modele=entry.model,
    )


def _first_upper(text: str) -> str:
    return text[:1].upper() + text[1:]


def policy_rows(
    source: Any, training: str, trial: bool, content: CloudContent
) -> list[dict[str, str]]:
    """E3: the provider point's rows (`ROW_KEYS` order, `warning.rows` labels), from the data
    policy's fields of `source` (a `CloudModel` or a `CloudProvider`). « Entraînement » is
    always there, its note after « — »; the trial's mention ends « Offre »; an empty value
    leaves its row out."""
    training_value = _first_upper(content.training_text.get(training, training))
    # The note explains the source's own `training`: never shown with another one (an
    # aggregator's card is shown `unknown`, whatever its provider declares).
    note = getattr(source, "training_note_text", "").strip()
    if note and training == getattr(source, "training", training):
        training_value += f" — {note}"
    offer = [getattr(source, "offer_text", "").strip()]
    if trial:
        offer.append(content.trial_text.strip())
    values = {
        "training": training_value,
        "offer": " ".join(part for part in offer if part),
        **{key: (getattr(source, name, "") or "").strip() for key, name in _ROW_FIELDS.items()},
    }
    rows = content.warning.rows
    return [
        {
            "key": key,
            "icon": rows[key].icon,
            "label_text": rows[key].label_text,
            "value_text": values[key],
        }
        for key in ROW_KEYS
        if values[key]
    ]


def rows_text(rows: list[dict[str, str]], content: CloudContent) -> list[str]:
    """E3: one plain line per row, « libellé : valeur. » (the tooltip, `provider_text`)."""
    w = content.warning
    return [
        (w.rows[row["key"]].row_text or w.row_text).format(
            libelle=row["label_text"], valeur=row["value_text"].rstrip(".")
        )
        for row in rows
    ]


def warning_fr(entry: CloudModel, content: CloudContent) -> dict[str, Any]:
    """The `cloud-warning` of EXPERIENCE.md: common text, provider part from the entry. E3:
    the provider point's facts as `provider_rows` (the windows' table) and as `provider_text`,
    the plain text (its heading, then one line per row)."""
    w = content.warning
    rows = policy_rows(entry, entry.training, entry.trial, content)
    heading = fill(w.provider_text, entry, content)
    return {
        "title_text": w.title_text,
        "sent_text": fill(w.sent_text, entry, content),
        "provider_heading_text": heading,
        "provider_text": "\n".join([heading, *rows_text(rows, content)]),
        "provider_rows": rows,
        "unseen_text": fill(w.unseen_text, entry, content),
        "icons": w.icons.model_dump(),
        "confirm_text": w.confirm_text,
        "cancel_text": w.cancel_text,
    }


FIGURE_KEYS = ("excerpts", "recipient", "cost", "turn")


def figure_rows(
    entry: CloudEmbedding, figures: CorpusFigures, content: CloudContent, lang: str
) -> list[dict[str, str]]:
    """J10: the figures of what leaves, as rows of the same shape as `provider_rows`, shown by
    the same table. Q3 adds its own rows (its scope, its steps) to these."""
    own = content.embedding_warning

    def day(value: date | None) -> str:
        if value is None:
            return own.undated_text
        return f"{value:%d.%m.%Y}" if lang == "de" else f"{value:%d/%m/%Y}"

    def euros(value: float) -> str:
        body = small_number(value, lang)
        return f"€{body}" if lang == "en" else f"{body} €"

    # A hosting that opens with the provider's name already says who receives: not named twice.
    provider, hosting = entry.source.provider, entry.source.hosting_text
    dollars = small_number(figures.usd, lang)
    values = {
        "extraits": number(figures.excerpts, lang),
        "mo": small_number(figures.size_bytes / 1_000_000, lang),
        "fournisseur": provider,
        "hebergement": hosting,
        "euros": euros(figures.eur),
        "dollars": f"${dollars}" if lang == "en" else f"{dollars} $",
        "prix_le": day(figures.price_checked),
        "taux": euros(figures.eur_per_usd),
        "taux_le": day(figures.rate_checked),
    }
    texts = {key: own.rows[key].value_text for key in FIGURE_KEYS}
    if plural_form(figures.excerpts, lang) == "one":
        texts["excerpts"] = own.rows["excerpts"].value_one_text or texts["excerpts"]
    if re.match(rf"{re.escape(provider)}\b", hosting):
        texts["recipient"] = "{hebergement}"
    return [
        {
            "key": key,
            "icon": own.rows[key].icon,
            "label_text": own.rows[key].label_text,
            "value_text": texts[key].format(**values),
        }
        for key in FIGURE_KEYS
    ]


def embedding_warning(
    entry: CloudEmbedding,
    lang: str,
    *,
    figures: CorpusFigures,
    consent_id: str,
    build: bool = False,
    notice: str | None = None,
) -> dict[str, Any] | None:
    """J9 (AD-21, AD-40): the same window for a cloud embedding of the RAG brick: what leaves,
    the provider's facts, what no longer happens. `build`: confirmed before an index build;
    `notice`, what the choice changes; `consent_id` (`active_models.consent_id`), sent back with
    the confirmation. `None` without readable texts: nothing can then be
    confirmed, so nothing leaves."""
    content = _readable_content(lang) or _readable_content(config.DEFAULT_LANGUAGE)
    if content is None:
        return None
    own, common, source = content.embedding_warning, content.warning, entry.source
    training = "unknown" if source.aggregator else source.training
    rows = policy_rows(source, training, False, content)
    return {
        "consent_id": consent_id,
        "title_text": own.title_text,
        "sent_text": own.sent_text,
        "figure_rows": figure_rows(entry, figures, content, lang),
        "provider_heading_text": common.provider_text,
        "provider_text": "\n".join([common.provider_text, *rows_text(rows, content)]),
        "provider_rows": rows,
        "unseen_text": own.unseen_text,
        "icons": common.icons.model_dump() | {"unseen": "warn"},
        "confirm_text": own.build_confirm_text if build else common.confirm_text,
        "cancel_text": common.cancel_text,
        "catalog_text": notice,
    }


def chat_fields(
    entry: CloudModel,
    max_tokens: int,
    reasoning: bool = False,
    sampling: Sampling | None = None,
) -> dict[str, Any]:
    """AD-4, chat mode: the body's fields besides `messages` and `tools`, in their order:
    `model`, `stream`, the output limit, story 29's sampling (only when `sampling` is given,
    by the « LLM nu » screen, and only the fields the entry declares), `stream_options`, the
    reasoning parameters (`on` while the reasoning brick is effective or the model always
    reasons, else `off`). The workshop's bodies stay byte for byte what they were."""
    fields: dict[str, Any] = {"model": entry.model, "stream": True}
    fields[entry.max_tokens_field] = max_tokens
    if sampling is not None:  # native providers 3/5, 4/5: none to a native API while it thinks
        for name in entry.sampling_sent(reasoning):
            fields[name] = getattr(sampling, name)
    if entry.stream_usage:
        fields["stream_options"] = {"include_usage": True}
    return {**fields, **entry.reasoning_params(reasoning)}


def usd_price_fr(value: float, lang: str = "fr") -> str:
    """FinOps: a price per million tokens, 2 decimals at least: « 0,30 $ » (French and
    German), « $0.30 » (English)."""
    text = f"{value:.4f}".rstrip("0")
    whole, _, decimals = text.partition(".")
    if lang == "en":
        return f"${whole}.{decimals.ljust(2, '0')}"
    return f"{whole},{decimals.ljust(2, '0')} $"


def price_fr(entry: CloudModel, lang: str = "fr") -> str | None:
    """FinOps: « 0,30 $ / 2,50 $ » (input / output, per million tokens); `None` without
    declared prices."""
    pricing = entry.pricing
    if pricing is None:
        return None
    return (
        f"{usd_price_fr(pricing.input_usd_per_mtok, lang)} / "
        f"{usd_price_fr(pricing.output_usd_per_mtok, lang)}"
    )


def price_reason_fr(entry: CloudModel, lang: str = "fr") -> str | None:
    """FinOps: what the price means and when it was read, in `lang`."""
    pricing = entry.pricing
    if pricing is None:
        return None
    checked = f"{pricing.checked:%d.%m.%Y}" if lang == "de" else f"{pricing.checked:%d/%m/%Y}"
    return msg("cloud.price.reason", lang, checked=checked)


def price_line_fr(entry: CloudModel, lang: str = "fr") -> str | None:
    """FinOps, the diagnostic's « Prix » line; `None` without declared prices. G3: with a
    `long_prompt` tier, its threshold and its input / output prices at the end."""
    price = price_fr(entry, lang)
    if not price:
        return None
    line = msg("cloud.price.line", lang, price=price, reason=price_reason_fr(entry, lang))
    tier = entry.pricing.long_prompt if entry.pricing is not None else None
    if tier is None:
        return line
    sep = {"en": ",", "de": "."}.get(lang, " ")
    tokens = f"{tier.above_tokens:,}".replace(",", sep)
    long_price = (
        f"{usd_price_fr(tier.input_usd_per_mtok, lang)} / "
        f"{usd_price_fr(tier.output_usd_per_mtok, lang)}"
    )
    return line + msg("cloud.price.long_tier", lang, tokens=tokens, price=long_price)


# G3: a price read more than this many days ago is flagged in the diagnostic.
PRICE_MAX_AGE_DAYS = 60


def stale_price_alerts(
    models: list[CloudModel], today: date, lang: str = "fr"
) -> list[dict[str, str | int]]:
    """G3: one alert per priced model whose `checked` is more than `PRICE_MAX_AGE_DAYS` days
    before `today` (exactly 60 days: not stale yet), the oldest first. Each names the provider,
    the model and the date of the reading, in `lang`; `today` is injected (tests)."""
    alerts: list[dict[str, str | int]] = []
    for entry in models:
        pricing = entry.pricing
        if pricing is None:
            continue
        age = (today - pricing.checked).days
        if age <= PRICE_MAX_AGE_DAYS:
            continue
        shown = f"{pricing.checked:%d.%m.%Y}" if lang == "de" else f"{pricing.checked:%d/%m/%Y}"
        alerts.append(
            {
                "id": entry.id,
                "provider": entry.provider,
                "model": entry.model,
                "checked": pricing.checked.isoformat(),
                "age_days": age,
                "text": msg(
                    "cloud.price.g3_stale",
                    lang,
                    provider=entry.provider,
                    model=entry.model,
                    checked=shown,
                    days=age,
                ),
            }
        )
    return sorted(alerts, key=lambda a: (str(a["checked"]), str(a["id"])))


def disclosure(entry: CloudModel, content: CloudContent | None) -> dict[str, Any]:
    """AD-20: `active_model.disclosure` of a cloud model. E3: with the data policy's fields
    and, with a readable `content`, their lines (`lines_text`, one per row); without it, the
    fields alone."""
    lines = (
        rows_text(policy_rows(entry, entry.training, entry.trial, content), content)
        if content
        else None
    )
    return {
        "hosting_text": entry.hosting_text,
        "training": entry.training,
        "trial": entry.trial,
        "notes_text": entry.notes_text,
        **{name: getattr(entry, name) for name in config.POLICY_FIELDS},
        "lines_text": lines,
    }


def _readable_content(lang: str) -> CloudContent | None:
    try:
        return load_cloud_content(lang)
    except Exception:  # noqa: BLE001 - the caller traced it at boot; the indicator stays bare
        return None


def active_model(entry: CloudModel, lang: str = config.DEFAULT_LANGUAGE) -> dict[str, Any]:
    """AD-12: the model indicator's only source; its tooltip is the warning's text, in
    `lang` (the session's), in French when that translation cannot be read."""
    content = _readable_content(lang) or _readable_content(config.DEFAULT_LANGUAGE)
    warning = warning_fr(entry, content) if content else None
    return {
        "id": entry.id,
        "label": entry.model,
        "hosting": "network",
        "kind": "cloud",
        "ref": entry.id,
        "provider": entry.provider,
        "disclosure": disclosure(entry, content),
        "warning_text": (
            " ".join(
                [
                    warning["title_text"] + ".",
                    *(warning[k] for k in ("sent_text", "provider_text", "unseen_text")),
                ]
            )
            if warning
            else None
        ),
        "banner_text": fill(content.banner_text, entry, content) if content else None,
    }
