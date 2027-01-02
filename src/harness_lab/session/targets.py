"""Which model a render and a call are for (L2, AD-8, AD-11, AD-26).

`ACTIVE`, the default everywhere, is the session's active model. A `cloud` target is a
declared cloud model, opened by the session's own factory beside the active model (it costs
no memory). A `local` target is named but refused for now (`two_local`): one generative local
model at a time. The session alone opens, calls and closes the engines (`AppSession`).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from harness_lab.config import CloudModel, Config

TargetKind = Literal["active", "cloud", "local"]


@dataclass(frozen=True)
class ModelTarget:
    target_id: str  # "active" | "cloud:{entry.id}" | "local:{ref}" (an `ActiveModel.ref`)
    kind: TargetKind
    entry: CloudModel | None = None  # kind == "cloud"


ACTIVE = ModelTarget("active", "active")


def parse_target(cfg: Config, target_id: str) -> ModelTarget:
    """The target `target_id` names; `ValueError` when it names nothing known. A disabled
    cloud model is known: `AppSession._target_available` refuses it with its reason."""
    if target_id == ACTIVE.target_id:
        return ACTIVE
    kind, _, ref = target_id.partition(":")
    if kind == "cloud" and ref:
        entry = cfg.cloud_model(ref) or next(
            (m for m in cfg.cloud_models_disabled if m.id == ref), None
        )
        if entry is not None:
            return ModelTarget(target_id, "cloud", entry)
    elif kind == "local" and ref:
        return ModelTarget(target_id, "local")
    raise ValueError(f"unknown model target: {target_id!r}")
