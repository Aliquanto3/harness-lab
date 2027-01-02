"""Starts the fake OpenAI server and HarnessLab on a throwaway data dir (end-to-end tests).

The fake model is declared as a cloud model in that data dir's `settings.json`, never in
`harness-lab.toml`; its key comes from the variable its `key_env` names. HarnessLab opens no
browser (`BROWSER=true`) and finds no local GGUF (`HF_HOME`, `OLLAMA_MODELS` in the dir).
Story 18: a fake llama-server and a fake Ollama (`fake_local_server.py`) run on free ports,
which `settings.json` gives as `[net.loopback_ports]`.
Lot D: HarnessLab's outbound network is cut by the launcher itself (`_env`, closed proxy), so
the run gives the same result on a connected workstation, behind a proxy or offline.

Run alone to explore by hand: `uv run python tools/e2e/stack.py` (Ctrl+C stops both);
`--network` keeps the workstation's proxies, so the real network stays reachable.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import tomllib
import urllib.request
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
KEY_ENV = "HARNESS_LAB_FAKE_API_KEY"
MODEL_ENTRY_ID = "fake"
# Story 17: a second fake model, for the hot switch; `launch_app.py` slows its loading.
SECOND_ENTRY_ID = "fake_b"
SECOND_MODEL = "faux-modele-b"
# Story 33: a third fake model that always reasons, for the locked reasoning card.
REASONING_ENTRY_ID = "fake_r"
REASONING_MODEL = "faux-modele-raisonne"
# A fourth fake model shaped as Gemini 3.x (`fake_openai.py`'s Gemini mode, by its name):
# the reasoning of the real `gemini` preset, read in harness-lab.toml.
GEMINI_ENTRY_ID = "fake_g"
GEMINI_MODEL = "gemini-e2e-flash-lite"
GEMINI_PROVIDER = "Faux Gemini (e2e)"
# Restes différés, story 6 (E135): a fifth fake model, priced, that never asks for `usage`
# (`stream_usage = false`, as the Mistral preset): its costs are estimated, said « ≈ ».
PRICED_ENTRY_ID = "fake_m"
PRICED_MODEL = "faux-modele-tarife"
PRICED_PROVIDER = "Faux fournisseur M (e2e)"
# Finition V1 (#28, #35): a sixth, in the shape of Anthropic's Messages API (`/v1/messages`
# of the fake server), for `reasoning_dropped`.
ANTHROPIC_ENTRY_ID = "fake_a"
ANTHROPIC_MODEL = "faux-claude"
ANTHROPIC_PROVIDER = "Faux Anthropic (e2e)"
# C5b: two fake providers whose lists the fake server serves (`/catalog/v1/models`, the key
# required, more than 20 models; `/router/v1/models`, OpenRouter's shape, public), neither with a
# key at first (their variables are never set). The six real providers of harness-lab.toml stay
# enabled: their lists are read through the closed proxy and fail, explained (CA7).
CATALOG_PROVIDER_ID = "e2e_catalog"
CATALOG_PROVIDER = "Fournisseur à liste (e2e)"
CATALOG_KEY_ENV = "HARNESS_LAB_E2E_CATALOG_KEY"
CATALOG_RECOMMENDED = "catalog-model-02"
# J9: the cloud embedding of the same provider (`/catalog/v1/embeddings` of the fake server).
CLOUD_EMBEDDING_ID = "e2e_embedding"
CLOUD_EMBEDDING_MODEL = "faux-embedding-cloud"
ROUTER_PROVIDER_ID = "e2e_router"
ROUTER_PROVIDER = "Relais public (e2e)"
ROUTER_KEY_ENV = "HARNESS_LAB_E2E_ROUTER_KEY"


# The launcher's own requests only reach the loopback: never through the workstation's proxy.
_loopback = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


EMBEDDING_FILE = "embedding/fake-e2e.gguf"
EMBEDDING_SIZE = 4096  # `fake_openai.MODEL_FILE_SIZE`
RERANKER_FILE = "reranker/fake-e2e.gguf"
RERANKER_SIZE = 2048  # `fake_openai.RERANKER_FILE_SIZE`


def _entry(
    fake_port: int, entry_id: str, provider: str, model: str, reasoning: dict | None = None
) -> dict:
    entry = {
        "id": entry_id,
        "provider": provider,
        "base_url": f"http://127.0.0.1:{fake_port}/v1",
        "model": model,
        "stream_usage": True,
        "tools": True,
        "context": 32768,
        "hosting_text": "Ce poste (faux serveur de test, boucle locale)",
        "training": "no",
        "notes_text": "Faux modèle scripté pour les tests de bout en bout.",
        # E3: two rows of the warning's table (« Offre », « Conditions relues le »).
        "offer_text": "Gratuit, sans quota (faux serveur).",
        "terms_checked": "2026-12-19",
        "key_env": KEY_ENV,
        # Story 29: as the Groq and Mistral presets, for the « LLM nu » screen.
        "sampling": ["temperature", "top_p"],
    }
    if reasoning is not None:
        entry["reasoning"] = reasoning
    return entry


def preset(preset_id: str) -> dict:
    """An entry of harness-lab.toml's `[[cloud.models]]`, as declared (never modified)."""
    with (REPO / "harness-lab.toml").open("rb") as f:
        models = tomllib.load(f)["cloud"]["models"]
    return next(m for m in models if m["id"] == preset_id)


