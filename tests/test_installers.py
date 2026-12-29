"""The one-command installers (install.bat, install.ps1, install.sh) stay in sync with
README.md's Qwen URL, and install.ps1's dry run / idempotent paths behave as documented.

No installer here ever touches the real `uv`, Documents or %LOCALAPPDATA%\\HarnessLab: every
PowerShell run below passes -InstallDir/-DataDir pointing at pytest's own tmp_path, and the
network calls (uv install, git clone, model download) are never reached: `uv` is a stand-in on
PATH that records its calls, and the witness model comes from a server on 127.0.0.1.
"""

from __future__ import annotations

import functools
import hashlib
import http.server
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import tomllib
from pathlib import Path

import pytest

from harness_lab import config

ROOT = config.repo_root()
README_TEXT = (ROOT / "README.md").read_text(encoding="utf-8")
QWEN_URL_RE = re.compile(r"https://huggingface\.co/unsloth/Qwen3\.5-2B-GGUF/resolve/[^\s)\"']+")


def _qwen_url(text: str) -> str:
    match = QWEN_URL_RE.search(text)
    assert match, "URL du modele Qwen introuvable"
    return match.group(0)


README_QWEN_URL = _qwen_url(README_TEXT)
# Hugging Face Hub public API: commit of unsloth/Qwen3.5-2B-GGUF and LFS oid of the file.
QWEN_REVISION = "f6d5376be1edb4d416d56da11e5397a961aca8ae"
QWEN_SHA256 = "aaf42c8b7c3cab2bf3d69c355048d4a0ee9973d48f16c731c0520ee914699223"


@pytest.mark.parametrize("name", ["install.ps1", "install.sh"])
def test_installer_reuses_readme_qwen_url(name: str) -> None:
    text = (ROOT / name).read_text(encoding="utf-8")
    assert _qwen_url(text) == README_QWEN_URL


@pytest.mark.parametrize("name", ["install.ps1", "install.sh", "docs/installation.md"])
def test_qwen_revision_is_pinned(name: str) -> None:
    text = (ROOT / name).read_text(encoding="utf-8")
    assert _qwen_url(text) == (
        "https://huggingface.co/unsloth/Qwen3.5-2B-GGUF/resolve/"
        f"{QWEN_REVISION}/Qwen3.5-2B-Q4_K_M.gguf"
    )
    assert "Qwen3.5-2B-GGUF/resolve/main/" not in text


def test_install_bat_delegates_to_install_ps1() -> None:
    text = (ROOT / "install.bat").read_text(encoding="utf-8")
    assert "install.ps1" in text
    assert "-NoProfile" in text
    assert "-ExecutionPolicy Bypass" in text


def test_install_sh_syntax() -> None:
    if not shutil.which("bash"):
        pytest.skip("bash indisponible sur ce poste")
    # The resolved path: Windows looks in System32 (WSL bash) before PATH.
    subprocess.run([shutil.which("bash"), "-n", str(ROOT / "install.sh")], check=True)


@pytest.mark.skipif(sys.platform != "win32", reason="install.ps1 cible Windows")
def test_install_ps1_dry_run_resolves_overridden_paths(tmp_path) -> None:
    install_dir = tmp_path / "project"
    data_dir = tmp_path / "data"
    result = subprocess.run(
        [
            "powershell",
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(ROOT / "install.ps1"),
            "-InstallDir",
            str(install_dir),
            "-DataDir",
            str(data_dir),
            "-DryRun",
        ],
        capture_output=True,
        text=True,
        check=True,
        timeout=30,
    )
    assert str(install_dir) in result.stdout
    assert str(data_dir) in result.stdout
    assert "Qwen3.5-2B-Q4_K_M.gguf" in result.stdout
    # Mode a blanc : aucun dossier ni fichier cree.
    assert not install_dir.exists()
    assert not data_dir.exists()


def test_install_sh_dry_run_creates_nothing(tmp_path) -> None:
    if not shutil.which("bash"):
        pytest.skip("bash indisponible sur ce poste")
    env = {
        **os.environ,
        "HARNESS_LAB_INSTALL_DIR": (tmp_path / "project").as_posix(),
        "HARNESS_LAB_DATA_DIR": (tmp_path / "data").as_posix(),
        "HARNESS_LAB_DRY_RUN": "1",
    }
    result = subprocess.run(
        [shutil.which("bash"), (ROOT / "install.sh").as_posix()],
        capture_output=True,
        text=True,
        check=True,
        env=env,
        timeout=30,
    )
    assert "Qwen3.5-2B-Q4_K_M.gguf" in result.stdout
    assert not (tmp_path / "project").exists()
    assert not (tmp_path / "data").exists()


@pytest.mark.skipif(sys.platform != "win32", reason="install.ps1 cible Windows")
@pytest.mark.skipif(
    shutil.which("uv") is None, reason="uv absent : eviterait un telechargement reel"
)
def test_install_ps1_stops_when_git_clone_fails(tmp_path) -> None:
    # A failing native command must stop the script before the 1.3 GB model download.
    fake_bin = tmp_path / "bin"
    fake_bin.mkdir()
    (fake_bin / "git.cmd").write_text("@exit /b 128\r\n", encoding="ascii")
    env = {**os.environ, "PATH": f"{fake_bin}{os.pathsep}{os.environ['PATH']}"}
    result = subprocess.run(
        [
            "powershell",
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(ROOT / "install.ps1"),
            "-InstallDir",
            str(tmp_path / "project"),
            "-DataDir",
            str(tmp_path / "data"),
            "-NoLaunch",
        ],
        capture_output=True,
        text=True,
        env=env,
        timeout=60,
    )
    assert result.returncode != 0
    assert "git clone a echoue" in result.stdout + result.stderr
    assert not (tmp_path / "data").exists()


