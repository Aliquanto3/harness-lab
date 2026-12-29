"""G2: the « Repères » box of the Security page (AI Act timeline, OWASP entries cited by the
limits) and the official texts the RAG sheets' regulatory axis links to.

The data lives in the front (`security.js`, `rag-sheets.js`) and the texts in content; these
tests read both as files, so a key dropped in one language, a date out of order or a code cited
by a limit that no longer exists fail here rather than as a blank on the page."""

from __future__ import annotations

import datetime as dt
import re
from pathlib import Path

import yaml

from harness_lab.session.app_session import _LIMIT_FAMILIES, _LIMIT_IDS

ROOT = Path(__file__).resolve().parents[1]
STATIC = ROOT / "src" / "harness_lab" / "web" / "static"
SECURITY_JS = (STATIC / "security.js").read_text(encoding="utf-8")
SHEETS_JS = (STATIC / "rag-sheets.js").read_text(encoding="utf-8")
LANGS = {"fr": ROOT / "content", "en": ROOT / "content/i18n/en", "de": ROOT / "content/i18n/de"}
EUR_LEX_OMNIBUS = "https://eur-lex.europa.eu/eli/reg/2026/1744/oj"


def _keys(node: object, prefix: str = "") -> set[str]:
    if not isinstance(node, dict):
        return {prefix}
    out: set[str] = set()
    for key, value in node.items():
        out |= _keys(value, f"{prefix}.{key}" if prefix else key)
    return out


def _landmarks(lang: str) -> dict:
    ui = yaml.safe_load((LANGS[lang] / "ui.yaml").read_text(encoding="utf-8"))
    return ui["security"]["landmarks"]


def _js_block(source: str, name: str) -> str:
    match = re.search(rf"const {name} = [\[{{](.*?)\n[\]}}];", source, re.S)
    assert match, name
    return match.group(1)


def _timeline() -> list[tuple[str, str]]:
    return re.findall(r'\["(\w+)", "([^"]+)"\]', _js_block(SECURITY_JS, "AI_ACT_TIMELINE"))


def test_landmark_keys_are_the_same_in_the_three_languages() -> None:
    fr = _keys(_landmarks("fr"))
    for lang in ("en", "de"):
        assert _keys(_landmarks(lang)) == fr, lang
    for lang in LANGS:
        assert all(isinstance(v, str) and v.strip() for v in _flat(_landmarks(lang))), lang


def _flat(node: object) -> list[object]:
    if isinstance(node, dict):
        return [x for v in node.values() for x in _flat(v)]
    return [node]


def test_timeline_dates_are_iso_sorted_and_each_has_its_texts() -> None:
    timeline = _timeline()
    assert [key for key, _ in timeline] == [
        "in_force", "art50", "art50_delay", "high_iii", "high_i",
    ]  # fmt: skip
    dates = [dt.date.fromisoformat(iso) for _, iso in timeline]
    assert dates == sorted(dates) and len(set(dates)) == len(dates)
    # The facts read on EUR-Lex (regulation (EU) 2026/1744): in force on the third day after
    # its publication of 24 July 2026; Annex III on 2 December 2027, Annex I on 2 August 2028.
    assert dict(timeline)["in_force"] == "2026-07-27"
    assert dict(timeline)["art50_delay"] == "2026-12-02"
    assert dict(timeline)["high_iii"] == "2027-12-02"
    assert dict(timeline)["high_i"] == "2028-08-02"
    for lang in LANGS:
        ai_act = _landmarks(lang)["ai_act"]
        for key, iso in timeline:
            day = dt.date.fromisoformat(iso)
            # The shown date is the same day as the machine-readable one, in every language.
            assert ai_act[key]["date"] == _shown_date(day, lang), (lang, key)


MONTHS = {
    "fr": "janvier février mars avril mai juin juillet août septembre octobre novembre décembre",
    "en": "January February March April May June July August September October November December",
    "de": "Januar Februar März April Mai Juni Juli August September Oktober November Dezember",
}


def _shown_date(day: dt.date, lang: str) -> str:
    month = MONTHS[lang].split()[day.month - 1]
    number = f"{day.day}." if lang == "de" else str(day.day)
    return f"{number} {month} {day.year}"


def test_each_limit_has_exactly_one_family() -> None:
    placed = [limit for ids in _LIMIT_FAMILIES.values() for limit in ids]
    assert [limit for limit in _LIMIT_IDS if placed.count(limit) != 1] == []
    assert set(placed) <= set(_LIMIT_IDS)
    assert list(_LIMIT_FAMILIES) == ["guardrails", "access", "demo"]


def test_each_family_has_its_title_in_the_three_languages() -> None:
    for lang, folder in LANGS.items():
        ui = yaml.safe_load((folder / "ui.yaml").read_text(encoding="utf-8"))
        limits = ui["security"]["limits"]
        assert set(limits["families"]) == set(_LIMIT_FAMILIES), lang
        assert all(title.strip() for title in limits["families"].values()), lang
        assert "{count}" in limits["grouped"] and "{families}" in limits["grouped"], lang


def test_the_sources_are_cited() -> None:
    assert f'"{EUR_LEX_OMNIBUS}"' in SECURITY_JS
    urls = _js_block(SECURITY_JS, "OWASP_URL")
    assert "https://genai.owasp.org/top-10-for-llm-applications-2026/" in urls
    assert "https://genai.owasp.org/top-10-for-agentic-applications-2026/" in urls
    for lang in LANGS:
        source = _landmarks(lang)["ai_act"]["source"]
        assert "2026/1744" in source and "EUR-Lex" in source, lang


def test_each_limit_cites_known_owasp_entries() -> None:
    entries = dict(
        re.findall(
            r'(\w+): \["([^"]+)", "(?:llm|agentic)"\]', _js_block(SECURITY_JS, "OWASP_ENTRIES")
        )
    )
    cited = {
        limit: re.findall(r'"(\w+)"', codes)
        for limit, codes in re.findall(
            r"(\w+): \[([^\]]*)\]", _js_block(SECURITY_JS, "LIMIT_OWASP")
        )
    }
    assert cited, "LIMIT_OWASP"
    assert set(cited) <= set(_LIMIT_IDS)
    for limit, codes in cited.items():
        assert codes and set(codes) <= set(entries), limit
        for code in codes:
            assert entries[code].startswith(code), code
    assert cited["guardrails_scope"] == ["LLM01"]
    assert cited["tool_name_only"] == ["ASI02", "ASI04"]
    assert cited["github_token_storage"] == ["LLM02"]
    assert "sandbox_not_isolated" not in cited  # its text says nothing of code execution


def test_the_regulatory_axis_links_to_the_official_texts() -> None:
    legal = re.findall(
        r'\["(legal_\w+_text)", "(https://[^"]+)"\]', _js_block(SHEETS_JS, "LEGAL_TEXTS")
    )
    assert dict(legal) == {
        "legal_gdpr_text": "https://eur-lex.europa.eu/eli/reg/2016/679/oj",
        "legal_ai_act_text": "https://eur-lex.europa.eu/eli/reg/2024/1689/oj",
        "legal_omnibus_text": EUR_LEX_OMNIBUS,
    }
    for lang, folder in LANGS.items():
        texts = yaml.safe_load((folder / "rag_sheets.yaml").read_text(encoding="utf-8"))["texts"]
        for key in [k for k, _ in legal] + ["legal_texts_text", "new_tab_text"]:
            assert isinstance(texts.get(key), str) and texts[key].strip(), (lang, key)
