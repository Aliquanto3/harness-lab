"""Q5: the injection classifier over each passage of « Mes documents », on the session's worker.

Local only: the guardrails' own classifier, loaded through their manager (their memory slot).
No text leaves the workstation, and what is written with a document is positions, a count and
the classifier's id. The worker reads a slice at a time, so that a turn sent meanwhile passes
between two slices, and an erasure stops the reading between two passages.
"""

from __future__ import annotations

import logging
import threading
import time
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from harness_lab import config
from harness_lab.guardrails.contract import Classifier, NotInstalled
from harness_lab.messages import Message, render
from harness_lab.rag import suspects
from harness_lab.rag import user_docs as store

if TYPE_CHECKING:
    from harness_lab.session.app_session import AppSession

SLICE_S = 0.2
LIMITS_KEY = "security.limits.guardrails_wrong.reason"  # the bench's figures, written once

logger = logging.getLogger(__name__)


class NotScanned(Exception):
    """Why a document could not be read by the classifier."""

    def __init__(self, reason: str) -> None:
        super().__init__("not scanned")
        self.reason = reason


@dataclass
class _Reading:
    """A document being read, between two slices."""

    model_id: str
    text: str
    passages: list[suspects.Span]
    seen: int  # the erasures known when its text was read
    at: int = 0
    found: list[suspects.Span] = field(default_factory=list)