OPTIONAL_MODELS = {
    "qwen3.5-0.8b": (
        "https://huggingface.co/unsloth/Qwen3.5-0.8B-GGUF/resolve/"
        "6ab461498e2023f6e3c1baea90a8f0fe38ab64d0/Qwen3.5-0.8B-Q4_K_M.gguf",
        "Qwen3.5-0.8B-Q4_K_M.gguf",
        "bd258782e35f7f458f8aced1adc053e6e92e89bc735ba3be89d38a06121dc517",
    ),
    "minicpm5": (
        "https://huggingface.co/openbmb/MiniCPM5-2B-GGUF/resolve/"
        "2079a22f3beaa4e306449978533478fe0522f4b3/MiniCPM5-2B-Q4_K_M.gguf",
        "MiniCPM5-2B-Q4_K_M.gguf",
        "ec2d5801640099e97d8d7e8003ad4d81f336e757811f03a26173dddf386602fd",
    ),
    "granite-4.0-350m": (
        "https://huggingface.co/ibm-granite/granite-4.0-350m-GGUF/resolve/"
        "b8208a86a58427e1739265318028eb5895b74bf2/granite-4.0-350m-Q4_K_M.gguf",
        "granite-4.0-350m-Q4_K_M.gguf",
        "771c588a49607f274a2bba3185733607ebe6f74b996ab90e2d6bee0d98bcec52",
    ),
    "granite-4.0-1b": (
        "https://huggingface.co/ibm-granite/granite-4.0-1b-GGUF/resolve/"
        "b27c2fe3f211b7f44e80fa620177aea371099aaa/granite-4.0-1b-Q4_K_M.gguf",
        "granite-4.0-1b-Q4_K_M.gguf",
        "22ec0f9cc99a90185312de3c882c84e7bd6789bdd050389844380a01a831d7f1",
    ),
}
VALID_IDS = ", ".join(OPTIONAL_MODELS)


@pytest.mark.parametrize("model_id", list(OPTIONAL_MODELS))
@pytest.mark.parametrize("name", ["install.ps1", "install.sh", "docs/installation.md"])
def test_optional_model_url_is_the_same_everywhere(name: str, model_id: str) -> None:
    url, _file, _sha = OPTIONAL_MODELS[model_id]
    assert url in (ROOT / name).read_text(encoding="utf-8")


@pytest.mark.parametrize("model_id", list(OPTIONAL_MODELS))
@pytest.mark.parametrize("name", ["install.ps1", "install.sh"])
def test_optional_model_row_is_complete(name: str, model_id: str) -> None:
    _url, file, sha = OPTIONAL_MODELS[model_id]
    text = (ROOT / name).read_text(encoding="utf-8")
    assert model_id in text
    assert file in text
    assert sha in text


def test_default_model_file_matches_the_installers() -> None:
    assert f"'{config.DEFAULT_MODEL_FILE}'" in (ROOT / "install.ps1").read_text(encoding="utf-8")
    assert f'"{config.DEFAULT_MODEL_FILE}"' in (ROOT / "install.sh").read_text(encoding="utf-8")


def _clean_env() -> dict[str, str]:
    """os.environ without the HARNESS_LAB_* variables a developer may have set on the machine,
    nor their former WAVESTACK_* names (2.0.0: read as a fallback)."""
    return {
        k: v
        for k, v in os.environ.items()
        if not k.upper().startswith(("HARNESS_LAB_", "WAVESTACK_"))
    }


def _sh(tmp_path, *, dry_run: bool = True, **extra: str) -> subprocess.CompletedProcess:
    env = {
        **_clean_env(),
        "HARNESS_LAB_INSTALL_DIR": (tmp_path / "project").as_posix(),
        "HARNESS_LAB_DATA_DIR": (tmp_path / "data").as_posix(),
        **({"HARNESS_LAB_DRY_RUN": "1"} if dry_run else {}),
        **extra,
    }
    return subprocess.run(
        [shutil.which("bash"), (ROOT / "install.sh").as_posix()],
        capture_output=True,
        text=True,
        env=env,
        timeout=30,
    )


def _ps(tmp_path, *option: str, **env_extra: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [
            "powershell",
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(ROOT / "install.ps1"),
            "-InstallDir",
            str(tmp_path / "project"),
            "-DataDir",
            str(tmp_path / "data"),
            *option,
        ],
        capture_output=True,
        text=True,
        env={**_clean_env(), **env_extra},
        timeout=30,
    )


needs_bash = pytest.mark.skipif(not shutil.which("bash"), reason="bash indisponible sur ce poste")
needs_windows = pytest.mark.skipif(sys.platform != "win32", reason="install.ps1 cible Windows")


@needs_bash
def test_install_sh_models_only_on_request(tmp_path) -> None:
    assert "MiniCPM5" not in _sh(tmp_path).stdout
    assert "Qwen3.5-0.8B" not in _sh(tmp_path).stdout
    both = _sh(tmp_path, HARNESS_LAB_MODELS="qwen3.5-0.8b,minicpm5")
    assert both.returncode == 0
    assert "Qwen3.5-0.8B-Q4_K_M.gguf" in both.stdout
    assert "MiniCPM5-2B-Q4_K_M.gguf" in both.stdout
    assert not (tmp_path / "data").exists()


@needs_bash
def test_install_sh_minicpm_alias(tmp_path) -> None:
    out = _sh(tmp_path, HARNESS_LAB_WITH_MINICPM="1").stdout
    assert "MiniCPM5-2B-Q4_K_M.gguf" in out
    assert "Qwen3.5-0.8B" not in out
    both = _sh(tmp_path, HARNESS_LAB_WITH_MINICPM="1", HARNESS_LAB_MODELS="minicpm5").stdout
    assert both.count("MiniCPM5-2B-Q4_K_M.gguf") == 1


