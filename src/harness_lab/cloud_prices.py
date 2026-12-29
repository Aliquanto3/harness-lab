"""S21: the prices a user read again on this workstation, `cloud_prices.<model id>` of
settings.json: `{model, input, output, cache_read, cache_write, cache_write_1h, long_prompt,
checked}`, in dollars per million tokens. They replace the declared price of that model while
their `checked` is not older than the declared one's. An invalid one is never applied, not even
in part: the declared price stays, so the session's spending cap never weakens, and the reason
is said (`Config.cloud_price_notes`)."""

from __future__ import annotations

import math
import re
from collections.abc import Mapping
from datetime import date, timedelta
from typing import Any

from harness_lab.config import CloudModel, CloudPricing
from harness_lab.messages import Lazy, Message, number

# The names of settings.json and of the page's form, in the form's order.
_FIELDS = {
    "input": "input_usd_per_mtok",
    "output": "output_usd_per_mtok",
    "cache_read": "cache_read_usd_per_mtok",
    "cache_write": "cache_write_usd_per_mtok",
    "cache_write_1h": "cache_write_1h_usd_per_mtok",
}
_TIER = "long_"  # the form's prefix of the long prompt tier's prices
# The smallest price the interface can show (4 decimals), and far above any price sold.
MIN_PRICE_USD = 0.0001
MAX_PRICE_USD = 10_000
# A typed price this many times below or above the one in use is asked again: a misplaced decimal
# mark would let the session's spending cap count almost nothing.
CONFIRM_FACTOR = 10
_TYPED = re.compile(r"-?[0-9]+(?:[.,][0-9]+)?")


class PriceRefused(ValueError):
    """Why a price typed or saved is not taken, as a `Message`."""

    def __init__(self, key: str, **kw: Any) -> None:
        self.message = Message(f"cloud.price.refused.{key}", **kw)
        super().__init__(str(self.message))


def fields_of(pricing: CloudPricing) -> dict[str, float]:
    """The prices `pricing` declares, by their form name, the long prompt tier's after."""
    found = {name: getattr(pricing, attr) for name, attr in _FIELDS.items()}
    if pricing.long_prompt is not None:
        for name, attr in _FIELDS.items():
            found[_TIER + name] = getattr(pricing.long_prompt, attr)
    return {name: value for name, value in found.items() if value is not None}


def label_of(name: str, pricing: CloudPricing) -> Message:
    """What the field `name` prices."""
    label = Message(f"cloud.price.fields.{name.removeprefix(_TIER)}")
    tier = pricing.long_prompt
    if not name.startswith(_TIER) or tier is None:
        return label
    tokens = Lazy(lambda lang: number(tier.above_tokens, lang))
    return Message("cloud.price.fields.long_prompt", label=label, tokens=tokens)


def _priced(pricing: CloudPricing, values: Mapping[str, float], checked: date) -> CloudPricing:
    """`pricing` with `values` in place of its own prices, read on `checked`."""
    data = pricing.model_dump() | {"checked": checked}
    for name, value in values.items():
        into = data["long_prompt"] if name.startswith(_TIER) else data
        into[_FIELDS[name.removeprefix(_TIER)]] = value
    return CloudPricing.model_validate(data)


def _checked_value(name: str, value: Any, declared: CloudPricing) -> float:
    """`value` as a price of the field `name`. Zero only where the declared price is zero: a
    free price by mistake would take the model out of the spending cap."""
    label = label_of(name, declared)
    if (
        isinstance(value, bool)
        or not isinstance(value, int | float)
        or (isinstance(value, float) and not math.isfinite(value))
    ):
        raise PriceRefused("not_a_number", label=label)
    if value < 0:
        raise PriceRefused("negative", label=label)
    if value == 0:
        if fields_of(declared)[name] != 0:
            raise PriceRefused("zero", label=label)
        return 0.0
    if not MIN_PRICE_USD <= value <= MAX_PRICE_USD:
        raise PriceRefused(
            "out_of_bounds",
            label=label,
            low=Lazy(lambda lang: number(MIN_PRICE_USD, lang, 4)),
            high=Lazy(lambda lang: number(MAX_PRICE_USD, lang)),
        )
    return float(value)


def read_typed(typed: Mapping[str, str], declared: CloudPricing, checked: date) -> CloudPricing:
    """The prices of the page's form: every declared field, each a plain number, its decimals
    after a comma or a point. Raises `PriceRefused` at the first one that is not."""
    values: dict[str, float] = {}
    for name in fields_of(declared):
        text = typed.get(name, "").strip()
        if not text:
            raise PriceRefused("empty", label=label_of(name, declared))
        if not _TYPED.fullmatch(text):
            raise PriceRefused("not_a_number", label=label_of(name, declared))
        values[name] = _checked_value(name, float(text.replace(",", ".")), declared)
    return _priced(declared, values, checked)


def far_changes(before: CloudPricing, after: CloudPricing) -> list[tuple[str, float, float]]:
    """The prices of `after` at least `CONFIRM_FACTOR` times below or above those of `before`,
    as (field name, before, after)."""
    old, new = fields_of(before), fields_of(after)
    return [
        (name, old[name], value)
        for name, value in new.items()
        if name in old
        and value != old[name]
        # 1e-9: 0.33 to 3.3 is ten times, whatever the binary rounding.
        and max(value, old[name]) >= min(value, old[name]) * CONFIRM_FACTOR * (1 - 1e-9)
    ]


def to_saved(entry: CloudModel, pricing: CloudPricing) -> dict[str, Any]:
    """What settings.json keeps of `pricing`; `model`: a later declaration that gives this id
    to another model never takes this price."""
    saved: dict[str, Any] = {"model": entry.model}
    tier: dict[str, float] = {}
    for name, value in fields_of(pricing).items():
        (tier if name.startswith(_TIER) else saved)[name.removeprefix(_TIER)] = value
    if tier:
        saved["long_prompt"] = tier
    return saved | {"checked": pricing.checked.isoformat()}


def from_saved(raw: Any, entry: CloudModel, today: date) -> CloudPricing:
    """The price of `entry` given what settings.json holds for it: the saved one, or the
    declared one when it was read later. A price `raw` does not give stays the declared one.
    Raises `PriceRefused` when any part of `raw` is invalid."""
    declared = entry.pricing
    if declared is None:
        raise PriceRefused("no_declared_price")
    if not isinstance(raw, dict):
        raise PriceRefused("unreadable")
    if raw.get("model", entry.model) != entry.model:
        raise PriceRefused("other_model", model=str(raw["model"]))
    tier = raw.get("long_prompt", {})
    if not isinstance(tier, dict):
        raise PriceRefused("unreadable")
    given = {k: v for k, v in raw.items() if k not in ("model", "checked", "long_prompt")}
    given |= {f"{_TIER}{k}": v for k, v in tier.items()}
    known = fields_of(declared)
    if unknown := [str(name) for name in given if name not in known]:
        raise PriceRefused("unknown_field", fields=", ".join(unknown))
    if not {"input", "output"} <= given.keys():
        raise PriceRefused("incomplete")
    values = {name: _checked_value(name, value, declared) for name, value in given.items()}
    try:
        checked = date.fromisoformat(raw["checked"])
    except (KeyError, TypeError, ValueError):
        raise PriceRefused("no_date") from None
    if checked > today + timedelta(days=1):  # one day: a workstation that changed time zone
        raise PriceRefused("future_date", checked=checked.isoformat())
    return declared if declared.checked > checked else _priced(declared, values, checked)
