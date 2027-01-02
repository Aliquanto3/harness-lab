"""V1.2 story 19 (CAP-16, CAP-17): the component and architecture sheets of the « Fiches » tab.

Declared content: no model, no index, no network (the guard of `conftest.py` stays on).
"""

from __future__ import annotations

import copy
import re
from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient
from pydantic import ValidationError

from harness_lab import config
from harness_lab.mcp.policy import RISKS
from harness_lab.rag import erasure, lab, sheets
from harness_lab.session.app_session import AppSession
from harness_lab.session.diagnostic import DiagnosticSession
from harness_lab.web.app import create_app

LANGS = ("fr", "en", "de")
CONTENT = config.repo_root() / "content"
STATIC = config.repo_root() / "src" / "harness_lab" / "web" / "static"
SPEC = (
    config.repo_root()
    / "_bmad-output"
    / "specs"
    / "spec-harness-lab-v1-2-atelier-recherche-documentaire"
)
LITERATURE = SPEC / "litterature.md"
AVERAGE = re.compile(r"\b(mean|average|avg|mrr|recall_at_k|aggregates?)\b", re.IGNORECASE)
GLOBAL_SCORE = {"score", "total", "overall"}
FORBIDDEN = {
    "fr": ["est conforme", "conforme au RGPD", "garantit la conformité", "assure la conformité"],
    "en": ["is compliant", "compliant with", "ensures compliance", "guarantees compliance"],
    "de": [
        "ist konform",
        "DSGVO-konform",
        "gewährleistet die Konformität",
        "garantiert die Konformität",
    ],
}
LEGAL = {"fr": "pas un avis juridique", "en": "not legal advice", "de": "keine rechtsberatung"}
UNMEASURED = {
    "fr": "Pas encore mesuré par notre banc de mesure.",
    "en": "Not measured yet by our bench.",
    "de": "Noch nicht gemessen auf unserem Prüfstand.",
}
NAME_TO_ID = {
    "dense": "dense",
    "hybride": "hybrid",
    "reranking": "rerank",
    "GraphRAG": "graphrag",
    "LLM Wiki": "llm_wiki",
    "PageIndex": "pageindex",
    "recherche agentique": "agentic",
    "Corrective RAG": "crag",
    "Self-RAG": "self_rag",
    "contexte long": "long_context",
    "CAG": "cag",
}
STATES_FR = ("non démontrée", "non étudiée", "partiellement soutenue", "soutenue", "contredite")
STATES = {
    "fr": dict(zip(STATES_FR, STATES_FR, strict=True)),
    "en": {
        "non démontrée": "not demonstrated",
        "non étudiée": "not studied",
        "partiellement soutenue": "partially supported",
        "soutenue": "supported",
        "contredite": "contradicted",
    },
    "de": {
        "non démontrée": "nicht belegt",
        "non étudiée": "nicht untersucht",
        "partiellement soutenue": "teilweise gestützt",
        "soutenue": "gestützt",
        "contredite": "widerlegt",
    },
}


@pytest.fixture(autouse=True)
def _fresh_content_caches():
    config.clear_content_caches()
    yield
    config.clear_content_caches()


def raw(lang: str) -> dict:
    path = (
        CONTENT / "rag_sheets.yaml" if lang == "fr" else CONTENT / "i18n" / lang / "rag_sheets.yaml"
    )
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def literature_rows() -> dict[str, list[str]]:
    rows = {}
    for line in LITERATURE.read_text(encoding="utf-8").splitlines():
        found = re.match(r"\| (H\d+) \|", line)
        if found:
            rows[found.group(1)] = [c.strip() for c in line.strip().strip("|").split(" | ")]
    return rows


needs_literature = pytest.mark.skipif(not LITERATURE.exists(), reason="dossier de specs absent")


# ---------- exhaustiveness (criteria 1, 2, 17) ----------


def test_the_families_of_options_are_split_between_sheeted_and_pending():
    sheeted, pending = set(lab.SHEETED_KINDS), set(sheets.PENDING_SHEET_KINDS)
    assert not sheeted & pending
    missing = set(lab.OPTIONS) - sheeted - pending
    assert not missing, f"family without a sheet or a pending mark: {sorted(missing)}"
    assert sheeted | pending == set(lab.OPTIONS)
    assert sheets.missing_sheets() == []


def test_a_new_family_or_a_new_preset_fails_the_check(monkeypatch):
    monkeypatch.setitem(lab.OPTIONS, "newfamily", ("a",))
    assert any("newfamily" in p for p in sheets.missing_sheets())
    monkeypatch.delitem(lab.OPTIONS, "newfamily")
    monkeypatch.setitem(lab.PRESETS, "newpreset", (("vector_search", "cosine"),))
    assert any("newpreset" in p for p in sheets.missing_sheets())


