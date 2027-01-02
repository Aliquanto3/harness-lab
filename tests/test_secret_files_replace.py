"""api_keys.json, hf_token.json and settings.json are replaced while something holds them
open (Windows refuses the replace). Real files, fake keys; only the clock, and what only
Windows can refuse, are doubled."""

import os
import sys
from pathlib import Path

import pytest
from pydantic import SecretStr

from harness_lab import config

HOST = "api.example.test"
OLD = "sk-fake-old"
NEW = "sk-fake-new"


@pytest.fixture(autouse=True)
def data_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("HARNESS_LAB_DATA_DIR", str(tmp_path))
    monkeypatch.delenv("HF_TOKEN", raising=False)
    return tmp_path


WRITERS = {
    "write_api_key": (
        config.api_keys_path,
        lambda: config.write_api_key("b", HOST, SecretStr(NEW)),
    ),
    "delete_api_key": (config.api_keys_path, lambda: config.delete_api_key("a")),
    "write_hf_token": (config.hf_token_path, lambda: config.write_hf_token(SecretStr(NEW))),
    "save_setting": (config.settings_path, lambda: config.save_setting("language", "de")),
}


def _seed() -> None:
    config.write_api_key("a", HOST, SecretStr(OLD))
    config.write_hf_token(SecretStr(OLD))
    config.save_setting("language", "en")


@pytest.mark.parametrize("name", WRITERS)
def test_a_reader_releasing_the_file_does_not_fail_the_write(name, data_dir, monkeypatch):
    _seed()
    path_of, write = WRITERS[name]
    path = path_of()
    before = path.read_bytes()
    reader = path.open("rb")
    delays = []

    def release(delay):
        delays.append(delay)
        reader.close()

    monkeypatch.setattr("time.sleep", release)
    try:
        write()
    finally:
        reader.close()
    assert path.read_bytes() != before
    assert delays == ([0.01] if sys.platform == "win32" else [])
    assert list(data_dir.glob("*.tmp")) == []


@pytest.mark.parametrize("name", WRITERS)
def test_a_lasting_block_raises_and_leaves_the_old_file_only(name, data_dir, monkeypatch):
    _seed()
    path_of, write = WRITERS[name]
    path = path_of()
    before = path.read_bytes()
    delays = []
    monkeypatch.setattr("time.sleep", delays.append)
    if sys.platform != "win32":  # POSIX never refuses to replace an open file

        def refuse(src, dst):
            raise PermissionError(13, "Permission denied", str(src), None, str(dst))

        monkeypatch.setattr(os, "replace", refuse)
    with path.open("rb"), pytest.raises(PermissionError) as raised:
        write()
    assert raised.value.filename2 == str(path)
    assert OLD not in str(raised.value) and NEW not in str(raised.value)
    assert path.read_bytes() == before
    assert list(data_dir.glob("*.tmp")) == []
    assert len(delays) == 13 and sum(delays) == pytest.approx(1.05)


def test_a_passing_refusal_to_read_is_not_taken_for_no_key(monkeypatch):
    _seed()
    read_text = Path.read_text
    refused = []

    def refuse_once(self, *args, **kwargs):
        if self.name not in refused:
            refused.append(self.name)
            raise PermissionError(13, "Permission denied", str(self))
        return read_text(self, *args, **kwargs)

    monkeypatch.setattr("time.sleep", lambda delay: None)
    monkeypatch.setattr(Path, "read_text", refuse_once)
    assert config._api_keys() == {"a": {"host": HOST, "key": OLD}}
    assert config.hf_token().get_secret_value() == OLD
    refused.clear()
    assert config.delete_api_key("a") is True
