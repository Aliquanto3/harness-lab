"""Story 24: the memory counted right (base measured before the engine), the dynamic budget
computed once at launch, and the hot switch's probe that « Arrêter » kills at once.

No real model: fake engines, an injected RSS, the machine's RAM injected
(`config.system_memory`), and for the probe a real child process that only sleeps.
"""

from __future__ import annotations

import subprocess
import sys
import threading
import time
from pathlib import Path

import psutil
import pytest
from fake_engine import FakeEngine

from harness_lab import config
from harness_lab.models import discovery, probe
from harness_lab.models.engine import CancelToken
from harness_lab.models.load_registry import LoadRegistry, ModelChoice
from harness_lab.session import diagnostic as diagnostic_module
from harness_lab.session.app_session import AppSession, SendRefused
from harness_lab.session.diagnostic import DiagnosticSession
from harness_lab.trace.journal import get_journal

MIB = 1024**2
GIB = 1024**3
NB = " "  # the French thousands separator of the figures
PCT = " %"


def _ram(monkeypatch, total_mb: int, available_mb: int) -> None:
    monkeypatch.setattr(config, "system_memory", lambda: (total_mb * MIB, available_mb * MIB))


def _cfg(**memory) -> config.Config:
    cfg = config.load_config()
    cfg.values["memory"] = {"load_margin_mb": 0, **memory}
    return cfg


def _memory_check(cfg: config.Config) -> dict:
    mark = get_journal().last_seq()
    DiagnosticSession(cfg, port=8420).check_memory()
    return [
        e.payload
        for e in get_journal().events_since(mark)
        if e.kind == "diagnostic_check" and e.payload["check"] == "memory"
    ][-1]


# ---------- the budget (matrix rows) ----------


def test_dynamic_budget_at_its_cap(monkeypatch):
    _ram(monkeypatch, 16071, 9600)
    budget = _cfg().memory_budget

    assert (budget.bytes, budget.mode, budget.ram_limited) == (4096 * MIB, "dynamic", False)
    assert budget.calc_fr() == (
        f"plafond [memory] budget_mb de 4{NB}096 Mo, plus petit que 60{PCT} des 9{NB}600 Mo de "
        f"RAM disponibles au lancement (5{NB}760 Mo), sur 16{NB}071 Mo"
    )


def test_dynamic_budget_limited_by_the_ram(monkeypatch):
    _ram(monkeypatch, 16071, 5000)
    cfg = _cfg()

    assert cfg.memory_budget.bytes == 3000 * MIB and cfg.memory_budget.ram_limited
    check = _memory_check(cfg)
    assert (check["status"], check["blocking"]) == ("warn", False)
    assert "fermez des applications puis relancez HarnessLab" in check["action_text"]
    assert f"Budget mémoire de HarnessLab : 3{NB}000 Mo" in check["message_text"]
    assert f"RAM du poste : 16{NB}071 Mo, dont 5{NB}000 Mo disponibles" in check["message_text"]

    registry = LoadRegistry(cfg.memory_budget, 0, rss_fn=lambda: 150 * MIB)
    refusal = registry.check("B", 3 * GIB)
    # One unit per sentence, the calculation in short (the diagnostic has it in full).
    assert (
        f"pour un budget de 2,9 Go (= 60{PCT} des 4,9 Go de RAM disponibles au lancement). "
        "Choisissez un modèle plus petit, ou fermez des applications puis relancez HarnessLab."
    ) in refusal
    component = registry.check_component("le modèle d'embedding X", 3 * GIB, "embedding")
    assert (
        f"au-delà du budget de 3{NB}000 Mo (= 60{PCT} des 5{NB}000 Mo de RAM disponibles au "
        "lancement). Désactivez une brique, ou fermez des applications puis relancez HarnessLab."
    ) in component
    assert "relevez [memory] budget_mb" not in component


