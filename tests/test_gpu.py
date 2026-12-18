"""B2 (T2): the graphics card detection, `[memory] gpu`, and the diagnostic's sentence.
`nvidia-smi` and `pynvml` are the external boundary: replaced by doubles."""

from __future__ import annotations

import subprocess
import sys
import threading
import time
import types

import pytest

from harness_lab import config
from harness_lab.models import gpu
from harness_lab.models.gpu import GpuInfo
from harness_lab.session.diagnostic import DiagnosticSession
from harness_lab.trace.journal import get_journal

MIB = 1024 * 1024
_REAL_DETECT = gpu.detect_gpus  # before the autouse pin of conftest.py
NB = "\u202f"  # the French thousands separator


@pytest.fixture
def real_detect(monkeypatch):
    """Undo the autouse pin: the real `detect_gpus`, no pynvml."""
    monkeypatch.setattr(gpu, "detect_gpus", _REAL_DETECT)
    monkeypatch.setattr(gpu, "_hanging", None)  # B3: no detection left hanging by another test
    monkeypatch.setitem(sys.modules, "pynvml", None)  # import raises ImportError


def _smi(monkeypatch, stdout="", returncode=0, raises=None, found="nvidia-smi"):
    calls = []

    def run(argv, **kw):
        calls.append((argv, kw))
        if raises:
            raise raises
        return subprocess.CompletedProcess(argv, returncode, stdout, "")

    monkeypatch.setattr(gpu.shutil, "which", lambda name: found)
    monkeypatch.setattr(gpu.subprocess, "run", run)
    return calls


def test_nvidia_smi_one_card(real_detect, monkeypatch):
    calls = _smi(monkeypatch, "NVIDIA GeForce RTX 4070, 12282, 10950\n")
    assert gpu.detect_gpus() == [
        GpuInfo("NVIDIA GeForce RTX 4070", 12282 * MIB, 10950 * MIB, "nvidia-smi")
    ]
    argv, kw = calls[0]
    assert argv[1:] == [
        "--query-gpu=name,memory.total,memory.free",
        "--format=csv,noheader,nounits",
    ]
    assert 1.0 < kw["timeout"] <= 1.5  # what NVML (absent here) left of the 1.5 s
    assert (kw["encoding"], kw["errors"]) == ("utf-8", "replace")  # not the locale's page


def test_nvidia_smi_two_cards_and_unknown_memory(real_detect, monkeypatch):
    _smi(monkeypatch, "Card A, 8192, 100\nCard B, [N/A], [N/A]\n")
    assert gpu.detect_gpus() == [
        GpuInfo("Card A", 8192 * MIB, 100 * MIB, "nvidia-smi"),
        GpuInfo("Card B", None, None, "nvidia-smi"),
    ]


@pytest.mark.parametrize("stdout", ["", "\n", "not csv at all\n", "a, b\n"])
def test_nvidia_smi_empty_or_unreadable(real_detect, monkeypatch, stdout):
    _smi(monkeypatch, stdout)
    assert gpu.detect_gpus() == []


def test_nvidia_smi_failing_exit_code(real_detect, monkeypatch):
    _smi(monkeypatch, "Card A, 8192, 100\n", returncode=9)
    assert gpu.detect_gpus() == []


def test_nvidia_smi_timeout(real_detect, monkeypatch):
    _smi(monkeypatch, raises=subprocess.TimeoutExpired("nvidia-smi", 1.5))
    assert gpu.detect_gpus() == []


def test_nvidia_smi_os_error(real_detect, monkeypatch):
    _smi(monkeypatch, raises=OSError("no"))
    assert gpu.detect_gpus() == []


def test_nvidia_smi_binary_absent(real_detect, monkeypatch):
    calls = _smi(monkeypatch, "Card A, 1, 1\n", found=None)
    assert gpu.detect_gpus() == []
    assert calls == []