@needs_bash
@pytest.mark.parametrize("dry_run", [True, False])
def test_install_sh_unknown_model_stops_before_anything(tmp_path, dry_run) -> None:
    result = _sh(tmp_path, dry_run=dry_run, HARNESS_LAB_MODELS="qwen3.5-0.8b,inconnu")
    assert result.returncode != 0
    assert "inconnu" in result.stderr
    assert VALID_IDS in result.stderr
    assert not (tmp_path / "data").exists()
    assert not (tmp_path / "project").exists()


@needs_bash
def test_install_sh_model_id_is_not_a_pattern(tmp_path) -> None:
    result = _sh(tmp_path, HARNESS_LAB_MODELS="qwen3[.]5-0.8b")
    assert result.returncode != 0
    assert "inconnu" in result.stderr


@needs_bash
def test_install_sh_models_list_prints_the_table_and_stops(tmp_path) -> None:
    result = _sh(tmp_path, dry_run=False, HARNESS_LAB_MODELS="list")
    assert result.returncode == 0
    for model_id, (_url, file, _sha) in OPTIONAL_MODELS.items():
        assert model_id in result.stdout
        assert file in result.stdout
    assert "Apache-2.0" in result.stdout
    assert not (tmp_path / "data").exists()
    assert not (tmp_path / "project").exists()


@needs_windows
@pytest.mark.parametrize("option", [[], ["-WithMiniCPM"], ["-Models", "qwen3.5-0.8b,minicpm5"]])
def test_install_ps1_models_dry_run(tmp_path, option) -> None:
    result = _ps(tmp_path, "-DryRun", *option)
    assert result.returncode == 0, result.stderr
    assert ("MiniCPM5-2B-Q4_K_M.gguf" in result.stdout) is bool(option)
    assert ("Qwen3.5-0.8B-Q4_K_M.gguf" in result.stdout) is ("-Models" in option)
    assert not (tmp_path / "data").exists()


@needs_windows
def test_install_ps1_models_as_a_powershell_array(tmp_path) -> None:
    # `.\install.ps1 -Models a,b` typed in a PowerShell session binds an array, not a string.
    project, data = tmp_path / "project", tmp_path / "data"
    command = (
        f"& '{ROOT / 'install.ps1'}' -InstallDir '{project}' -DataDir '{data}' -DryRun "
        "-Models qwen3.5-0.8b,minicpm5"
    )
    result = subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", command],
        capture_output=True,
        text=True,
        env=_clean_env(),
        timeout=30,
    )
    assert result.returncode == 0, result.stderr
    assert "Qwen3.5-0.8B-Q4_K_M.gguf" in result.stdout
    assert "MiniCPM5-2B-Q4_K_M.gguf" in result.stdout
    assert not data.exists()


@needs_windows
def test_install_ps1_models_from_environment(tmp_path) -> None:
    result = _ps(tmp_path, "-DryRun", HARNESS_LAB_MODELS="qwen3.5-0.8b")
    assert result.returncode == 0, result.stderr
    assert "Qwen3.5-0.8B-Q4_K_M.gguf" in result.stdout
    assert "MiniCPM5" not in result.stdout


@needs_windows
@pytest.mark.parametrize("option", [["-DryRun"], []])
def test_install_ps1_unknown_model_stops_before_anything(tmp_path, option) -> None:
    result = _ps(tmp_path, "-Models", "inconnu", *option)
    assert result.returncode != 0
    output = result.stdout + result.stderr
    assert "inconnu" in output
    assert VALID_IDS in " ".join(output.split())
    assert not (tmp_path / "data").exists()
    assert not (tmp_path / "project").exists()


@needs_windows
def test_install_ps1_models_list_prints_the_table_and_stops(tmp_path) -> None:
    result = _ps(tmp_path, "-Models", "list")
    assert result.returncode == 0, result.stderr
    for model_id, (_url, file, _sha) in OPTIONAL_MODELS.items():
        assert model_id in result.stdout
        assert file in result.stdout
    assert not (tmp_path / "data").exists()
    assert not (tmp_path / "project").exists()


# -- Verification d'empreinte, sur un petit fichier local (aucun reseau).
GOOD_BYTES = b"petit faux modele"


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _function_source(text: str, start: str) -> str:
    """The function whose definition line starts with `start`, up to its closing brace."""
    lines = text.splitlines()
    first = next(i for i, line in enumerate(lines) if line.strip().startswith(start))
    indent = lines[first][: len(lines[first]) - len(lines[first].lstrip())]
    last = next(i for i in range(first + 1, len(lines)) if lines[i] == indent + "}")
    return "\n".join(lines[first : last + 1])


@needs_bash
@pytest.mark.parametrize("good", [True, False])
def test_install_sh_verify_sha256(tmp_path, good) -> None:
    func = _function_source((ROOT / "install.sh").read_text(encoding="utf-8"), "verify_sha256()")
    model = tmp_path / "m.gguf.part"
    model.write_bytes(GOOD_BYTES)
    expected = _sha256(GOOD_BYTES if good else b"autre contenu")
    result = subprocess.run(
        [
            shutil.which("bash"),
            "-c",
            f'{func}\nverify_sha256 "$1" "$2"',
            "bash",
            model.as_posix(),
            expected,
        ],
        capture_output=True,
        text=True,
        timeout=30,
    )
    if good:
        assert result.returncode == 0
        assert model.exists()
    else:
        assert result.returncode != 0
        assert "non conforme" in result.stderr
        assert not model.exists()


