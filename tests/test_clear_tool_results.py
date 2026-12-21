"""Spec v2-agents P6: compaction by tiers.

The first tier, `clear_tool_results` (the old tool results replaced by a marker, no model
call), alone then through the session: « Compacter ▾ », the automatic option of the short
memory at `[context] clear_ratio`, the cache cause of the next call. Then the summary written
in four sections, in each language. On `FakeEngine` (one token per byte), no model loaded.
"""

from __future__ import annotations

from typing import NamedTuple

import pytest
from fake_engine import FakeEngine, booted_session
from test_bricks import HEADERS, _client
from test_tools import QWEN, call

from harness_lab import config
from harness_lab.messages import msg
from harness_lab.session import compaction
from harness_lab.session.app_session import AUTO_CLEAR, SendRefused
from harness_lab.trace.catalog import PAYLOAD_MODELS
from harness_lab.trace.journal import get_journal

MARKER = "[résultat retiré : {tokens} tokens]"
NOTES = "notes_reunion.txt"


class Ex(NamedTuple):
    turn_id: str
    steps: tuple = ()
    summary: bool = False


def by_char(text: str) -> int:
    return len(text)


def result(content: str, **extra) -> dict:
    return {"role": "tool", "name": "read_file", "content": content, "component": "x"} | extra


# ---------- the pure function ----------


def test_old_results_are_replaced_by_their_marker_and_the_recent_ones_stay():
    asked = {"role": "assistant", "content": "", "tool_calls": [{"name": "read_file"}]}
    history = [
        Ex(f"t{i}", (asked, result("r" * (100 + i), compressed_from={"tokens_before": 9})))
        for i in range(5)
    ]
    cleared = compaction.clear_tool_results(history, 2, MARKER, by_char)

    assert cleared.results == 3
    assert cleared.tokens == 100 + 101 + 102
    marks = [MARKER.format(tokens=100 + i) for i in range(3)]
    assert cleared.saved == 303 - sum(len(m) for m in marks)
    for i, ex in enumerate(cleared.exchanges[:3]):
        assert ex.steps[0] is asked  # the call stays as it was
        assert ex.steps[1] == {
            "role": "tool",
            "name": "read_file",
            "content": marks[i],
            "component": "x",
            "cleared": 100 + i,
        }  # `compressed_from` leaves with the text it described
    assert list(cleared.exchanges[3:]) == history[3:]  # the 2 most recent, untouched
    assert history[0].steps[1]["content"] == "r" * 100  # the input is not modified


def test_documentations_skills_errors_too_short_and_cleared_results_stay():
    doc = result("d" * 200, kind="tool_catalog", stub="stub")
    skill = result("s" * 200, kind="skill_body")
    short = result("42")  # its marker would be longer than itself
    done = result("[résultat retiré : 80 tokens]", cleared=80)
    empty = result("")
    summary = Ex("t0", (result("z" * 300),), summary=True)
    history = [summary, Ex("t1", (doc, skill, short, done, empty)), Ex("t2"), Ex("t3")]

    cleared = compaction.clear_tool_results(history, 2, MARKER, by_char)

    assert (cleared.results, cleared.tokens, cleared.saved) == (0, 0, 0)
    assert list(cleared.exchanges) == history
    assert cleared.exchanges[1] is history[1]


@pytest.mark.parametrize("keep", [0, -1])
def test_keep_zero_or_less_still_keeps_the_last_exchange_whole(keep):
    history = [Ex("t0", (result("a" * 100),)), Ex("t1", (result("b" * 100),))]
    cleared = compaction.clear_tool_results(history, keep, MARKER, by_char)
    assert cleared.results == 1
    assert cleared.exchanges[1] is history[1]
    assert cleared.exchanges[0].steps[0]["content"] == MARKER.format(tokens=100)