def test_pynvml_present(real_detect, monkeypatch):
    fake = types.SimpleNamespace(
        nvmlInit=lambda: None,
        nvmlShutdown=lambda: None,
        nvmlDeviceGetCount=lambda: 1,
        nvmlDeviceGetHandleByIndex=lambda i: i,
        nvmlDeviceGetName=lambda h: b"NVIDIA Test",
        nvmlDeviceGetMemoryInfo=lambda h: types.SimpleNamespace(total=8 * 1024 * MIB, free=MIB),
    )
    monkeypatch.setitem(sys.modules, "pynvml", fake)
    calls = _smi(monkeypatch, "never, 1, 1\n")
    assert gpu.detect_gpus() == [GpuInfo("NVIDIA Test", 8 * 1024 * MIB, MIB, "nvml")]
    assert calls == []  # nvidia-smi is not run when NVML answered


def test_pynvml_without_driver_falls_back_to_nvidia_smi(real_detect, monkeypatch):
    def boom():
        raise RuntimeError("NVML Shared Library Not Found")

    monkeypatch.setitem(sys.modules, "pynvml", types.SimpleNamespace(nvmlInit=boom))
    _smi(monkeypatch, "Card A, 2, 1\n")
    assert gpu.detect_gpus() == [GpuInfo("Card A", 2 * MIB, MIB, "nvidia-smi")]


def test_hanging_nvml_is_cut_at_the_timeout(real_detect, monkeypatch):
    """CA5: `nvmlInit` has no timeout of its own; the detection still returns in time."""
    release = threading.Event()
    monkeypatch.setitem(
        sys.modules, "pynvml", types.SimpleNamespace(nvmlInit=lambda: release.wait(10))
    )
    _smi(monkeypatch, "Card A, 2, 1\n")
    start = time.monotonic()
    try:
        assert gpu.detect_gpus(timeout=0.3) == []
        assert time.monotonic() - start < 1.0
    finally:
        release.set()
        if gpu._hanging is not None:
            gpu._hanging.join(5)


def test_a_hanging_detection_never_starts_a_second_thread(real_detect, monkeypatch):
    """B3: each load reads the card again; a hanging NVML keeps one thread, not one per load."""
    release = threading.Event()
    entered: list[int] = []

    def init() -> None:
        entered.append(1)
        release.wait(10)

    monkeypatch.setitem(sys.modules, "pynvml", types.SimpleNamespace(nvmlInit=init))
    _smi(monkeypatch, "Card A, 2, 1\n")
    try:
        assert gpu.detect_gpus(timeout=0.2) == []
        start = time.monotonic()
        assert gpu.free_vram_per_card(timeout=0.2) is None  # no card seen, at once
        assert time.monotonic() - start < 0.1
        assert entered == [1]
    finally:
        release.set()
        gpu._hanging.join(5)
    assert gpu.detect_gpus(timeout=1.0) != []  # the driver answers again: read as before


# ---------- the budget and the diagnostic ----------


def _cfg(**memory) -> config.Config:
    cfg = config.load_config()
    cfg.values["memory"] = {"load_margin_mb": 0, **memory}
    return cfg


def _message(cfg: config.Config) -> str:
    mark = get_journal().last_seq()
    DiagnosticSession(cfg, port=8420).check_memory()
    return [
        e.payload
        for e in get_journal().events_since(mark)
        if e.kind == "diagnostic_check" and e.payload["check"] == "memory"
    ][-1]["message_text"]


def test_no_card(monkeypatch):
    cfg = _cfg()
    assert cfg.memory_budget.gpus == ()
    assert cfg.memory_budget.vram_free_bytes is None
    assert _message(cfg).endswith("). Aucune carte graphique vue.")


