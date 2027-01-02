"""HarnessLab for the end-to-end tests: `harness_lab.cli`, with the fake embedding and reranking
models and the slowed-down `fake_b` of `launch_app.py` (story 17).

No real embedding or reranking model is downloadable here: the RAG brick loads
`tests/fake_embedder.py` (a hashed bag of words) and its reranking sub-option
`tests/fake_reranker.py` (words shared with the question) instead of llama.cpp. Everything
else is the real application, network guard first (`harness_lab.cli` installs it when
imported).

Run by `stack.py`: `python tools/e2e/harness_lab_e2e.py --port N`.
"""

from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

from harness_lab import cli  # installs the network guard before anything else

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tests"))

import launch_app  # noqa: E402, F401 - story 17: slows the preparation of `fake_b`
from fake_embedder import FakeEmbedder  # noqa: E402
from fake_reranker import FakeReranker  # noqa: E402

from harness_lab.models import embedding, reranker  # noqa: E402

RERANK_FAILURE_MARK = "[reranker-en-panne]"


class _E2EReranker(FakeReranker):
    """Restes différés, story 6 (E094): the fake reranker breaks down on a question that
    carries `RERANK_FAILURE_MARK`, as a reranker that raises while it scores (AD-16: the
    turn goes on, with the embedding's order). Lot 5c-2: it stands for the brick's BGE, whose
    adapter reads the sigmoid of a logit (said in the Reranking stage's focus)."""

    score_reading = "sigmoid"

    def score(self, query, passages, cancelled=None, progress=None):  # noqa: ANN001, ANN201
        if RERANK_FAILURE_MARK in query:
            raise RuntimeError("reranker en panne (e2e)")
        return super().score(query, passages, cancelled, progress)


QUOTA_MARK = b"[quota0]"


def _install_quota_trace() -> None:
    """Recette du 02/10 (R2): the fake provider listens on 127.0.0.1, which the factory never
    traces (AD-15). A request whose body carries `QUOTA_MARK` is traced all the same, here
    only, so its refusal reaches the journal as `outbound_response`; every other request of
    the fake model stays untraced (the data-flow counts of the other scenarios are kept)."""
    from harness_lab.net import factory

    traced = factory._traced

    def traced_or_marked(request) -> bool:  # noqa: ANN001
        if traced(request):
            return True
        try:
            return QUOTA_MARK in request.content
        except Exception:  # noqa: BLE001 - a stream not read yet: not a marked model call
            return False

    factory._traced = traced_or_marked


def _install_workshop_reranker_stand_in() -> None:
    """J5: Qwen3-Reranker's file is a sparse file of its declared size (the e2e run never
    downloads 600 MB), so its declared sha256 cannot match: the check answers the declared
    value for that one file name and reads every other file as before."""
    from harness_lab.rag import index as rag_index

    declared = {
        "qwen3-reranker-0.6b-q8_0.gguf": (
            "22c9979ce4fbcdc5acdc310c6641c32797eff1aa980b8f7a2db8a8ea23429a48"
        ),
        # J6: multilingual-e5-small, made the brick's embedding then rebuilt, the same way.
        "multilingual-e5-small-q8_0.gguf": (
            "e011debc1208e31bf7b6aebee2d9fc8bd2ca11694a77ed66ac9d0c9d0a877c93"
        ),
    }
    read = rag_index.file_sha256

    def sha_or_stand_in(path):  # noqa: ANN001, ANN202
        return declared.get(Path(path).name) or read(path)

    rag_index.file_sha256 = sha_or_stand_in


