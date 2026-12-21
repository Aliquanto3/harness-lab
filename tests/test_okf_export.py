"""Q13: the LLM Wiki exported as an Open Knowledge Format bundle (OKF v0.3), and its sheet.

`okf.export_bundle` is pure (a wiki in, zip bytes out). A small conformance check reads the zip
like a consumer of OKF v0.3 would (the SPEC.md of open-knowledge-format/open-knowledge-format,
read on 2026-12-21): each header a YAML mapping carrying `type`, the reserved files without header
(but the root `index.md`), each link resolved in the bundle or left broken, no path out of it.
Files in `tmp_path`, the models are fakes.
"""

from __future__ import annotations

import io
import posixpath
import re
import tomllib
import zipfile
from datetime import datetime, timedelta, timezone
from urllib.parse import unquote

import pytest
import yaml
from test_rag_erasure import client_for
from test_rag_lab_no_index import lab

from harness_lab import __version__, config
from harness_lab.rag import lab as rag_lab
from harness_lab.rag import okf, workcopy
from harness_lab.rag import wiki as rag_wiki
from harness_lab.rag.corpus import DocText, load_rag_content, read_documents
from harness_lab.session.app_session import SendRefused

LANGS = ("fr", "en", "de")
WHEN = datetime(2026, 12, 21, 10, 30, 5, tzinfo=timezone(timedelta(hours=2)))
SPEC = (
    config.repo_root()
    / "_bmad-output"
    / "specs"
    / "spec-harness-lab-v2-modeles-donnees"
    / "SPEC.md"
)
# The version an install says: the one of `pyproject.toml`, read here apart from the package.
VERSION = tomllib.loads((config.repo_root() / "pyproject.toml").read_text(encoding="utf-8"))[
    "project"
]["version"]
DOCS = [
    DocText(
        "alpha",
        "Alpha",
        "# Alpha\n\nLa cellule gère les pannes. La cellule se réunit le lundi avec le support.\n\n"
        "Le budget vaut 40 euros par mois.",
    ),
    DocText(
        "beta",
        "Beta",
        "# Beta\n\nLa cellule appelle le support. Le support répond vite.\n\n"
        "Le support ferme à 18 heures.",
    ),
    DocText("gamma", "Gamma", "# Gamma\n\nUn texte isolé. Rien de commun ici, pas même un mot."),
]
LINK = re.compile(r"(?<!\])\[([^\[\]]*)\]\(([^)\s]+)\)")


def small_wiki(audiences=None) -> rag_wiki.Wiki:
    return rag_wiki.assemble(DOCS, "fr", None, None, audiences)


def opened(data: bytes) -> dict[str, str]:
    archive = zipfile.ZipFile(io.BytesIO(data))
    assert archive.testzip() is None
    return {name: archive.read(name).decode("utf-8") for name in archive.namelist()}


def header_of(text: str) -> dict:
    assert text.startswith("---\n")
    block, _, _ = text[4:].partition("\n---\n")
    found = yaml.safe_load(block)
    assert isinstance(found, dict)
    return found


def check_bundle(files: dict[str, str]) -> dict[str, dict]:
    """The conformance check: returns each concept's header, raises on a non-conformant bundle."""
    concepts: dict[str, dict] = {}
    for name, text in files.items():
        parts = name.split("/")
        assert not name.startswith("/") and ".." not in parts and "\\" not in name, name
        assert name.endswith(".md"), name
        assert posixpath.basename(name) not in ("index.md", "log.md") or name in files
        if posixpath.basename(name) == "log.md":
            assert not text.startswith("---"), "log.md has no header"
        elif posixpath.basename(name) == "index.md":
            assert name == "index.md" or not text.startswith("---")
            if name == "index.md":
                assert header_of(text)["okf_version"] == okf.OKF_VERSION
        else:
            header = header_of(text)
            assert str(header.get("type", "")).strip(), name
            concepts[name] = header
    for name, text in files.items():
        if text.startswith("---\n"):
            text = text.partition("\n---\n")[2]
        for _, target in LINK.findall(text):
            if re.match(r"^[a-z][a-z0-9+.-]*:", target):
                continue  # an absolute URL
            path = unquote(target.partition("#")[0])
            resolved = posixpath.normpath(
                path[1:] if path.startswith("/") else posixpath.join(posixpath.dirname(name), path)
            )
            assert not resolved.startswith(".."), (name, target)  # nothing outside the bundle
    return concepts