@pytest.mark.parametrize("lang", LANGS)
def test_one_sheet_per_architecture_of_the_erasure_card(lang):
    ids = [a["id"] for a in raw(lang)["architectures"]]
    assert ids == [a.id for a in erasure.load_erasure(lang).architectures]
    assert set(lab.PRESETS) <= set(ids)
    assert len(ids) == 12


@pytest.mark.parametrize("lang", LANGS)
def test_the_listing_serves_a_sheet_for_each_component(lang):
    body = sheets.listing(lang)
    expected = [f"{k}.{o}" for k in lab.SHEETED_KINDS for o in lab.OPTIONS[k]]
    assert [c["key"] for c in body["components"]] == expected
    # Story 19b (end of CAP-17): every option of every family has a sheet, none is pending.
    assert set(expected) == {f"{k}.{o}" for k, opts in lab.OPTIONS.items() for o in opts}
    assert sheets.PENDING_SHEET_KINDS == () and body["pending"] == []
    assert body["pending_text"] == ""
    for key in expected:
        # V1.2 story 8: System One's sheets say what the bench of story 2 measured.
        measured = key.split(".")[0] in lab.DECISION_KINDS
        assert bool(sheets.component(lang, key)["bench_text"]) == measured


@pytest.mark.parametrize("lang", LANGS)
def test_every_component_sheet_has_a_source(lang):
    for key in lab_components():
        sheet = sheets.component(lang, key)
        assert sheet["sources"], key
        assert all(s["url"].startswith("https://") for s in sheet["sources"]), key


@needs_literature
def test_the_sources_of_the_story_19b_sheets_are_those_of_the_literature():
    """H1 (search, fusion, rerank), H14 (vector store), H10 (generation): the links are the ones of
    `litterature.md`, as they stand; the embeddings, absent from it, carry primary sources of
    arXiv instead (read when the sheets were written), never an invented reference."""
    rows = literature_rows()
    links = {
        "H1": ["vector_search.cosine", "lexical_search.bm25", "fusion.rrf", "rerank.declared"],
        "H14": [f"vector_store.{o}" for o in lab.OPTIONS["vector_store"]],
        "H10": [f"generation.{o}" for o in lab.OPTIONS["generation"]],
    }
    for hyp, keys in links.items():
        wanted = re.findall(r"\[([^\]]+)\]\((https://[^)]+)\)", rows[hyp][2])
        assert wanted, hyp
        for key in keys:
            have = [(s["label_text"], s["url"]) for s in sheets.component("fr", key)["sources"]]
            assert have == wanted, key
    literature_text = LITERATURE.read_text(encoding="utf-8")
    for key in ("embedding.declared", "embedding.fastembed"):
        for source in sheets.component("fr", key)["sources"]:
            assert source["url"] not in literature_text, key  # not in the framing's table
    assert {s["url"] for s in sheets.component("fr", "embedding.declared")["sources"]} == {
        "https://arxiv.org/abs/1908.10084",
        "https://arxiv.org/abs/2004.04906",
    }


# ---------- structure and validation (criteria 3 to 5) ----------


def forged(mutate) -> None:
    data = copy.deepcopy(raw("fr"))
    mutate(data["architectures"][0])
    sheets.SheetsContent.model_validate(data)


REQUIRED = (
    "summary_text",
    "purpose_text",
    "use_text",
    "avoid_text",
    "cost_build_text",
    "cost_update_text",
    "cost_query_text",
)


def test_the_delivered_content_validates_and_has_its_blocks_and_seven_axes():
    for lang in LANGS:
        for arch in sheets.load_sheets(lang).architectures:
            assert tuple(arch.axes) == sheets.AXES
            for block in (*REQUIRED, "literature_text"):
                assert getattr(arch, block)
            assert arch.bench_text == "" and arch.sources


def test_levels_are_those_of_the_risk_matrix_of_the_security_page():
    for arch in sheets.load_sheets("fr").architectures:
        for name, axis in arch.axes.items():
            if name == "regulatory":
                assert axis.level is None
            else:
                assert axis.level in RISKS


def test_the_levels_proposed_by_the_spec():
    mid5 = "mid mid mid mid low"
    table = {
        "dense": mid5,
        "hybrid": mid5,
        "rerank": mid5,
        "crag": mid5,
        "self_rag": mid5,
        "pageindex": mid5,
        "long_context": "low low high high mid",
        "cag": "mid high high high mid",
        "agentic": "low low mid high low",
        "raptor": "high high high mid mid",
        "graphrag": "high high high high mid",
        "llm_wiki": "high high high high mid",
    }
    axes = ("copies", "erasure", "rights", "injection", "traceability")
    for arch in sheets.load_sheets("fr").architectures:
        got = [arch.axes[a].level for a in axes]
        assert got == table[arch.id].split(), arch.id