class UserDocScan:
    def __init__(self, session: AppSession, load_bytes: int) -> None:
        self._session, self._load_bytes = session, load_bytes
        self._lock = threading.Lock()
        self._running: set[str] = set()
        self._failed: dict[str, str] = {}  # doc_id -> reason, in memory only
        self._notice: str | None = None  # a model released to make room, said
        self._loaded = False  # the classifier in memory because of a reading

    # ---------- the classifier that would read ----------

    def model(self) -> config.GuardrailModel | None:
        return self._session._injection_choice().active

    def model_id(self) -> str | None:
        model = self.model()
        return model.id if model is not None else None

    def unavailable(self) -> str | None:
        """Why nothing can be read now (a `Message`), or `None`. Loads nothing."""
        s = self._session
        if s._guardrails_missing is not None:
            return s._guardrails_missing
        model = self.model()
        if model is None:
            return Message("config.guardrail_models.absent")
        if s._guardrails.injection_installed():
            return None
        if model.gated and config.hf_token() is None:
            return Message("guardrails.injection.target_needs_token")
        return Message("user_docs.scan_absent", model=model.name_text)

    def borrow(self) -> Classifier:
        """The classifier loaded, within the memory budget; `NotScanned` with its reason."""
        s = self._session
        guardrails = s._guardrails
        if guardrails.loaded_classifier("injection") is None:
            model = self.model()
            registry = s._load_registry
            name = model.name_text if model is not None else ""
            refusal = registry.check(name, self._load_bytes, "guardrails")
            if refusal is not None:
                raise NotScanned(Message("user_docs.scan_memory", cause=refusal))
            if registry.make_room(self._load_bytes, "guardrails"):
                self._notice = Message("user_docs.scan_released")
            self._loaded = True
        try:
            classifier = guardrails.borrow_injection()
        except NotInstalled as exc:
            raise NotScanned(self.unavailable() or exc.args[0]) from None
        except Exception:  # noqa: BLE001 - kept by the manager, its paths removed
            classifier = None
        if classifier is None:
            cause = guardrails.load_error("injection") or ""
            raise NotScanned(Message("user_docs.scan_load_failed", cause=cause))
        return classifier

    def release(self) -> None:
        """The classifier loaded for the reading leaves, unless the brick asks for it."""
        s = self._session
        wanted = "guardrails" in s._wanted and s._guardrails.modes["injection"] != "off"
        if self._loaded and not wanted:
            s._guardrails.release_injection()
        self._loaded = False

    # ---------- the reading ----------

    def queue(self, doc_id: str) -> None:
        with self._lock:
            if doc_id in self._running:
                return
            self._running.add(doc_id)
            self._failed.pop(doc_id, None)
            self._notice = None
        self._submit(doc_id, None)

    def retry(self, doc_id: str) -> None:
        self._session._guardrails.clear_error("injection")  # a load that failed is tried again
        self.queue(doc_id)

    def _submit(self, doc_id: str, reading: _Reading | None) -> None:
        try:
            self._session._executor.submit(self._slice, doc_id, reading)
        except RuntimeError:  # the session is closing
            with self._lock:
                self._running.discard(doc_id)

    def _slice(self, doc_id: str, reading: _Reading | None) -> None:
        owner = self._session._owner_id
        try:
            model_id = self.model_id()
            if reading is None or reading.model_id != model_id or self._gone(doc_id, reading):
                seen = store.removals(owner)  # before the text is read
                read = store.read_doc(owner, doc_id)
                if read is None:
                    return self._over(doc_id)
                size = self._session.cfg.rag_chunk_max_chars
                spans = suspects.passages(read.text, size)
                reading = _Reading(model_id or "", read.text, spans, seen)
            classifier = self.borrow()
            classify = getattr(classifier, "classify_long", None) or classifier.classify
            started = time.monotonic()
            while reading.at < len(reading.passages):
                if self._gone(doc_id, reading):
                    return self._over(doc_id)
                start, end = reading.passages[reading.at]
                if classify(reading.text[start:end]).detected:
                    reading.found.append((start, end))
                reading.at += 1
                if time.monotonic() - started >= SLICE_S:
                    break
            if reading.at < len(reading.passages):
                return self._submit(doc_id, reading)
            store.record_suspects(owner, doc_id, reading.found, reading.model_id)
        except NotScanned as exc:
            self._fail(doc_id, exc.reason)
        except Exception as exc:  # noqa: BLE001 - AD-16: never `exc` itself, it may quote
            logger.warning("user document %s not scanned: %s", doc_id, type(exc).__name__)
            self._fail(doc_id, Message("user_docs.scan_failed", error=type(exc).__name__))
        self._over(doc_id)

    def _gone(self, doc_id: str, reading: _Reading) -> bool:
        """An erasure since the text was read, and this document with it."""
        owner = self._session._owner_id
        now = store.removals(owner)
        if now == reading.seen:
            return False
        reading.seen = now
        return store.read_doc(owner, doc_id) is None

    def _fail(self, doc_id: str, reason: str) -> None:
        with self._lock:
            self._failed[doc_id] = reason

    def _over(self, doc_id: str) -> None:
        with self._lock:
            self._running.discard(doc_id)
            last = not self._running
        if last:
            self.release()

    # ---------- what the page shows ----------

    def shown(self, doc: store.UserDoc) -> dict[str, Any]:
        lang = self._session._language
        with self._lock:
            running, reason = doc.doc_id in self._running, self._failed.get(doc.doc_id)
        if running:
            state = "running"
        elif reason is not None:
            state = "failed"
        elif doc.suspect_chunks is None:
            state = "none"
        else:
            state = "done" if doc.suspect_model == self.model_id() else "stale"
        counted = None
        if doc.suspect_model is not None:
            model = self._session.cfg.guardrail_model_by_id(doc.suspect_model)
            counted = render(model.name_text, lang) if model else doc.suspect_model
        return doc.model_dump(mode="json") | {
            "scan": state,
            "model_text": counted,
            "reason_text": render(reason, lang) if reason is not None else None,
        }

    def panel(self) -> dict[str, Any]:
        """Why no passage can be looked for (and what to do about it), and what the marks
        are worth."""
        s = self._session
        lang = s._language
        reason = self.unavailable()
        model = self.model()
        offer = download = target = None
        if reason is not None and s._guardrails_missing is not None:
            offer = s._install_offer("guardrails")
        elif reason is not None and model is not None:
            target = f"guardrail:{model.id}"
            offered = s._guardrail_offer(model)
            if offered is not None and not (model.gated and config.hf_token() is None):
                download = offered.get("download")
        name = render(model.name_text, lang) if model is not None else None
        with self._lock:
            running, notice = bool(self._running), self._notice
        return {
            "reason_text": render(reason, lang) if reason is not None else None,
            "offer": offer,
            "download": download,
            "target": target,
            "downloading": s.state == "download",
            "model_text": name,
            "limits_text": s._t(LIMITS_KEY),
            "notice_text": render(notice, lang) if notice is not None else None,
            "running": running,
        }