@needs_windows
@pytest.mark.parametrize("good", [True, False])
def test_install_ps1_verify_hash(tmp_path, good) -> None:
    func = _function_source(
        (ROOT / "install.ps1").read_text(encoding="utf-8"), "function Test-ModelHash"
    )
    model = tmp_path / "m.gguf.part"
    model.write_bytes(GOOD_BYTES)
    expected = _sha256(GOOD_BYTES if good else b"autre contenu").upper()
    script = tmp_path / "check.ps1"
    script.write_text(
        f"$ErrorActionPreference = 'Stop'\n{func}\nTest-ModelHash '{model}' '{expected}'\n",
        encoding="utf-8",
    )
    result = subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script)],
        capture_output=True,
        text=True,
        timeout=30,
    )
    if good:
        assert result.returncode == 0, result.stderr
        assert model.exists()
    else:
        assert result.returncode != 0
        assert "non conforme" in result.stdout + result.stderr
        assert not model.exists()


# ---------- 2.0.0: the former WAVESTACK_* variables, read as a fallback ----------


@needs_bash
def test_install_sh_reads_the_former_variable_with_a_warning(tmp_path) -> None:
    result = _sh(tmp_path, WAVESTACK_MODELS="minicpm5")
    assert result.returncode == 0, result.stderr
    assert "MiniCPM5-2B-Q4_K_M.gguf" in result.stdout
    assert "WAVESTACK_MODELS est obsolete, utilisez HARNESS_LAB_MODELS" in result.stderr


@needs_bash
def test_install_sh_new_variable_wins_over_the_former(tmp_path) -> None:
    result = _sh(tmp_path, HARNESS_LAB_MODELS="qwen3.5-0.8b", WAVESTACK_MODELS="minicpm5")
    assert result.returncode == 0, result.stderr
    assert "Qwen3.5-0.8B-Q4_K_M.gguf" in result.stdout
    assert "MiniCPM5" not in result.stdout
    assert "obsolete" not in result.stderr


@needs_windows
def test_install_ps1_reads_the_former_variable_with_a_warning(tmp_path) -> None:
    result = _ps(tmp_path, "-DryRun", WAVESTACK_MODELS="qwen3.5-0.8b")
    assert result.returncode == 0, result.stderr
    assert "Qwen3.5-0.8B-Q4_K_M.gguf" in result.stdout
    assert "WAVESTACK_MODELS est obsolete, utilisez HARNESS_LAB_MODELS" in (
        result.stdout + result.stderr
    )


# ---------- S12: full install by default, with a fallback ----------

PYPROJECT = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
WITNESS = tomllib.loads((ROOT / "harness-lab.toml").read_text(encoding="utf-8"))["llm_lab"][
    "witness"
]
LABELS = {
    "compression": "Compression",
    "guardrails": "Garde-fous",
    "rag-alt": "FAISS et LanceDB",
    "greenops": "GreenOps",
    "decision": "Classifieur local de System One",
    "otel": "Export OpenTelemetry",
}
ALL_LABELS = ", ".join(LABELS.values())
WITNESS_BYTES = b"petit faux temoin"
QWEN_BYTES = b"petit faux Qwen complet"
BASE_SYNC = ["sync", "--locked", "--inexact"]
FULL_SYNC = ["sync", "--locked", "--all-extras", "--inexact"]
CHECKS = [["sync", "--locked", "--extra", e, "--inexact", "--check", "-qq"] for e in LABELS]
LAUNCH = ["run", "harness-lab"]
FAKE_UV = """
import json, os, sys
args = sys.argv[1:]
with open(os.environ["FAKE_UV_LOG"], "a", encoding="utf-8") as log:
    log.write(json.dumps({
        "args": args,
        "cwd": os.getcwd(),
        "stdin": sys.stdin.read() if args[0] == "sync" else "",
        "venv": os.environ.get("UV_PROJECT_ENVIRONMENT"),
        "cache": os.environ.get("UV_CACHE_DIR"),
        "data": os.environ.get("HARNESS_LAB_DATA_DIR"),
    }) + "\\n")
sys.exit(3 if set(args) & set(os.environ.get("FAKE_UV_FAIL", "").split()) else 0)
"""


def _script_extras(name: str) -> dict[str, str]:
    text = (ROOT / name).read_text(encoding="utf-8")
    if name == "install.ps1":
        block = text.split("$Extras = @(")[1].split("\n    )")[0]
        return dict(re.findall(r"Id = '([^']+)'; Label = '([^']+)'", block))
    block = text.split('\nEXTRAS="')[1].split('"')[0]
    return dict(line.split("|") for line in block.splitlines())


@pytest.mark.parametrize("name", ["install.ps1", "install.sh"])
def test_installer_extras_are_those_of_pyproject(name: str) -> None:
    extras = _script_extras(name)
    assert extras == LABELS
    assert list(extras) == list(PYPROJECT["project"]["optional-dependencies"])


@pytest.mark.parametrize("name", ["install.ps1", "install.sh"])
def test_installer_witness_is_the_declared_one(name: str) -> None:
    [file] = WITNESS["files"]
    text = (ROOT / name).read_text(encoding="utf-8")
    if name == "install.ps1":
        block = text.split("$Witness = @{")[1].split("\n    }")[0]
        found = dict(re.findall(r"(\w+) = '?([^';\n]+)", block))
        values = (found["File"], int(found["Bytes"]), found["Sha256"], found["Url"])
    else:
        found = dict(re.findall(r'^WITNESS_(\w+)="?([^"\n]+)', text, re.MULTILINE))
        values = (found["FILE"], int(found["BYTES"]), found["SHA256"], found["URL"])
    # The installer writes at the root of the models folder, where `load_path` is looked up.
    assert values == (WITNESS["load_path"], file["size"], file["sha256"], file["url"])
    assert file["path"] == WITNESS["load_path"]


