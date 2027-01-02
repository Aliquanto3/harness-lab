"""The GitHub token's file while another program holds it. Fake tokens, no network, real files
in `tmp_path`. On Windows a real handle holds the file; elsewhere, what only Windows refuses is
simulated."""

from __future__ import annotations

import json
import os
import sys
import threading
import time
from dataclasses import asdict
from pathlib import Path

import httpx
import pytest
from test_mcp_github_auth import FakeGithub
from test_mcp_policy_http import HEADERS, _client, loop, mcp_session  # noqa: F401

from harness_lab.mcp import github_auth

OLD = "gho_fake_old"


@pytest.fixture(autouse=True)
def data_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("HARNESS_LAB_DATA_DIR", str(tmp_path))
    return tmp_path


def token(access: str = OLD) -> github_auth.GithubToken:
    return github_auth.GithubToken(access, "fake_refresh", time.time(), 28800, 15897600)


def write(path: Path, access: str = OLD) -> None:
    path.write_text(json.dumps(asdict(token(access))), encoding="utf-8")


def auth(tmp_path: Path) -> github_auth.GithubAuth:
    return github_auth.GithubAuth(
        transport=httpx.MockTransport(FakeGithub()), path=tmp_path / "github_token.json"
    )


@pytest.fixture
def hold(monkeypatch):
    """`hold(path)`: held without any sharing (an antivirus). `hold(path, shared=True)`: held by
    a plain reader, which Windows lets write but neither delete nor replace. `.close()` frees."""
    held: list = []

    def start(path: Path, *, shared: bool = False):
        handle = _windows(path, shared) if sys.platform == "win32" else _simulated(path, shared)
        held.append(handle)
        return handle

    def _windows(path: Path, shared: bool):
        if shared:
            return path.open("rb")
        import ctypes
        from ctypes import wintypes

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        create = kernel32.CreateFileW
        create.restype = wintypes.HANDLE
        create.argtypes = [
            wintypes.LPCWSTR,
            wintypes.DWORD,
            wintypes.DWORD,
            ctypes.c_void_p,
            wintypes.DWORD,
            wintypes.DWORD,
            wintypes.HANDLE,
        ]
        # GENERIC_READ, no sharing, OPEN_EXISTING
        handle = create(str(path), 0x80000000, 0, None, 3, 0, None)
        assert handle != wintypes.HANDLE(-1).value, ctypes.get_last_error()

        class Handle:
            closed = False

            def close(self) -> None:
                if not self.closed:
                    self.closed = True
                    kernel32.CloseHandle(wintypes.HANDLE(handle))

        return Handle()

    blocked: dict[str, bool] = {}  # path -> shared

    def refuse(path, shared_too: bool = True) -> None:
        shared = blocked.get(str(path))
        if shared is not None and (shared_too or not shared):
            raise PermissionError(13, "Permission denied", str(path))

    def _simulated(path: Path, shared: bool):
        blocked[str(path)] = shared

        class Handle:
            def close(self) -> None:
                blocked.pop(str(path), None)

        return Handle()

    if sys.platform != "win32":
        unlink, write_bytes, replace = Path.unlink, Path.write_bytes, os.replace
        read_text = Path.read_text

        def _read_text(self, *args, **kwargs):
            refuse(self, shared_too=False)
            return read_text(self, *args, **kwargs)

        def _unlink(self, missing_ok=False):
            refuse(self)
            unlink(self, missing_ok=missing_ok)

        def _write_bytes(self, data):
            refuse(self, shared_too=False)
            return write_bytes(self, data)

        def _replace(src, dst):
            refuse(dst)
            replace(src, dst)

        monkeypatch.setattr(Path, "unlink", _unlink)
        monkeypatch.setattr(Path, "write_bytes", _write_bytes)
        monkeypatch.setattr(Path, "read_text", _read_text)
        monkeypatch.setattr(os, "replace", _replace)
    yield start
    for handle in held:
        handle.close()


def connect(a: github_auth.GithubAuth) -> bool:
    a.start()
    return a.poll()


def temporaries(folder: Path) -> list[Path]:
    return list(folder.glob("*.tmp"))


# ---------- writing ----------


def test_a_refused_write_keeps_the_connection_and_leaves_no_temporary(tmp_path, hold, monkeypatch):
    path = tmp_path / "github_token.json"
    write(path)
    before = path.read_bytes()
    a = auth(tmp_path)
    delays: list[float] = []
    monkeypatch.setattr("time.sleep", delays.append)
    handle = hold(path)

    assert connect(a) is True
    assert a.access_token() == "gho_token"
    assert a.state()["unsaved"] is True  # the next launch will not find it: said
    handle.close()
    assert path.read_bytes() == before
    assert temporaries(tmp_path) == []
    assert sum(delays) == pytest.approx(1.05)


