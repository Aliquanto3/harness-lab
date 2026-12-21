"""HarnessLab: a local, CPU-only agentic harness training demo."""

from importlib.metadata import PackageNotFoundError, version

try:  # the version of `pyproject.toml`, as installed by `uv sync`: never a second copy to bump
    __version__ = version("harness-lab")
except PackageNotFoundError:  # run from the sources without an install
    __version__ = "0+unknown"