@pytest.mark.parametrize(
    "mutate",
    [
        lambda a: a["axes"].pop("copies"),
        lambda a: a["axes"].update(extra={"level": "low", "text": "x"}),
        lambda a: a["axes"]["copies"].update(level="critical"),
        lambda a: a["axes"]["regulatory"].update(level="low"),
        lambda a: a["axes"]["location"]["components"][0].update({"class": "mars"}),
        lambda a: a.update(sources=[]),
        lambda a: a.update(summary_text="x" * 91),
        lambda a: a.update(summary_text=""),
        lambda a: a.pop("avoid_text"),
        lambda a: a.pop("cost_update_text"),
        lambda a: a.update(when_text="À utiliser toujours."),
        lambda a: a["axes"]["erasure"].update(demo="rag-unknown"),
        lambda a: a["axes"]["copies"].update(demo="rag-erasure-card"),
        lambda a: a.update(story=10),
        lambda a: a["axes"]["rights"].pop("before_search"),
    ],
)
def test_invalid_sheets_are_refused_at_load(mutate):
    with pytest.raises(ValidationError):
        forged(mutate)


def test_a_story_is_required_outside_the_presets():
    data = copy.deepcopy(raw("fr"))
    # V1.2 story 12: RAPTOR joined the presets; any architecture still to come serves.
    waiting = [a for a in data["architectures"] if "story" in a]
    if not waiting:
        pytest.skip("every architecture is a workshop preset")
    waiting[0].pop("story")
    with pytest.raises(ValidationError):
        sheets.SheetsContent.model_validate(data)


def test_location_classes_are_local_or_depend_on_the_provider():
    for arch in sheets.load_sheets("fr").architectures:
        classes = {c.id: c.cls for c in arch.axes["location"].components}
        assert set(classes.values()) <= {"local", "depends_on_provider"}
        assert classes["generation"] == "depends_on_provider"


def test_the_crag_sheet_says_jev_is_proprietary_without_local_hosting():
    text = sheets.architecture("fr", "crag")["axes"][0]["text"]
    assert "Jev" in text and "propriétaire" in text and "sans hébergement local" in text
    classes = {
        c["id"]: c["class"] for c in sheets.architecture("fr", "crag")["axes"][0]["components"]
    }
    assert classes["judge"] == "depends_on_provider"


# ---------- links and coherence with the story 18 (criteria 6, 7) ----------


def test_the_demo_ids_are_elements_of_the_page():
    html = (STATIC / "security.html").read_text(encoding="utf-8")
    assert set(sheets.DEMO_OF_AXIS.values()) == {
        "rag-erasure-card",
        "rag-access-card",
        "rag-atk-title",
    }
    for element in sheets.DEMO_OF_AXIS.values():
        assert f'id="{element}"' in html
    for arch in sheets.load_sheets("fr").architectures:
        with_demo = {n for n, a in arch.axes.items() if a.demo}
        assert with_demo == set(sheets.DEMO_OF_AXIS)


@pytest.mark.parametrize("lang", LANGS)
def test_places_and_update_cost_are_those_of_the_erasure_card(lang):
    info = erasure.load_erasure(lang)
    for a in info.architectures:
        body = sheets.architecture(lang, a.id)
        axis = next(x for x in body["axes"] if x["id"] == "erasure")
        assert axis["places"] == [
            {"id": p.id, "label_text": p.label_text} for p in info.places if a.id in p.architectures
        ]
        assert axis["update_text"] == a.update_text
        assert body["label_text"] == a.label_text
        assert body["available"] == a.available == (a.id in lab.PRESETS)
        assert body["story"] == a.story


def test_available_follows_the_presets_and_the_others_have_their_story():
    for arch_id in erasure.ARCHITECTURES:
        body = sheets.architecture("fr", arch_id)
        assert body["available"] == (arch_id in lab.PRESETS)
        assert (body["story"] is None) == body["available"]
        assert len(body["axes"]) == 7 and body["sources"]


# ---------- sources (criterion 9) ----------


@needs_literature
def test_literature_hypotheses_sources_and_states():
    rows = literature_rows()
    link = re.compile(r"\[([^\]]+)\]\((https://[^)]+)\)")
    all_urls = set(re.findall(r"\((https://[^)]+)\)", LITERATURE.read_text(encoding="utf-8")))
    content = {lang: sheets.load_sheets(lang) for lang in LANGS}
    for arch in content["fr"].architectures:
        assert arch.sources and all(s.url.startswith("https://") for s in arch.sources)
        assert set(arch.hypotheses) <= set(rows) - {"H8", "H16", "H17"}
        cited = {(s.label_text, s.url) for s in arch.sources}
        for h in arch.hypotheses:
            assert set(link.findall(rows[h][2])) <= cited, (arch.id, h)
    for hyp, cells in rows.items():
        if hyp in ("H8", "H16", "H17"):
            continue
        named = {NAME_TO_ID[n] for n in re.split(r", ", cells[3]) if n in NAME_TO_ID}
        if "fiches conformité" in cells[3]:
            named = set(erasure.ARCHITECTURES)
        for arch in content["fr"].architectures:
            if arch.id in named:
                assert hyp in arch.hypotheses, (arch.id, hyp)
    for lang in LANGS:
        for arch in content[lang].architectures:
            assert {s.url for s in arch.sources} <= all_urls
            for h in arch.hypotheses:
                state = next(s for s in STATES_FR if rows[h][2].lower().startswith(s))
                assert STATES[lang][state].lower() in arch.literature_text.lower(), (
                    lang,
                    arch.id,
                    h,
                )
    # V1.2 story 12: RAPTOR's and CRAG's primary sources, opened and added to the literature.
    for arch_id, url in (
        ("raptor", "https://arxiv.org/abs/2401.18059"),
        ("crag", "https://arxiv.org/abs/2401.15884"),
    ):
        arch = next(a for a in content["fr"].architectures if a.id == arch_id)
        assert not arch.no_source_text and url in {s.url for s in arch.sources}