def test_lock_check_does_not_fetch_the_url_sources() -> None:
    # Without static metadata, `uv sync --locked` and `uv run` fetch these wheels each time they
    # check the lock: GitHub blocked, neither the base nor the launch worked.
    from_url = {n for n, s in PYPROJECT["tool"]["uv"]["sources"].items() if "url" in s}
    declared = {m["name"] for m in PYPROJECT["tool"]["uv"]["dependency-metadata"]}
    lock = tomllib.loads((ROOT / "uv.lock").read_text(encoding="utf-8"))
    assert from_url == {"fr-core-news-sm"}
    assert from_url <= declared
    assert from_url <= {m["name"] for m in lock["manifest"]["dependency-metadata"]}


def test_install_sh_has_no_bash_4_syntax() -> None:
    # macOS ships bash 3.2.
    text = (ROOT / "install.sh").read_text(encoding="utf-8")
    for pattern in (
        r"\bmapfile\b",
        r"\breadarray\b",
        r"declare -A",
        r"\$\{\w+(,,|\^\^)",
        r"&>>",
        r"\|&",
    ):
        assert not re.search(pattern, text), pattern
    # bash 3.2 ends `$(` at the `)` of a `case` pattern without its opening parenthesis.
    [selected] = re.findall(r'^SELECTED="\$\((.*?)^done\)"', text, re.MULTILINE | re.DOTALL)
    assert selected.count("(") == selected.count(")")


@pytest.fixture
def witness_server():
    """The models' host: a real HTTP server on 127.0.0.1, which counts its requests."""
    hits: list[str] = []

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            hits.append(self.path)
            body = {
                "/witness.gguf": WITNESS_BYTES,
                "/cut.gguf": WITNESS_BYTES,  # the connection closes halfway
                "/qwen.gguf": QWEN_BYTES,
                "/qwen-cut.gguf": QWEN_BYTES,
                "/qwen-short.gguf": QWEN_BYTES[:5],  # truncated, yet a successful response
            }.get(self.path)
            self.send_response(404 if body is None else 200)
            self.send_header("Content-Length", str(len(body or b"")))
            self.end_headers()
            if body is not None:
                self.wfile.write(body[:5] if "cut" in self.path else body)

        def log_message(self, *args):
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}/witness.gguf", hits
    server.shutdown()
    server.server_close()


class Installer:
    """One installer (`ps1` or `sh`) run for real in tmp_path, with a stand-in `uv`."""

    def __init__(self, kind: str, tmp_path: Path, witness_url: str) -> None:
        self.kind = kind
        self.project, self.data = tmp_path / "project", tmp_path / "data"
        self.models = self.data / "models"
        self.witness = self.models / WITNESS["load_path"]
        self.log = tmp_path / "uv.log"
        self.models.mkdir(parents=True)
        self.project.mkdir()
        (self.project / "pyproject.toml").write_text("[project]\nname = 'fake'\n", "utf-8")
        (self.models / config.DEFAULT_MODEL_FILE).write_bytes(b"faux Qwen")
        bin_dir = tmp_path / "bin"
        bin_dir.mkdir()
        (bin_dir / "fake_uv.py").write_text(FAKE_UV, "utf-8")
        if kind == "ps1":
            (bin_dir / "uv.cmd").write_text(
                f'@"{sys.executable}" "%~dp0fake_uv.py" %*\r\n', "utf-8", newline=""
            )
        else:
            stub = bin_dir / "uv"
            python, fake = Path(sys.executable).as_posix(), (bin_dir / "fake_uv.py").as_posix()
            stub.write_text(f'#!/bin/sh\nexec "{python}" "{fake}" "$@"\n', "utf-8", newline="")
            stub.chmod(0o755)
        self.path = f"{bin_dir}{os.pathsep}{os.environ['PATH']}"
        self.script = tmp_path / f"install.{kind}"
        self.script.write_bytes((ROOT / self.script.name).read_bytes())
        [file] = WITNESS["files"]
        self.patch(file["url"], witness_url)
        self.patch(file["sha256"], _sha256(WITNESS_BYTES))
        self.patch(README_QWEN_URL, witness_url.replace("/witness.gguf", "/qwen.gguf"))
        self.patch(QWEN_SHA256, _sha256(QWEN_BYTES))

    def patch(self, old: str, new: str) -> None:
        text = self.script.read_bytes().decode("utf-8")
        assert text.count(old) == 1, old
        self.script.write_bytes(text.replace(old, new).encode("utf-8"))

    def size(self, ps1: str, sh: str, value: int) -> None:
        """Replaces a size constant of the script, to simulate a disk that is too small."""
        name, op = (ps1, " = ") if self.kind == "ps1" else (sh, "=")
        text = self.script.read_bytes().decode("utf-8")
        text, count = re.subn(rf"({re.escape(name + op)})\d+", rf"\g<1>{value}", text)
        assert count == 1, name
        self.script.write_bytes(text.encode("utf-8"))

    def run(
        self, *, launch: bool = False, minimal: str = "", stdin: bool = False, **extra: str
    ) -> subprocess.CompletedProcess:
        env = {**_clean_env(), "PATH": self.path, "FAKE_UV_LOG": str(self.log), **extra}
        if minimal == "env":
            env["HARNESS_LAB_MINIMAL"] = "1"
        if self.kind == "ps1":
            command = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File"]
            command += [str(self.script), "-InstallDir", str(self.project)]
            command += ["-DataDir", str(self.data)]
            command += [] if launch else ["-NoLaunch"]
            command += ["-Minimal"] if minimal == "option" else []
        else:
            env["HARNESS_LAB_INSTALL_DIR"] = self.project.as_posix()
            env["HARNESS_LAB_DATA_DIR"] = self.data.as_posix()
            if not launch:
                env["HARNESS_LAB_NO_LAUNCH"] = "1"
            command = [shutil.which("bash"), *(["-s", "--"] if stdin else [self.script.as_posix()])]
            command += ["--minimal"] if minimal == "option" else []
        return subprocess.run(
            command,
            input=self.script.read_text("utf-8") if stdin else "",
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            env=env,
            timeout=90,
        )

    def calls(self) -> list[dict]:
        if not self.log.exists():
            return []
        return [json.loads(line) for line in self.log.read_text("utf-8").splitlines()]

    def args(self) -> list[list[str]]:
        return [call["args"] for call in self.calls()]