def resolved_links(files: dict[str, str]) -> list[tuple[str, str]]:
    """(page, path of the target) for each relative link of a concept."""
    out = []
    for name, text in files.items():
        if posixpath.basename(name) in ("index.md", "log.md"):
            continue
        for _, target in LINK.findall(text.partition("\n---\n")[2]):
            out.append(
                (name, posixpath.normpath(posixpath.join(posixpath.dirname(name), unquote(target))))
            )
    return out


# ---------- the bundle of the shipped wiki (criterion 1) ----------


def exemplia(lang: str = "fr") -> rag_wiki.Wiki:
    content = load_rag_content(lang)
    docs = read_documents(content, lang)
    return rag_wiki.load_wiki(docs, lang, audiences={d.id: d.audience for d in content.documents})


def test_the_shipped_wiki_gives_a_conformant_bundle_whose_links_all_resolve():
    book = exemplia()
    files = opened(okf.export_bundle(book, "fr", "all", built_at=WHEN, license="Apache-2.0"))
    concepts = check_bundle(files)
    assert len(concepts) == len(book.listed()) >= 50
    assert {h["type"] for h in concepts.values()} == {"wiki_source", "wiki_concept"}
    assert set(files) - set(concepts) == {"index.md", "log.md"}
    assert all("[[" not in text for text in files.values())
    targets = resolved_links(files)
    assert len(targets) >= 250  # the wiki's own links, rewritten
    assert all(target in files for _, target in targets)
    root = header_of(files["index.md"])
    assert root["okf_version"] == "0.3" and root["license"] == "Apache-2.0"
    assert all(f"({name})" in files["index.md"] for name in concepts)
    assert files["log.md"].splitlines()[2] == "## 2026-12-21"


def test_a_page_links_to_its_neighbours_relative_to_its_folder():
    files = opened(okf.export_bundle(small_wiki(), "fr", built_at=WHEN))
    alpha = files["source/alpha.md"]
    assert "[cellule](../concept/cellule.md)" in alpha
    cell = files["concept/cellule.md"]
    assert "([Alpha](../source/alpha.md))" in cell
    assert "[[" not in alpha + cell


def test_the_header_of_a_page_has_its_type_title_description_tags_and_sources():
    files = opened(okf.export_bundle(small_wiki(), "fr", built_at=WHEN))
    source = header_of(files["source/alpha.md"])
    assert source["type"] == "wiki_source" and source["title"] == "Alpha"
    assert source["description"].startswith("La cellule gère les pannes.")
    assert source["tags"] == ["llm-wiki", "source"]
    assert source["sources"] == [{"resource": "corpus/alpha.md", "title": "Alpha"}]
    concept = header_of(files["concept/cellule.md"])
    assert concept["type"] == "wiki_concept" and concept["tags"] == ["llm-wiki", "concept"]
    assert [s["resource"] for s in concept["sources"]] == ["corpus/alpha.md", "corpus/beta.md"]
    assert [s["title"] for s in concept["sources"]] == ["Alpha", "Beta"]
    assert files["concept/cellule.md"].startswith("---\ntype: wiki_concept\n")


# ---------- who wrote it, when (criterion 2) ----------


def test_the_package_version_is_the_one_of_pyproject():
    assert __version__ == VERSION and re.fullmatch(r"\d+\.\d+\.\d+", VERSION)


def test_a_wiki_of_the_rule_says_harness_lab_and_its_version_with_the_offset():
    files = opened(okf.export_bundle(small_wiki(), "fr", built_at=WHEN))
    for name, header in check_bundle(files).items():
        assert header["generated"] == {
            "by": f"harness-lab/{VERSION}",
            "at": "2026-12-21T10:30:05+02:00",
        }, name