# ---------- compliance wording (criterion 10) ----------


@pytest.mark.parametrize("lang", LANGS)
def test_no_text_asserts_compliance_and_the_banner_is_everywhere(lang):
    blob = yaml.safe_dump(raw(lang), allow_unicode=True).lower()
    for pattern in FORBIDDEN[lang]:
        assert pattern.lower() not in blob, pattern
    assert LEGAL[lang] in raw(lang)["texts"]["banner_text"].lower()
    assert sheets.listing(lang)["texts"]["banner_text"] == raw(lang)["texts"]["banner_text"]
    for arch_id in erasure.ARCHITECTURES:
        assert (
            sheets.architecture(lang, arch_id)["banner_text"] == raw(lang)["texts"]["banner_text"]
        )
    assert UNMEASURED[lang] == raw(lang)["texts"]["bench_empty_text"]


# ---------- parity (criterion 11) ----------


def skeleton(node):
    """The data that do not depend on the language: texts are blanked."""
    if isinstance(node, dict):
        return {k: skeleton(v) for k, v in node.items()}
    if isinstance(node, list):
        return [skeleton(v) for v in node]
    if isinstance(node, str):
        return "<text>" if len(node.split()) > 3 else node
    return node


def test_the_three_languages_mirror_each_other():
    fr = raw("fr")
    for lang in ("en", "de"):
        other = raw(lang)
        assert set(other["texts"]) == set(fr["texts"])
        for key, value in fr["texts"].items():
            if isinstance(value, dict):
                assert set(other["texts"][key]) == set(value), key
            for placeholder in re.findall(r"\{\w+\}", str(value)):
                assert placeholder in str(other["texts"][key]), key
        for a, b in zip(fr["architectures"], other["architectures"], strict=True):
            assert a["id"] == b["id"] and a.get("story") == b.get("story")
            assert a["hypotheses"] == b["hypotheses"] and a["sources"] == b["sources"]
            for name, axis in a["axes"].items():
                twin = b["axes"][name]
                assert {k: v for k, v in axis.items() if k != "text"} == {
                    k: v for k, v in twin.items() if k != "text"
                }
            assert bool(a.get("no_source_text")) == bool(b.get("no_source_text"))
        assert other["texts"]["banner_text"] != fr["texts"]["banner_text"]


# ---------- the endpoints (criterion 12) ----------


def lab_components() -> list[str]:
    return [f"{k}.{o}" for k in lab.SHEETED_KINDS for o in lab.OPTIONS[k]]


def keys_of(node) -> set[str]:
    if isinstance(node, dict):
        return set(node) | {k for v in node.values() for k in keys_of(v)}
    if isinstance(node, list):
        return {k for v in node for k in keys_of(v)}
    return set()


def client_for(lang: str = "fr") -> TestClient:
    session = AppSession(config.Config(values={"language": lang}))
    app = create_app(
        DiagnosticSession(session.cfg, port=8421), port=8421, version="t", app_session=session
    )
    return TestClient(app, base_url="http://127.0.0.1:8421")


def test_endpoints_and_404():
    client = client_for()
    listing = client.get("/api/rag_lab/sheets")
    assert listing.status_code == 200
    assert len(listing.json()["components"]) == len(lab_components())
    assert len(listing.json()["architectures"]) == 12
    comp = client.get("/api/rag_lab/sheets/component/chunking.semantic")
    assert comp.status_code == 200 and comp.json()["bench_text"] == ""
    arch = client.get("/api/rag_lab/sheets/architecture/graphrag")
    assert arch.status_code == 200
    assert [a["id"] for a in arch.json()["axes"]] == list(sheets.AXES)
    for url in (
        "/api/rag_lab/sheets/component/embedding.unknown",
        "/api/rag_lab/sheets/component/query.unknown",
        "/api/rag_lab/sheets/component/nothing",
        "/api/rag_lab/sheets/architecture/unknown",
    ):
        assert client.get(url).status_code == 404, url
    shown = [listing.json(), comp.json(), arch.json()]
    for body in shown:
        keys = keys_of(body)
        assert not [k for k in keys if AVERAGE.search(k)]
        assert not keys & GLOBAL_SCORE