def test_fixed_budget(monkeypatch):
    _ram(monkeypatch, 16071, 9600)  # the RAM does not set the budget
    cfg = _cfg(budget_mode="fixed", budget_mb=6144)

    assert (cfg.memory_budget.bytes, cfg.memory_budget.mode) == (6144 * MIB, "fixed")
    assert cfg.memory_budget.calc_fr().startswith(f"valeur fixe [memory] budget_mb de 6{NB}144 Mo")
    check = _memory_check(cfg)
    assert check["status"] == "ok" and check["action_text"] is None
    assert f"Budget mémoire de HarnessLab : 6{NB}144 Mo (valeur fixe" in check["message_text"]
    refusal = LoadRegistry(cfg.memory_budget, 0, rss_fn=lambda: 0).check("B", 7 * GIB)
    assert "pour un budget de 6,0 Go (= valeur fixe [memory] budget_mb)." in refusal


def test_ram_at_the_cap_is_ok(monkeypatch):
    _ram(monkeypatch, 16071, 9600)
    check = _memory_check(_cfg())

    assert (check["status"], check["action_text"]) == ("ok", None)
    assert f"Budget mémoire de HarnessLab : 4{NB}096 Mo (plafond" in check["message_text"]


def test_a_budget_the_ram_lowers_to_4096_or_more_is_an_information(monkeypatch):
    """E1: Anaël's 32 Go machine, 9 529 Mo free: the budget (5 717 Mo) follows the free RAM
    under its cap (8 000 Mo): no « fermez des applications »."""
    _ram(monkeypatch, 32000, 9529)
    cfg = _cfg()

    assert cfg.memory_budget.ram_limited and cfg.memory_budget.bytes // MIB == 5717
    check = _memory_check(cfg)
    assert (check["status"], check["action_text"]) == ("ok", None)
    assert check["message_text"].endswith("Le budget suit la RAM libre au lancement.")
    assert "fermez des applications" not in check["message_text"]


@pytest.mark.parametrize(("available_mb", "status"), [(6827, "ok"), (6826, "warn"), (3000, "warn")])
def test_the_ram_limited_warning_starts_under_4096(monkeypatch, available_mb, status):
    """60 % of 6 827 Mo is 4 096,2 Mo, of 6 826 Mo 4 095,6 Mo: the boundary, in bytes."""
    _ram(monkeypatch, 32000, available_mb)
    cfg = _cfg()

    assert cfg.memory_budget.ram_limited
    check = _memory_check(cfg)
    assert check["status"] == status
    if status == "warn":
        assert check["action_text"].startswith("La RAM disponible limite le budget")


@pytest.mark.parametrize(
    ("available_mb", "budget_mb", "said"),
    [
        (800, 512, "La RAM disponible est faible"),
        (5000, 6144, "Le budget fixe dépasse la RAM disponible au lancement"),
        (5000, 20000, "Le budget fixe dépasse la RAM totale du poste"),
    ],
)
def test_fixed_budget_warns_when_the_ram_is_short(monkeypatch, available_mb, budget_mb, said):
    _ram(monkeypatch, 16071, available_mb)
    check = _memory_check(_cfg(budget_mode="fixed", budget_mb=budget_mb))

    assert (check["status"], check["blocking"]) == ("warn", False)
    assert check["action_text"].startswith(said)


def test_fixed_budget_with_unreadable_ram_warns(monkeypatch):
    def unreadable():  # noqa: ANN202
        raise OSError("RAM illisible")

    monkeypatch.setattr(config, "system_memory", unreadable)
    check = _memory_check(_cfg(budget_mode="fixed", budget_mb=6144))

    assert (check["status"], check["blocking"]) == ("warn", False)
    assert check["message_text"].startswith("RAM du poste non mesurée.")


@pytest.mark.parametrize("available_mb", [0, -1])
def test_ram_said_to_be_zero_counts_as_unmeasured(monkeypatch, available_mb):
    _ram(monkeypatch, 16071, available_mb)
    budget = _cfg().memory_budget

    assert (budget.bytes, budget.measured) == (4096 * MIB, False)
    assert "RAM du poste non mesurée" in budget.calc_fr()