@pytest.fixture(
    params=[pytest.param("ps1", marks=needs_windows), pytest.param("sh", marks=needs_bash)]
)
def make_installer(request, tmp_path, witness_server):
    return functools.partial(Installer, request.param, tmp_path, witness_server[0])


def _one_line(result: subprocess.CompletedProcess) -> str:
    """Both streams on one line: Windows PowerShell wraps its warnings and errors."""
    return " ".join((result.stdout + result.stderr).split())


@pytest.mark.parametrize("launch", [False, True])
def test_full_install_is_the_default(make_installer, launch) -> None:
    installer = make_installer()
    result = installer.run(launch=launch)
    assert result.returncode == 0, result.stderr
    assert installer.args() == [BASE_SYNC, FULL_SYNC, *([LAUNCH] if launch else [])]
    assert installer.witness.read_bytes() == WITNESS_BYTES
    assert sorted(p.name for p in installer.models.iterdir()) == sorted(
        [config.DEFAULT_MODEL_FILE, WITNESS["load_path"]]
    )
    assert "Installation complete terminee." in result.stdout
    assert "Il manque" not in result.stdout
    # The same folders for the install and the launch, from the project's folder.
    for call in installer.calls():
        assert Path(call["cwd"]).samefile(installer.project)
        assert Path(call["venv"]) == installer.data / "venv"
        assert Path(call["cache"]) == installer.data / "uv-cache"
        assert Path(call["data"]) == installer.data


def test_second_run_downloads_nothing(make_installer, witness_server) -> None:
    installer = make_installer()
    installer.run()
    result = installer.run()
    assert result.returncode == 0, result.stderr
    assert witness_server[1] == ["/witness.gguf"]
    assert "Modele Qwen deja present, pas de nouveau telechargement." in result.stdout
    assert "Modele temoin deja present, pas de nouveau telechargement." in result.stdout
    assert "pas de nouveau clone" in result.stdout
    # The extras are synchronised again: a new version of HarnessLab updates them.
    assert installer.args() == [BASE_SYNC, FULL_SYNC] * 2
    assert (installer.models / config.DEFAULT_MODEL_FILE).read_bytes() == b"faux Qwen"


@pytest.mark.parametrize("minimal", ["option", "env"])
def test_minimal_installs_the_base_only(make_installer, witness_server, minimal) -> None:
    installer = make_installer()
    result = installer.run(launch=True, minimal=minimal)
    assert result.returncode == 0, result.stderr
    assert installer.args() == [BASE_SYNC, LAUNCH]
    assert witness_server[1] == []
    assert not installer.witness.exists()
    assert "Composants  : aucun (version legere)" in result.stdout
    assert "Installation legere terminee (base et modele Qwen)." in result.stdout


def test_failing_extra_leaves_the_others_and_the_launch(make_installer) -> None:
    installer = make_installer()
    result = installer.run(launch=True, FAKE_UV_FAIL="--all-extras guardrails")
    assert result.returncode == 0, result.stderr

    def sync(*extras: str) -> list[str]:
        return ["sync", "--locked", *(a for e in extras for a in ("--extra", e)), "--inexact"]

    # One try per extra, on top of those that succeeded (never the one that failed).
    assert installer.args() == [
        BASE_SYNC,
        FULL_SYNC,
        sync("compression"),
        sync("compression", "guardrails"),
        sync("compression", "rag-alt"),
        sync("compression", "rag-alt", "greenops"),
        sync("compression", "rag-alt", "greenops", "decision"),
        sync("compression", "rag-alt", "greenops", "decision", "otel"),
        LAUNCH,
    ]
    assert installer.witness.exists()
    assert "Il manque : Garde-fous.\n" in result.stdout
    assert "l'application proposera de l'installer" in result.stdout
    # Said before the launch, which holds the terminal.
    assert result.stdout.index("Il manque") < result.stdout.index("Lancement de HarnessLab")


def test_every_extra_failing_still_launches(make_installer) -> None:
    installer = make_installer()
    result = installer.run(launch=True, FAKE_UV_FAIL="--all-extras --extra")
    assert result.returncode == 0, result.stderr
    assert installer.args()[-1] == LAUNCH
    assert len(installer.args()) == 9
    assert f"Il manque : {ALL_LABELS}.\n" in result.stdout


def test_failing_base_stops_the_install(make_installer, witness_server) -> None:
    installer = make_installer()
    result = installer.run(launch=True, FAKE_UV_FAIL="--locked")
    assert result.returncode != 0
    assert "L'installation de la base a echoue" in _one_line(result)
    assert installer.args() == [BASE_SYNC]
    assert witness_server[1] == []