def test_the_endpoints_follow_the_language():
    for lang in ("en", "de"):
        body = client_for(lang).get("/api/rag_lab/sheets/architecture/hybrid").json()
        assert body["banner_text"] == raw(lang)["texts"]["banner_text"]


def test_no_model_is_opened():
    def boom(*args, **kwargs):
        raise AssertionError("a model was opened")

    session = AppSession(config.Config(values={"language": "fr"}))
    session._engine_factory = boom  # type: ignore[assignment]
    session._embedder_factory = boom  # type: ignore[assignment]
    session._reranker_factory = boom  # type: ignore[assignment]
    session.rag_lab_sheets()
    session.rag_lab_sheet_architecture("cag")
    session.rag_lab_sheet_component("query.hyde")


def test_the_page_keeps_a_hidden_soon_note_in_the_sheets_panel():
    html = (STATIC / "rag.html").read_text(encoding="utf-8")
    panel = html.split('id="rag-panel-sheets"')[1].split("</main>")[0]
    assert re.search(r'<p class="rag-note rag-soon" hidden>', panel)
    assert Path(STATIC / "rag-sheets.js").read_text(encoding="utf-8")


# ---------- F3: no hypothesis code, three sheets to read first, card badges ----------

HYPOTHESIS_CODE = re.compile(r"\bH\d+\b")


def _displayed_texts(value: object):
    """Every string a learner may read; the `hypotheses` ids (data, never drawn) are skipped."""
    if isinstance(value, dict):
        for key, item in value.items():
            if key != "hypotheses":
                yield from _displayed_texts(item)
    elif isinstance(value, list):
        for item in value:
            yield from _displayed_texts(item)
    elif isinstance(value, str):
        yield value


@pytest.mark.parametrize("lang", LANGS)
def test_no_hypothesis_code_is_displayed(lang):
    path = config.content_file("rag_sheets.yaml", lang)
    lab_path = config.content_file("rag_lab.yaml", lang)
    for file in (path, lab_path):
        raw = yaml.safe_load(file.read_text(encoding="utf-8"))
        found = [s for s in _displayed_texts(raw) if HYPOTHESIS_CODE.search(s)]
        assert not found, (file.name, found[0][:120])


@pytest.mark.parametrize("lang", LANGS)
def test_three_sheets_to_read_first_come_first_in_the_listing(lang):
    body = sheets.listing(lang)
    first = [a["id"] for a in body["architectures"] if a["first_read_text"]]
    assert first == ["dense", "hybrid", "long_context"]
    assert all(a["available"] for a in body["architectures"] if a["first_read_text"])
    assert body["texts"]["first_reads_title_text"] and body["texts"]["first_reads_hint_text"]
    # S31: a mention on the three buttons (and in their sheet), no longer a group of their own.
    script = (STATIC / "rag-sheets.js").read_text(encoding="utf-8")
    assert "if (sheet.first) button.append(" in script
    assert 'tx("first_reads_title_text")' in script and "rag-sh-first-item" not in script


def test_exactly_three_sheets_to_read_first():
    raw = yaml.safe_load(config.content_file("rag_sheets.yaml", "fr").read_text(encoding="utf-8"))
    raw["architectures"][1]["first_read_text"] = ""
    with pytest.raises(ValidationError, match="exactly 3 sheets to read first"):
        sheets.SheetsContent.model_validate(raw)


# The origin of each card of « Piéger le RAG », from the code: the access card is BM25 and a filter
# over the corpus in memory (access.py: « deterministic, no model »), the erasure card rebuilds the
# copies in memory (its caches alone are `constructed`), the trapped-document answers are recorded.
BADGES = {
    "fr": ("calculé ici", "exemple simulé"),
    "en": ("computed here", "simulated example"),
    "de": ("hier berechnet", "simuliertes Beispiel"),
}
CARD_ORIGINS = {
    "rag_attack.yaml": ("rag-atk-origin", "simulated"),
    "rag_erasure.yaml": ("rag-era-origin", "computed"),
    "rag_access.yaml": ("rag-acc-origin", "computed"),
}


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("file", CARD_ORIGINS)
def test_attack_cards_are_questions_with_an_exact_badge(lang, file):
    texts = yaml.safe_load(config.content_file(file, lang).read_text(encoding="utf-8"))["texts"]
    computed, simulated = BADGES[lang]
    assert texts["origin"]["computed_text"] == computed
    assert texts["origin"]["simulated_text"] == simulated
    assert texts["card_question_text"].endswith("?")
    assert texts["origin"]["note_text"]
    badge_id, origin = CARD_ORIGINS[file]
    page = (STATIC / "security.html").read_text(encoding="utf-8")
    assert f'id="{badge_id}" data-origin="{origin}"' in page
    # Review F3: the nuance is a visible line under the badge, never a tooltip.
    prefix = badge_id.removesuffix("-origin")
    assert f'id="{prefix}-origin-note"' in page
    assert len(texts["origin"]["note_text"]) <= 100