def test_a_page_a_model_wrote_says_its_provider_and_model():
    book = small_wiki()
    book.rebuilt = rag_wiki.WikiFile(
        author="rebuilt",
        method="llm",
        model="ollama/qwen3:4b",
        tokens=10,
        duration_ms=5,
        concepts=book.concepts,
        pages=[],
    )
    book.pages["source/alpha"].source = "rebuilt"
    files = opened(okf.export_bundle(book, "fr", built_at=WHEN))
    assert header_of(files["source/alpha.md"])["generated"]["by"] == "ollama/qwen3:4b"
    # The syntheses the rule wrote stay the rule's, even in a recompiled wiki.
    assert header_of(files["source/beta.md"])["generated"]["by"] == f"harness-lab/{VERSION}"
    at = header_of(files["source/alpha.md"])["generated"]["at"]
    assert datetime.fromisoformat(at).utcoffset() == timedelta(hours=2)


@pytest.mark.parametrize(
    ("model", "actor"),
    [
        ("openai/gpt-oss-120b", "openai/gpt-oss-120b"),
        ("Qwen3 4B Instruct", "model:Qwen3_4B_Instruct"),  # a local label: no provider to say
        ("mistral-small-latest", "model:mistral-small-latest"),
        ("ollama/qwen3:4b + Qwen3 4B", "model:ollama/qwen3:4b+Qwen3_4B"),  # two rebuilds
    ],
)
def test_the_actor_of_a_model_is_an_okf_actor(model, actor):
    """OKF § 7: `<producer>/<version>`, or `<scheme>:<id>` (non-human) when no provider is
    known: never a bare label with spaces."""
    book = small_wiki()
    book.rebuilt = rag_wiki.WikiFile(
        author="rebuilt",
        method="llm",
        model=model,
        tokens=1,
        duration_ms=1,
        concepts=book.concepts,
        pages=[],
    )
    book.pages["source/alpha"].source = "rebuilt"
    files = opened(okf.export_bundle(book, "fr", built_at=WHEN))
    assert header_of(files["source/alpha.md"])["generated"]["by"] == actor


def test_without_a_given_time_the_offset_is_still_written():
    files = opened(okf.export_bundle(small_wiki(), "fr"))
    at = header_of(files["source/alpha.md"])["generated"]["at"]
    assert datetime.fromisoformat(at).utcoffset() is not None
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}[+-]\d{2}:\d{2}", at)


def test_the_license_is_written_only_when_given():
    files = opened(okf.export_bundle(small_wiki(), "fr", built_at=WHEN))
    assert "license" not in header_of(files["index.md"])
    assert header_of(files["index.md"])["okf_version"] == "0.3"


# ---------- paths that stay in the bundle (criterion 3) ----------


def page(page_id: str, title: str, text: str = "", sources: list[str] | None = None, **kw):
    return rag_wiki.Page(
        page_id,
        kw.pop("kind", "concept"),
        title,
        "Une synthèse.",
        sources or ["alpha"],
        kw.pop("audience", "all"),
        "0" * 64,
        "x",
        text,
    )


def wiki_of(*pages: rag_wiki.Page) -> rag_wiki.Wiki:
    book = rag_wiki.Wiki(pages={p.id: p for p in pages}, concepts=[])
    return book


def test_a_title_with_spaces_accents_or_dot_dot_slashes_stays_in_the_bundle():
    pages = [
        page("concept/../../Étê chaud/x y", "../../etc/passwd", "[[concept/ok]]"),
        page("concept/ok", "Ok", "Voir [[concept/../../Étê chaud/x y]] et [[../../absent]]."),
        page("source//abs", "/abs", "", kind="source"),
        page("source/C:\\win", "win", "", kind="source"),
        page("concept/%2e%2e", "enc", ""),
    ]
    files = opened(okf.export_bundle(wiki_of(*pages), "fr", built_at=WHEN))
    check_bundle(files)
    for name in files:
        assert re.fullmatch(r"[a-z0-9/._%-]+", name), name
        assert ".." not in name.split("/")
    assert "concept/ete-chaud-x-y.md" in files and "source/abs.md" in files
    # The broken link is kept, in the bundle, as a Markdown link to the file it would have.
    assert "[../../absent](../absent.md)" in files["concept/ok.md"]
    assert "[../../etc/passwd](ete-chaud-x-y.md)" in files["concept/ok.md"]


