"""J14 (lot J, AM-12b): which compression variant the brick serves
(`active_models.compression`), whether the loaded model lets each be chosen, and what each
says on its card. Pure functions: the session calls them at each read.

* `rules`: Headroom's, as before (the default);
* `surprisal`: the SLM loaded in the process reads the text and the most predictable tokens go.
  Local only: a cloud model, Ollama or llama-server do not give the probabilities of the text
  (J13: not verified), so the variant is greyed with its reason;
* `abstractive`: the active LLM rewrites the text shorter. Local or cloud; with a cloud model
  every compressed text leaves for the provider and costs, the card says it.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from harness_lab import config
from harness_lab.messages import Message, number
from harness_lab.models.cloud_base import effective_pricing

VARIANTS = ("rules", "surprisal", "abstractive")
DEFAULT = "rules"
TYPICAL_CHARS = 2000  # the text the cost is given for (the story's example)
INSTRUCTION_TOKENS = 120  # the rewrite prompt's own tokens, added to the text's


@dataclass(frozen=True)
class Choice:
    """`active`: the variant the brick serves; `stale`: the id `settings.json` names that is
    none of the three (the rules serve, the card says so)."""

    active: str
    stale: str | None


def resolve(cfg: config.Config, unsaved: Mapping[str, str] | None = None) -> Choice:
    """`unsaved` (a choice `settings.json` refused) > `active_models.compression` > `rules`."""
    wanted = (unsaved or {}).get("compression") or cfg.active_models.get("compression")
    if wanted is None:
        return Choice(DEFAULT, None)
    if wanted in VARIANTS:
        return Choice(wanted, None)
    return Choice(DEFAULT, wanted)


@dataclass(frozen=True)
class Availability:
    """`reason`: why the variant cannot be chosen now (`None`: it can); `note`: what it costs
    or where the text goes, written on its card."""

    id: str
    reason: Message | None
    note: Message | None
    cloud: bool = False  # every text leaves for the provider

    @property
    def available(self) -> bool:
        return self.reason is None


def surprisal_reason(*, loaded: bool, active: Any, cloud: Any, can_measure: bool) -> Message | None:
    """Why the loaded model cannot serve the « surprise » variant; `None`: it can. `active` is
    the `ModelChoice` of a file or a served model, `cloud` the cloud entry (either, or none)."""
    if not loaded:
        return Message("compression.variants.reasons.no_model")
    if cloud is not None:
        return Message("compression.variants.reasons.cloud", provider=cloud.provider)
    if active is not None and active.kind == "server":
        return Message("compression.variants.reasons.server", provider=active.provider or "")
    if not can_measure:
        return Message("compression.variants.reasons.unsupported")
    return None


def estimate_usd(
    entry: Any, chars: int, chars_per_token: float, ratio: float = 1.0
) -> float | None:
    """The most rewriting one text of `chars` characters should cost with the cloud `entry`:
    its prompt (the instruction and the text) and an answer as long as the text, the limit the
    call is sent with (V6), at the declared prices; `None` without declared prices. `ratio`:
    the provider's tokens for one estimated, as learned; one below 1 never lowers the cost."""
    pricing = entry.pricing
    if pricing is None:
        return None
    ratio = max(1.0, ratio)
    tokens = max(1, math.ceil(chars / chars_per_token * ratio))
    prompt = tokens + math.ceil(INSTRUCTION_TOKENS * ratio)
    prices = effective_pricing(pricing, prompt)
    return (prompt * prices.input_usd_per_mtok + tokens * prices.output_usd_per_mtok) / 1_000_000


def cost_text(usd: float, lang: str) -> str:
    """A small amount in dollars with two significant digits (« 0,00024 $ », « $0.00024 »)."""
    digits = 2 if usd <= 0 else max(2, 1 - math.floor(math.log10(usd)))
    body = number(usd, lang, digits)
    point = "." if lang == "en" else ","
    body = body.rstrip("0").rstrip(point) if point in body else body
    return f"${body}" if lang == "en" else f"{body} $"


def availability(
    variant: str,
    *,
    loaded: bool,
    active: Any,
    cloud: Any,
    can_measure: bool,
    rules_reason: Any,
    chars_per_token: float,
    lang: str,
    ratio: float = 1.0,
) -> Availability:
    """`variant`'s state against the model loaded now. `rules_reason`: why Headroom cannot be
    used (its own message), `None` when it can; `ratio`: `estimate_usd`'s."""
    if variant == "rules":
        if rules_reason and not isinstance(rules_reason, Message):
            rules_reason = Message("common.verbatim", text=str(rules_reason))
        return Availability(variant, rules_reason or None, None)
    if variant == "surprisal":
        reason = surprisal_reason(
            loaded=loaded, active=active, cloud=cloud, can_measure=can_measure
        )
        note = None if reason else Message("compression.variants.notes.surprisal_local")
        return Availability(variant, reason, note)
    if not loaded:
        return Availability(variant, Message("compression.variants.reasons.no_model"), None)
    if cloud is None:
        return Availability(variant, None, Message("compression.variants.notes.abstractive_local"))
    usd = estimate_usd(cloud, TYPICAL_CHARS, chars_per_token, ratio)
    where = {"provider": cloud.provider, "hosting": cloud.hosting_text}
    if usd is None:
        return Availability(
            variant,
            None,
            Message("compression.variants.notes.abstractive_unpriced", **where),
            cloud=True,
        )
    cost = cost_text(usd, lang)
    return Availability(
        variant,
        None,
        Message(
            "compression.variants.notes.abstractive_cloud",
            **where,
            cost=cost,
            chars=number(TYPICAL_CHARS, lang),
        ),
        cloud=True,
    )