def gemini_preset() -> dict:
    """The `gemini` entry of harness-lab.toml, as declared (never modified)."""
    return preset("gemini")


def _priced_entry(fake_port: int) -> dict:
    """E135: the Mistral preset's prices, no `usage` asked: every cost is an estimate. S21: read
    long ago, so that the « Modèles » page lists it among the prices to check again."""
    entry = _entry(fake_port, PRICED_ENTRY_ID, PRICED_PROVIDER, PRICED_MODEL)
    entry["stream_usage"] = False
    entry["pricing"] = preset("mistral")["pricing"] | {"checked": "2026-09-01"}
    return entry


def _gemini_entry(fake_port: int) -> dict:
    preset = gemini_preset()
    entry = _entry(
        fake_port, GEMINI_ENTRY_ID, GEMINI_PROVIDER, GEMINI_MODEL, reasoning=preset["reasoning"]
    )
    entry["pricing"] = preset["pricing"]  # FinOps: the preset's prices, for the cost lines
    entry["impacts"] = preset["impacts"]  # GreenOps: its EcoLogits names, for the footprint
    return entry


def _anthropic_entry(fake_port: int) -> dict:
    entry = _entry(fake_port, ANTHROPIC_ENTRY_ID, ANTHROPIC_PROVIDER, ANTHROPIC_MODEL)
    entry["api"] = "anthropic_messages"
    entry["auth_header"] = {"name": "x-api-key", "scheme": ""}
    entry["extra_headers"] = {"anthropic-version": "2023-06-01"}
    entry["sampling"] = ["temperature"]
    return entry


def rag_settings(fake_port: int, data_dir: Path) -> dict:
    """Story 15: the index in the data dir (absent at first, built from the RAG card, as on a
    fresh install), the fake embedding model (its file served by the fake server, over the
    loopback); story 16: the fake reranker's, likewise."""
    return {
        "index_path": str(data_dir / "rag_index.sqlite"),
        "embedding": {
            "id": "fake-embedding",
            "label_text": "Faux embedding (e2e)",
            "dims": 64,
            "load_path": EMBEDDING_FILE,
            "files": [
                {
                    "url": f"http://127.0.0.1:{fake_port}/_e2e/model.gguf",
                    "path": EMBEDDING_FILE,
                    "size": EMBEDDING_SIZE,
                }
            ],
        },
        # Story 16: the fake reranker, absent at first, its file served by the fake server.
        "reranker": {
            "id": "fake-reranker",
            "label_text": "Faux reranker (e2e)",
            "load_path": RERANKER_FILE,
            "files": [
                {
                    "url": f"http://127.0.0.1:{fake_port}/_e2e/reranker.gguf",
                    "path": RERANKER_FILE,
                    "size": RERANKER_SIZE,
                }
            ],
        },
    }