def test_a_write_succeeds_once_the_reader_lets_go_and_readers_never_wait(
    tmp_path, hold, monkeypatch
):
    path = tmp_path / "github_token.json"
    write(path)
    a = auth(tmp_path)
    handle = hold(path, shared=True)
    read: list[str | None] = []

    def wait(delay):
        reader = threading.Thread(target=lambda: read.append(a.access_token()), daemon=True)
        reader.start()
        reader.join(5)
        handle.close()

    monkeypatch.setattr("time.sleep", wait)
    assert connect(a) is True

    assert read == ["gho_token"]
    assert json.loads(path.read_text(encoding="utf-8"))["access_token"] == "gho_token"
    assert temporaries(tmp_path) == []


def test_a_disconnection_during_a_waiting_write_is_not_undone(tmp_path, hold, monkeypatch):
    path = tmp_path / "github_token.json"
    write(path)
    a = auth(tmp_path)
    handle = hold(path, shared=True)
    other = threading.Thread(target=a.disconnect)

    def wait(delay):
        if threading.current_thread() is threading.main_thread() and not other.ident:
            other.start()
            other.join(0.2)
            assert a.access_token() is None  # memory first, the file in its turn
            assert other.is_alive()  # the removal waits for the write to end
            handle.close()

    monkeypatch.setattr("time.sleep", wait)
    connect(a)
    other.join(5)

    assert other.ident and not path.exists()
    assert temporaries(tmp_path) == []


# ---------- disconnecting ----------


def test_disconnect_empties_a_file_it_cannot_delete(tmp_path, hold, monkeypatch):
    path = tmp_path / "github_token.json"
    write(path)
    a = auth(tmp_path)
    monkeypatch.setattr("time.sleep", lambda delay: None)
    handle = hold(path, shared=True)

    assert a.disconnect() is None
    handle.close()
    assert path.read_bytes() == b""
    assert a.state() == {"status": "disconnected"}
    assert auth(tmp_path).state() == {"status": "disconnected"}


def test_disconnect_says_which_file_still_holds_the_token_then_removes_it(
    tmp_path, hold, monkeypatch
):
    path = tmp_path / "github_token.json"
    write(path)
    a = auth(tmp_path)
    delays: list[float] = []
    monkeypatch.setattr("time.sleep", delays.append)
    handle = hold(path)

    assert a.disconnect() == "github_token.json"
    assert a.access_token() is None
    assert a.state() == {"status": "disconnected", "token_file": "github_token.json"}
    assert sum(delays) == pytest.approx(1.05)

    handle.close()
    assert a.disconnect() is None
    assert a.state() == {"status": "disconnected"}
    assert not path.exists()


def test_disconnect_deletes_the_file_released_while_it_waits(tmp_path, hold, monkeypatch):
    path = tmp_path / "github_token.json"
    write(path)
    a = auth(tmp_path)
    handle = hold(path)
    monkeypatch.setattr("time.sleep", lambda delay: handle.close())

    assert a.disconnect() is None
    assert not path.exists()


# ---------- the next launch ----------


def test_a_token_removed_but_held_is_never_used_again(tmp_path, hold, monkeypatch):
    path = tmp_path / "github_token.json"
    write(path)
    a = auth(tmp_path)
    monkeypatch.setattr("time.sleep", lambda delay: None)
    handle = hold(path)
    a.disconnect()
    left = {"status": "disconnected", "token_file": "github_token.json"}
    assert auth(tmp_path).state() == left  # still held at the next launch
    assert all(OLD.encode() not in f.read_bytes() for f in tmp_path.iterdir() if f != path)
    handle.close()

    assert OLD in path.read_text(encoding="utf-8")
    later = auth(tmp_path)
    assert later.access_token() is None
    assert later.state() == {"status": "disconnected"}
    assert list(tmp_path.iterdir()) == []


def test_the_stop_of_the_application_during_the_wait_does_not_bring_the_token_back(
    tmp_path, hold, monkeypatch
):
    path = tmp_path / "github_token.json"
    write(path)
    a = auth(tmp_path)
    handle = hold(path)

    def stopped(delay):
        raise KeyboardInterrupt

    monkeypatch.setattr("time.sleep", stopped)
    with pytest.raises(KeyboardInterrupt):
        a.disconnect()
    handle.close()
    assert auth(tmp_path).access_token() is None


def test_a_connection_saved_after_a_held_removal_is_found_at_the_next_launch(
    tmp_path, hold, monkeypatch
):
    path = tmp_path / "github_token.json"
    write(path)
    a = auth(tmp_path)
    monkeypatch.setattr("time.sleep", lambda delay: None)
    handle = hold(path)
    a.disconnect()
    handle.close()
    assert connect(a) is True
    assert auth(tmp_path).access_token() == "gho_token"
    assert [f.name for f in tmp_path.iterdir()] == ["github_token.json"]


