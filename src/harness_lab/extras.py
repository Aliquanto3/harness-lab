"""The optional extras HarnessLab installs itself (story S13): a closed list with their sizes,
the one `uv sync` run behind every « Installer » button, and its output made safe to show.
Nothing here builds a shell line: the command is a list of arguments, and a name outside
`EXTRAS_MB` never reaches it."""

from __future__ import annotations

import os
import re
import subprocess
import sys
import threading
import time
from collections.abc import Callable, Iterator, Sequence
from pathlib import Path
from typing import Any
from urllib.parse import unquote

# Each extra of `pyproject.toml` and what it adds on disk, in Mo: the only place it is said
# to the application (docs/installation.md gives the same figures to the installer).
EXTRAS_MB: dict[str, int] = {
    "compression": 285,
    "guardrails": 500,
    "rag-alt": 390,
    "greenops": 150,
    "decision": 100,
    "otel": 5,
}
# What each extra is used through: imported in a fresh process once installed (`load_error`).
MODULES: dict[str, tuple[str, ...]] = {
    # `import headroom` is lazy: its native parts, else loaded at the first compression.
    "compression": ("headroom._core", "tiktoken"),
    "guardrails": (
        "onnxruntime",
        "tokenizers",
        "presidio_analyzer",
        "presidio_anonymizer",
        "spacy",
        "fr_core_news_sm",
    ),
    "rag-alt": ("faiss", "lancedb"),
    "greenops": ("codecarbon.emissions_tracker",),
    "decision": ("onnxruntime", "tokenizers"),
    "otel": ("opentelemetry.sdk.trace", "opentelemetry.exporter.otlp.proto.common.trace_encoder"),
}
TIMEOUT_S = 600
LOAD_TIMEOUT_S = 180  # spaCy and Presidio: 11 s on a fast PC, far more under an antivirus
GRACE_S = 3.0  # closing HarnessLab: what a running child gets to end by itself (AD-21)
POLL_S = 0.2
OUTPUT_CHARS = 1500  # the end of uv's output that reaches the screen and the journal

# A secret's value in the environment (proxy password, token, key) is masked wherever it is.
_SECRET_NAMES = re.compile(r"TOKEN(?!IZ)|SECRET|PASSWORD|PASSWD|API_?KEY")  # not TOKENIZERS_*
_URL_NAMES = ("PROXY", "INDEX_URL", "UV_INDEX", "FIND_LINKS")
_CREDENTIALS = (
    re.compile(r"(?<=://)[^\s/]*@"),  # scheme://user:password@host
    re.compile(r"(?<![\w/.-])[^\s/:@'\"=]+:[^\s/'\"]*@(?=[\w.-]+)"),  # user:password@host
)
_HEADER = re.compile(r"(?i)((?:proxy-)?authorization\s*[:=]\s*)[^\r\n]+")
_PARAMETER = re.compile(r"(?i)((?:token|password|passwd|secret|api_?key|signature)=)[^&\s'\"]+")


def sync_args(*extras: str) -> list[str]:
    """`uv`'s arguments (without the `uv` program) that add `extras` to the environment.
    `--inexact` keeps the extras already installed: a plain `uv sync --extra X` would
    uninstall every other extra (docs/installation.md)."""
    args = ["sync"]
    for extra in extras:
        args += ["--extra", extra]
    return [*args, "--inexact"]


def _secrets() -> list[str]:
    found: set[str] = set()
    for name, value in os.environ.items():
        upper = name.upper()
        if _SECRET_NAMES.search(upper):
            found.add(value)
        if any(part in upper for part in _URL_NAMES):
            for url in value.split():
                # Up to the last « @ »: a password typed as it is may hold a « / ».
                user = url.rpartition("://")[2].rpartition("@")[0]
                password = user.partition(":")[2]
                if password:
                    found |= {password, unquote(password), user}
    return sorted((s for s in found if len(s) >= 4), key=len, reverse=True)


def safe_output(text: str) -> str:
    """uv's output with no secret, then its end only. Masked before cutting: a cut in the
    middle of a proxy address would leave its password without the pattern around it."""
    for secret in _secrets():
        text = text.replace(secret, "***")
    for pattern in _CREDENTIALS:
        text = pattern.sub("***@", text)
    text = _HEADER.sub(r"\1***", text)
    text = _PARAMETER.sub(r"\1***", text).strip()
    return text if len(text) <= OUTPUT_CHARS else "…" + text[-OUTPUT_CHARS:]


class InstallStopped(Exception):
    """HarnessLab closes: the child was ended, nothing is left to say."""


def run_program(
    args: list[str], *, stop: threading.Event, timeout: float, **kw: Any
) -> subprocess.CompletedProcess[str]:
    """The one place an « Installer » starts a program (the end-to-end run replaces this).
    `stop` (HarnessLab closes) leaves it `GRACE_S`, then kills it and raises
    `InstallStopped`: no child outlives HarnessLab (AD-21). Its own console or session: a
    Ctrl+C in HarnessLab's window does not cut it without that delay."""
    if stop.is_set():
        raise InstallStopped
    if sys.platform == "win32":
        kw["creationflags"] = subprocess.CREATE_NO_WINDOW
    else:
        kw["start_new_session"] = True
    proc = subprocess.Popen(
        args,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        **kw,
    )
    deadline = time.monotonic() + timeout
    stopping = False
    while True:
        try:
            out, err = proc.communicate(timeout=POLL_S)  # retried without losing any output
            return subprocess.CompletedProcess(args, proc.returncode, out, err)
        except subprocess.TimeoutExpired:
            pass
        if stop.is_set() and not stopping:
            stopping, deadline = True, min(deadline, time.monotonic() + GRACE_S)
        if time.monotonic() >= deadline:
            proc.kill()
            proc.wait()
            if stopping:
                raise InstallStopped
            raise subprocess.TimeoutExpired(args, timeout)