@pytest.mark.parametrize("fault", ["absent", "cut", "sha256"])
def test_failing_witness_still_launches(make_installer, witness_server, fault) -> None:
    installer = make_installer()
    if fault != "sha256":
        installer.patch("/witness.gguf", f"/{fault}.gguf")
    else:
        installer.patch(_sha256(WITNESS_BYTES), "0" * 64)
    result = installer.run(launch=True)
    assert result.returncode == 0, result.stderr
    assert installer.args() == [BASE_SYNC, FULL_SYNC, LAUNCH]
    assert len(witness_server[1]) == 1
    assert "Il manque : Modele temoin.\n" in result.stdout
    assert [p.name for p in installer.models.iterdir()] == [config.DEFAULT_MODEL_FILE]
    if fault == "sha256":
        assert "Empreinte SHA-256 non conforme" in _one_line(result)


def test_absent_qwen_is_downloaded_and_checked(make_installer, witness_server) -> None:
    installer = make_installer()
    model = installer.models / config.DEFAULT_MODEL_FILE
    model.unlink()
    result = installer.run(minimal="option")
    assert result.returncode == 0, result.stderr
    assert model.read_bytes() == QWEN_BYTES
    assert witness_server[1] == ["/qwen.gguf"]
    assert [p.name for p in installer.models.iterdir()] == [config.DEFAULT_MODEL_FILE]


@pytest.mark.parametrize("fault", ["short", "cut"])
def test_truncated_qwen_is_refused(make_installer, witness_server, fault) -> None:
    installer = make_installer()
    model = installer.models / config.DEFAULT_MODEL_FILE
    model.unlink()
    installer.patch("/qwen.gguf", f"/qwen-{fault}.gguf")
    result = installer.run(launch=True)
    assert result.returncode != 0
    assert not model.exists()
    assert witness_server[1] == [f"/qwen-{fault}.gguf"]
    # Nothing after the base: neither extras, witness nor launch.
    assert installer.args() == [BASE_SYNC]
    if fault == "short":
        assert "Empreinte SHA-256 non conforme" in _one_line(result)
        assert list(installer.models.iterdir()) == []


def test_present_qwen_is_neither_removed_nor_downloaded_again(
    make_installer, witness_server
) -> None:
    # A file of the user's own, whose SHA-256 is not the pinned one.
    installer = make_installer()
    result = installer.run()
    assert result.returncode == 0, result.stderr
    assert (installer.models / config.DEFAULT_MODEL_FILE).read_bytes() == b"faux Qwen"
    assert witness_server[1] == ["/witness.gguf"]


@needs_windows
@pytest.mark.parametrize("code", [0, 7])
def test_install_ps1_uv_install_with_redirected_output(tmp_path, witness_server, code) -> None:
    # uv's installer writes on stderr: with `*> file`, that must not stop the script.
    installer = Installer("ps1", tmp_path, witness_server[0])
    bin_dir = tmp_path / "bin"
    uv_dir = tmp_path / "uv-home"
    uv_dir.mkdir()
    (bin_dir / "uv.cmd").rename(uv_dir / "uv.cmd")
    (bin_dir / "fake_uv.py").rename(uv_dir / "fake_uv.py")
    # Stands in for the `powershell -c "irm ... | iex"` child: nothing is fetched.
    (bin_dir / "powershell.cmd").write_text(
        f"@echo progression 1>&2\r\n@exit /b {code}\r\n", "ascii", newline=""
    )
    system = Path(os.environ["SystemRoot"]) / "System32"
    path = os.pathsep.join([str(bin_dir), str(system)])
    assert shutil.which("uv", path=path) is None
    log = tmp_path / "install.log"
    command = (
        f"& '{installer.script}' -InstallDir '{installer.project}' -DataDir '{installer.data}' "
        f"-UvInstallDir '{uv_dir}' -Minimal -NoLaunch *> '{log}'"
    )
    result = subprocess.run(
        [
            shutil.which("powershell"),
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-Command",
            command,
        ],
        capture_output=True,
        text=True,
        env={**_clean_env(), "PATH": path, "FAKE_UV_LOG": str(installer.log)},
        timeout=90,
    )
    out = " ".join(log.read_text("utf-16").split())
    assert "progression" in out
    if code:
        assert result.returncode != 0
        assert installer.args() == []
    else:
        assert result.returncode == 0, result.stderr + out
        assert installer.args() == [BASE_SYNC]


def test_disk_too_small_for_the_base_stops_before_anything(make_installer, witness_server) -> None:
    installer = make_installer()
    installer.size("$BaseMB", "BASE_MB", 900_000_000)
    result = installer.run(HARNESS_LAB_MODELS="qwen3.5-0.8b,granite-4.0-1b")
    assert result.returncode != 0
    # Qwen, already there, does not count; the two requested models do.
    need = 900_000_000 + (508 + 977 if installer.kind == "ps1" else 500 + 1000)
    out = _one_line(result)
    assert "Espace disque insuffisant" in out
    assert f"{need} Mo necessaires" in out
    assert installer.args() == []
    assert witness_server[1] == []


def test_disk_too_small_does_not_stop_an_installed_base(make_installer) -> None:
    installer = make_installer()
    installer.size("$BaseMB", "BASE_MB", 900_000_000)
    (installer.data / "venv").mkdir()
    (installer.data / "venv" / "pyvenv.cfg").write_text("", "utf-8")
    result = installer.run()
    assert result.returncode == 0, result.stderr
    assert installer.args() == [BASE_SYNC, FULL_SYNC]