def test_the_plan_of_the_first_tier():
    some = compaction.Cleared((), 3, 300, 240)
    none = compaction.Cleared((), 0, 0, 0)
    clear = compaction.CLEAR_TOOL_RESULTS
    assert compaction.clear_plan(some, 5, 2) == compaction.Plan(clear, True, 2, 3)
    assert compaction.clear_plan(none, 5, 2) == compaction.Plan(
        clear, False, 2, 0, "no_tool_results"
    )
    assert compaction.clear_plan(some, 2, 2) == compaction.Plan(clear, False, 2, 0, "too_few")
    assert compaction.clear_plan(none, 0, 2) == compaction.Plan(clear, False, 0, 0, "too_few")
    assert compaction.STRATEGIES == ("compaction", "sliding_window")  # the overflow's two
    assert compaction.ALL_STRATEGIES == ("compaction", "sliding_window", "clear_tool_results")


def test_the_ratio_setting_is_bounded():
    def ratio(value):
        return config.Config(values={"context": {"clear_ratio": value}}).clear_ratio

    assert config.Config(values={}).clear_ratio == 0.6
    assert ratio(0.7) == 0.7
    assert ratio(0.0) == 0.05 and ratio(2) == 0.95
    assert ratio("abc") == 0.6 and ratio(float("nan")) == 0.6


# ---------- the summary in sections ----------

TITLES = {"goal": "Objectif", "decisions": "Décisions", "facts": "Faits établis", "todo": "À faire"}


def test_a_summary_with_its_four_titles_stays_as_written():
    text = "## Objectif\nA\n## Décisions\nB\n## Faits établis\nC\n## À faire\nD"
    assert compaction.sectioned(f"  {text}\n", TITLES, "Rien.") == text


def test_a_summary_without_titles_goes_under_the_first_one():
    assert compaction.sectioned("Il est 9 h.", TITLES, "Rien.") == (
        "## Objectif\nIl est 9 h.\n## Décisions\nRien.\n## Faits établis\nRien.\n## À faire\nRien."
    )


def test_the_missing_titles_are_added_at_the_end_whatever_their_case():
    text = "## objectif\nA\n## À faire\nD"
    assert compaction.sectioned(text, TITLES, "Rien.") == (
        f"{text}\n## Décisions\nRien.\n## Faits établis\nRien."
    )


def test_a_title_counts_only_on_a_line_of_its_own():
    text = "Il reste à faire le point sur l'objectif et les décisions."
    assert compaction.sectioned(text, TITLES, "Rien.") == (
        f"## Objectif\n{text}\n## Décisions\nRien.\n## Faits établis\nRien.\n## À faire\nRien."
    )
    bold = "**Objectif :**\nA\n### Décisions\nB\nFaits établis:\nC\n## À faire\nD"
    assert compaction.sectioned(bold, TITLES, "Rien.") == bold


@pytest.mark.parametrize("lang", ["fr", "en", "de"])
def test_the_prompt_asks_for_the_four_titles_of_its_language(lang):
    prompt = config.content_file("prompts/compaction.md", lang).read_text(encoding="utf-8")
    titles = [msg(f"session.compaction.sections.{k}", lang) for k in compaction.SECTIONS]
    assert len(set(titles)) == 4
    for title in titles:
        assert f"## {title}" in prompt
    assert msg("session.compaction.sections.empty", lang) in prompt


# ---------- the session ----------

VALUES = {"context": {"compaction_keep": 2}}


def session_with_results(turns: int = 5, values: dict | None = None, lang: str = "fr"):
    """`turns` exchanges, each with one `read_file` of the meeting notes."""
    outputs = []
    for i in range(turns):
        outputs += [call("read_file", path=NOTES), f"Réponse {i}."]
    engine = FakeEngine(outputs=outputs + ["Fini."], template=QWEN.decode(), architecture="qwen35")
    merged = config._deep_merge({"language": lang} | VALUES, values or {})
    session = booted_session(engine, window=8192, values=merged)
    session.set_brick("tools", True)
    session.set_brick("short_memory", True)
    session.join()
    for i in range(turns):
        session.send(f"Lis les notes, question {i}.")
        session.join()
    return engine, session


