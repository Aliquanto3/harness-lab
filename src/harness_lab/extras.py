"""The optional extras HarnessLab installs itself (story S13): a closed list with their sizes,
the one `uv sync` run behind every « Installer » button, and its output made safe to show.
Nothing here builds a shell line: the command is a list of arguments, and a name outside
`EXTRAS_MB` never reaches it."""

from __future__ import annotations

import os
import re
import subprocess
from typing import Any
from urllib.parse import unquote, urlsplit

from harness_lab.messages import missing_extra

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
TIMEOUT_S = 600
OUTPUT_CHARS = 1500  # the end of uv's output that reaches the screen and the journal

# A secret's value in the environment (proxy password, token, key) is masked wherever it is.
_SECRET_NAMES = ("TOKEN", "SECRET", "PASSWORD", "PASSWD", "API_KEY", "APIKEY")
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


def install_command(*extras: str) -> str:
    """The command line the installer types, from HarnessLab's folder."""
    return " ".join(["uv", *sync_args(*extras)])


def _secrets() -> list[str]:
    found: set[str] = set()
    for name, value in os.environ.items():
        upper = name.upper()
        if any(part in upper for part in _SECRET_NAMES):
            found.add(value)
        if any(part in upper for part in _URL_NAMES):
            for url in value.split():
                try:
                    parts = urlsplit(url if "://" in url else f"//{url}")
                    password = parts.password
                except ValueError:
                    continue
                if password:
                    found |= {password, unquote(password), parts.netloc.rpartition("@")[0]}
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


def run_uv(args: list[str], **kw: Any) -> subprocess.CompletedProcess[str]:
    """The one program an « Installer » starts (the end-to-end run replaces this)."""
    return subprocess.run(args, **kw)


def run_install(extra: str, *, cwd: os.PathLike[str] | str, environment: str) -> str | None:
    """Add `extra` to `environment` (this very one): `None` once done, else what to show of
    the failure. `KeyError` for a name outside `EXTRAS_MB`, before anything is started."""
    if extra not in EXTRAS_MB:
        raise KeyError(extra)
    args = [
        # `UV`: the uv that launched this process (`uv run`), else the one on PATH.
        os.environ.get("UV", "uv"),
        *sync_args(extra),
        "--locked",
        # Never rewrites HarnessLab's own launcher, locked by Windows while it runs.
        "--no-install-project",
    ]
    try:
        done = run_uv(
            args,
            cwd=cwd,
            # install.ps1 puts the environment under %LOCALAPPDATA%, not in the project.
            env={
                **os.environ,
                "UV_PROJECT_ENVIRONMENT": environment,
                "UV_NO_PROGRESS": "1",
                "NO_COLOR": "1",
            },
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=TIMEOUT_S,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return safe_output(f"{type(exc).__name__}: {exc}")
    if done.returncode == 0:
        return None
    return safe_output(done.stderr or done.stdout or "") or f"uv sync: code {done.returncode}"


__all__ = ["EXTRAS_MB", "install_command", "missing_extra", "run_install", "safe_output"]