def test_the_attacks_have_no_raw_browser_control():
    page = (STATIC / "security.html").read_text(encoding="utf-8")
    start = page.index('id="sec-panel-rag"')
    panel = page[start : page.index('id="sec-panel-controls"')]
    assert "<select" not in panel and "<input" not in panel and "<fieldset" not in panel
    scripts = "".join(
        (STATIC / n).read_text(encoding="utf-8")
        for n in ("rag-attack.js", "rag-attack-erasure.js", "rag-attack-access.js")
    )
    assert 'el("option"' not in scripts and 'type="checkbox"' not in scripts
    # Review F3: pressed buttons, not a partial radio pattern; no tooltip for the badge's nuance.
    assert 'role="radio' not in panel and '"role", "radio"' not in scripts
    common = (STATIC / "rag-attack-common.js").read_text(encoding="utf-8")
    assert ".title" not in common and "origin-note" in common


@pytest.mark.parametrize("lang", LANGS)
def test_a_demonstration_link_names_its_attack_and_opens_it(lang):
    """S28: the demonstrations are attacks of the page Sécurité, named as on that page."""
    script = (STATIC / "rag-sheets.js").read_text(encoding="utf-8")
    table = re.search(r"const ATTACK = \{(.+?)\};", script)[1]
    attacks = dict(re.findall(r'(\w+): "(\w+)"', table))
    assert attacks == {"erasure": "erasure", "rights": "access", "injection": "injection"}
    assert "link.href = `/security?attack=${ATTACK[axis.id]}#rag`;" in script
    texts = yaml.safe_load(config.content_file("rag_sheets.yaml", lang).read_text("utf-8"))
    rag = yaml.safe_load(config.content_file("ui.yaml", lang).read_text("utf-8"))["security"]["rag"]
    demo = texts["texts"]["demo"]
    assert set(demo) == set(attacks)
    for axis, attack in attacks.items():
        assert rag[attack]["title"] in demo[axis], (lang, axis)


# ---------- S31: the grid by family, the filter, the dialog ----------


def every_sheet(body: dict) -> list[tuple[str, str]]:
    """(name, family) of every sheet the listing serves."""
    return (
        [(a["id"], a["family"]) for a in body["architectures"]]
        + [(c["key"], c["family"]) for c in body["components"]]
        + [(s["id"], s["family"]) for s in body["state_of_art"]["sheets"]]
    )


def unfiled(body: dict) -> list[str]:
    families = {f["id"] for f in body["families"]}
    return [name for name, family in every_sheet(body) if family not in families]


@pytest.mark.parametrize("lang", LANGS)
def test_every_sheet_is_filed_once_in_a_family(lang):
    body = sheets.listing(lang)
    assert not unfiled(body), f"sheet without a family: {unfiled(body)}"
    names = [name for name, _ in every_sheet(body)]
    assert len(names) == len(set(names))
    assert len(names) == len(lab_components()) + len(erasure.ARCHITECTURES) + len(
        raw(lang)["g4_state_of_art"]["sheets"]
    )
    assert [f["id"] for f in body["families"]] == list(sheets.FAMILIES)
    assert [f["label_text"] for f in body["families"]] == [
        raw(lang)["texts"]["families"][f] for f in sheets.FAMILIES
    ]
    assert {family for _, family in every_sheet(body)} == set(sheets.FAMILIES)


def test_the_french_families_are_those_of_the_mockup():
    assert [f["label_text"] for f in sheets.listing("fr")["families"]] == [
        "Architectures",
        "Préparer les documents",
        "Comprendre la question",
        "Chercher et trier",
        "Composer le prompt",
        "Répondre et vérifier",
        "Autour des agents",
    ]


def test_the_family_of_a_component_is_that_of_its_stage():
    family = dict(every_sheet(sheets.listing("fr")))
    assert family["chunking.semantic"] == "prepare"
    assert family["router.cloud"] == "question"
    assert family["passage_filter.cloud"] == "search"
    assert family["context.raptor_search"] == "prompt"
    assert family["grounding_check.cloud"] == "answer"
    assert family["graphrag"] == "architectures"
    assert family["memory_poisoning"] == "agents"


def test_a_sheet_without_a_family_is_named(monkeypatch):
    monkeypatch.delitem(sheets.FAMILY_OF_KIND, "fusion")
    assert unfiled(sheets.listing("fr")) == ["fusion.rrf"]