def test_one_card_sentence(monkeypatch):
    card = GpuInfo("NVIDIA GeForce RTX 4070", 12282 * MIB, 10950 * MIB, "nvml")
    monkeypatch.setattr(gpu, "detect_gpus", lambda timeout=1.5: [card])
    cfg = _cfg()
    assert cfg.memory_budget.gpus == (card,)
    assert cfg.memory_budget.vram_free_bytes == 10950 * MIB
    assert _message(cfg).endswith(
        f"Carte graphique : NVIDIA GeForce RTX 4070, 12{NB}282 Mo de mémoire vidéo, "
        f"dont 10{NB}950 Mo libres."
    )


def test_two_cards_and_unknown_memory(monkeypatch):
    cards = [
        GpuInfo("A", 1024 * MIB, 512 * MIB, "nvml"),
        GpuInfo("B", None, None, "nvidia-smi"),
        GpuInfo("C", 2048 * MIB, None, "nvml"),
    ]
    monkeypatch.setattr(gpu, "detect_gpus", lambda timeout=1.5: cards)
    budget = _cfg().memory_budget
    assert budget.vram_free_bytes == 512 * MIB
    assert budget.gpu_fr() == (
        f"Cartes graphiques : A, 1{NB}024 Mo de mémoire vidéo, dont 512 Mo libres ; "
        f"B, mémoire vidéo inconnue ; C, 2{NB}048 Mo de mémoire vidéo."
    )
    assert "video memory unknown" in budget.gpu_fr("en")
    assert "Grafikspeicher unbekannt" in budget.gpu_fr("de")


def test_off_calls_nothing(monkeypatch):
    def called(timeout=1.5):
        raise AssertionError("detect_gpus must not be called")

    monkeypatch.setattr(gpu, "detect_gpus", called)
    cfg = _cfg(gpu="off")
    assert cfg.memory_budget.gpu_mode == "off"
    assert cfg.memory_budget.gpus == ()
    assert _message(cfg).endswith("Carte graphique ignorée ([memory] gpu = off).")


@pytest.mark.parametrize("value", ["auto", "AUTO", "maybe", 3, True])
def test_other_values_mean_auto(monkeypatch, value):
    seen = []
    monkeypatch.setattr(gpu, "detect_gpus", lambda timeout=1.5: seen.append(1) or [])
    assert _cfg(gpu=value).memory_budget.gpu_mode == "auto"
    assert seen == [1]


def test_detected_once_per_config(monkeypatch):
    """T2: read once at launch: the budget, the diagnostic and a second read reuse it."""
    seen = []
    monkeypatch.setattr(gpu, "detect_gpus", lambda timeout=1.5: seen.append(1) or [])
    cfg = _cfg()
    cfg.memory_budget  # noqa: B018 - as cli.py does at launch
    _message(cfg)
    assert cfg.memory_budget_bytes > 0
    assert seen == [1]


def test_sentence_in_three_languages():
    budget = _cfg().memory_budget
    assert budget.gpu_fr("en") == "No graphics card seen."
    assert budget.gpu_fr("de") == "Keine Grafikkarte erkannt."


# ---------- B3: the free video memory, read again at a load's check ----------


@pytest.mark.parametrize(
    ("cards", "free"),
    [
        ([], None),  # no card seen
        ([GpuInfo("A", 8 * 1024**3, 6 * 1024**3, "nvml")], [6 * 1024**3]),
        (
            [GpuInfo("A", 4 * 1024**3, 1024**3, "nvidia-smi"), GpuInfo("B", 12, 10, "nvidia-smi")],
            [1024**3, 10],
        ),
        ([GpuInfo("A", None, None, "nvidia-smi")], []),  # seen, its free memory unreadable
    ],
)
def test_free_vram_per_card(monkeypatch, cards, free):
    timeouts: list[float] = []

    def detect(timeout: float = 1.5) -> list[GpuInfo]:
        timeouts.append(timeout)
        return cards

    monkeypatch.setattr(gpu, "detect_gpus", detect)
    assert gpu.free_vram_per_card() == free
    assert gpu.free_vram_per_card(0.4) == free
    assert timeouts == [1.5, 0.4]  # the same bounded detection, read again at each call