def test_dynamic_budget_never_below_its_floor(monkeypatch):
    _ram(monkeypatch, 16071, 100)  # 60 % of 100 Mo: 60 Mo, every load would be refused
    budget = _cfg().memory_budget

    assert budget.bytes == 512 * MIB and budget.floored and budget.ram_limited
    assert budget.calc_fr().endswith("relevé au plancher de 512 Mo")
    assert _cfg(budget_mb=300).memory_budget.bytes == 300 * MIB  # never above the cap


@pytest.mark.parametrize("value", [float("inf"), float("nan"), True, "abc", 0, -5, None])
def test_invalid_budget_mb_is_the_default(monkeypatch, value):
    _ram(monkeypatch, 16071, 12000)
    cfg = _cfg(budget_mb=value)

    assert cfg.memory_budget.cap_bytes == 4096 * MIB
    AppSession(cfg, engine_factory=lambda path, n_ctx: FakeEngine())  # never raises


@pytest.mark.parametrize(
    ("memory", "ratio", "mode"),
    [
        ({"budget_ram_ratio": 3}, 0.9, "dynamic"),
        ({"budget_ram_ratio": 0.01}, 0.1, "dynamic"),
        ({"budget_ram_ratio": "abc"}, 0.6, "dynamic"),
        ({"budget_ram_ratio": True}, 0.6, "dynamic"),
        ({"budget_mode": "turbo"}, 0.6, "dynamic"),
        ({"budget_mode": " FIXED "}, 0.6, "fixed"),
    ],
)
def test_invalid_settings_are_bounded_or_defaulted(monkeypatch, memory, ratio, mode):
    _ram(monkeypatch, 16384, 4000)
    budget = _cfg(**memory).memory_budget

    assert (budget.ratio, budget.mode) == (ratio, mode)
    if mode == "dynamic":
        assert budget.bytes == min(4096 * MIB, max(512 * MIB, int(ratio * 4000 * MIB)))


def test_unreadable_ram_gives_the_cap_and_a_warning(monkeypatch):
    def unreadable():  # noqa: ANN202
        raise OSError("RAM illisible")

    monkeypatch.setattr(config, "system_memory", unreadable)
    cfg = _cfg()

    assert cfg.memory_budget.bytes == 4096 * MIB and not cfg.memory_budget.measured
    assert "RAM du poste non mesurée" in cfg.memory_budget.calc_fr()
    check = _memory_check(cfg)
    assert (check["status"], check["blocking"]) == ("warn", False)
    assert "RAM du poste non mesurée" in check["message_text"]


def test_budget_computed_once_and_shared_by_diagnostic_and_session(monkeypatch):
    """Never recomputed during the session: the diagnostic's figure is the refusals'."""
    _ram(monkeypatch, 16384, 5000)
    cfg = _cfg()
    session = AppSession(cfg, engine_factory=lambda path, n_ctx: FakeEngine())
    _ram(monkeypatch, 16384, 12000)  # the RAM frees up afterwards: nothing changes

    assert cfg.memory_budget.bytes == 3000 * MIB
    assert session._load_registry.budget is cfg.memory_budget
    assert f"Budget mémoire de HarnessLab : 3{NB}000 Mo" in _memory_check(cfg)["message_text"]


# ---------- the base, measured before the engine ----------


def test_refusal_never_says_zero_when_the_weights_are_little_resident():
    """C4: RSS 900 Mo with the model, the probe's share 2,5 Go: « 150 Mo », the base."""
    registry = LoadRegistry(4 * GIB, 0, rss_fn=lambda: 900 * MIB)
    registry.grant("A", 3 * GIB, share=round(2.5 * GIB), base=150 * MIB)

    refusal = registry.check("B", 4 * GIB)

    assert "HarnessLab occupe 150 Mo sans le modèle actif" in refusal
    registry.grant("A", 3 * GIB, share=round(2.5 * GIB))  # without the base (lot E): 0 Mo,
    assert registry.check("B", 4 * GIB) is None  # and a 4 Go model let through


