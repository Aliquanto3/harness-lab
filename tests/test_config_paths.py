from __future__ import annotations

import json

import pytest

from harness_lab import config


def test_data_dir_honors_env_override(monkeypatch, tmp_path):
    override = tmp_path / "custom-data"
    monkeypatch.setenv("HARNESS_LAB_DATA_DIR", str(override))
    assert config.data_dir() == override


def test_models_dir_and_settings_path_are_under_data_dir(monkeypatch, tmp_path):
    monkeypatch.setenv("HARNESS_LAB_DATA_DIR", str(tmp_path))
    assert config.models_dir() == tmp_path / "models"
    assert config.settings_path() == tmp_path / "settings.json"


def test_settings_json_overrides_harness_lab_toml(monkeypatch, tmp_path):
    monkeypatch.setenv("HARNESS_LAB_DATA_DIR", str(tmp_path))
    tmp_path.mkdir(parents=True, exist_ok=True)
    (tmp_path / "settings.json").write_text(
        json.dumps({"server": {"port": 9999}}), encoding="utf-8"
    )
    cfg = config.load_config()
    assert cfg.port == 9999
    # Untouched defaults from harness_lab.toml still come through.
    assert "huggingface.co" in cfg.allowed_hosts


def test_hf_token_file_first_then_env_then_none(monkeypatch, tmp_path):
    """Story 13: the file `write_hf_token` writes, else `HF_TOKEN`, else `None` — never the
    repository, always under `data_dir()` (erasable by deleting the file)."""
    from pydantic import SecretStr

    monkeypatch.setenv("HARNESS_LAB_DATA_DIR", str(tmp_path))
    monkeypatch.delenv("HF_TOKEN", raising=False)
    assert config.hf_token() is None

    monkeypatch.setenv("HF_TOKEN", "hf_env_token")
    assert config.hf_token().get_secret_value() == "hf_env_token"

    config.write_hf_token(SecretStr("hf_file_token"))
    assert config.hf_token().get_secret_value() == "hf_file_token"  # the file wins over HF_TOKEN
    assert config.hf_token_path() == tmp_path / "hf_token.json"

    config.hf_token_path().unlink()
    assert config.hf_token().get_secret_value() == "hf_env_token"  # erased: back to the env var


def test_default_config_has_expected_defaults():
    cfg = config.load_config()
    assert cfg.context_window == 4096
    assert cfg.connectivity_probe_host


def test_save_setting_keeps_the_other_keys(monkeypatch, tmp_path):
    from harness_lab.models import probe

    monkeypatch.setenv("HARNESS_LAB_DATA_DIR", str(tmp_path))
    result = probe.ProbeResult(ok=True, path="m.gguf", architecture="qwen35")

    config.save_setting("selected_model", "a.gguf")
    probe.record_success(result)
    assert config.read_settings()["selected_model"] == "a.gguf"
    assert "m.gguf" in config.read_settings()["probed_models"]

    config.save_setting("selected_model", "b.gguf")
    assert config.read_settings()["selected_model"] == "b.gguf"
    assert "m.gguf" in config.read_settings()["probed_models"]


def test_concurrent_save_setting_loses_no_key(monkeypatch, tmp_path):
    """Several threads write settings.json at once (web intentions, session, probes): every
    key lands, the file always parses, no temporary file is left behind."""
    import threading

    monkeypatch.setenv("HARNESS_LAB_DATA_DIR", str(tmp_path))
    config.save_setting("language", "de")
    errors: list[BaseException] = []

    def writer(n: int) -> None:
        try:
            for i in range(20):
                config.save_setting(f"k{n}", i)
                assert config.read_settings()["language"] == "de"
        except BaseException as exc:  # noqa: BLE001 - reported by the main thread
            errors.append(exc)

    threads = [threading.Thread(target=writer, args=(n,)) for n in range(6)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert errors == []
    settings = json.loads(config.settings_path().read_text(encoding="utf-8"))
    assert settings == {"language": "de", **{f"k{n}": 19 for n in range(6)}}
    assert [p.name for p in tmp_path.iterdir()] == ["settings.json"]


@pytest.mark.parametrize("raw", ['{"language": "de", ', "[1, 2]", "\x00\xff"])
def test_an_unreadable_settings_file_is_never_rewritten(monkeypatch, tmp_path, raw):
    monkeypatch.setenv("HARNESS_LAB_DATA_DIR", str(tmp_path))
    config.settings_path().write_bytes(raw.encode("latin-1"))
    with pytest.raises(OSError, match="settings.json is not a JSON object"):
        config.save_setting("language", "en")
    with pytest.raises(OSError, match="settings.json is not a JSON object"):
        config.merge_setting("active_models", {"reranking": "x"})
    assert config.settings_path().read_bytes() == raw.encode("latin-1")
    assert [p.name for p in tmp_path.iterdir()] == ["settings.json"]


def test_a_settings_file_not_in_utf8_reads_as_empty(monkeypatch, tmp_path):
    monkeypatch.setenv("HARNESS_LAB_DATA_DIR", str(tmp_path))
    config.settings_path().write_bytes('{"language": "de", "x": "é"}'.encode("latin-1"))
    assert config.read_settings() == {}
    assert config.current_language() == "fr"
    assert config.current_models_view() == "compact"