def test_a_concept_is_never_named_index_or_log_and_two_ids_never_share_a_path():
    pages = [
        page("concept/index", "Index"),
        page("concept/log", "Log"),
        page("concept/Café", "Café"),
        page("concept/cafe", "Cafe"),
        page("concept/CAFÉ", "CAFÉ"),
    ]
    files = opened(okf.export_bundle(wiki_of(*pages), "fr", built_at=WHEN))
    check_bundle(files)
    assert sorted(n for n in files if n.startswith("concept/")) == [
        "concept/cafe-2.md",
        "concept/cafe-3.md",
        "concept/cafe.md",
        "concept/index-page.md",
        "concept/log-page.md",
    ]
    assert "type: wiki_concept" not in files["index.md"] and "log.md" in files


def test_the_slug():
    assert okf.slug("Étê chaud / x") == "ete-chaud-x"
    assert okf.slug("../..") == "page" and okf.slug("") == "page"
    assert okf.slug("INDEX") == "index-page" and okf.slug("log") == "log-page"


@pytest.mark.parametrize("name", ["con", "PRN", "Aux", "nul", "com1", "LPT9", "com0"])
def test_a_name_windows_reserves_is_never_a_file_name(name):
    assert okf.slug(name) == f"{name.lower()}-page"
    files = opened(okf.export_bundle(wiki_of(page(f"concept/{name}", name)), "fr", built_at=WHEN))
    assert f"concept/{name.lower()}-page.md" in files


def test_a_name_that_only_starts_like_a_reserved_one_is_kept():
    assert okf.slug("console") == "console" and okf.slug("com10") == "com10"


def test_a_document_id_with_a_slash_stays_a_single_path_segment_of_the_source():
    book = wiki_of(page("concept/x", "X", sources=["../etc/passwd"]))
    files = opened(okf.export_bundle(book, "fr", built_at=WHEN))
    resource = header_of(files["concept/x.md"])["sources"][0]["resource"]
    assert resource == "corpus/..%2Fetc%2Fpasswd.md"
    assert resource.count("/") == 1


# ---------- profiles, empty wiki, purity ----------


def test_the_default_profile_leaves_out_the_hr_pages_and_unlinks_them():
    book = small_wiki({"alpha": "hr"})
    everything = opened(okf.export_bundle(book, "fr", "all", built_at=WHEN))
    open_only = opened(okf.export_bundle(book, "fr", built_at=WHEN))  # `no_hr`, the button's
    assert open_only == opened(okf.export_bundle(book, "fr", "no_hr", built_at=WHEN))
    assert "source/alpha.md" in everything and "source/alpha.md" not in open_only
    assert header_of(everything["source/alpha.md"])["tags"] == ["llm-wiki", "source", "hr"]
    check_bundle(open_only)
    # The concept both documents feed is HR too: left out, its name stays as plain text in
    # the page kept, so every link left resolves in the bundle.
    assert "concept/cellule.md" in everything and "concept/cellule.md" not in open_only
    beta = open_only["source/beta.md"].partition("\n---\n")[2]
    assert "cellule" in beta and "cellule.md" not in beta and "[[" not in beta
    assert "[cellule](../concept/cellule.md)" in everything["source/beta.md"]
    assert all(target in open_only for _, target in resolved_links(open_only))
    assert "source/alpha.md" not in open_only["index.md"]
    assert "source/alpha.md" in everything["index.md"]
    assert "Alpha" not in open_only["index.md"]


def test_a_wiki_with_no_page_and_an_unknown_profile_are_refused():
    with pytest.raises(ValueError, match="no page"):
        okf.export_bundle(rag_wiki.Wiki(pages={}, concepts=[]), "fr")
    book = small_wiki({"alpha": "hr", "beta": "hr", "gamma": "hr"})
    with pytest.raises(ValueError, match="no page"):
        okf.export_bundle(book, "fr", "no_hr")
    assert opened(okf.export_bundle(book, "fr", "all", built_at=WHEN))
    with pytest.raises(ValueError, match="profile"):
        okf.export_bundle(small_wiki(), "fr", "hr")  # type: ignore[arg-type]


