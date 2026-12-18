"""B2 (T2): the graphics card(s) the machine shows, read once at launch.

NVML through `pynvml` when it is importable (no dependency is added), else `nvidia-smi`. Any
failure (absent, slow, unreadable) gives an empty list: the detection never raises, never
installs anything and is bounded by `timeout`. It is called where `system_memory()` is, never
during a turn."""

from __future__ import annotations

import shutil
import subprocess
import sys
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


def detect_gpus(timeout: float = 1.5) -> list[GpuInfo]:
    """The NVIDIA cards seen (NVML, else `nvidia-smi`), `[]` when there is none or on any error."""
    try:
        return _from_nvml() or _from_nvidia_smi(timeout)
    except Exception:  # noqa: BLE001 - never an exception at launch
        return []