class Stopped(BaseException):
    """The process killed at this point: no handler of the code runs its course."""


@pytest.mark.parametrize("after_the_replace", [False, True])
def test_a_stop_while_a_new_connection_is_saved_uses_the_right_token(
    tmp_path, hold, monkeypatch, after_the_replace
):
    path = tmp_path / "github_token.json"
    write(path)
    a = auth(tmp_path)
    with monkeypatch.context() as patched:
        patched.setattr("time.sleep", lambda delay: None)
        handle = hold(path)
        a.disconnect()
        handle.close()
        replace = os.replace

        def stopped(src, dst):
            if after_the_replace:
                replace(src, dst)
            raise Stopped

        patched.setattr(os, "replace", stopped)
        with pytest.raises(Stopped):
            connect(a)
    files = [f for f in tmp_path.iterdir() if f != path]
    assert [f.name for f in files] == ["github_token.json.removed"]
    assert b"gho" not in files[0].read_bytes() and b"fake" not in files[0].read_bytes()

    later = auth(tmp_path)
    assert later.access_token() == ("gho_token" if after_the_replace else None)
    left = ["github_token.json"] if after_the_replace else []
    assert [f.name for f in tmp_path.iterdir()] == left
    assert auth(tmp_path).access_token() == later.access_token()


def test_a_held_marker_does_not_condemn_the_new_connection(tmp_path, hold, monkeypatch):
    path = tmp_path / "github_token.json"
    marker = tmp_path / "github_token.json.removed"
    a = auth(tmp_path)
    marker.touch()
    monkeypatch.setattr("time.sleep", lambda delay: None)
    handle = hold(marker, shared=True)  # written, but not deleted
    assert connect(a) is True
    assert "unsaved" not in a.state()
    assert auth(tmp_path).access_token() == "gho_token"
    handle.close()
    assert auth(tmp_path).access_token() == "gho_token"
    assert not marker.exists() and path.exists()


@pytest.mark.parametrize("removed", [False, True])
def test_a_marker_unreadable_at_launch_neither_erases_nor_uses_the_token(tmp_path, hold, removed):
    """The marker may name this token (HarnessLab stopped right after saving it) or none (the
    learner disconnected): held by an antivirus, it does not say which."""
    path = tmp_path / "github_token.json"
    marker = tmp_path / "github_token.json.removed"
    saved = token()
    path.write_text(json.dumps(asdict(saved)), encoding="utf-8")
    marker.write_text("" if removed else repr(saved.obtained_at), encoding="utf-8")
    handle = hold(marker)
    a = auth(tmp_path)
    assert a.access_token() is None
    assert a.state() == {
        "status": "disconnected",
        "token_file": "github_token.json",
        "token_resumes": True,
    }
    assert path.exists()
    handle.close()
    assert auth(tmp_path).access_token() == (None if removed else OLD)
    assert path.exists() is not removed
    assert not marker.exists()


@pytest.mark.parametrize("content", [b"", b"anything", b"\xff\xfe"])
def test_a_marker_made_by_hand_removes_the_token(tmp_path, content):
    write(tmp_path / "github_token.json")
    (tmp_path / "github_token.json.removed").write_bytes(content)
    assert auth(tmp_path).access_token() is None
    assert list(tmp_path.iterdir()) == []


def test_a_refused_write_after_a_held_removal_keeps_the_old_token_out(tmp_path, hold, monkeypatch):
    path = tmp_path / "github_token.json"
    write(path)
    a = auth(tmp_path)
    monkeypatch.setattr("time.sleep", lambda delay: None)
    handle = hold(path)
    a.disconnect()
    assert connect(a) is True
    with a._lock:  # the connection ends without a removal (GitHub's refusal shown instead)
        a._token = None
    assert a.state() == {"status": "disconnected", "token_file": "github_token.json"}
    handle.close()
    assert auth(tmp_path).access_token() is None


def test_a_refused_write_of_a_refreshed_token_keeps_the_old_one_out(tmp_path, hold, monkeypatch):
    path = tmp_path / "github_token.json"
    old = asdict(token()) | {"obtained_at": time.time() - 30000}
    path.write_text(json.dumps(old), encoding="utf-8")
    a = auth(tmp_path)
    monkeypatch.setattr("time.sleep", lambda delay: None)
    handle = hold(path)
    assert a.access_token() == "gho_refreshed"
    assert a.state()["status"] == "connected" and a.state()["unsaved"] is True
    handle.close()
    assert auth(tmp_path).state() == {"status": "disconnected"}