@pytest.mark.parametrize("up_to_date", [False, True])
def test_disk_too_small_for_the_extras(make_installer, up_to_date) -> None:
    installer = make_installer()
    installer.size("$ExtrasMB", "EXTRAS_MB", 900_000_000)
    result = installer.run(launch=True, FAKE_UV_FAIL="" if up_to_date else "--check")
    assert result.returncode == 0, result.stderr
    assert installer.witness.exists()
    if up_to_date:
        assert installer.args() == [BASE_SYNC, *CHECKS, FULL_SYNC, LAUNCH]
        assert "insuffisant" not in _one_line(result)
    else:
        assert installer.args() == [BASE_SYNC, *CHECKS, LAUNCH]
        assert "espace disque insuffisant" in _one_line(result).lower()
        assert f"Il manque : {ALL_LABELS}.\n" in result.stdout


def test_disk_too_small_names_only_the_absent_extras(make_installer) -> None:
    installer = make_installer()
    installer.size("$ExtrasMB", "EXTRAS_MB", 900_000_000)
    result = installer.run(FAKE_UV_FAIL="guardrails")
    assert result.returncode == 0, result.stderr
    assert installer.args() == [BASE_SYNC, *CHECKS]
    assert "Il manque : Garde-fous.\n" in result.stdout


def test_disk_too_small_for_the_witness(make_installer, witness_server) -> None:
    installer = make_installer()
    installer.patch("378138016", str(900_000_000 * 1024 * 1024))
    result = installer.run()
    assert result.returncode == 0, result.stderr
    assert installer.args() == [BASE_SYNC, FULL_SYNC]
    assert witness_server[1] == []
    assert "Il manque : Modele temoin.\n" in result.stdout


@needs_windows
def test_install_ps1_with_redirected_output(tmp_path, witness_server) -> None:
    # `*> file` turns uv's stderr (its progress) into errors, which must not stop the script.
    installer = Installer("ps1", tmp_path, witness_server[0])
    fake = tmp_path / "bin" / "fake_uv.py"
    fake.write_text("import sys\nprint('progress', file=sys.stderr)\n" + FAKE_UV, "utf-8")
    log = tmp_path / "install.log"
    command = (
        f"& '{installer.script}' -InstallDir '{installer.project}' -DataDir '{installer.data}' "
        f"*> '{log}'"
    )
    result = subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", command],
        capture_output=True,
        text=True,
        env={
            **_clean_env(),
            "PATH": installer.path,
            "FAKE_UV_LOG": str(installer.log),
            "FAKE_UV_FAIL": "--all-extras guardrails",
        },
        timeout=90,
    )
    assert result.returncode == 0, result.stderr
    assert installer.args()[-1] == LAUNCH
    assert "Il manque : Garde-fous." in log.read_text("utf-16")


@needs_bash
def test_install_sh_piped_on_stdin(tmp_path, witness_server) -> None:
    # `curl | bash -s -- --minimal`: `uv sync` must not swallow the rest of the script.
    installer = Installer("sh", tmp_path, witness_server[0])
    result = installer.run(stdin=True)
    assert result.returncode == 0, result.stderr
    assert [c["stdin"] for c in installer.calls()] == ["", ""]
    assert "Installation complete terminee." in result.stdout
    light = installer.run(stdin=True, minimal="option")
    assert light.returncode == 0, light.stderr
    assert "Installation legere terminee" in light.stdout


@needs_bash
def test_install_sh_unknown_option_stops_before_anything(tmp_path) -> None:
    result = subprocess.run(
        [shutil.which("bash"), (ROOT / "install.sh").as_posix(), "--minimale"],
        capture_output=True,
        text=True,
        env={**_clean_env(), "HARNESS_LAB_DATA_DIR": (tmp_path / "data").as_posix()},
        timeout=30,
    )
    assert result.returncode == 1
    assert "Option inconnue : '--minimale'. Seule option : --minimal." in result.stderr
    assert not (tmp_path / "data").exists()


@needs_bash
@pytest.mark.parametrize(
    ("line", "expected"),
    [
        ("/dev/disk3s1 482797652 400000000 43320320 91% /System/Volumes/Data", "42305"),
        ("map auto home 482797652 400000000 2048 91% /Volumes/Mon Disque", "2"),
        ("C:/Program Files/Git 100 100 0 100% /", "0"),
        ("illisible", ""),
    ],
)
def test_install_sh_free_mb(tmp_path, line, expected) -> None:
    func = _function_source((ROOT / "install.sh").read_text(encoding="utf-8"), "free_mb()")
    fake_df = "df() { printf 'Filesystem\\n%s\\n' \"$LINE\"; }"
    script = f'set -euo pipefail\n{fake_df}\n{func}\nfree_mb "$1"'
    result = subprocess.run(
        [shutil.which("bash"), "-c", script, "bash", (tmp_path / "a" / "b").as_posix()],
        capture_output=True,
        text=True,
        env={**os.environ, "LINE": line},
        timeout=30,
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout == expected


@pytest.mark.parametrize("doc", ["README.md", "docs/installation.md"])
def test_the_manual_download_of_qwen_is_checked_like_install_ps1(doc: str) -> None:
    """S13: the pinned revision and the SHA-256 of install.ps1, verified before the file takes
    its name."""
    script = (config.repo_root() / "install.ps1").read_text(encoding="utf-8")
    url = re.search(r"\$QwenUrl\s*=\s*'([^']+)'", script).group(1)
    sha = re.search(r"\$QwenSha256\s*=\s*'([0-9a-f]{64})'", script).group(1)
    text = (config.repo_root() / doc).read_text(encoding="utf-8")
    assert f'"{url}" -OutFile "$qwen.part"' in text
    assert f'.Hash -eq "{sha}") {{ Move-Item -Force "$qwen.part" $qwen }}' in text
    if doc != "README.md":
        assert f'echo "{sha}  $qwen.part" | sha256sum -c - && mv "$qwen.part" "$qwen"' in text