def since(mark: int, kind: str) -> list:
    return [e for e in get_journal().events_since(mark) if e.kind == kind]


def tool_contents(session) -> list[str]:
    return [s["content"] for ex in session._history for s in ex.steps if s.get("role") == "tool"]


def test_clearing_from_the_menu_calls_no_model_and_the_next_call_reads_again():
    _, session = session_with_results()
    try:
        before = tool_contents(session)
        expected = session._cleared(list(session._history))
        (state,) = [e.payload for e in since(0, "compaction_state")][-1:]
        choice = {c["strategy"]: c for c in state["choices"]}["clear_tool_results"]
        assert choice == {
            "strategy": "clear_tool_results",
            "available": True,
            "count": 3,
            "kept": 2,
            "detail_text": (
                "retirer les 3 anciens résultats d'outils (aucun appel au modèle ; "
                f"≈ {expected.saved} tokens libérés)"
            ),
            "reason_text": None,
            "saved_tokens": expected.saved,
        }
        PAYLOAD_MODELS["compaction_state"].model_validate(state)

        mark = get_journal().last_seq()
        session.compact("clear_tool_results")
        session.join()
        session.join()  # the preview and « Compacter ▾ » follow on the worker

        assert not since(mark, "model_call_started") and not since(mark, "turn_started")
        (done,) = since(mark, "history_compacted")
        assert done.turn_id is None and done.actor == "harness"
        p = done.payload
        assert p["strategy"] == "clear_tool_results" and p["removed_turn_ids"] == []
        assert p["summary_text"] is None
        assert p["after_tokens"] < p["before_tokens"]
        assert p["message_text"] == (
            f"3 anciens résultats d'outils retirés (≈ {expected.saved} tokens libérés)"
        )
        PAYLOAD_MODELS["history_compacted"].model_validate(p)
        after = tool_contents(session)
        assert len(session._history) == 5
        tokens = [config.estimate_tokens(t, session.cfg.chars_per_token) for t in before[:3]]
        assert after[:3] == [f"[résultat retiré : {n} tokens]" for n in tokens]
        assert after[3:] == before[3:]
        assert session._last is None and session.state == "idle"
        last = {c["strategy"]: c for c in since(mark, "compaction_state")[-1].payload["choices"]}
        assert last["clear_tool_results"]["available"] is False  # nothing left to clear

        mark = get_journal().last_seq()
        session.send("Et maintenant ?")
        session.join()
        (reread,) = [e.payload for e in since(mark, "prefix_not_reused")]
        assert reread["cause"] == "clear_tool_results"
        assert reread["message_text"].startswith("Les anciens résultats d'outils ont été retirés")
        rendered = since(mark, "context_rendered")[0].payload
        text = "".join(s["text"] for s in rendered["segments"])
        assert len(set(after[:3])) == 1  # the same file read thrice: the same marker
        assert text.count(after[0]) == 3 and text.count(before[0]) == 2  # 2 kept whole
        assert rendered["clear_ratio"] == 0.6 and rendered["near_limit_ratio"] == 0.8
        assert rendered["gauge_tier"] == "none"  # P7: the cleared history weighs about 59 %
    finally:
        session.close()


def test_without_old_results_clearing_is_refused_with_its_reason():
    _, session = session_with_results(turns=2)
    try:
        with pytest.raises(SendRefused) as refused:
            session.compact("clear_tool_results")
        assert refused.value.reason_text.key == "session.overflow.choices.unavailable.too_few"
        with pytest.raises(SendRefused) as stale:  # no overflow card offers it
            session.compact("clear_tool_results", "t2")
        assert stale.value.reason_text.key == "session.refused.compact_stale"
    finally:
        session.close()


