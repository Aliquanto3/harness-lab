"""Lot H (H3, I-04 and I-05): the end-of-module quizzes and the « Que va-t-il se passer ? »
predictions (`content/quiz.yaml` and its translations, `GET /api/quiz`, `quiz.js`)."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import yaml
from fake_engine import FakeEngine, booted_session
from test_bricks import _client

from harness_lab import config, quiz
from harness_lab.trace.journal import get_journal

CONTENT = config.content_dir()
STATIC = config.repo_root() / "src" / "harness_lab" / "web" / "static"
LANGS = config.LANGUAGES


@pytest.fixture(autouse=True)
def _fresh_content_caches():
    config.clear_content_caches()
    yield
    config.clear_content_caches()


def _scenarios() -> dict:
    return yaml.safe_load((CONTENT / "scenarios.yaml").read_text(encoding="utf-8"))


def test_every_module_of_the_programme_has_two_or_three_questions():
    modules = _scenarios()["program"]
    for lang in LANGS:
        content = quiz.load_quiz(lang)
        assert list(content.modules) == [f"m{i}" for i in range(1, len(modules) + 1)], lang
        assert len(modules) == 11
        for key, questions in content.modules.items():
            assert 2 <= len(questions) <= 3, (lang, key)


def test_each_question_has_one_right_option_and_a_one_sentence_explanation():
    for lang in LANGS:
        for key, questions in quiz.load_quiz(lang).modules.items():
            for n, q in enumerate(questions):
                where = (lang, key, n)
                assert 2 <= len(q.options_text) <= 4, where
                assert 1 <= q.answer <= len(q.options_text), where
                assert len(set(q.options_text)) == len(q.options_text), where
                # One sentence: a single final stop, none inside.
                assert q.explanation_text.strip().endswith((".", "!")), where
                assert not re.search(r"[.!?] [A-ZÀ-ÖÉ]", q.explanation_text), where


def test_a_question_with_two_right_options_or_none_is_refused(tmp_path: Path):
    bad = {
        "question_text": "Q ?",
        "options_text": ["a", "b"],
        "answer": 3,
        "explanation_text": "E.",
    }
    with pytest.raises(ValueError, match="number"):
        quiz.Question.model_validate(bad)
    same = {**bad, "answer": 1, "options_text": ["a", "a"]}
    with pytest.raises(ValueError, match="same thing"):
        quiz.Question.model_validate(same)
    one = {**bad, "answer": 1, "options_text": ["a"]}
    with pytest.raises(ValueError):
        quiz.Question.model_validate(one)


def test_a_module_with_one_question_is_refused():
    one = {
        "question_text": "Q ?",
        "options_text": ["a", "b"],
        "answer": 1,
        "explanation_text": "E.",
    }
    with pytest.raises(ValueError, match="two or three"):
        quiz.QuizContent.model_validate({"modules": {"m1": [one]}})
    with pytest.raises(ValueError, match="m3"):
        quiz.QuizContent.model_validate({"modules": {"first": [one, one]}})


def test_every_prediction_points_at_an_existing_scenario_and_prompt():
    data = _scenarios()
    in_programme = {s for m in data["program"] for s in m["scenarios"]}
    for lang in LANGS:
        predictions = quiz.load_quiz(lang).predictions
        assert 4 <= len(predictions) <= 6, lang
        for p in predictions:
            scenario = data["scenarios"][p.scenario]
            assert p.scenario in in_programme, (lang, p.scenario)
            assert p.prompt < len(scenario["prompts"]), (lang, p.scenario, p.prompt)
            if p.brick_off:
                assert p.brick_off in data["scenarios"][p.scenario]["bricks"], (lang, p.scenario)
            if p.requires and p.requires.startswith("hook_on:"):
                # Review H3: the hook the right answer needs is ticked at the launch.
                assert p.requires.removeprefix("hook_on:") in scenario.get("hooks", []), lang
            if p.requires == "trio_broken":
                assert scenario.get("show_trifecta"), (lang, p.scenario)
            assert 2 <= len(p.options_text) <= 4 and 1 <= p.answer <= len(p.options_text)


def test_a_prediction_whose_answer_needs_a_state_names_it():
    # Review H3: the hook's and the trio's questions are true only in their state.
    by_scenario = {p.scenario: p for p in quiz.load_quiz("fr").predictions}
    assert by_scenario["hooks"].requires == "hook_on:h1"
    assert by_scenario["lethal_trio"].requires == "trio_broken"
    base = by_scenario["hooks"].model_dump()
    with pytest.raises(ValueError):
        quiz.Prediction.model_validate({**base, "requires": "anything"})


def test_translations_keep_the_same_structure_answers_and_targets():
    french = quiz.load_quiz("fr")
    for lang in ("en", "de"):
        other = quiz.load_quiz(lang)
        assert config.content_file("quiz.yaml", lang) == CONTENT / "i18n" / lang / "quiz.yaml"
        assert list(other.modules) == list(french.modules)
        for key, questions in french.modules.items():
            assert [(len(q.options_text), q.answer) for q in other.modules[key]] == [
                (len(q.options_text), q.answer) for q in questions
            ], (lang, key)
            for q, translated in zip(questions, other.modules[key], strict=True):
                assert translated.question_text != q.question_text, (lang, key)
                assert translated.explanation_text != q.explanation_text, (lang, key)
        assert [
            (p.scenario, p.prompt, p.brick_off, p.requires, p.answer, len(p.options_text))
            for p in other.predictions
        ] == [
            (p.scenario, p.prompt, p.brick_off, p.requires, p.answer, len(p.options_text))
            for p in french.predictions
        ]
        for p, translated in zip(french.predictions, other.predictions, strict=True):
            assert translated.question_text != p.question_text
            assert translated.happened_text != p.happened_text


def test_load_quiz_names_the_file_when_it_is_invalid(tmp_path: Path, monkeypatch):
    (tmp_path / "quiz.yaml").write_text("modules: {m1: []}\n", encoding="utf-8")
    monkeypatch.setattr(config, "content_dir", lambda: tmp_path)
    with pytest.raises(quiz.QuizError, match=r"quiz\.yaml"):
        quiz.load_quiz("fr")


def test_an_invalid_translation_gives_french(tmp_path: Path, monkeypatch):
    (tmp_path / "i18n" / "en").mkdir(parents=True)
    (tmp_path / "quiz.yaml").write_text(
        (CONTENT / "quiz.yaml").read_text(encoding="utf-8"), encoding="utf-8"
    )
    (tmp_path / "i18n" / "en" / "quiz.yaml").write_text("modules: {}\nbad: 1\n", encoding="utf-8")
    monkeypatch.setattr(config, "content_dir", lambda: tmp_path)
    body = quiz.payload("en")
    assert body["language"] == "fr"
    assert len(body["modules"]) == 11


def test_the_endpoint_serves_the_session_language_without_touching_the_session():
    session = booted_session(FakeEngine())
    client = _client(session)
    mark = get_journal().last_seq()
    body = client.get("/api/quiz").json()
    assert body["language"] == "fr"
    assert len(body["modules"]) == 11 and len(body["predictions"]) == 5
    first = body["modules"]["m1"][0]
    assert set(first) == {"question_text", "options_text", "answer", "explanation_text"}
    assert set(body["predictions"][0]) == {
        "question_text",
        "options_text",
        "answer",
        "scenario",
        "prompt",
        "brick_off",
        "requires",
        "happened_text",
    }
    assert get_journal().events_since(mark) == []  # nothing emitted: no state, no journal


def test_nothing_is_written_to_disk_by_the_page_code():
    """The answers live in the page's memory: no storage API, no request carrying them."""
    source = (STATIC / "quiz.js").read_text(encoding="utf-8")
    code = re.sub(r"//.*", "", source)
    for forbidden in (
        "localStorage",
        "sessionStorage",
        "document.cookie",
        "indexedDB",
        "POST",
        "sendBeacon",
    ):
        assert forbidden not in code, forbidden
    assert code.count("fetch(") == 1  # only `GET /api/quiz`
    app = (STATIC / "app.js").read_text(encoding="utf-8")
    # The prediction travels to no intention: `/api/intentions/send` gets the message, and the
    # server and address of the MCP resources joined to it (S35), nothing else.
    assert "const joined = attachments.map(({ server, uri }) => ({ server, uri }));" in app
    composer = (
        'postIntention("/api/intentions/send", '
        "{ message, ...(joined.length ? { attachments: joined } : {}) });"
    )
    assert app.count(composer) == 1
    sends = re.findall(r'postIntention\("/api/intentions/send".*', app)
    assert sends and not [line for line in sends if "predict" in line.lower()]
    assert "settings.json" not in source


def test_reading_the_quiz_leaves_the_data_folder_unchanged():
    client = _client(booted_session(FakeEngine()))
    data = config.data_dir()
    before = (
        sorted(p.relative_to(data).as_posix() for p in data.rglob("*")) if data.exists() else []
    )
    assert client.get("/api/quiz").status_code == 200
    after = sorted(p.relative_to(data).as_posix() for p in data.rglob("*")) if data.exists() else []
    assert after == before