def uv_program() -> str:
    """The uv that launched this process (`uv run` sets `UV`), else the one on PATH, by its
    whole path: a bare name would let Windows start a `uv.exe` of the current folder."""
    if found := os.environ.get("UV"):
        return found
    name = "uv.exe" if sys.platform == "win32" else "uv"
    for entry in os.get_exec_path():
        folder = Path(entry.strip('"'))
        if folder.is_absolute() and os.access(folder / name, os.X_OK):
            return str(folder / name)
    raise FileNotFoundError("uv")


def _marker(environment: str, extra: str) -> Path:
    return Path(environment) / f".harness-lab-install-{extra}"


def interrupted(environment: str) -> list[str]:
    """The extras whose installation was cut (HarnessLab closed, workstation off): their
    packages may be there by halves, though a module's file is found."""
    return [extra for extra in EXTRAS_MB if _marker(environment, extra).exists()]


def _incomplete(environment: str) -> list[str]:
    """The packages uv was writing when it was cut. It writes INSTALLER last, and takes a
    package without it for installed: only `--reinstall-package` completes it."""
    root = Path(environment)
    folders = [*root.glob("Lib/site-packages"), *root.glob("lib/python*/site-packages")]
    return sorted(
        {
            info.name.removesuffix(".dist-info").rpartition("-")[0]
            for folder in folders
            for info in folder.glob("*.dist-info")
            if not (info / "INSTALLER").exists()
        }
    )


def run_install(
    extra: str,
    *,
    cwd: os.PathLike[str] | str,
    environment: str,
    stop: threading.Event | None = None,
) -> str | None:
    """Add `extra` to `environment` (this very one): `None` once done, else what to show of
    the failure. `KeyError` for a name outside `EXTRAS_MB`, before anything is started;
    `InstallStopped` when `stop` cut it, its marker left for the next launch."""
    if extra not in EXTRAS_MB:
        raise KeyError(extra)
    marker = _marker(environment, extra)
    try:
        args = [
            uv_program(),
            *sync_args(extra),
            "--locked",
            # Never rewrites HarnessLab's own launcher, locked by Windows while it runs.
            "--no-install-project",
        ]
        for package in _incomplete(environment):
            args += ["--reinstall-package", package]
        if Path(environment).is_dir():
            marker.touch()
        done = run_program(
            args,
            stop=stop or threading.Event(),
            timeout=TIMEOUT_S,
            cwd=cwd,
            # install.ps1 puts the environment under %LOCALAPPDATA%, not in the project.
            env={
                **os.environ,
                "UV_PROJECT_ENVIRONMENT": environment,
                "UV_NO_PROGRESS": "1",
                "NO_COLOR": "1",
            },
        )
        # Kept after a failure that left a package by halves, as after a cut.
        if done.returncode == 0 or not _incomplete(environment):
            marker.unlink(missing_ok=True)
    except (OSError, subprocess.SubprocessError) as exc:
        return safe_output(f"{type(exc).__name__}: {exc}")
    if done.returncode == 0:
        return None
    return safe_output(done.stderr or done.stdout or "") or f"uv sync: code {done.returncode}"


def run_installs(
    names: Sequence[str],
    *,
    cwd: os.PathLike[str] | str,
    environment: str,
    stop: threading.Event | None = None,
    before: Callable[[str], bool] = lambda extra: True,
) -> Iterator[tuple[str, str | None]]:
    """U6: `run_install` for a list, one `uv sync` each, in order: each extra with its failure
    (`None`: done), which does not stop the next ones. The whole list is checked now, before
    anything is started (`KeyError`). `before(extra)` announces one; `False` ends the list.
    `InstallStopped` ends it too."""
    for extra in names:
        if extra not in EXTRAS_MB:
            raise KeyError(extra)

    def each() -> Iterator[tuple[str, str | None]]:
        for extra in names:
            if not before(extra):
                return
            try:
                failure = run_install(extra, cwd=cwd, environment=environment, stop=stop)
            except InstallStopped:
                raise
            except Exception as exc:  # noqa: BLE001 - AD-16: a failure said, the next one starts
                failure = safe_output(f"{type(exc).__name__}: {exc}")
            yield extra, failure

    return each()


def load_error(modules: Sequence[str], *, stop: threading.Event | None = None) -> str | None:
    """Why `modules` do not import, or `None`. In a fresh process: a library blocked by the
    workstation is seen, and this one keeps its memory (AD-8: loaded at first use only)."""
    try:
        done = run_program(
            [sys.executable, "-I", "-c", f"import {', '.join(modules)}"],
            stop=stop or threading.Event(),
            timeout=LOAD_TIMEOUT_S,
            env={**os.environ, "HF_HUB_OFFLINE": "1"},
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return safe_output(f"{type(exc).__name__}: {exc}")
    if done.returncode == 0:
        return None
    return safe_output(done.stderr or "") or f"import: code {done.returncode}"