def option(mark: int = 0) -> dict:
    bricks = since(mark, "bricks_changed")[-1].payload["bricks"]
    (memory,) = [b for b in bricks if b["id"] == "short_memory"]
    return memory["options"]


def test_the_option_is_unticked_by_default_and_set_by_its_route():
    _, session = session_with_results(turns=0)
    try:
        assert option() == [
            {
                "id": AUTO_CLEAR,
                "label_text": "Retirer automatiquement les anciens résultats d'outils à 60 %",
                "enabled": False,
                "hosting_text": "Local",
                "network": False,
            }
        ]
        client = _client(session)
        answer = client.post("/api/intentions/auto_clear", json={"enabled": True}, headers=HEADERS)
        assert answer.status_code == 200 and answer.json() == {"accepted": True}
        assert option()[0]["enabled"] is True and session._auto_clear
        session.reset()
        session.join()
        assert session._auto_clear is False and option()[0]["enabled"] is False
    finally:
        session.close()


@pytest.mark.parametrize(
    ("ticked", "ratio", "clears"),
    [(True, 0.05, True), (False, 0.05, False), (True, 0.95, False)],
)
def test_the_automatic_clearing_runs_before_the_first_call_only_when_ticked(ticked, ratio, clears):
    _, session = session_with_results(values={"context": {"clear_ratio": ratio}})
    try:
        session.set_auto_clear(ticked)
        before = tool_contents(session)
        preview = session._preview_payload()
        percent = round(preview["used"] / preview["usable"] * 100)
        mark = get_journal().last_seq()
        session.send("Et maintenant ?")
        session.join()

        compacted = since(mark, "history_compacted")
        if not clears:
            assert not compacted and tool_contents(session)[:5] == before
            assert all(
                e.payload["cause"] != "clear_tool_results" for e in since(mark, "prefix_not_reused")
            )
            return
        (done,) = compacted
        (started,) = since(mark, "turn_started")
        first_call = since(mark, "model_call_started")[0]
        assert done.turn_id == started.turn_id and done.seq < first_call.seq
        assert done.payload["message_text"].endswith(
            f" · retrait automatique : la jauge était à {percent} %, seuil 5 %"
        )
        assert done.payload["before_tokens"] == preview["used"]
        assert (
            tool_contents(session)[3:5] == before[3:5] and tool_contents(session)[:3] != before[:3]
        )
        assert since(mark, "prefix_not_reused")[0].payload["cause"] == "clear_tool_results"
        assert session._last is not None  # the turn keeps its replay
        assert [e.payload["status"] for e in since(mark, "turn_ended")] == ["completed"]
    finally:
        session.close()


def test_the_automatic_clearing_needs_the_short_memory():
    _, session = session_with_results(values={"context": {"clear_ratio": 0.05}})
    try:
        session.set_auto_clear(True)
        session.set_brick("short_memory", False)
        mark = get_journal().last_seq()
        session.send("Et maintenant ?")
        session.join()
        assert not since(mark, "history_compacted")
    finally:
        session.close()


@pytest.mark.parametrize("lang", ["fr", "en", "de"])
def test_the_summary_comes_back_with_the_four_titles_of_the_session_language(lang):
    engine = FakeEngine(outputs=["ok", "ok", "ok", "Il est 9 h."])
    session = booted_session(engine, window=4096, values={"language": lang})
    try:
        session.set_brick("short_memory", True)
        session.join()
        for i in range(3):
            session.send(f"Message {i}")
            session.join()
        mark = get_journal().last_seq()
        session.compact("compaction")
        session.join()
        session.join()
        (done,) = [e.payload for e in since(mark, "history_compacted")]
        titles = [msg(f"session.compaction.sections.{k}", lang) for k in compaction.SECTIONS]
        empty = msg("session.compaction.sections.empty", lang)
        assert done["summary_text"] == "\n".join(
            [f"## {titles[0]}\nIl est 9 h."] + [f"## {t}\n{empty}" for t in titles[1:]]
        )
        assert session._history[0].text == done["summary_text"]
    finally:
        session.close()


