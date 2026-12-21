"""L1 (spec v2-agents): the shared contracts of lots L, M and P in the event catalog.

The new kinds are strict (an unknown field or a value outside its Literal is refused); the
fields added to existing kinds are optional, so a journal written before these lots still
validates.
"""

from __future__ import annotations

import copy

import pytest
from fake_engine import FakeEngine, booted_session
from pydantic import ValidationError
from test_tools import QWEN, call
from test_turn import _run

from harness_lab.trace.catalog import (
    PAYLOAD_MODELS,
    BrickOption,
    BrickState,
    CompactionChoice,
    ContextWindowPayload,
    HistoryCompactedPayload,
    HookDecidedPayload,
    RouteDecidedPayload,
    SubagentEndedPayload,
    SubagentStartedPayload,
    TargetChoice,
    TeamEndedPayload,
    TeamMessagePayload,
    TeamStartedPayload,
    TodoUpdatedPayload,
)
from harness_lab.trace.journal import get_journal

LOCAL = {"id": "qwen", "label": "Qwen 3.5 0.8B", "hosting": "local"}
CLOUD = {"id": "haiku", "label": "Claude Haiku", "hosting": "network", "kind": "cloud"}

FULL = {
    "route_decided": {
        "tier": "classifier",
        "author": "rule",
        "labels": ["light", "strong"],
        "verdict": "light",
        "probability": 0.42,
        "threshold": 0.6,
        "below": True,
        "note": "sous le seuil",
        "rule_text": "Moins de 40 mots : modèle léger.",
        "chosen": LOCAL,
        "alternative": CLOUD,
        "alternative_cost_usd": 0.0012,
        "decision_ms": 35,
        "decision_cost_usd": None,
        "phase_label": "Choix du modèle",
    },
    "team_started": {
        "team_id": "team1",
        "task": "Relire le README",
        "agents": [
            {"agent_id": "a1", "role_text": "Explorateur", "model": None},
            {"agent_id": "a2", "role_text": "Relecteur", "model": CLOUD},
        ],
        "max_rounds": 2,
        "phase_label": "Équipe au travail",
    },
    "team_message": {
        "team_id": "team1",
        "round": 1,
        "from_agent": "a1",
        "to_agent": "a2",
        "text": "Voici ce que j'ai trouvé.",
        "tokens": 12,
        "cut": False,
        "a2a": {"role": "agent", "parts": [{"text": "Voici"}]},
    },
    "team_ended": {
        "team_id": "team1",
        "status": "limit",
        "rounds": 2,
        "result": "Deux remarques.",
        "per_agent": [
            {
                "agent_id": "a1",
                "calls": 2,
                "input_tokens": 300,
                "output_tokens": 40,
                "cost_in_usd": None,
                "cost_out_usd": None,
            },
            {
                "agent_id": "a2",
                "calls": 1,
                "input_tokens": 120,
                "output_tokens": 30,
                "cost_in_usd": 0.0001,
                "cost_out_usd": 0.0002,
            },
        ],
        "duration_ms": 5400,
    },
    "todo_updated": {
        "items": [
            {"id": 1, "text": "Lire le fichier", "status": "done"},
            {"id": 2, "text": "Résumer", "status": "in_progress"},
            {"id": 3, "text": "Conclure", "status": "pending"},
        ]
    },
}

MODELS = {
    "route_decided": RouteDecidedPayload,
    "team_started": TeamStartedPayload,
    "team_message": TeamMessagePayload,
    "team_ended": TeamEndedPayload,
    "todo_updated": TodoUpdatedPayload,
}


def test_the_new_kinds_are_registered_with_their_model():
    assert {k: PAYLOAD_MODELS[k] for k in MODELS} == MODELS


@pytest.mark.parametrize("kind", sorted(FULL))
def test_a_complete_payload_of_each_new_kind_passes_and_round_trips(kind):
    payload = PAYLOAD_MODELS[kind].model_validate(FULL[kind])
    assert payload.model_dump(exclude_unset=True) == FULL[kind]


@pytest.mark.parametrize("kind", sorted(FULL))
def test_an_unknown_field_is_refused(kind):
    with pytest.raises(ValidationError, match="extra_forbidden"):
        PAYLOAD_MODELS[kind].model_validate({**FULL[kind], "surprise": 1})


@pytest.mark.parametrize(
    ("kind", "path", "value"),
    [
        ("route_decided", ("tier",), "oracle"),
        ("route_decided", ("author",), "human"),
        ("team_ended", ("status",), "overflow"),  # a sub-agent's status, not a team's
        ("todo_updated", ("items", 0, "status"), "blocked"),
    ],
)
def test_a_value_outside_its_literal_is_refused(kind, path, value):
    data = copy.deepcopy(FULL[kind])
    target = data
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = value
    with pytest.raises(ValidationError, match="literal_error"):
        PAYLOAD_MODELS[kind].model_validate(data)