def test_a_reconnection_while_the_removal_waits_its_turn_leaves_no_old_token(
    tmp_path, hold, monkeypatch
):
    path = tmp_path / "github_token.json"
    write(path)
    a = auth(tmp_path)
    monkeypatch.setattr("time.sleep", lambda delay: None)
    handle = hold(path)
    a._write_lock.acquire()  # another write is under way
    threads = [threading.Thread(target=a.disconnect)]
    threads[0].start()
    while a.access_token() is not None:
        pass
    a.start()
    threads.append(threading.Thread(target=a.poll))
    threads[1].start()
    while a.access_token() is None:
        pass
    a._write_lock.release()
    for thread in threads:
        thread.join(5)
    assert a.access_token() == "gho_token"
    handle.close()
    assert auth(tmp_path).access_token() is None  # neither saved, nor the old one back


def test_a_marker_refused_too_is_said(tmp_path, hold, monkeypatch):
    path = tmp_path / "github_token.json"
    write(path)
    a = auth(tmp_path)
    monkeypatch.setattr("time.sleep", lambda delay: None)

    def refused(self, *args, **kwargs):
        raise PermissionError(13, "Permission denied")

    monkeypatch.setattr(Path, "write_bytes", refused)  # a folder the system protects
    hold(path)
    a.disconnect()
    assert a.state() == {
        "status": "disconnected",
        "token_file": "github_token.json",
        "token_resumes": True,
    }


def test_several_held_files_share_one_wait(tmp_path, hold, monkeypatch):
    files = [tmp_path / "github_token.json"]
    files += [tmp_path / f"github_token.json.1.{n}.tmp" for n in range(3)]
    write(files[0])
    a = auth(tmp_path)
    for file in files:
        write(file)
        hold(file)
    delays: list[float] = []
    monkeypatch.setattr("time.sleep", delays.append)
    assert a.disconnect() == "github_token.json"
    assert sum(delays) == pytest.approx(1.05)


# ---------- temporaries left by an abrupt stop ----------

TEMPORARIES = ["github_token.tmp", "github_token.json.123.456.tmp"]


@pytest.mark.parametrize("name", TEMPORARIES)
def test_a_temporary_left_over_is_erased_at_load_and_at_disconnect(name, tmp_path):
    tmp = tmp_path / name
    write(tmp)
    a = auth(tmp_path)
    assert not tmp.exists()
    write(tmp)
    assert a.disconnect() is None
    assert not tmp.exists()


@pytest.mark.parametrize("name", TEMPORARIES)
def test_a_held_temporary_is_emptied_else_named(name, tmp_path, hold, monkeypatch):
    monkeypatch.setattr("time.sleep", lambda delay: None)
    tmp = tmp_path / name
    write(tmp)
    handle = hold(tmp, shared=True)
    a = auth(tmp_path)
    assert tmp.read_bytes() == b""
    assert a.state() == {"status": "disconnected"}
    handle.close()

    write(tmp)
    handle = hold(tmp)
    assert a.disconnect() == name
    assert a.state() == {"status": "disconnected", "token_file": name}
    handle.close()
    assert a.disconnect() is None
    assert not tmp.exists()


# ---------- the route ----------


def test_the_route_says_the_token_stayed_without_ever_giving_it(
    loop,  # noqa: F811
    data_dir,
    hold,
    monkeypatch,
):
    path = github_auth._token_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    write(path)
    session = mcp_session(loop)
    client = _client(session)
    monkeypatch.setattr("time.sleep", lambda delay: None)
    handle = hold(path)

    response = client.post("/api/intentions/github_disconnect", json={}, headers=HEADERS)
    shown = client.get("/api/mcp_lab")

    assert response.json() == {"accepted": True, "token_file": "github_token.json"}
    assert shown.json()["github"] == {"status": "disconnected", "token_file": "github_token.json"}
    assert OLD not in response.text + shown.text
    handle.close()
    again = client.post("/api/intentions/github_disconnect", json={}, headers=HEADERS)
    assert again.json() == {"accepted": True}
    session.close()


def test_the_security_page_never_believes_a_removed_connection(
    loop,  # noqa: F811
    data_dir,
    hold,
    monkeypatch,
):
    """K10: the challenge « github_write » follows the memory and the marker, not the file."""
    path = github_auth._token_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    write(path)
    monkeypatch.setattr("time.sleep", lambda delay: None)

    def seen(client) -> tuple[str, bool]:
        body = client.get("/api/security").json()
        challenge = next(c for c in body["challenges"]["items"] if c["id"] == "github_write")
        return body["controls"]["github"]["status"], challenge["unavailable_text"] is None

    session = mcp_session(loop)
    client = _client(session)
    assert seen(client) == ("connected", True)
    hold(path)
    client.post("/api/intentions/github_disconnect", json={}, headers=HEADERS)
    assert seen(client) == ("disconnected", False)
    session.close()

    restarted = mcp_session(loop)  # the file is still held, with its token
    assert seen(_client(restarted)) == ("disconnected", False)
    restarted.close()