def test_a_summary_cut_at_its_bound_is_never_sectioned_nor_kept():
    """A summary stopped at `compaction_max_tokens` (64, one token per character) comes back
    without text (`_ModelOutput("limit")`): the compaction fails, the history stays, so no
    section can be filled with « Rien à signaler » under a cut summary."""
    long = "## Objectif\n" + "x" * 200
    engine = FakeEngine(outputs=["ok", "ok", "ok", long])
    values = {"context": {"compaction_max_tokens": 64}}
    session = booted_session(engine, window=4096, values=values)
    try:
        session.set_brick("short_memory", True)
        session.join()
        for i in range(3):
            session.send(f"Message {i}")
            session.join()
        mark = get_journal().last_seq()
        session.compact("compaction")
        session.join()
        session.join()
        assert not since(mark, "history_compacted")
        assert [e.payload["status"] for e in since(mark, "turn_ended")] == ["limit"]
        assert [ex.turn_id for ex in session._history] == ["t1", "t2", "t3"]
        assert not any(ex.summary for ex in session._history)
    finally:
        session.close()


@pytest.mark.parametrize("how", ["scenario", "undo"])
def test_a_scenario_unticks_the_option_and_undoing_a_reset_ticks_it_again(how):
    _, session = session_with_results(turns=0)
    try:
        session.set_auto_clear(True)
        if how == "scenario":
            session.launch_scenario("short_memory")
            session.join()
            assert session._auto_clear is False and option()[0]["enabled"] is False
            return
        assert session.reset()
        session.join()
        assert session._auto_clear is False
        session.undo_erase()
        session.join()
        assert session._auto_clear is True and option()[0]["enabled"] is True
    finally:
        session.close()


@pytest.mark.parametrize(
    ("used", "tier"), [(500, "none"), (600, "clear"), (799, "clear"), (800, "near"), (950, "near")]
)
def test_the_gauge_says_its_tier_at_the_two_ratios(used, tier):
    """P7: below 60 % nothing, from 60 % the first tier, from 80 % the second (the page
    only displays what the session says)."""
    from harness_lab.context import window
    from harness_lab.context.segments import Segment, SegmentKind, SegmentLabels

    labels = SegmentLabels(kinds={k: k.value for k in SegmentKind}, groups={})
    seg = Segment(id="s", kind=SegmentKind.USER_MESSAGE, text="x", tokens=used)
    payload = window.gauge(
        [seg], window=1000, reserve=0, near_limit_ratio=0.8, labels=labels, clear_ratio=0.6
    )
    assert payload["gauge_tier"] == tier
    older = window.gauge([seg], window=1000, reserve=0, near_limit_ratio=0.8, labels=labels)
    assert "gauge_tier" not in older


@pytest.mark.parametrize(("window_size", "reserve"), [(0, 0), (1000, 1000), (1000, 1200)])
def test_a_gauge_with_no_usable_room_stands_at_its_second_tier(window_size, reserve):
    """P7: no usable room (an empty window, or a reserve as large as it): the second tier,
    as `near_limit` says, never the first."""
    from harness_lab.context import window
    from harness_lab.context.segments import Segment, SegmentKind, SegmentLabels

    labels = SegmentLabels(kinds={k: k.value for k in SegmentKind}, groups={})
    seg = Segment(id="s", kind=SegmentKind.USER_MESSAGE, text="x", tokens=1)
    payload = window.gauge(
        [seg],
        window=window_size,
        reserve=reserve,
        near_limit_ratio=0.8,
        labels=labels,
        clear_ratio=0.6,
    )
    assert payload["gauge_tier"] == "near" and payload["near_limit"] is True