@pytest.mark.parametrize(
    ("kind", "nested"),
    [
        ("team_started", ("agents", 0)),
        ("team_ended", ("per_agent", 1)),
        ("todo_updated", ("items", 2)),
    ],
)
def test_an_unknown_field_in_a_nested_item_is_refused(kind, nested):
    key, i = nested
    items = [dict(x) for x in FULL[kind][key]]
    items[i]["extra"] = True
    with pytest.raises(ValidationError, match="extra_forbidden"):
        PAYLOAD_MODELS[kind].model_validate({**FULL[kind], key: items})


def test_route_decided_optional_fields_default_to_none():
    required = {
        k: FULL["route_decided"][k]
        for k in ("tier", "author", "labels", "verdict", "below", "rule_text", "chosen")
    } | {"decision_ms": 3, "phase_label": "Choix"}
    p = RouteDecidedPayload.model_validate(required)
    assert (p.probability, p.threshold, p.note, p.alternative) == (None, None, None, None)
    assert (p.alternative_cost_usd, p.decision_cost_usd) == (None, None)
    assert p.chosen.hosting == "local"
    with pytest.raises(ValidationError, match="missing"):
        RouteDecidedPayload.model_validate({k: v for k, v in required.items() if k != "chosen"})


def test_target_choice_is_strict_and_its_texts_optional():
    c = TargetChoice.model_validate(
        {
            "target_id": "cloud:haiku",
            "label_text": "Haiku",
            "hosting": "network",
            "available": False,
        }
    )
    assert (c.reason_text, c.price_text) == (None, None)
    with pytest.raises(ValidationError, match="literal_error"):
        TargetChoice.model_validate({**c.model_dump(), "hosting": "cloud"})
    with pytest.raises(ValidationError, match="extra_forbidden"):
        TargetChoice.model_validate({**c.model_dump(), "price": 1})


# ---------- old journals: the fields added to existing kinds are optional ----------

OLD_BRICK = {
    "id": "subagent",
    "label_text": "Sous-agent",
    "category": "harness",
    "category_text": "Harnais",
    "hosting_text": "Local",
    "explanation_text": ["Délègue une tâche."],
    "wanted": False,
    "available": True,
    "pending": False,
}
OLD_WINDOW = {
    "segments": [],
    "window": 4096,
    "reserve": 512,
    "usable": 3584,
    "used": 100,
    "percent": 2.8,
    "near_limit": False,
    "near_limit_ratio": 0.8,
    "overflow": False,
    "breakdown": [],
}


def test_old_payloads_of_the_widened_kinds_still_validate_with_defaults():
    sub = SubagentStartedPayload.model_validate(
        {"task": "Lire", "tools": ["read_file"], "phase_label": "Sous-agent"}
    )
    assert (sub.model, sub.role_id, sub.role_text, sub.team_id) == (None, None, None, None)
    hook = HookDecidedPayload.model_validate(
        {
            "hook": "deny_rm",
            "point": "before_tool",
            "decision": "block",
            "detail_text": "refusé",
            "hook_text": "Garde",
            "point_text": "Avant l'outil",
        }
    )
    assert (hook.rule_id, hook.rule_text) == (None, None)
    assert ContextWindowPayload.model_validate(OLD_WINDOW).clear_ratio is None
    brick = BrickState.model_validate(OLD_BRICK)
    assert (brick.target_choices, brick.target_id) == (None, None)
    for strategy in ("compaction", "sliding_window"):
        CompactionChoice.model_validate(
            {"strategy": strategy, "available": True, "count": 1, "detail_text": "x"}
        )


def test_the_widened_kinds_take_their_new_values():
    sub = SubagentStartedPayload.model_validate(
        {
            "task": "Relire",
            "tools": [],
            "phase_label": "Sous-agent",
            "model": CLOUD,
            "role_id": "reviewer",
            "role_text": "Relecteur",
            "team_id": "team1",
        }
    )
    assert sub.model.kind == "cloud" and sub.role_id == "reviewer" and sub.team_id == "team1"
    assert (
        ContextWindowPayload.model_validate({**OLD_WINDOW, "clear_ratio": 0.6}).clear_ratio == 0.6
    )
    brick = BrickState.model_validate(
        {
            **OLD_BRICK,
            "target_choices": [
                {
                    "target_id": "active",
                    "label_text": "Modèle actif",
                    "hosting": "local",
                    "available": True,
                }
            ],
            "target_id": "active",
        }
    )
    assert brick.target_choices[0].target_id == "active" and brick.target_id == "active"
    choice = CompactionChoice.model_validate(
        {"strategy": "clear_tool_results", "available": True, "count": 3, "detail_text": "x"}
    )
    assert choice.strategy == "clear_tool_results"
    done = HistoryCompactedPayload.model_validate(
        {
            "strategy": "clear_tool_results",
            "removed_turn_ids": [],
            "before_tokens": 900,
            "after_tokens": 400,
            "message_text": "Anciens résultats d'outils retirés.",
        }
    )
    assert done.summary_text is None
    with pytest.raises(ValidationError, match="literal_error"):
        CompactionChoice.model_validate({**choice.model_dump(), "strategy": "forget_all"})