def test_what_loaded_after_the_model_still_counts():
    """`max(base, rss − share)`: weights resident, an embedding loaded afterwards."""
    registry = LoadRegistry(4 * GIB, 0, rss_fn=lambda: 150 * MIB + 2 * GIB + 300 * MIB)
    registry.grant("A", 2 * GIB, share=2 * GIB, base=150 * MIB)

    assert "HarnessLab occupe 450 Mo sans le modèle actif" in registry.check("B", 4 * GIB)


def test_session_measures_the_base_just_before_the_engine(tmp_path):
    """The RSS injected changes once the engine is created: the base is the one before."""
    a, b = tmp_path / "A.gguf", tmp_path / "B.gguf"
    for path in (a, b):
        path.write_bytes(b"placeholder")
    for path, rss in ((a, round(2.5 * GIB)), (b, round(3.9 * GIB))):
        stat = path.stat()
        probe.record_success(
            probe.ProbeResult(
                ok=True,
                path=str(path),
                rss_bytes=rss,
                size_bytes=stat.st_size,
                mtime=stat.st_mtime,
                probe_version=probe.PROBE_VERSION,
                probe_window=4096,
                rss_eval_tokens=512,
                kv_bytes_per_token=None,
            )
        )
    loaded: list[str] = []

    def factory(path: str, n_ctx: int) -> FakeEngine:
        loaded.append(path)
        return FakeEngine()

    session = AppSession(
        _cfg(),
        engine_factory=factory,
        rss_fn=lambda: 900 * MIB if loaded else 150 * MIB,
    )
    assert session.boot(str(a)).result() == "ok"

    with pytest.raises(SendRefused) as refused:
        session.switch_model(ModelChoice("file", str(b)))

    assert "HarnessLab occupe 150 Mo sans le modèle actif" in refused.value.reason_text
    assert "pour un budget de 4,0 Go (= plafond [memory] budget_mb)." in refused.value.reason_text


# ---------- the probe « Arrêter » kills ----------

SLEEPER = "import sys, time; time.sleep(60)"


def _sleeper_argv(path: str, window: int) -> list[str]:
    return [sys.executable, "-c", SLEEPER, path]  # the path last, to find the child again


def _children_with(marker: str) -> list[psutil.Process]:
    found = []
    for child in psutil.Process().children(recursive=True):
        try:
            if any(marker in part for part in child.cmdline()):
                found.append(child)
        except psutil.Error:
            continue
    return found


def _wait_for_child(marker: str, timeout: float = 10.0) -> psutil.Process:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if children := _children_with(marker):
            return children[0]
        time.sleep(0.05)
    raise AssertionError(f"no child process for {marker}")


def test_run_probe_kills_the_child_when_stopped(tmp_path):
    marker = str(tmp_path / "sonde-lente.gguf")
    cancel = CancelToken()
    outcome: dict = {}

    def run() -> None:
        outcome["result"] = diagnostic_module._run_probe(
            _sleeper_argv(marker, 4096), cancel=cancel, timeout=300
        )
        outcome["at"] = time.monotonic()

    worker = threading.Thread(target=run)
    worker.start()
    child = _wait_for_child(marker)
    stopped = time.monotonic()
    cancel.cancel()
    worker.join(5)

    assert not worker.is_alive() and outcome["result"] is None
    assert outcome["at"] - stopped < 2
    assert not psutil.pid_exists(child.pid)  # killed and reaped


def test_run_probe_past_its_timeout_kills_the_child(tmp_path):
    marker = str(tmp_path / "sonde-bloquee.gguf")

    with pytest.raises(subprocess.TimeoutExpired):
        diagnostic_module._run_probe(_sleeper_argv(marker, 4096), cancel=None, timeout=0.5)

    assert _children_with(marker) == []