def test_the_page_opens_a_sheet_in_a_dialog_outside_the_panels():
    html = (STATIC / "rag.html").read_text(encoding="utf-8")
    assert html.count("<dialog") == 1
    dialog = html.index('id="rag-sh-dialog"')
    assert dialog > html.index('id="rag-sh-list"') and 'id="rag-sh-sheet"' in html[dialog:]
    assert 'id="rag-sh-count" role="status"' in html
    script = (STATIC / "rag-sheets.js").read_text(encoding="utf-8")
    assert "showModal()" in script
    assert "detail-drawer" not in script


# ---------- T7: the summary, the uses and the costs in fields, the banner, the arrows ----------


def every_sheet_text(lang: str) -> dict[str, dict]:
    """Every sheet as the page receives it, by name."""
    body = sheets.listing(lang)
    served = {key: sheets.component(lang, key) for key in lab_components()}
    served |= {a: sheets.architecture(lang, a) for a in erasure.ARCHITECTURES}
    return served | {s["id"]: s for s in body["state_of_art"]["sheets"]}


@pytest.mark.parametrize("lang", LANGS)
def test_each_of_the_58_sheets_has_a_short_summary_served_by_the_grid(lang):
    served = every_sheet_text(lang)
    assert len(served) == 58
    summaries = {name: sheet["summary_text"] for name, sheet in served.items()}
    wrong = {n: s for n, s in summaries.items() if not (s.strip() == s and 20 <= len(s) <= 90)}
    assert not wrong
    assert all(s.endswith(".") and s[0].isupper() for s in summaries.values())
    assert len(set(summaries.values())) == 58
    body = sheets.listing(lang)
    grid = {c["key"]: c["summary_text"] for c in body["components"]}
    grid |= {a["id"]: a["summary_text"] for a in body["architectures"]}
    grid |= {s["id"]: s["summary_text"] for s in body["state_of_art"]["sheets"]}
    assert grid == summaries


@pytest.mark.parametrize("lang", LANGS)
def test_uses_and_costs_are_fields_without_the_words_of_their_titles(lang):
    """The title of a box says « À utiliser » or « Construire »: its text does not repeat it."""
    titles = {
        "fr": r"^(À utiliser|À éviter|Construction :|Mise à jour :|Requête :)",
        "en": r"^(Use it|Avoid it|To use|To avoid|Build:|Update:|Query:)",
        "de": r"^(Einsetzen|Verwenden|Vermeiden|Zu vermeiden|Aufbau:|Aktualisierung:|Anfrage:)",
    }[lang]
    for name, sheet in every_sheet_text(lang).items():
        if "facts" in sheet:  # a state-of-the-art sheet has neither uses nor costs
            continue
        assert "when_text" not in sheet and "cost_text" not in sheet
        for field in REQUIRED:
            assert sheet[field].strip(), (name, field)
            assert not re.search(titles, sheet[field]), (name, field, sheet[field])


def test_the_optional_notes_are_the_same_in_the_three_languages():
    def notes(lang: str) -> list[tuple[str, bool, bool]]:
        return [
            (name, bool(s["when_note_text"]), bool(s["cost_note_text"]))
            for name, s in every_sheet_text(lang).items()
            if "facts" not in s
        ]

    assert notes("fr") == notes("en") == notes("de")
    assert sum(when for _, when, _ in notes("fr")) == 13


def test_the_summary_is_bounded_for_the_art_sheets_too():
    data = copy.deepcopy(raw("fr"))
    data["g4_state_of_art"]["sheets"][0]["summary_text"] = "x" * 90
    sheets.SheetsContent.model_validate(data)
    data["g4_state_of_art"]["sheets"][0]["summary_text"] = "x" * 91
    with pytest.raises(ValidationError, match="at most 90 characters"):
        sheets.SheetsContent.model_validate(data)


def test_the_legal_notice_left_the_grid_for_the_compliance_part():
    html = (STATIC / "rag.html").read_text(encoding="utf-8")
    script = (STATIC / "rag-sheets.js").read_text(encoding="utf-8")
    assert "rag-sh-banner" not in html and "rag-sh-banner" not in script
    compliance = script.split("function complianceBlock(")[1].split("\n}\n")[0]
    assert "sheet.banner_text" in compliance and 'axis.level === "high"' in compliance
    assert "details.open" not in script  # folded when the sheet opens


@pytest.mark.parametrize("lang", LANGS)
def test_the_arrows_the_position_and_the_compliance_title_are_written(lang):
    texts = raw(lang)["texts"]
    arrows = [texts[k] for k in ("previous_text", "next_text", "at_first_text", "at_last_text")]
    assert all(arrows) and len(set(arrows)) == 4
    assert {"{n}", "{total}"} == set(re.findall(r"\{\w+\}", texts["position_text"]))
    assert "{n}" in texts["compliance_many_text"] and "1" in texts["compliance_one_text"]
    assert "{" not in texts["compliance_none_text"]


def test_the_arrows_add_no_history_entry():
    script = (STATIC / "rag-sheets.js").read_text(encoding="utf-8")
    assert 'history.replaceState(null, "", `#sheets/${type}/${id}`);' in script
    assert "pushState" not in script and "location.hash =" not in script