def test_the_export_is_pure_and_the_same_for_the_same_input(tmp_path, monkeypatch):
    book = small_wiki()
    monkeypatch.chdir(tmp_path)
    first = okf.export_bundle(book, "fr", built_at=WHEN)
    assert okf.export_bundle(book, "fr", built_at=WHEN) == first
    assert list(tmp_path.iterdir()) == []
    info = zipfile.ZipFile(io.BytesIO(first)).infolist()
    assert [i.filename for i in info] == sorted(i.filename for i in info)
    assert all(i.date_time[0] == 2026 for i in info)


@pytest.mark.parametrize("lang", LANGS)
def test_the_index_and_the_log_speak_the_language_of_the_session(lang):
    files = opened(okf.export_bundle(exemplia(lang), lang, built_at=WHEN))
    check_bundle(files)
    # The button's export (no HR page) of Exemplia: every link left resolves in the bundle.
    assert "source/grille-remunerations.md" not in files
    assert all(target in files for _, target in resolved_links(files))
    heading = {"fr": "# Pages des sources", "en": "# Source pages", "de": "# Quellenseiten"}[lang]
    assert heading in files["index.md"]
    log_title = {"fr": "Journal des modifications", "en": "Change log", "de": "Änderungsprotokoll"}
    assert files["log.md"].startswith(f"# {log_title[lang]}\n\n## 2026-12-21\n* **Creation**: ")


def test_a_bracket_in_a_title_does_not_break_the_markdown_link():
    book = wiki_of(page("concept/a", "A [x]", "Voir [[concept/b]]."), page("concept/b", "B [y] z"))
    files = opened(okf.export_bundle(book, "fr", built_at=WHEN))
    assert "[B (y) z](b.md)" in files["concept/a.md"]
    assert "* [A (x)](concept/a.md) - Une synthèse." in files["index.md"]


# ---------- the route and the button (criteria 1 and 4) ----------


@pytest.fixture
def session(tmp_path):
    from test_rag import build

    path = tmp_path / "rag_index.sqlite"
    build(path)
    opened_session = lab(path)
    yield opened_session
    opened_session.close()


def test_the_route_downloads_the_zip_of_the_small_corpus(session):
    client = client_for(session)
    answer = client.get("/api/rag_lab/wiki/okf")
    assert answer.status_code == 200
    assert answer.headers["content-type"] == "application/zip"
    assert (
        answer.headers["content-disposition"]
        == 'attachment; filename="harness-lab-wiki-okf-fr.zip"'
    )
    files = opened(answer.content)
    check_bundle(files)
    assert header_of(files["index.md"])["license"] == "Apache-2.0"
    assert set(files) >= {"index.md", "log.md", "source/teletravail.md"}
    assert client.get("/api/rag_lab/wiki/okf?profile=root").status_code == 422
    assert client.get("/api/rag_lab/wiki/okf?profile=hr").status_code == 422  # the old name


def test_the_route_leaves_out_the_hr_pages_unless_asked_for_all(session):
    content = session._rag_content
    docs = [
        d.model_copy(update={"audience": "hr"}) if d.id == "teletravail" else d
        for d in content.documents
    ]
    session._rag_content = content.model_copy(update={"documents": docs})
    client = client_for(session)
    default = opened(client.get("/api/rag_lab/wiki/okf").content)
    no_hr = opened(client.get("/api/rag_lab/wiki/okf?profile=no_hr").content)
    everything = opened(client.get("/api/rag_lab/wiki/okf?profile=all").content)
    assert "source/teletravail.md" not in default and "source/mots-de-passe.md" in default
    assert set(no_hr) == set(default)
    assert "source/teletravail.md" in everything and set(default) < set(everything)
    assert session._rag_lab_contexts()["wiki"]["okf_blocked_text"] is None