def _catalog_providers(fake_port: int) -> list[dict]:
    """C5b: the two fake providers, on the loopback, declared as `[[cloud.providers]]`."""
    base = f"http://127.0.0.1:{fake_port}"
    return [
        {
            "id": CATALOG_PROVIDER_ID,
            "provider": CATALOG_PROVIDER,
            "base_url": f"{base}/catalog/v1",
            "catalog": "openai",
            "key_env": CATALOG_KEY_ENV,
            "hosting_text": "Ce poste (faux serveur de test, boucle locale)",
            "training": "no",
            "notes_text": "Faux fournisseur scripté pour les tests de bout en bout.",
            "offer_text": "Gratuit, sans quota (faux serveur).",
            "terms_checked": "2026-12-19",
            "defaults": {"stream_usage": True, "sampling": ["temperature", "top_p"]},
        },
        {
            "id": ROUTER_PROVIDER_ID,
            "provider": ROUTER_PROVIDER,
            "base_url": f"{base}/router/v1",
            "catalog": "openrouter",
            "key_required_for_catalog": False,
            "key_env": ROUTER_KEY_ENV,
            "hosting_text": "Relais factice (e2e) puis l'hébergeur du modèle",
            "training": "unknown",
            "notes_text": "Faux relais scripté pour les tests de bout en bout.",
            "defaults": {"stream_usage": True},
        },
    ]


def settings(fake_port: int, data_dir: Path, llama_port: int = 0, ollama_port: int = 0) -> dict:
    """The `settings.json` override: six cloud models, all on the fake server (the third
    always reasons, story 33; the fourth is shaped as Gemini; the fifth is priced and never
    asks for `usage`, restes différés story 6; the sixth speaks Anthropic's Messages API,
    C5b: two fake providers whose model lists it serves, and a recommended model;
    finition V1); the RAG's
    index and fake embedding model (story 15); the ports of the fake local servers (story
    18)."""
    values: dict = {
        "rag": rag_settings(fake_port, data_dir),
        # A3 (Mo-01): the model marked « pour débuter »: the fake llama-server's, usable.
        "models": {"starter": "faux-llama-server"},
        "cloud": {
            "providers": _catalog_providers(fake_port),
            "embeddings": [
                {
                    "id": CLOUD_EMBEDDING_ID,
                    "provider_id": CATALOG_PROVIDER_ID,
                    "model": CLOUD_EMBEDDING_MODEL,
                    "dims": 64,
                    "max_tokens": 512,
                    "batch_max_inputs": 32,
                    "pricing": {"input_usd_per_mtok": 0.1, "checked": "2027-01-02"},
                }
            ],
            "models": [
                _entry(fake_port, MODEL_ENTRY_ID, "Faux fournisseur (e2e)", "harness-lab-fake"),
                _entry(fake_port, SECOND_ENTRY_ID, "Faux fournisseur B (e2e)", SECOND_MODEL),
                _entry(
                    fake_port,
                    REASONING_ENTRY_ID,
                    "Faux fournisseur R (e2e)",
                    REASONING_MODEL,
                    reasoning={"format": "field", "always": True},
                ),
                _gemini_entry(fake_port),
                _priced_entry(fake_port),
                _anthropic_entry(fake_port),
                # C5b: the recommended model of the fake list provider.
                {
                    "id": "e2e_catalog_reco",
                    "provider_id": CATALOG_PROVIDER_ID,
                    "model": CATALOG_RECOMMENDED,
                    "recommended": True,
                    "tools": True,
                    "context": 32768,
                },
            ],
        },
    }
    if llama_port and ollama_port:
        values["net"] = {"loopback_ports": {"ollama": ollama_port, "llama_server": llama_port}}
    return values


def _write_ollama_blob(root: Path) -> None:
    """B4: the GGUF of the fake Ollama's second model (`faux-ollama-gpu`, in `/api/ps` with a
    `size_vram`), so that its card is usable and shows its part in video memory. The first
    model (`faux-ollama`) keeps no file on this disk. Independent of the machine's GPU: the
    page shows `size_vram`, whatever the detection says."""
    manifest = root / "manifests" / "registry.ollama.ai" / "library" / "faux-ollama-gpu" / "latest"
    blob = root / "blobs" / "sha256-e2egpu"
    manifest.parent.mkdir(parents=True, exist_ok=True)
    blob.parent.mkdir(parents=True, exist_ok=True)
    blob.write_bytes(b"GGUF" + b"\0" * 60)
    layer = {"mediaType": "application/vnd.ollama.image.model", "digest": "sha256:e2egpu"}
    manifest.write_text(json.dumps({"layers": [layer]}), encoding="utf-8")


