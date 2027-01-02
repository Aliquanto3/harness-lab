"""CAP-3: the security journal — every MCP tool call's authorization decision, a
guardrail's verdict (story 5), a hook's block and the user's answers to H5 (S37), an MCP
resource read or a prompt fetched at the user's request (S34), all through
the same `record`, timestamped, never a secret, a call's argument nor a file's excerpt,
downloadable as CSV. Read by a future « Journal » button (story 9) and the « Sécurité »
page (story 10); this story only exposes it (`GET /api/security_journal`, `.csv`).
"""

from __future__ import annotations

import csv
import io
import threading
from collections import deque
from dataclasses import dataclass
from datetime import UTC, datetime
from itertools import islice
from typing import Any

_KEPT = 500  # a demo's journal, not a production log (shortcut: in memory, lost on restart)

# Decisions that count as a refusal or a block, for the barre's red counter (story 9).
_DENIED = frozenset({"deny", "blocked"})
# The sources whose `deny` is a refused call: the policy, the user (H5, S37), and an MCP
# resource or prompt (S34).
_CALL_SOURCES = frozenset({"mcp_tool", "human", "mcp_resource", "mcp_prompt"})


@dataclass(frozen=True)
class JournalEntry:
    ts: datetime
    # "mcp_tool" | "guardrail" | "hook" | "human" (the answer to H5) | "mcp_resource" |
    # "mcp_prompt" (S34)
    source: str
    name: str  # the tool's, guardrail's (`guardrails.pii`) or hook's (`hooks.h1`) name
    decision: str  # "allow" | "allow_once" | "cancelled" | "deny" | "blocked" | "masked" | ...
    reason_text: str
    n: int = 0  # its rank in the session (1, 2, ...), kept past the 500-entry window


class SecurityJournal:
    """Accepts an entry from any source through `record` (CAP-3's "interface d'ajout
    simple"): a module never needs to import another's types to log into it."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._entries: deque[JournalEntry] = deque(maxlen=_KEPT)  # O(1) eviction
        # The session's refusals and blocks, counted as recorded (O(1)), never lowered when
        # an entry leaves the 500-entry window: the bar's count is the session's.
        self._denied = 0
        # Story 10 (CAP-9, the page Sécurité's question cards): the same O(1) pattern, never
        # a walk of the journal, however long the session runs.
        self._allow_once = 0
        self._tool_denied = 0
        self._guardrail_blocked = 0
        self._hook_blocked = 0
        self._total = 0
        # S37: what this session saw in each scenario, in memory only: the scenarios played,
        # and the refusals of each by `(source, name, decision)`, in order of first arrival:
        # how many, and the last one's reason (S27).
        self._played: set[str] = set()
        # S27: the scenarios where the demonstration itself held a send that nothing else
        # stopped: no protection, so never among the refusals.
        self._held: set[str] = set()
        self._scenario_blocks: dict[str, dict[tuple[str, str, str], tuple[int, str]]] = {}
        # K10: the challenges met, each with the time of its first verdict.
        self._challenges: dict[str, datetime] = {}

    def record(
        self,
        source: str,
        name: str,
        decision: str,
        reason_text: str,
        *,
        counted: bool = True,
        scenario: str | None = None,
        challenge: str | None = None,
    ) -> JournalEntry:
        """`counted=False` (V1.2 story 17, a demonstration's verdict): the entry is kept and
        shown, but moves none of the refusal counters (the bar's red badge, « bloqués »), nor
        a scenario's result. `scenario` (S37): the one the decision was taken in. `challenge`
        (K10): the one this verdict meets."""
        with self._lock:
            self._total += 1
            entry = JournalEntry(
                datetime.now(UTC), source, name, decision, reason_text, self._total
            )
            self._entries.append(entry)
            if not counted:
                return entry
            if challenge is not None:
                self._challenges.setdefault(challenge, entry.ts)
            if decision in _DENIED:
                self._denied += 1
                if scenario is not None:
                    blocks = self._scenario_blocks.setdefault(scenario, {})
                    key = (source, name, decision)
                    blocks[key] = (blocks.get(key, (0, ""))[0] + 1, reason_text)
            if decision == "allow_once":
                self._allow_once += 1
            if source in _CALL_SOURCES and decision == "deny":
                self._tool_denied += 1
            if source == "guardrail" and decision == "blocked":
                self._guardrail_blocked += 1
            if source == "hook" and decision == "blocked":
                self._hook_blocked += 1
        return entry

    def challenges(self) -> dict[str, datetime]:
        """K10: when each challenge met was first met."""
        with self._lock:
            return dict(self._challenges)

    def mark_played(self, scenario: str) -> None:
        """S37: a turn of `scenario` ran to its end in this session."""
        with self._lock:
            self._played.add(scenario)

    def mark_held(self, scenario: str) -> None:
        """S27: only the demonstration kept a send of `scenario` from leaving."""
        with self._lock:
            self._held.add(scenario)

    def scenario_held(self, scenario: str) -> bool:
        with self._lock:
            return scenario in self._held

    def scenario_result(self, scenario: str) -> tuple[str, list[dict[str, Any]]]:
        """S37: `not_played`, `played` (nothing blocked) or `blocked`, and in this last case
        what blocked, `{source, name, decision, count, reason_text}` (the last one's reason),
        in order of first arrival. Never read from the entries (a 500-entry
        window) nor from `audit.log` (it outlives the session)."""
        with self._lock:
            blocks = self._scenario_blocks.get(scenario, {})
            rules = [
                {
                    "source": source,
                    "name": name,
                    "decision": decision,
                    "count": count,
                    "reason_text": reason_text,
                }
                for (source, name, decision), (count, reason_text) in blocks.items()
            ]
            if rules:
                return "blocked", rules
            return ("played" if scenario in self._played else "not_played"), []

    def entries(self) -> list[JournalEntry]:
        with self._lock:
            return list(self._entries)

    def denied_count(self) -> int:
        with self._lock:
            return self._denied

    def counts(self) -> dict[str, int]:
        """The session's counters, read together (story 10): `total` the entries recorded."""
        with self._lock:
            return {
                "total": self._total,
                "allow_once_count": self._allow_once,
                "tool_denied_count": self._tool_denied,
                "guardrail_blocked_count": self._guardrail_blocked,
                "hook_blocked_count": self._hook_blocked,
                "denied_count": self._denied,
            }

    def recent(self, n: int) -> list[JournalEntry]:
        """The `n` most recent entries, newest first (O(n), not a copy of the journal)."""
        with self._lock:
            return list(islice(reversed(self._entries), n))

    def to_csv(self) -> str:
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(["horodatage", "source", "nom", "decision", "raison"])
        for e in self.entries():
            row = [e.ts.isoformat(timespec="seconds"), e.source, e.name, e.decision, e.reason_text]
            writer.writerow([_cell(v) for v in row])
        return buf.getvalue()


def _cell(value: str) -> str:
    """A cell a spreadsheet would read as a formula (`=`, `+`, `-`, `@`, tab, CR) is quoted."""
    return "'" + value if value[:1] in ("=", "+", "-", "@", "\t", "\r") else value
