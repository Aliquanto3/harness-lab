"""Lot H (H5): the session memo, a Markdown file the learner downloads.

It holds what the session *did* (scenarios done, bricks seen, glossary terms the done
scenarios' instructions cite, the cost so far) and nothing the learner or the model *said*:
no prompt, no answer, no key, no local path, no file name. It is not a replay of the session.
Every text is the content's (titles, labels, instructions' citations) or `session.memo.*`.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from typing import Any

from harness_lab import glossary
from harness_lab.messages import msg


@dataclass(frozen=True)
class MemoData:
    """What the memo is built from; all of it already free of conversation text."""

    day: date
    journey_title: str | None  # `None`: the full programme
    journey_done: int
    journey_total: int
    done_titles: list[str]
    brick_labels: list[str]
    instruction_texts: list[str]  # the three blocks of the done scenarios (citations only)
    consumption: dict[str, Any] | None


def _num(value: float, lang: str) -> str:
    text = f"{value:.4g}"
    return text if lang == "en" else text.replace(".", ",")


def _usd(value: float, lang: str) -> str:
    text = f"{value:.4f}"
    return text if lang == "en" else text.replace(".", ",")


def cited_terms(texts: Iterable[str], terms: dict[str, dict[str, str]]) -> list[dict[str, str]]:
    """The glossary entries the texts cite, once each, in the glossary's own order."""
    keys: set[str] = set()
    for text in texts:
        keys |= glossary.cited_keys(text)
    return [terms[key] for key in terms if key in keys]


def _cost_lines(consumption: dict[str, Any] | None, lang: str) -> list[str]:
    c = consumption or {}
    lines: list[str] = []
    if c.get("calls", 0) > 0:
        guess = "≈ " if c.get("approx") else ""
        lines.append(
            msg(
                "session.memo.cost_paid",
                lang,
                count=c["calls"],
                total=guess + _usd(c["total_usd"], lang),
                input=guess + _usd(c["total_in_usd"], lang),
                output=guess + _usd(c["total_out_usd"], lang),
            )
        )
    # The bar's own counts (`bar.js`, `freeCalls`): a call of a catalog model whose price is
    # unknown is a produced cloud answer, so its cells count it in `unpriced_calls` too; the
    # free tier is the rest. A local call is free but never « sans prix déclaré »: not here.
    unknown = c.get("unknown_price_calls", 0)
    free = max(0, c.get("unpriced_calls", 0) - unknown)
    if free > 0:
        lines.append(msg("session.memo.cost_free", lang, count=free))
    if unknown > 0:
        lines.append(msg("session.memo.cost_unknown", lang, count=unknown))
    return lines + _footprint_lines(c.get("footprint") or {}, lang)


def _footprint_lines(footprint: dict[str, Any], lang: str) -> list[str]:
    """U5: the electricity, the carbon and the water of each hosting on their own lines (two
    scopes, never one sum), then the calls left out for want of a measure."""
    lines: list[str] = []
    missing = 0
    for hosting in ("network", "local"):
        part = footprint.get(hosting) or {}
        missing += part.get("calls", 0) - part.get("measured", 0)
        for name in ("energy_wh", "gco2e", "water_l"):
            if part.get(f"{name}_min") is None:
                continue
            lines.append(
                msg(
                    f"session.memo.cost_{name}_{hosting}",
                    lang,
                    value=_range(part[f"{name}_min"], part[f"{name}_max"], lang),
                    count=part["water_measured" if name == "water_l" else "measured"],
                )
            )
    if missing:
        lines.append(msg("session.memo.cost_unmeasured", lang, count=missing))
    return lines


def _range(low: float, high: float, lang: str) -> str:
    return _num(low, lang) if low == high else f"{_num(low, lang)}–{_num(high, lang)}"


def filename(day: date, lang: str) -> str:
    return msg("session.memo.filename", lang, date=day.isoformat())


def build_memo(data: MemoData, terms: dict[str, dict[str, str]], lang: str) -> str:
    """The memo in Markdown, in `lang`."""
    out = [f"# {msg('session.memo.title', lang)}", ""]
    out.append(msg("session.memo.date", lang, date=data.day.isoformat()))
    if data.journey_title is not None:
        out += [
            "",
            msg(
                "session.memo.journey",
                lang,
                title=data.journey_title,
                done=data.journey_done,
                total=data.journey_total,
            ),
        ]

    def section(title_key: str, none_key: str, items: list[str]) -> None:
        out.extend(["", f"## {msg(title_key, lang)}", ""])
        out.extend(items if items else [msg(none_key, lang)])

    section(
        "session.memo.done_title",
        "session.memo.done_none",
        [f"- {title}" for title in data.done_titles],
    )
    section(
        "session.memo.bricks_title",
        "session.memo.bricks_none",
        [f"- {label}" for label in data.brick_labels],
    )
    cited = cited_terms(data.instruction_texts, terms)
    section(
        "session.memo.terms_title",
        "session.memo.terms_none",
        [
            f"- **{t['term']}** : {t['definition']}"
            if lang == "fr"
            else f"- **{t['term']}**: {t['definition']}"
            for t in cited
        ],
    )
    cost = [f"- {line}" for line in _cost_lines(data.consumption, lang)]
    section("session.memo.cost_title", "session.memo.cost_none", cost)
    # The spend is the process's (« Depuis le lancement » of the bar), not the session's.
    out.extend(["", msg("session.memo.cost_scope", lang)])
    out += ["", "---", "", f"*{msg('session.memo.footer', lang)}*", ""]
    return "\n".join(out)