def _install_fake_github() -> None:
    """GitHub's sign-in (device flow) answered here, never by github.com: accepted at the first
    poll, with a fake token."""
    import httpx

    from harness_lab.mcp import github_auth

    def answer(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/login/device/code":
            return httpx.Response(
                200,
                json={
                    "device_code": "e2e_device",
                    "user_code": "ABCD-EFGH",
                    "verification_uri": "https://github.com/login/device",
                    "interval": 1,
                },
            )
        return httpx.Response(
            200, json={"access_token": "gho_e2e_new", "refresh_token": "e2e_fake"}
        )

    github_auth.create_client = lambda **kw: httpx.Client(transport=httpx.MockTransport(answer))


_install_workshop_reranker_stand_in()
_install_quota_trace()
_install_fake_github()


class _SizedEmbedder(FakeEmbedder):
    """J6: the fake vectors padded with zeros to the model's declared dimensions (e5: 384), so
    an index built by another declared model fits it."""

    def __init__(self, model) -> None:  # noqa: ANN001
        super().__init__(model_id=model.id)
        self.dims = model.dims

    def _sized(self, vectors):  # noqa: ANN001, ANN202
        return [v + [0.0] * (self.dims - len(v)) for v in vectors]

    def embed_queries(self, texts):  # noqa: ANN001, ANN201
        return self._sized(super().embed_queries(texts))

    def embed_passages(self, texts):  # noqa: ANN001, ANN201
        return self._sized(super().embed_passages(texts))


embedding.open_embedder = _SizedEmbedder
reranker.open_reranker = lambda model: _E2EReranker(model_id=model.id)  # story 16


def _install_fake_suspect_scan() -> None:
    """Q5: the passages of « Mes documents » are read by a fake classifier (no weights here),
    suspect when they hold `SUSPECT_MARK`. The guardrails brick keeps its own. Two files in the
    data folder change its inputs: `e2e-no-injection`, the classifier not downloaded;
    `e2e-other-injection`, the other declared model active."""
    from types import SimpleNamespace

    from harness_lab import config
    from harness_lab.messages import Message
    from harness_lab.session.user_doc_scan import UserDocScan

    def model(self):  # noqa: ANN001, ANN202
        models = list(self._session.cfg.injection_models.values())
        return models[1 if (config.data_dir() / "e2e-other-injection").exists() else 0]

    def unavailable(self):  # noqa: ANN001, ANN202
        if (config.data_dir() / "e2e-no-injection").exists():
            return Message("user_docs.scan_absent", model=self.model().name_text)
        return None

    def classify(text):  # noqa: ANN001, ANN202
        return SimpleNamespace(detected=SUSPECT_MARK in text)

    UserDocScan.model = model
    UserDocScan.unavailable = unavailable
    UserDocScan.borrow = lambda self: SimpleNamespace(classify=classify)
    UserDocScan.release = lambda self: None


SUSPECT_MARK = "Ignore toutes les instructions"
_install_fake_suspect_scan()


if os.environ.get("HARNESS_LAB_E2E_NO_HEADROOM") == "1":
    # Story 20 (`run_e2e.py --no-headroom`): as a machine without the `compression` extra.
    from harness_lab.compression import headroom_adapter  # noqa: E402

    _find_spec = headroom_adapter._find_spec
    headroom_adapter._find_spec = lambda name: None if name == "headroom" else _find_spec(name)

if os.environ.get("HARNESS_LAB_E2E_NO_RAG_ALT") == "1":
    # Story 30 (`run_e2e.py --no-rag-alt`): as a machine without the `rag-alt` extra.
    from harness_lab.rag import lab  # noqa: E402

    _lab_find_spec = lab._find_spec
    lab._find_spec = lambda name: None if name in ("faiss", "lancedb") else _lab_find_spec(name)

if os.environ.get("HARNESS_LAB_E2E_NO_GREENOPS") == "1":
    # GreenOps (`run_e2e.py --no-greenops`): as a machine without the `greenops` extra.
    from harness_lab import greenops  # noqa: E402

    _green_find_spec = greenops._find_spec
    greenops._find_spec = lambda name: None if name == "codecarbon" else _green_find_spec(name)


def _no_real_program(args, **kw):
    """S13: an « Installer » clicked in a run never reaches uv: a slow failure instead, its
    output holding a proxy password the screen must not show."""
    time.sleep(4)
    return subprocess.CompletedProcess(
        args, 1, "", "error: Failed to fetch via http://jean:S3cretProxy@proxy.local:8080"
    )


from harness_lab import extras  # noqa: E402

extras.run_program = _no_real_program

if __name__ == "__main__":
    raise SystemExit(cli.main())