def test_the_compliance_title_names_the_level_not_a_highlight():
    """T7 review: « 3 high points » reads as three highlights; the title names axes and a level."""
    assert raw("en")["texts"]["compliance_many_text"] == "Compliance: {n} axes rated high"
    assert raw("de")["texts"]["compliance_many_text"] == "Konformität: {n} Achsen mit Stufe „hoch“"


@pytest.mark.parametrize(
    ("lang", "whole", "unmeasured"),
    [
        ("fr", "l'atelier, lui, redécoupe tout le corpus", "L'atelier ne mesure pas"),
        ("en", "the workshop splits the whole corpus again", "The workshop does not measure"),
        ("de", "die Werkstatt zerlegt den ganzen Korpus neu", "Die Werkstatt misst"),
    ],
)
def test_the_update_cost_of_a_chunking_says_what_the_workshop_does(lang, whole, unmeasured):
    """T7 review: `UpdateRun` splits the whole copy again, and refuses the other chunkings."""
    said = {
        k: sheets.component(lang, f"chunking.{k}")["cost_update_text"]
        for k in lab.OPTIONS["chunking"]
    }
    assert whole in said.pop("paragraphs")
    assert len(said) == 3 and all(unmeasured in text for text in said.values())


# ---------- T8: the grid in colour, a sentence per card, the stage labels translated ----------

STAGE_LABELS = {
    "chunking": ("Découpage", "Chunking", "Zerlegung"),
    "embedding": ("Vectorisation", "Embedding", "Embedding"),
    "vector_store": ("Base vectorielle", "Vector store", "Vektordatenbank"),
    "vector_search": ("Recherche dense", "Dense retrieval", "Dichte Suche"),
    "lexical_search": ("BM25", "BM25", "BM25"),
    "fusion": ("Fusion (RRF)", "Fusion (RRF)", "Fusion (RRF)"),
    "rerank": ("Reclassement", "Reranking", "Reranking"),
    "context": ("Enrichissement du prompt", "Prompt augmentation", "Prompt-Anreicherung"),
    "generation": ("Génération", "Generation", "Generierung"),
    "query": ("Compréhension de la question", "Query understanding", "Anfrageverständnis"),
    "router": ("Routeur de stratégie", "Strategy router", "Strategie-Router"),
    "passage_filter": ("Filtre de passages", "Passage filter", "Passagenfilter"),
    "grounding_check": ("Contrôle d'ancrage", "Grounding check", "Verankerungsprüfung"),
    "fallback": ("Repli correctif", "Corrective fallback", "Korrigierende Rückfallstufe"),
}


@pytest.mark.parametrize(("rank", "lang"), list(enumerate(("fr", "en", "de"))))
def test_the_stage_labels_of_the_sheets_are_in_the_language_of_the_page(rank, lang):
    assert set(STAGE_LABELS) == set(lab.SHEETED_KINDS)
    expected = {kind: labels[rank] for kind, labels in STAGE_LABELS.items()}
    assert sheets.load_sheets(lang).texts["kinds"] == expected
    body = sheets.listing(lang)
    assert {c["kind"]: c["kind_label_text"] for c in body["components"]} == expected
    for key in lab_components():  # the banner of a sheet says the same
        assert sheets.component(lang, key)["kind_label_text"] == expected[key.split(".")[0]], key
    # The other tabs keep the English words: served beside, so that the filter still finds them.
    english = {kind: labels[1] for kind, labels in STAGE_LABELS.items()}
    assert {c["kind"]: c["workshop_label_text"] for c in body["components"]} == english


@pytest.mark.parametrize(
    ("lang", "count", "found"),
    [
        ("fr", "{n} fiches", "{n} sur {total} fiches"),
        ("en", "{n} sheets", "{n} of {total} sheets"),
        ("de", "{n} Steckbriefe", "{n} von {total} Steckbriefen"),
    ],
)
def test_the_count_of_a_band_follows_the_filter(lang, count, found):
    texts = sheets.listing(lang)["texts"]
    assert (texts["family_count_text"], texts["family_found_text"]) == (count, found)


def test_the_grid_marks_each_family_with_a_pictogram_of_the_sprite():
    script = (STATIC / "rag-sheets.js").read_text(encoding="utf-8")
    block = script[script.index("const FAMILY_ICON = {") :]
    icons = dict(re.findall(r'(\w+): "([\w-]+)",', block[: block.index("};")]))
    assert tuple(icons) == sheets.FAMILIES
    assert len(set(icons.values())) == len(icons)
    sprite = (STATIC / "icons.svg").read_text(encoding="utf-8")
    assert [i for i in icons.values() if f'id="i-{i}"' not in sprite] == []
    assert "sheet.summary" in script[script.index("button.dataset.search") :].split("\n")[0]
