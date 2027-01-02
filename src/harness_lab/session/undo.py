"""D2: the one snapshot kept before an erasure, so that « Annuler » puts the session back.

The state is the session's (`AppSession._undo`), never a global one. The snapshot holds a copy of
every attribute the three erasures touch (`ATTRS`) and the same attributes as they stood right
after the erasure (`after`): an undo is accepted only while the session is still exactly there
(no other action changed it) and the window of `WINDOW_S` seconds is not over.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass
from typing import Any

WINDOW_S = 10.0  # the banner's lifetime, as the page shows it
GRACE_S = 1.0  # the server's margin for the click's trip (never shown)

KINDS = ("clear_conversation", "reset", "default_prompt")

# The conversation (« Vider »), the configuration (« Réinitialiser ») and the system prompt
# (« Rétablir le prompt par défaut »), as `AppSession` names them.
ATTRS = (
    "_history",
    "_loaded_docs",
    "_loaded_skills",
    "_todos",  # P1: the to-do list leaves with the conversation
    "_last",
    "_memory_snapshot",
    "_cache_cause",
    "_overflowed",
    "_overflow_plans",
    "_wanted",
    "_custom_prompt",
    "_tools_enabled",
    "_mcp_enabled",
    "_mcp_lazy",
    "_skills_history",
    "_rag_rerank",
    "_auto_clear",
    "_trap_document",
    "_sent_rerank",
    "_sent_skills_history",
    "_skills_enabled",
    "_hooks_enabled",
    "_permission_rules",  # P5: the rules added in the session
    "_subagent_target",  # L2: an undone reset gives it back
    "_subagent_aside",  # L3: with the local choice set aside, and what the brick says of it
    "_subagent_note",
    "_sent",
    "_active_scenario",
    "_rag_lab_asked",
    "_mcp_lab_first",
    "_mcp_lab_since",
    "_memory",
)


@dataclass
class UndoSnapshot:
    kind: str
    taken_at: float
    before: dict[str, Any]
    spend: dict[str, Any]
    after: dict[str, Any] | None = None
    # H1: the guided tour's facts, restored but kept out of `before`/`after` (never compared).
    guide_facts: list[Any] | None = None


def copy_state(state: dict[str, Any]) -> dict[str, Any]:
    return {name: copy.copy(value) for name, value in state.items()}


def capture(owner: Any) -> dict[str, Any]:
    """Under the session's lock: a shallow copy of each container (the values are immutable)."""
    return copy_state({name: getattr(owner, name) for name in ATTRS})