def test_run_probe_reads_utf8_and_replaces_invalid_bytes():
    """C6: the child's output is UTF-8 on every OS (never cp1252), invalid bytes replaced."""
    code = (
        "import sys; sys.stdout.buffer.write('abîmé\\n'.encode('utf-8') + b'\\xff\\n'); "
        "sys.stdout.flush()"
    )
    done = diagnostic_module._run_probe([sys.executable, "-c", code], cancel=None, timeout=30)

    assert done is not None and done.returncode == 0
    assert done.stdout.splitlines() == ["abîmé", "�"]


def _diagnostic_and_session(monkeypatch, tmp_path):  # noqa: ANN202
    monkeypatch.setenv("OLLAMA_MODELS", str(tmp_path / "no-ollama"))
    monkeypatch.setenv("HF_HUB_CACHE", str(tmp_path / "no-hf-cache"))
    monkeypatch.setattr(discovery, "_lm_studio_dirs", lambda: [])
    monkeypatch.setattr(discovery, "_server_candidates", lambda cfg: [])
    monkeypatch.setattr(probe, "_llama_cpp_version", lambda: "0.3.35")
    a = tmp_path / "A.gguf"
    a.write_bytes(b"placeholder")
    cfg = _cfg()
    diagnostic = DiagnosticSession(cfg, port=8420)
    loaded: list[str] = []

    def factory(path: str, n_ctx: int) -> FakeEngine:
        loaded.append(Path(path).stem)
        return FakeEngine()

    session = AppSession(cfg, engine_factory=factory, rss_fn=lambda: 150 * MIB)
    assert session.boot(str(a)).result() == "ok"
    return diagnostic, session, loaded


def test_stop_during_a_slow_probe_kills_it_and_records_nothing(monkeypatch, tmp_path):
    """C4: « Arrêter » during the probe of a hot-switched file: the child is gone at once,
    the previous model is back, nothing marks the file incompatible."""
    diagnostic, session, loaded = _diagnostic_and_session(monkeypatch, tmp_path)
    monkeypatch.setattr(diagnostic_module, "_probe_argv", _sleeper_argv)
    slow = tmp_path / "sonde-lente.gguf"
    slow.write_bytes(b"any bytes")
    mark = get_journal().last_seq()

    _, future = session.switch_model(ModelChoice("file", str(slow)), probe=diagnostic.probe_path)
    child = _wait_for_child(str(slow))
    stopped = time.monotonic()
    threading.Thread(target=session.stop).start()

    assert future.result(timeout=5) == "cancelled"
    assert time.monotonic() - stopped < 2
    assert not psutil.pid_exists(child.pid)  # killed and reaped
    assert _children_with(str(slow)) == []
    assert "sonde-lente" not in loaded and session.active_model()["label"] == "A"
    assert "failed_probes" not in config.read_settings()
    assert probe.failed_entry(str(slow)) is None and probe.probed_entry(str(slow)) is None
    events = get_journal().events_since(mark)
    assert not [e for e in events if e.kind == "harness_error"]
    ended = [e.payload for e in events if e.kind == "model_load_ended"][-1]
    assert (ended["status"], ended["reason_text"]) == (
        "cancelled",
        "Chargement arrêté : A est de nouveau actif.",
    )


def test_launch_probe_is_never_interruptible(monkeypatch, tmp_path):
    """The launch's diagnostic probes without a token: nothing can stop it (no « Arrêter »)."""
    seen: list = []
    monkeypatch.setattr(
        diagnostic_module,
        "_run_probe",
        lambda argv, cancel, timeout: seen.append(cancel) or None,
    )
    diagnostic, _, _ = _diagnostic_and_session(monkeypatch, tmp_path)
    candidate = discovery.ModelCandidate(
        source="explicit", status="found", path=str(tmp_path / "A.gguf"), name="A.gguf"
    )

    diagnostic._probe_candidate(candidate)

    assert seen == [None]


