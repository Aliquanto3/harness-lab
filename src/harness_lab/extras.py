"""Story B5b (review): the one `uv sync` command that installs an optional extra, shown to the
installer in the « Pour l'installateur » detail and run by the brick's « Installer »
(`AppSession._run_install_extra`). `--inexact` keeps the extras already installed: a plain
`uv sync --extra X` would uninstall every other extra (docs/installation.md)."""

from __future__ import annotations


def sync_args(*extras: str) -> list[str]:
    """`uv`'s arguments (without the `uv` program) that add `extras` to the environment."""
    args = ["sync"]
    for extra in extras:
        args += ["--extra", extra]
    return [*args, "--inexact"]


def install_command(*extras: str) -> str:
    """The command line the installer types, from HarnessLab's folder."""
    return " ".join(["uv", *sync_args(*extras)])
