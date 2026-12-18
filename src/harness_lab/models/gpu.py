"""B2 (T2): the graphics card(s) the machine shows, read once at launch.

NVML through `pynvml` when it is importable (no dependency is added), else `nvidia-smi`. Any
failure (absent, slow, unreadable) gives an empty list: the detection never raises, never
installs anything and is bounded by `timeout`. It is called where `system_memory()` is, never
during a turn."""

from __future__ import annotations

import shutil
import subprocess
import sys
import threading
import time
from dataclasses import dataclass
from typing import Any, Literal

_MIB = 1024 * 1024


@dataclass(frozen=True)
class GpuInfo:
    name: str
    total_bytes: int | None
    free_bytes: int | None
    source: Literal["nvml", "nvidia-smi"]


def _text(value: Any) -> str:
    return value.decode("utf-8", "replace") if isinstance(value, bytes) else str(value)


def _from_nvml() -> list[GpuInfo]:
    try:
        import pynvml  # type: ignore[import-not-found,unused-ignore]
    except Exception:  # noqa: BLE001 - not installed, or its import failed
        return []
    try:
        pynvml.nvmlInit()
    except Exception:  # noqa: BLE001 - no driver
        return []
    try:
        found = []
        for index in range(int(pynvml.nvmlDeviceGetCount())):
            handle = pynvml.nvmlDeviceGetHandleByIndex(index)
            name = _text(pynvml.nvmlDeviceGetName(handle)).strip()
            memory = pynvml.nvmlDeviceGetMemoryInfo(handle)
            found.append(GpuInfo(name, int(memory.total), int(memory.free), "nvml"))
        return found
    except Exception:  # noqa: BLE001 - a half-read list is no list
        return []
    finally:
        try:
            pynvml.nvmlShutdown()
        except Exception:  # noqa: BLE001, S110
            pass


def _mib(field: str) -> int | None:
    try:
        return int(field.strip()) * _MIB
    except ValueError:
        return None  # "[N/A]", "[Not Supported]"


def _from_nvidia_smi(timeout: float) -> list[GpuInfo]:
    binary = shutil.which("nvidia-smi")
    if not binary:
        return []
    extra: dict[str, Any] = {}
    if sys.platform == "win32":
        extra["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
    try:
        done = subprocess.run(  # noqa: S603 - a binary found on the PATH, fixed arguments
            [
                binary,
                "--query-gpu=name,memory.total,memory.free",
                "--format=csv,noheader,nounits",
            ],
            capture_output=True,
            text=True,
            # Not the locale's code page (cp1252 under a French Windows): a non-ASCII byte
            # neither loses the card nor raises.
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
            stdin=subprocess.DEVNULL,
            **extra,
        )
    except Exception:  # noqa: BLE001 - timeout, OS error
        return []
    if done.returncode != 0:
        return []
    found = []
    for line in (done.stdout or "").splitlines():
        parts = [p.strip() for p in line.split(",")]
        if len(parts) < 3 or not parts[0]:
            continue
        name = ",".join(parts[:-2])
        found.append(GpuInfo(name, _mib(parts[-2]), _mib(parts[-1]), "nvidia-smi"))
    return found


# B3: a detection still hanging (NVML without a timeout): no second thread behind it.
_hanging: threading.Thread | None = None
_hanging_lock = threading.Lock()


def detect_gpus(timeout: float = 1.5) -> list[GpuInfo]:
    """The NVIDIA cards seen (NVML, else `nvidia-smi`), `[]` when there is none or on any error.

    The whole detection runs in a daemon thread bounded by `timeout`: a hanging NVML driver
    (`nvmlInit` has no timeout of its own) delays the launch by `timeout` at most (CA5);
    `nvidia-smi` gets the time NVML left. B3: while a previous detection still hangs, no
    card is seen and no other thread is started (one thread at most, however many loads)."""
    global _hanging
    with _hanging_lock:
        if _hanging is not None and _hanging.is_alive():
            return []
    deadline = time.monotonic() + timeout
    found: list[GpuInfo] = []

    def work() -> None:
        try:
            found.extend(_from_nvml() or _from_nvidia_smi(max(0.1, deadline - time.monotonic())))
        except Exception:  # noqa: BLE001, S110 - never an exception at launch
            pass

    worker = threading.Thread(target=work, name="harness-gpu-detect", daemon=True)
    worker.start()
    worker.join(timeout)
    if worker.is_alive():
        with _hanging_lock:
            _hanging = worker
        return []
    return list(found)


def free_vram_per_card(timeout: float = 1.5) -> list[int] | None:
    """B3: the free video memory of each card seen, read again now (a load's or a reload's
    check, never during a turn), by `detect_gpus` (same bound, never an exception). `None`
    when no card is seen; a card whose free memory is unreadable is left out."""
    cards = detect_gpus(timeout)
    if not cards:
        return None
    return [card.free_bytes for card in cards if card.free_bytes is not None]