def test_probe_ending_in_the_slice_of_the_stop_records_nothing(monkeypatch, tmp_path):
    """The child ends (a failure) in the very slice « Arrêter » is pressed: the load reports
    `cancelled`, so nothing is recorded against the file."""
    diagnostic, _, _ = _diagnostic_and_session(monkeypatch, tmp_path)
    path = tmp_path / "course.gguf"
    path.write_bytes(b"bad")
    cancel = CancelToken()

    def ended_as_stopped(argv, cancel, timeout):  # noqa: ANN001, ANN202
        cancel.cancel()  # pressed while the child was ending
        failure = probe.ProbeResult(ok=False, path=argv[-1], reason="Architecture inconnue.")
        return subprocess.CompletedProcess(argv, 1, failure.model_dump_json(), "")

    monkeypatch.setattr(diagnostic_module, "_run_probe", ended_as_stopped)
    mark = get_journal().last_seq()

    assert diagnostic.probe_path(str(path), cancel) is None
    assert probe.failed_entry(str(path)) is None and "failed_probes" not in config.read_settings()
    assert not [e for e in get_journal().events_since(mark) if e.kind == "harness_error"]


def test_run_probe_checks_the_stop_before_returning_a_result():
    cancel = CancelToken()
    cancel.cancel()  # set while the child was already done

    done = diagnostic_module._run_probe(
        [sys.executable, "-c", "print('fini')"], cancel=cancel, timeout=30
    )

    assert done is None


# ---------- B1: the cap follows the total RAM ----------


@pytest.mark.parametrize(
    ("total_mb", "available_mb", "cap_mb", "budget_mb", "source"),
    [
        (16384, 16000, 4096, 4096, "default"),  # 25 % = 4 096 Mo: not above the minimum
        (16071, 9600, 4096, 4096, "default"),  # 25 % = 4 017 Mo: the minimum, 2.1.1 messages
        (32768, 15872, 8192, 8192, "ram_total"),  # CA2: 60 % of 15,5 Go = 9 523 Mo, the cap binds
        (32768, 10000, 8192, 6000, "ram_total"),  # the RAM share binds
        (65536, 60000, 16384, 16384, "ram_total"),
        (8192, 8000, 4096, 4096, "default"),  # small PC: the minimum, no lower
    ],
)
def test_dynamic_cap_follows_the_total_ram(
    monkeypatch, total_mb, available_mb, cap_mb, budget_mb, source
):
    _ram(monkeypatch, total_mb, available_mb)
    budget = _cfg().memory_budget

    assert (budget.cap_bytes, budget.bytes, budget.cap_source) == (
        cap_mb * MIB,
        budget_mb * MIB,
        source,
    )


def test_ca1_messages_on_a_16_go_pc_are_those_of_2_1_1(monkeypatch):
    _ram(monkeypatch, 16071, 9600)
    budget = _cfg().memory_budget

    assert budget.calc_fr() == (
        f"plafond [memory] budget_mb de 4{NB}096 Mo, plus petit que 60{PCT} des 9{NB}600 Mo de "
        f"RAM disponibles au lancement (5{NB}760 Mo), sur 16{NB}071 Mo"
    )
    assert budget.short_fr() == "= plafond [memory] budget_mb"


def test_ca2_a_5_go_model_is_accepted_on_32_go_with_15_5_go_free(monkeypatch):
    _ram(monkeypatch, 32768, 15872)
    cfg = _cfg()

    assert LoadRegistry(cfg.memory_budget, 0, rss_fn=lambda: 0).check("B", 5 * GIB) is None
    assert cfg.memory_budget.calc_fr() == (
        f"plafond de 8{NB}192 Mo = 25{PCT} des 32,0 Go de RAM, plus petit que 60{PCT} des "
        f"15{NB}872 Mo de RAM disponibles au lancement (9{NB}523 Mo), sur 32{NB}768 Mo"
    )
    assert _memory_check(cfg)["status"] == "ok"