def test_a_wiki_of_hr_pages_only_says_the_export_leaves_them_out(session):
    content = session._rag_content
    docs = [d.model_copy(update={"audience": "hr"}) for d in content.documents]
    session._rag_content = content.model_copy(update={"documents": docs})
    reason = session._rag_lab_contexts()["wiki"]["okf_blocked_text"]
    assert reason and "réservés aux RH" in reason and "aucune page" not in reason
    client = client_for(session)
    answer = client.get("/api/rag_lab/wiki/okf")
    assert answer.status_code == 409 and answer.json()["detail"] == reason
    assert client.get("/api/rag_lab/wiki/okf?profile=all").status_code == 200


def test_the_learners_own_text_leaves_the_license_out(session):
    copy = workcopy.WorkCopy(appended={session._rag_content.documents[0].id: ["Un ajout."]})
    workcopy.save(copy, "fr")
    files = opened(client_for(session).get("/api/rag_lab/wiki/okf").content)
    assert "license" not in header_of(files["index.md"])


def test_an_empty_wiki_says_why_the_export_is_not_possible(session):
    ids = [d.id for d in session._rag_content.documents]
    workcopy.save(workcopy.WorkCopy(deleted=ids), "fr")
    card = session._rag_lab_contexts()["wiki"]
    reason = card["okf_blocked_text"]
    assert reason and "aucune page à exporter" in reason
    client = client_for(session)
    answer = client.get("/api/rag_lab/wiki/okf")
    assert answer.status_code == 409 and answer.json()["detail"] == reason
    with pytest.raises(SendRefused):
        session.export_rag_lab_wiki_okf()


def test_a_wiki_with_pages_has_no_blocked_reason(session):
    assert session._rag_lab_contexts()["wiki"]["okf_blocked_text"] is None


def test_the_button_and_its_reason_are_in_the_wiki_card():
    static = config.repo_root() / "src" / "harness_lab" / "web" / "static" / "rag-wiki.js"
    code = static.read_text(encoding="utf-8")
    assert 'okf.id = "rag-wiki-okf"' in code and "/api/rag_lab/wiki/okf" in code
    assert "okf_blocked_text" in code and "okf.disabled = Boolean(info.okf_blocked_text)" in code


# ---------- the sheet (criterion 4) ----------


@pytest.mark.parametrize("lang", LANGS)
def test_the_sheet_explains_okf_its_purpose_agents_md_and_the_wiki_links(lang):
    sheet = rag_lab.load_lab_content(lang).wiki_okf
    assert "OKF" in sheet.what_text and "Markdown" in sheet.what_text
    assert "AGENTS.md" in sheet.agents_text
    assert "[[" in sheet.links_text and "OKF" in sheet.links_text
    assert "0.3" in sheet.sources_text and "2026" in sheet.sources_text
    for text in (sheet.what_text, sheet.why_text, sheet.agents_text, sheet.links_text):
        assert not re.search(r"\b(okf\.py|export_bundle|rag_lab|wiki_source|wiki_concept)\b", text)
    assert [s.url for s in sheet.sources] == [
        "https://github.com/open-knowledge-format/open-knowledge-format",
        "https://agents.md/",
    ]
    assert sheet.button_text and sheet.hint_text and sheet.failed_text


def test_the_sheet_is_really_translated():
    texts = {lang: rag_lab.load_lab_content(lang).wiki_okf for lang in LANGS}
    for field in (
        "what_text",
        "why_text",
        "agents_text",
        "links_text",
        "button_text",
        "title_text",
    ):
        values = {getattr(texts[lang], field) for lang in LANGS}
        assert len(values) == 3, field


def test_every_url_of_the_sheet_is_in_the_sources_of_the_spec():
    if not SPEC.exists():
        pytest.skip("dossier de specs absent")
    known = set(re.findall(r"\((https://[^)]+)\)", SPEC.read_text(encoding="utf-8")))
    for lang in LANGS:
        for source in rag_lab.load_lab_content(lang).wiki_okf.sources:
            assert source.url in known, (lang, source.url)


def test_the_okf_messages_exist_in_the_three_languages():
    from harness_lab.messages import msg

    for lang in LANGS:
        assert "{" not in msg("rag_lab.okf.description", lang, pages=3)
        assert msg("rag_lab.okf.log_entry", lang, pages=3, version="1.2.3").count("3") >= 1
        assert msg("session.rag_lab.okf_empty", lang)
        assert msg("session.rag_lab.okf_only_hr", lang)