def wait_http(url: str, timeout_s: float = 60.0) -> None:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        try:
            with _loopback.open(url, timeout=2) as response:
                if response.status == 200:
                    return
        except OSError:
            pass
        time.sleep(0.3)
    raise TimeoutError(f"{url} ne répond pas après {timeout_s:g} s")


def _stop(proc: subprocess.Popen) -> None:
    proc.terminate()
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()


@dataclass
class Stack:
    app_url: str
    fake_url: str
    data_dir: Path
    log_dir: Path
    app_port: int
    env: dict[str, str]
    llama_url: str = ""
    ollama_url: str = ""
    # Fake servers first, HarnessLab last (`restart_app` pops it).
    procs: list[subprocess.Popen] = field(default_factory=list)
    launches: int = 0

    def fake_requests(self) -> list[dict]:
        with _loopback.open(f"{self.fake_url}/_e2e/requests", timeout=5) as r:
            return json.loads(r.read().decode("utf-8"))

    def local_requests(self, url: str) -> list[dict]:
        """What a fake local server received: `{path, body}`, newest last."""
        with _loopback.open(f"{url}/_e2e/requests", timeout=5) as r:
            return json.loads(r.read().decode("utf-8"))

    def start_app(self) -> None:
        """Launch HarnessLab (again) on the same port and data dir; its log is numbered."""
        self.launches += 1
        suffix = "" if self.launches == 1 else f"-{self.launches}"
        log = open(self.log_dir / f"harness-lab{suffix}.log", "w", encoding="utf-8")  # noqa: SIM115
        self.procs.append(
            subprocess.Popen(
                [sys.executable, str(HERE / "harness_lab_e2e.py"), "--port", str(self.app_port)],
                cwd=REPO,
                env=self.env,
                stdout=log,
                stderr=subprocess.STDOUT,
            )
        )
        wait_http(f"{self.app_url}/api/health")

    def restart_app(self) -> None:
        """Stop HarnessLab, then launch it again: a « prochain lancement »."""
        _stop(self.procs.pop())
        self.start_app()


# Lot D: the run cuts HarnessLab's outbound network itself, so that it gives the same result
# on a connected workstation, behind an office proxy or offline. Its proxy variables name a
# loopback port on which nothing listens (`closed_port`): a request to a public host still
# passes the network guard and is traced (`outbound_request`, which `network_tools` and H5
# check), then fails (proxy unreachable), explained. `allowed_hosts` cannot do it: the guard
# refuses a host outside the list before tracing it. The loopback (fake servers) bypasses it.
LOOPBACK_NO_PROXY = "127.0.0.1,localhost,::1"
PROXY_VARS = ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY")


@contextmanager
def closed_port() -> Iterator[int]:
    """A loopback port bound but never listening while the stack runs: a connection to it is
    refused, and no other process can take it meanwhile."""
    with socket.socket() as s:
        if sys.platform == "win32":  # else a socket with SO_REUSEADDR could still bind it
            s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        s.bind(("127.0.0.1", 0))
        yield s.getsockname()[1]


# The Hugging Face token (`config.hf_token`, `huggingface_hub`), which no provider declares.
HF_TOKEN_ENVS = {"HF_TOKEN", "HUGGING_FACE_HUB_TOKEN"}


def _declared_key_envs() -> set[str]:
    """The variables' names (never their values) that hold a provider's key."""
    with (REPO / "harness-lab.toml").open("rb") as f:
        cloud = tomllib.load(f)["cloud"]
    entries = [*cloud.get("providers", []), *cloud.get("models", [])]
    return {e["key_env"] for e in entries if "key_env" in e}


def _env(data_dir: Path, proxy_port: int | None) -> dict[str, str]:
    """`proxy_port=None` (manual exploration with `--network`) keeps the workstation's
    proxies: the real network stays reachable."""
    env = dict(os.environ)
    if proxy_port is not None:
        # Z3: the run is the same whatever keys the workstation holds: HarnessLab sees none
        # of those `harness-lab.toml` names, nor a Hugging Face token (`--network` keeps them).
        for name in _declared_key_envs() | HF_TOKEN_ENVS:
            env.pop(name, None)
    if proxy_port is not None:
        # Every inherited proxy variable goes (any case, any scheme): only ours remain.
        env = {k: v for k, v in env.items() if not k.lower().endswith("_proxy")}
        proxy = f"http://127.0.0.1:{proxy_port}"
        for name, value in [(n, proxy) for n in PROXY_VARS] + [("NO_PROXY", LOOPBACK_NO_PROXY)]:
            env[name] = value
            if sys.platform != "win32":  # case-insensitive there: one name only
                env[name.lower()] = value
    env.update(
        {
            "HARNESS_LAB_DATA_DIR": str(data_dir),
            KEY_ENV: "e2e-fake-key",
            "BROWSER": "true",  # webbrowser.open runs `true`: nothing opens
            "HF_HOME": str(data_dir / "hf"),
            "OLLAMA_MODELS": str(data_dir / "ollama"),
            "PYTHONUNBUFFERED": "1",
        }
    )
    return env


