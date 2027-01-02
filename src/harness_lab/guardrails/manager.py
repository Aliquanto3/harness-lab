"""`GuardrailsManager` (CAP-5): one mode per guardrail, applied to a turn's input or output.

The manager owns the only decision a `Classifier` never makes itself: what `block`, `flag`
or `off` means for the turn. `toxicity` and `pii` lazily build their real classifier
(`ToxicityGuardrail`, `PiiGuardrail`); a test passes its own `Classifier` fake instead, so no
test ever downloads a model (story 4).
"""

from __future__ import annotations

import threading
from collections.abc import Callable
from typing import TYPE_CHECKING

from harness_lab.config import error_text
from harness_lab.guardrails.contract import (
    Classifier,
    Direction,
    GuardrailId,
    GuardrailMode,
    NotInstalled,
    Verdict,
)
from harness_lab.messages import KeyedError, Message

if TYPE_CHECKING:
    from harness_lab.config import GuardrailModel

DEFAULT_MODES: dict[GuardrailId, GuardrailMode] = {
    "toxicity": "off",
    "pii": "off",
    "injection": "off",
}


def _default_classifiers(
    injection_model: Callable[[], GuardrailModel | None],
) -> dict[GuardrailId, Callable[[], Classifier]]:
    from harness_lab.guardrails.injection import InjectionFactory
    from harness_lab.guardrails.pii import PiiGuardrail
    from harness_lab.guardrails.toxicity import ToxicityGuardrail

    return {
        "toxicity": ToxicityGuardrail,
        "pii": PiiGuardrail,
        "injection": InjectionFactory(injection_model),
    }


def _reason(exc: Exception) -> str:
    """What the exception says, still a `Message` when it is one: the session renders it. A
    library's own words lose their absolute paths (ONNX Runtime names the file it opens)."""
    if isinstance(exc, KeyedError):
        return exc.message
    return exc.args[0] if exc.args and isinstance(exc.args[0], Message) else error_text(exc)