# The fields L1 adds whose names no older payload uses: stripping them anywhere in a payload
# gives back what a journal held before these lots, even once their emitters exist.
L1_ONLY_FIELDS = {
    "clear_ratio",
    "gauge_tier",
    "target_choices",
    "target_id",
    "target_ids",
    "route_tiers",
    "route_tier",
    "agent_roles",
    "permission_rules",
    "rule_id",
    "rule_text",
    "role_id",
    "team_id",
    "report_retries",
    "report_refused_text",
}


def _strip_l1(value):
    if isinstance(value, dict):
        return {k: _strip_l1(v) for k, v in value.items() if k not in L1_ONLY_FIELDS}
    if isinstance(value, list):
        return [_strip_l1(v) for v in value]
    return value


def test_a_journal_of_a_real_turn_validates_with_and_without_the_new_fields():
    """A turn with a tool call, played by the fake engine. Every envelope validates as
    emitted, and as an older journal held it (without the fields L1 added)."""
    engine = FakeEngine(
        outputs=[call("calculator", expression="12*37"), "Cela fait 444."],
        template=QWEN.decode("utf-8"),
        architecture="qwen35",
    )
    session = booted_session(engine)
    session.set_brick("tools", True)
    mark = get_journal().last_seq()
    _run(session, "Combien font 12 × 37 ?")
    events = list(get_journal().events_since(mark))
    kinds = {e.kind for e in events}
    assert {"turn_started", "context_rendered", "tool_ended", "turn_ended"} <= kinds
    for e in events:
        PAYLOAD_MODELS[e.kind].model_validate(e.payload)
        PAYLOAD_MODELS[e.kind].model_validate(_strip_l1(e.payload))


def test_the_fields_added_after_review_are_optional_and_strict_where_new():
    """Fields the emitting stories need on L1's contracts (M1 reason, P3 retries, cards of
    L5, P1, P3/P4, P5, gain of P6), all optional."""
    ended = TeamEndedPayload.model_validate(
        {**FULL["team_ended"], "status": "cancelled", "reason_text": "Arrêt demandé."}
    )
    assert ended.reason_text == "Arrêt demandé."
    assert TeamEndedPayload.model_validate(FULL["team_ended"]).reason_text is None
    agent = TeamStartedPayload.model_validate(FULL["team_started"]).agents[0]
    assert agent.role_id is None
    sub = SubagentEndedPayload.model_validate(
        {
            "status": "error",
            "result": "",
            "context_tokens": 0,
            "result_tokens": 0,
            "saved_tokens": 0,
            "calls": 2,
        }
    )
    assert (sub.report_retries, sub.report_refused_text) == (0, None)
    assert (
        BrickOption.model_validate(
            {
                "id": "todos",
                "label_text": "Liste",
                "enabled": False,
                "hosting_text": "Local",
                "network": False,
            }
        ).note_text
        is None
    )
    choice = CompactionChoice.model_validate(
        {
            "strategy": "clear_tool_results",
            "available": True,
            "count": 3,
            "detail_text": "x",
            "saved_tokens": 500,
        }
    )
    assert choice.saved_tokens == 500
    brick = BrickState.model_validate(
        {
            **OLD_BRICK,
            "target_ids": {"light": "active", "strong": "cloud:claude_haiku"},
            "route_tier": "classifier",
            "route_tiers": [
                {
                    "tier": "rule",
                    "label_text": "Règle",
                    "where_text": "Dans le texte",
                    "available": True,
                },
                {
                    "tier": "classifier",
                    "label_text": "Classifieur",
                    "where_text": "Un modèle",
                    "available": False,
                    "reason_text": "Extra absent",
                },
            ],
            "agent_roles": [
                {
                    "role_id": "reviewer",
                    "label_text": "Relecteur",
                    "description_text": "Relit.",
                    "tools": ["read_file"],
                }
            ],
            "permission_rules": [
                {
                    "rule_id": "r1",
                    "rule_text": "Refuser read_file(confidentiel/**)",
                    "effect": "deny",
                }
            ],
        }
    )
    assert brick.route_tiers[1].reason_text == "Extra absent"
    assert brick.permission_rules[0].added is False
    old = BrickState.model_validate(OLD_BRICK)
    assert (old.target_ids, old.route_tiers, old.agent_roles, old.permission_rules) == (
        None,
        None,
        None,
        None,
    )
    with pytest.raises(ValidationError, match="literal_error"):
        BrickState.model_validate({**OLD_BRICK, "route_tier": "oracle"})
    with pytest.raises(ValidationError, match="literal_error"):
        BrickState.model_validate(
            {
                **OLD_BRICK,
                "permission_rules": [{"rule_id": "r", "rule_text": "x", "effect": "maybe"}],
            }
        )
    with pytest.raises(ValidationError, match="extra_forbidden"):
        BrickState.model_validate(
            {
                **OLD_BRICK,
                "agent_roles": [
                    {
                        "role_id": "r",
                        "label_text": "R",
                        "description_text": "d",
                        "tools": [],
                        "x": 1,
                    }
                ],
            }
        )