@contextmanager
def running_stack(
    data_dir: Path | None = None,
    log_dir: Path | None = None,
    keep: bool = False,
    network: bool = False,
) -> Iterator[Stack]:
    """Both servers, stopped on exit; the data dir is removed unless `keep`. HarnessLab's
    outbound network is cut unless `network` (manual exploration only)."""
    owned = data_dir is None
    data_dir = data_dir or Path(tempfile.mkdtemp(prefix="harness-lab-e2e-"))
    log_dir = log_dir or data_dir
    log_dir.mkdir(parents=True, exist_ok=True)
    data_dir.mkdir(parents=True, exist_ok=True)
    with closed_port() as proxy_port:
        fake_port, app_port = free_port(), free_port()
        llama_port, ollama_port = free_port(), free_port()
        (data_dir / "settings.json").write_text(
            json.dumps(
                settings(fake_port, data_dir, llama_port, ollama_port), ensure_ascii=False, indent=2
            ),
            encoding="utf-8",
        )
        _write_ollama_blob(data_dir / "ollama")
        stack = Stack(
            app_url=f"http://127.0.0.1:{app_port}",
            fake_url=f"http://127.0.0.1:{fake_port}",
            data_dir=data_dir,
            log_dir=log_dir,
            app_port=app_port,
            env=_env(data_dir, None if network else proxy_port),
            llama_url=f"http://127.0.0.1:{llama_port}",
            ollama_url=f"http://127.0.0.1:{ollama_port}",
        )
        try:
            fake_log = open(log_dir / "fake_openai.log", "w", encoding="utf-8")  # noqa: SIM115
            stack.procs.append(
                subprocess.Popen(
                    [sys.executable, str(HERE / "fake_openai.py"), "--port", str(fake_port)],
                    cwd=REPO,
                    env=stack.env,
                    stdout=fake_log,
                    stderr=subprocess.STDOUT,
                )
            )
            wait_http(f"{stack.fake_url}/v1/models")
            for flavor, port in (("llama_server", llama_port), ("ollama", ollama_port)):
                log = open(log_dir / f"fake_{flavor}.log", "w", encoding="utf-8")  # noqa: SIM115
                stack.procs.append(
                    subprocess.Popen(
                        [
                            sys.executable,
                            str(HERE / "fake_local_server.py"),
                            "--flavor",
                            flavor,
                            "--port",
                            str(port),
                        ],
                        cwd=REPO,
                        env=stack.env,
                        stdout=log,
                        stderr=subprocess.STDOUT,
                    )
                )
            wait_http(f"{stack.llama_url}/health")
            wait_http(f"{stack.ollama_url}/api/tags")
            stack.start_app()
            yield stack
        finally:
            for proc in reversed(stack.procs):
                _stop(proc)
            if owned and not keep:
                shutil.rmtree(data_dir, ignore_errors=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Faux modèle et HarnessLab, pour explorer.")
    parser.add_argument(
        "--network",
        action="store_true",
        help="garder le réseau sortant (proxys du poste) ; coupé par défaut, comme le parcours",
    )
    args = parser.parse_args()
    with running_stack(keep=True, network=args.network) as stack:
        print(f"HarnessLab : {stack.app_url}/diagnostic")
        print(f"Faux modèle : {stack.fake_url}/v1 (clé via {KEY_ENV})")
        print(f"Faux llama-server : {stack.llama_url} · faux Ollama : {stack.ollama_url}")
        print(f"Dossier de données : {stack.data_dir}")
        print(
            "Réseau sortant : " + ("gardé" if args.network else "coupé (--network pour le garder)")
        )
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
