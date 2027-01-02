"""HarnessLab for the end-to-end run: `harness_lab.cli`, the second fake model slowed down.

Loading a cloud model takes no time (no request, AD-21): the run could never see the
« Chargement du modèle… » stopwatch. Here, preparing the model `fake_b` waits
`HARNESS_LAB_E2E_LOAD_DELAY_S` seconds (2 by default); every other load is untouched.

Story 24: the probe of a file named `sonde-lente-e2e.gguf` is a child that only sleeps
(120 s), its path kept last to find it again: a slow probe without a real model, for
« Arrêter » to kill.

S5: while the file `e2e-witness` is in the data folder, the LLM workshop's witness is a fake
engine (tests/fake_engine.py) and nothing is read on the disk: the INPUT and the OUTPUT run on
the session's real paths. Without the file the witness is absent, as on a new workstation.

T6: the witness's download never reaches the network: it stays at 50 % until the file
`e2e-witness-download` says `fail` or `done` (which writes `e2e-witness`), or « Arrêter ».
While `e2e-witness-refused` is there, the witness costs more than any budget: the session's own
check refuses it, its file absent.

U6: during « Tout installer », no model reaches the network either: each fails after 1.2 s
(the extras' `uv` is `harness_lab_e2e.py`'s, which fails too).

Restes différés, story 6: `read_file` of `confidentiel/outil-lent-e2e` waits
`HARNESS_LAB_E2E_TOOL_DELAY_S` seconds (1.5 by default), a slow tool to see the schema at work.
"""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

from harness_lab import config
from harness_lab.models.engine import Fragment
from harness_lab.session import app_session, diagnostic, llm_witness

SLOW_REF = "fake_b"
DELAY_S = float(os.environ.get("HARNESS_LAB_E2E_LOAD_DELAY_S", "2"))
_install = app_session.AppSession._install


def _slow_install(self: app_session.AppSession, choice, window=None) -> None:  # noqa: ANN001
    if choice.ref == SLOW_REF:
        time.sleep(DELAY_S)
    _install(self, choice, window)  # story 26: the window of a reload, if any


app_session.AppSession._install = _slow_install

SLOW_PROBE = "sonde-lente-e2e.gguf"
_probe_argv = diagnostic._probe_argv


def _slow_probe_argv(path: str, window: int) -> list[str]:
    if Path(path).name == SLOW_PROBE:
        return [sys.executable, "-c", "import time; time.sleep(120)", path]
    return _probe_argv(path, window)


diagnostic._probe_argv = _slow_probe_argv

# Restes différés, story 6 (E020, E032): `read_file` of this path waits before it reads (the
# file does not exist: the tool then fails, explained), long enough for the page to show the
# robot « utilise un outil », the tool's halo and the path to its node.
SLOW_TOOL_PATH = "confidentiel/outil-lent-e2e"
SLOW_TOOL_DELAY_S = float(os.environ.get("HARNESS_LAB_E2E_TOOL_DELAY_S", "1.5"))
_read_file = app_session.AppSession._read_file


def _slow_read_file(self: app_session.AppSession, path: str) -> str:
    if path == SLOW_TOOL_PATH:
        time.sleep(SLOW_TOOL_DELAY_S)
    return _read_file(self, path)


app_session.AppSession._read_file = _slow_read_file

# S5: the fake witness, one token per byte; its next token « P » before « L » and « M ».
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tests"))
from fake_engine import FakeEngine  # noqa: E402

_status = llm_witness.Witness.status
_load = llm_witness.Witness._load


def _faked() -> bool:
    return (config.data_dir() / "e2e-witness").exists()


class _WitnessFake(FakeEngine):
    """S6: « Paris », each token with its candidates; a prompt with « [lent] » answers slowly
    and long (past the comparison's limit), for « Arrêter » to be pressed."""

    def complete(self, prompt_ids, *args, **kwargs):  # noqa: ANN001, ANN002, ANN003, ANN201
        # V11: while `e2e-witness-token` is there, a single-token call draws its whole text
        # (blanks and line breaks kept), where the scripted output gives one character.
        order = config.data_dir() / "e2e-witness-token"
        if args[1] == 1 and order.exists():  # stop, max_tokens
            drawn = order.read_bytes().decode("utf-8")
            whole = Fragment(drawn, 1, piece=drawn.encode("utf-8"), token_id=ord("P"))
            return (fragment for fragment in (whole, Fragment("", 1, "length")))
        slow = b"[lent]" in bytes(i for i in prompt_ids if i < 256)
        self.output, self.delay = ("Paris " * 10, 0.12) if slow else ("Paris", 0.0)
        return super().complete(prompt_ids, *args, **kwargs)


def _fake_witness() -> FakeEngine:
    logits = [0.0] * 256
    for byte, score in ((ord("P"), 12.0), (ord("L"), 9.0), (ord("M"), 8.0)):
        logits[byte] = score
    return _WitnessFake(output="Paris", logits_script=[logits] * 60)


def _witness_status(self, *, preview: bool = True):  # noqa: ANN001, ANN202
    if self.model is None and _faked():  # S24: the larger models are never faked
        return ("loaded" if self.loaded else "ready"), None
    if isinstance(self._engine, FakeEngine):
        self._engine = None
    if self.model is None:
        refused = (config.data_dir() / "e2e-witness-refused").exists()
        self._cost = 1 << 50 if refused else llm_witness.COST_MB * 1024**2
    return _status(self, preview=preview)


def _witness_load(self, cancel=None) -> None:  # noqa: ANN001
    if self.model is None and _faked():
        self._engine = _fake_witness()
        return
    _load(self, cancel)


_fetch = app_session.AppSession._fetch


def _fake_fetch(self, files, dest, cancel, text, scope, headers, before):  # noqa: ANN001, ANN202
    if self._setup is not None and self._setup.running:  # U6: « Tout installer »
        total = sum(f.size for f in files)
        for step in range(1, 5):
            if cancel.cancelled:
                return "arrêté", True, {}
            self._throttled("download", text)(total * step // 5, total)
            time.sleep(0.3)
        return "coupure simulée (e2e)", False, {}
    if self._downloading_target != llm_witness.TARGET:
        return _fetch(self, files, dest, cancel, text, scope, headers, before)
    control = config.data_dir() / "e2e-witness-download"
    progress = self._throttled("download", text)
    total = sum(f.size for f in files)
    while not cancel.cancelled:
        order = control.read_text(encoding="utf-8") if control.exists() else ""
        if order:
            control.unlink()
        if order == "fail":
            return "coupure simulée (e2e)", False, {}
        if order == "done":
            (config.data_dir() / "e2e-witness").write_text("", encoding="utf-8")
            return None, False, {}
        progress((total + 1) // 2, total)
        time.sleep(0.2)
    return "arrêté", True, {}


app_session.AppSession._fetch = _fake_fetch
llm_witness.Witness.status = _witness_status
llm_witness.Witness._load = _witness_load

if __name__ == "__main__":
    from harness_lab import cli

    raise SystemExit(cli.main())