class GuardrailsManager:
    def __init__(
        self,
        classifier_factories: dict[GuardrailId, Callable[[], Classifier]] | None = None,
        before_load: Callable[[], object] = lambda: None,
        injection_model: Callable[[], GuardrailModel | None] = lambda: None,
        on_change: Callable[[], object] = lambda: None,
    ) -> None:
        # S3: called just before a real classifier loads its model (its memory made room for).
        self._before_load = before_load
        self.modes: dict[GuardrailId, GuardrailMode] = dict(DEFAULT_MODES)
        self._factories = (
            classifier_factories
            if classifier_factories is not None
            else _default_classifiers(injection_model)
        )
        # S15: called when what the cards say changes here: a load started, ended or failed.
        self._on_change = on_change
        # S15: an instance's creation and its load, one thread at a time (the worker, and
        # « Installer »'s own thread). The cards' reads never take it: a load lasts seconds.
        self._lock = threading.RLock()
        self._loading: set[GuardrailId] = set()
        self._instances: dict[GuardrailId, Classifier] = {}
        # Story 5 (review of story 4): a failed first load (e.g. the 135 MB download) is
        # cached here, never retried on every turn; cleared by `unload_idle` or, S15,
        # « Réessayer » (`clear_error`), as for a classify-time failure (AD-16).
        self._load_errors: dict[GuardrailId, str] = {}

    def set_mode(self, guardrail: GuardrailId, mode: GuardrailMode) -> None:
        if guardrail not in DEFAULT_MODES:
            raise ValueError(f"unknown guardrail: {guardrail!r}")
        self.modes[guardrail] = mode

    def withholds_output(self) -> bool:
        """Story 5 (story 13: `injection` included now that it is a real guardrail, not a
        placeholder): whether an answer must be checked before it is shown (`block`, or `pii`
        in `flag`, which masks): then it is never streamed live."""
        return any(m == "block" or (g == "pii" and m == "flag") for g, m in self.modes.items())

    def _classifier(self, guardrail: GuardrailId) -> Classifier | None:
        if guardrail not in self._factories or guardrail in self._load_errors:
            return None
        factory = self._factories[guardrail]
        instance = self._instances.get(guardrail)
        outdated = getattr(factory, "outdated", None)
        if instance is None or (outdated is not None and outdated(instance)):
            try:
                instance = factory()
            except NotInstalled:
                raise
            except Exception as exc:  # noqa: BLE001 - cached, never retried every turn
                self._load_errors[guardrail] = _reason(exc)
                return None
            self._instances[guardrail] = instance
        return instance

    def _ready(self, guardrail: GuardrailId) -> Classifier | None:
        """The instance, its model loaded when it can load apart from `classify` (S15): one
        load at a time, whoever asks. Raises `NotInstalled`, or the load's own failure, kept
        in `_load_errors` before the cards read it."""
        with self._lock:
            classifier = self._classifier(guardrail)
            if classifier is None or getattr(classifier, "loaded", True):
                return classifier
            load = getattr(classifier, "load", None)
            if load is None:  # `classify` loads it
                self._before_load()
                return classifier
            classifier.require_installed()  # type: ignore[attr-defined]
            self._loading.add(guardrail)
            self._on_change()
            try:
                self._before_load()
                load()
            except NotInstalled:
                raise
            except Exception as exc:
                self._load_errors[guardrail] = _reason(exc)
                self._instances.pop(guardrail, None)
                raise
            finally:
                self._loading.discard(guardrail)
                self._on_change()
            return classifier

    def load(self, guardrail: GuardrailId) -> None:
        """S15: the load asked as soon as a mode is chosen. Its failure is not raised: the card
        reads it (`load_error`)."""
        if not hasattr(self._factories.get(guardrail), "is_installed"):
            return
        try:
            self._ready(guardrail)
        except Exception:  # noqa: BLE001 - AD-16: kept in `_load_errors`, or not installed
            pass

    def loading(self, guardrail: GuardrailId) -> bool:
        return guardrail in self._loading

    def check(self, direction: Direction, text: str, *, long: bool = False) -> list[Verdict]:
        """One `Verdict` per guardrail whose mode is not `off`. Never raises: a classifier
        that fails to load reports `error`, one that is not set up yet (story 13: injection
        without a Hugging Face token) reports `not_installed`; neither blocks the turn.
        `long` (S34, a third party's text, already bounded): read whole, through
        `classify_long` when the guardrail has it."""
        verdicts: list[Verdict] = []
        for guardrail, mode in self.modes.items():
            if mode == "off":
                continue
            verdicts.append(self._check_one(guardrail, mode, direction, text, long))
        return verdicts

    def _check_one(
        self,
        guardrail: GuardrailId,
        mode: GuardrailMode,
        direction: Direction,
        text: str,
        long: bool,
    ) -> Verdict:
        masked = None
        try:
            classifier = self._ready(guardrail)
            if classifier is None:
                if guardrail in self._load_errors:
                    error = self._load_errors[guardrail]
                    return Verdict(guardrail, direction, mode, "error", detail_text=error)
                return Verdict(guardrail, direction, mode, "not_installed")
            whole = getattr(classifier, "classify_long", None) if long else None
            result = (whole or classifier.classify)(text)
            if mode == "flag" and result.detected and result.entities:
                masked = classifier.mask(text, result.entities)
        except NotInstalled as exc:
            # Story 13: cheap to check again next turn (a token file, not a model download),
            # so never cached in `_load_errors` like a real load failure below.
            return Verdict(guardrail, direction, mode, "not_installed", detail_text=_reason(exc))
        except Exception as exc:  # noqa: BLE001 - a missing/broken model never blocks the turn
            # The real classifiers load (and download) inside `classify`: the failure is
            # cached here, never retried on every turn, until `unload_idle`.
            self._load_errors[guardrail] = _reason(exc)
            self._instances.pop(guardrail, None)
            self._on_change()
            return Verdict(guardrail, direction, mode, "error", detail_text=_reason(exc))
        return Verdict(
            guardrail,
            direction,
            mode,
            "active",
            detected=result.detected,
            score=result.score,
            threshold=result.threshold,
            entities=tuple(e.label for e in result.entities),
            masked_text=masked,
            partial=result.partial,
            model_id=getattr(getattr(classifier, "model", None), "id", None),
        )

    def borrow_injection(self) -> Classifier | None:
        """Q5: the injection classifier, loaded, whatever its mode, for a text that is not a
        turn's. `None` after a failed load (`load_error`); raises `NotInstalled`, or the
        load's own failure."""
        return self._ready("injection")

    def load_error(self, guardrail: GuardrailId) -> str | None:
        """Story 13: the card's own read of `_load_errors`, without reaching into the
        manager's private cache."""
        return self._load_errors.get(guardrail)

    def clear_error(self, guardrail: GuardrailId) -> None:
        """S15, « Réessayer »: the next load is a fresh try."""
        self._load_errors.pop(guardrail, None)

    def injection_ready(self) -> bool:
        """Whether the card may show the switch. S15: never after a failed load, whose files
        are still there: nothing is checked then."""
        return "injection" not in self._load_errors and self.injection_installed()

    def injection_installed(self) -> bool:
        """Story 13: whether the injection classifier is already loaded, or can be from the
        disk — the card's switch replaces « non installé » once
        this is true, instead of waiting for the first turn's lazy load. Checking `.loaded`,
        not just presence in `_instances`: `_classifier` caches the lazy, still-unloaded
        instance there on the very first `check()`, token or not (AD-16: a verdict is still
        produced, so the instance is kept)."""
        instance = self._instances.get("injection")
        if instance is not None and getattr(instance, "loaded", False):
            return True
        # Review: files and token already there (after a restart, or `unload_idle`), so the
        # card does not ask for the token again; a fake factory has no such check.
        is_installed = getattr(self._factories.get("injection"), "is_installed", None)
        return bool(is_installed is not None and is_installed())

    def install_injection(
        self,
        on_progress: Callable[[int, int], None],
        cancel: object | None = None,
        *,
        model: GuardrailModel | None = None,
        serve: bool = True,
    ) -> None:
        """Story 13, the brick's « Installer »: an eager, explicit load (unlike the other
        guardrails' lazy first-`classify` download), so a bad token or a network failure
        surfaces here, with progress, rather than silently as the next turn's `error`
        verdict. Found through the normal factory so `check()` reuses this same instance
        afterwards. Raises `NotInstalled` (no token) or the classifier's own error.

        S15: `model`, the one to install, the one that serves by default. `serve` false:
        another model serves; the files are fetched, and its instance is left alone."""
        factory = self._factories.get("injection")
        if factory is None:
            raise NotInstalled("")
        build = getattr(factory, "build", None) if model is not None else None
        if not serve and build is not None:
            build(model).fetch(on_progress, cancel)
            return
        self._load_errors.pop("injection", None)
        instance = build(model) if build is not None else self._instances.get("injection")
        if instance is None:
            instance = factory()
        fetch = getattr(instance, "fetch", None)
        if fetch is not None:  # outside the lock: the worker never waits for a download
            fetch(on_progress, cancel)
        with self._lock:
            self._loading.add("injection")
            self._on_change()
            try:
                if not getattr(instance, "loaded", True):
                    self._before_load()
                instance.ensure_loaded(on_progress, cancel)  # type: ignore[attr-defined]
                self._instances["injection"] = instance
            except NotInstalled:
                raise
            except Exception as exc:
                # Review: the card's `error` state reads this; « Arrêter » is no failure.
                if not getattr(exc, "cancelled", False):
                    self._load_errors["injection"] = _reason(exc)
                raise
            finally:
                self._loading.discard("injection")
                self._on_change()

    def release_injection(self) -> None:
        """S15: another model is to serve: the old instance unloaded, its error forgotten. The
        mode, and the other guardrails' instances, are kept."""
        with self._lock:
            instance = self._instances.pop("injection", None)
            if instance is not None:
                instance.unload()
            self._load_errors.pop("injection", None)

    def unload_idle(self) -> None:
        """Frees every loaded model's RAM (RAM budget, story 4): called when the brick turns
        off, or when the session wants the memory back."""
        with self._lock:
            for classifier in self._instances.values():
                classifier.unload()
            self._instances.clear()
            self._load_errors.clear()  # story 5: a fresh try next time (off, then on again)

    # V1.2 story 17 (Document piégé): a read of the instance a turn already uses.
    def loaded_classifier(self, guardrail: GuardrailId) -> Classifier | None:
        """The instance of `guardrail` already loaded (`loaded` true), else `None`. Loads
        nothing, downloads nothing, reads no token: the Document piégé card borrows it to
        classify a passage without ever triggering the lazy load of `classify`."""
        instance = self._instances.get(guardrail)
        if instance is not None and getattr(instance, "loaded", False):
            return instance
        return None