def test_ram_total_cap_short_and_other_languages(monkeypatch):
    _ram(monkeypatch, 32768, 4000)  # RAM-limited: 60 % of 4 000 Mo under the 8 192 Mo cap
    budget = _cfg().memory_budget

    assert budget.calc_fr().startswith(f"60{PCT} des 4{NB}000 Mo de RAM disponibles")
    assert "sous le plafond de 8" in budget.calc_fr()
    _ram(monkeypatch, 32768, 30000)
    capped = _cfg().memory_budget
    assert capped.short_fr() == f"= plafond de 8{NB}192 Mo = 25{PCT} des 32,0 Go de RAM"
    assert "cap of 8,192 MB = 25% of the 32.0 GB of RAM" in capped.short_fr(lang="en")
    assert "Obergrenze von 8.192 MB = 25" in capped.short_fr(lang="de")


def test_written_budget_mb_stays_the_imposed_cap(monkeypatch):
    _ram(monkeypatch, 65536, 60000)
    budget = _cfg(budget_mb=6144).memory_budget

    assert (budget.cap_bytes, budget.bytes, budget.cap_source) == (
        6144 * MIB,
        6144 * MIB,
        "setting",
    )
    assert "[memory] budget_mb de 6" in budget.calc_fr()
    assert budget.short_fr() == "= plafond [memory] budget_mb"


def test_ca6_fixed_ignores_the_total_ram(monkeypatch):
    _ram(monkeypatch, 65536, 60000)
    assert _cfg(budget_mode="fixed", budget_mb=6144).memory_budget.bytes == 6144 * MIB
    # Fixed without budget_mb: the minimum, never the proportional cap.
    assert _cfg(budget_mode="fixed").memory_budget.bytes == 4096 * MIB


def test_unreadable_ram_cap_is_4096_by_default(monkeypatch):
    def unreadable():  # noqa: ANN202
        raise OSError("RAM illisible")

    monkeypatch.setattr(config, "system_memory", unreadable)
    budget = _cfg().memory_budget

    assert (budget.cap_bytes, budget.cap_source) == (4096 * MIB, "default")
    assert config.compute_memory_budget("dynamic", None, 0.6).cap_bytes == 4096 * MIB


@pytest.mark.parametrize(
    ("value", "cap_mb"),
    [
        (0.5, 16384),
        (0.9, 16384),  # bounded to 0,5
        (0.1, 4096),
        (0.01, 4096),  # bounded to 0,1: 3 276 Mo, under the minimum
        ("abc", 8192),  # unreadable: 0,25
        (True, 8192),
        (float("nan"), 8192),
    ],
)
def test_budget_total_ratio_is_bounded(monkeypatch, value, cap_mb):
    _ram(monkeypatch, 32768, 32000)

    assert _cfg(budget_total_ratio=value).memory_budget.cap_bytes == cap_mb * MIB


def test_ram_total_cap_said_when_the_available_ram_reads_zero(monkeypatch):
    # B1 review: the total read (32 Go) but no available RAM: the proportional cap is said as
    # such, never as a « [memory] budget_mb » nobody wrote.
    _ram(monkeypatch, 32768, 0)
    budget = _cfg().memory_budget

    assert (budget.bytes, budget.cap_source, budget.measured) == (8192 * MIB, "ram_total", False)
    assert budget.calc_fr() == (
        f"plafond de 8{NB}192 Mo = 25{PCT} des 32,0 Go de RAM, RAM du poste non mesurée"
    )
    assert "budget_mb" not in budget.calc_fr(lang="en")


@pytest.mark.parametrize("value", [float("inf"), True, -5, "abc"])
def test_invalid_budget_mb_follows_the_total_ram(monkeypatch, value):
    _ram(monkeypatch, 32768, 30000)
    budget = _cfg(budget_mb=value).memory_budget

    assert (budget.cap_bytes, budget.cap_source) == (8192 * MIB, "ram_total")


def test_budget_total_ratio_has_no_effect_with_a_written_budget_mb(monkeypatch):
    _ram(monkeypatch, 65536, 60000)
    budget = _cfg(budget_mb=6144, budget_total_ratio=0.5).memory_budget

    assert (budget.cap_bytes, budget.cap_source) == (6144 * MIB, "setting")
