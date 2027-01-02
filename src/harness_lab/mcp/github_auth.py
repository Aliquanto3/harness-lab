"""CAP-4: GitHub's remote MCP server, reached by the OAuth App HarnessLab's device flow.

Decisions (this story, 2026-10-16):
- Scope: `read:user` only, the minimum the real test of 2026-10-16 validated (this Client ID,
  this scope: the device flow lists the remote server's tools, alerts included, on a public
  repo). No broader scope is requested.
- Renewal: GitHub's device-flow access token expires (8h), but a public OAuth App (no client
  secret) can still redeem its refresh token (6 months) with `grant_type=refresh_token` and
  the client id alone. `access_token()` refreshes it once expired, transparently.
- Storage: the token (access + refresh, their expiry) is written to a local JSON file under
  `config.data_dir()`, outside the repository, so a connection the next day (flow 4 of
  EXPERIENCE.md) still finds it; never logged, journalled or traced. In memory the rest of
  the time.
- Removal: a disconnection deletes the file, else empties it; when Windows refuses both, a
  marker beside it keeps the token from being used at the next launch, and the state names the
  file (`token_file`) so that the learner can act. A connection that could not be saved works
  until HarnessLab closes, and the state says so (`unsaved`).
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import threading
import time
from collections.abc import AsyncGenerator
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import httpx
import httpx2

from harness_lab import config
from harness_lab.net.factory import create_client

CLIENT_ID = "Ov23li3Ovj8ZnyXMFUPQ"  # HarnessLab's OAuth App (public), device flow, no secret.
SCOPE = "read:user"
DEVICE_CODE_URL = "https://github.com/login/device/code"
TOKEN_URL = "https://github.com/login/oauth/access_token"
MCP_URL = "https://api.githubcopilot.com/mcp/"
# Without these, the alerts tools are not exposed (mcp-tools.md). No `X-MCP-Readonly`: the
# write tools stay listed, so HarnessLab's own policy is the one that refuses them (the first
# of the three refusal levels, demonstrated without GitHub's own 403 first).
TOOLSETS = "secret_protection,dependabot,code_security"
_DEFAULT_EXPIRES_IN = 28800  # 8h, GitHub's stated default (recon of 2026-10-16)
_DEFAULT_REFRESH_EXPIRES_IN = 15897600  # ~6 months
_RETRY_S = 30.0  # a refresh that failed on the network waits this long before the next try
NETWORK_ERROR = "mcp.github.error.network"


@dataclass(frozen=True)
class GithubToken:
    access_token: str
    refresh_token: str
    obtained_at: float
    expires_in: int
    refresh_expires_in: int

    @property
    def expired(self) -> bool:
        return time.time() >= self.obtained_at + self.expires_in

    @property
    def refresh_expired(self) -> bool:
        return time.time() >= self.obtained_at + self.refresh_expires_in

    @property
    def expires_in_s(self) -> int:
        return max(0, round(self.obtained_at + self.expires_in - time.time()))


def _token_file() -> Path:
    return config.data_dir() / "github_token.json"


def _load(path: Path) -> GithubToken | None:
    try:
        text = config._retry_locked(
            lambda: path.read_text(encoding="utf-8"), config._READ_RETRY_DELAYS
        )
        return GithubToken(**json.loads(text))
    except (OSError, ValueError, TypeError):
        return None


def _marker(path: Path) -> Path:
    """The file that says `path` holds a token not to be used again: written when it can be
    neither deleted nor emptied, removed once it is, or once a new token is saved. Empty, except
    while a new token is being saved: it then names that one (`_name`), the only one to use."""
    return path.with_name(f"{path.name}.removed")


def _name(token: GithubToken) -> str:
    """What tells a token from another in the marker: its date, nothing secret."""
    return repr(token.obtained_at)


_UNREADABLE = "unreadable"  # the marker is held: it may name the token, or none


def _named(marker: Path) -> str | None:
    """The token the marker names, "" for none, `_UNREADABLE`; `None`: no marker."""
    try:
        return config._retry_locked(
            lambda: marker.read_text(encoding="utf-8"), config._READ_RETRY_DELAYS
        )
    except FileNotFoundError:
        return None
    except OSError:
        return _UNREADABLE
    except ValueError:
        return ""


def _erase(path: Path) -> bool:
    """Deletes `path`, else empties it, in one try. `False`: it still holds its content."""
    try:
        path.unlink(missing_ok=True)
    except OSError:
        with contextlib.suppress(OSError):
            path.write_bytes(b"")
        try:
            return path.stat().st_size == 0
        except FileNotFoundError:
            return True
        except OSError:
            return False
    return True


def _temporaries(path: Path) -> list[Path]:
    """What an abrupt stop may leave beside `path`: `config._replace_file`'s names, and the one
    of the earlier versions."""
    return [path.with_suffix(".tmp"), *path.parent.glob(f"{path.name}.*.tmp")]


def _erase_all(left: list[Path], delays: tuple[float, ...]) -> Path | None:
    """Erases the files, the refused ones again after each delay (one wait for all of them);
    the first that still holds its content, else `None`."""
    left = [file for file in left if not _erase(file)]
    for delay in delays:
        if not left:
            break
        time.sleep(delay)
        left = [file for file in left if not _erase(file)]
    return left[0] if left else None


def _remove(path: Path, delays: tuple[float, ...]) -> Path | None:
    """Removes the token from the disk; the file that still holds one, else `None`."""
    marker = _marker(path)
    if not _erase(path):  # before any wait: HarnessLab may be stopped during it
        with contextlib.suppress(OSError):
            marker.write_bytes(b"")
    left = _erase_all([path, *_temporaries(path)], delays)
    if left != path:
        _erase_all([marker], config._READ_RETRY_DELAYS)
    return left


def _save(path: Path, token: GithubToken | None) -> tuple[Path | None, bool]:
    """Writes `token`, or removes it (`None`). The file that still holds a removed or replaced
    one, else `None`; and whether the next launch will find `token`."""
    if token is None:
        return _remove(path, config._REPLACE_RETRY_DELAYS), True
    marker = _marker(path)
    if marker.exists():  # before the write: a stop at any time uses neither token wrongly
        with contextlib.suppress(OSError):
            config._retry_locked(
                lambda: marker.write_text(_name(token), encoding="utf-8"),
                config._READ_RETRY_DELAYS,
            )
    try:
        config._replace_file(path, json.dumps(asdict(token)))
    except OSError:
        # Memory keeps the new token. The file's is out of date (GitHub revokes a refreshed
        # one) or was removed: it must not come back at the next launch.
        return _remove(path, ()), False
    _unmark(marker)
    saved = _named(marker) in (None, _name(token))
    return _erase_all(_temporaries(path), ()), saved


def _unmark(marker: Path) -> None:
    """Deletes the marker of a saved token. Never emptied: it would then condemn that token."""
    with contextlib.suppress(OSError):
        config._retry_locked(lambda: marker.unlink(missing_ok=True), config._READ_RETRY_DELAYS)


class _Bearer(httpx2.Auth):
    """The bearer token set on each request, not once at connect time: a workshop connection
    outlives the access token's 8 h, so each request gets the token refreshed if need be
    (off the event loop: a refresh is a blocking request)."""

    def __init__(self, auth: GithubAuth) -> None:
        self._auth = auth

    async def async_auth_flow(
        self, request: httpx2.Request
    ) -> AsyncGenerator[httpx2.Request, httpx2.Response]:
        token = await asyncio.to_thread(self._auth.access_token)
        if token is not None:  # none: the session refuses the call before it is sent
            request.headers["Authorization"] = f"Bearer {token}"
        yield request


class GithubAuth:
    """One device flow and its token, thread-safe. `transport`/`path` are for tests only (no
    real network, no file under the real data directory)."""

    def __init__(
        self, *, transport: httpx.BaseTransport | None = None, path: Path | None = None
    ) -> None:
        self._client = create_client(timeout=10.0, transport=transport)
        self._path = path or _token_file()
        self._lock = threading.Lock()
        # One writer of the file at a time. Never held with `_lock` while the disk is waited
        # for: the token stays readable during a turn.
        self._write_lock = threading.Lock()
        self._token: GithubToken | None = None
        # The file a removal could not delete nor empty, if any.
        self._left: Path | None
        self._unsaved = False  # the token in memory could not be written
        marker, token = _marker(self._path), _load(self._path)
        named = _named(marker)
        if named == _UNREADABLE and token is not None:
            # Removed by the learner, or just saved: neither used nor erased, and said. The next
            # launch will tell.
            self._left = self._path
            _erase_all(_temporaries(self._path), config._READ_RETRY_DELAYS)
        elif named is None or (named and (token is None or named == _name(token))):
            self._token = token
            if token is not None:  # else the file is held: the next launch will tell
                _unmark(marker)
            self._left = _erase_all(_temporaries(self._path), config._READ_RETRY_DELAYS)
        else:  # removed by the learner: never used again
            self._left = _remove(self._path, config._READ_RETRY_DELAYS)
        self._device: dict[str, Any] | None = None  # the device flow under way, if any
        self._error: str | None = None
        # Flow 4 (EXPERIENCE.md): the refresh refused, state « expiré » with « Se reconnecter ».
        self._expired = False
        self._retry_at = 0.0  # no refresh attempt before this time (after a network failure)
        self.bearer = _Bearer(self)

    def _post(self, url: str, data: dict[str, str]) -> dict[str, Any]:
        """GitHub's JSON answer. `httpx.HTTPError` on the network, `ValueError` on a body
        that is no JSON object (a proxy's or captive portal's page answered instead)."""
        response = self._client.post(url, data=data, headers={"Accept": "application/json"})
        response.raise_for_status()
        body = response.json()
        if not isinstance(body, dict):
            raise ValueError("GitHub's answer is not a JSON object")
        return body

    # ---------- device flow ----------

    def start(self) -> dict[str, str]:
        """Starts (or restarts) a device flow: the user code and address to show. Raises
        `httpx.HTTPError` on a network failure, `ValueError` on an unexpected answer (the
        caller turns either into a session state)."""
        data = self._post(DEVICE_CODE_URL, {"client_id": CLIENT_ID, "scope": SCOPE})
        try:
            device = {
                "device_code": str(data["device_code"]),
                "user_code": str(data["user_code"]),
                "verification_uri": str(data["verification_uri"]),
                "interval": float(data.get("interval", 5)),
                "next_poll": 0.0,
            }
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("GitHub's device code answer lacks a field") from exc
        with self._lock:
            self._device = device
            self._error = None
        return {"user_code": data["user_code"], "verification_uri": data["verification_uri"]}

    def poll(self) -> bool:
        """Advances a pending device flow by at most one request, never more often than its
        own interval; never raises (a transient error waits for the next poll). `True` once
        the token is obtained."""
        with self._lock:
            device = self._device
        if device is None:
            return self._token is not None
        if time.time() < device["next_poll"]:
            return False
        try:
            data = self._post(
                TOKEN_URL,
                {
                    "client_id": CLIENT_ID,
                    "device_code": device["device_code"],
                    "grant_type": "urn:ietf:params:oauth:grant-type:device_code",
                },
            )
        except (httpx.HTTPError, ValueError):
            with self._lock:
                if self._device is device:
                    device["next_poll"] = time.time() + device["interval"]
            return False
        return self._apply_poll(device, data)

    def _apply_poll(self, device: dict[str, Any], data: dict[str, Any]) -> bool:
        error = data.get("error")
        with self._lock:
            if self._device is not device:
                return self._token is not None  # superseded by a later `start()`
            if error == "authorization_pending" or (not error and "access_token" not in data):
                device["next_poll"] = time.time() + device["interval"]
                return False
            if error == "slow_down":
                device["interval"] += 5
                device["next_poll"] = time.time() + device["interval"]
                return False
            if error:  # expired_token, access_denied, incorrect_client_credentials...
                self._device, self._error = None, f"mcp.github.error.{error}"
                return False
            token = GithubToken(
                access_token=data["access_token"],
                refresh_token=data.get("refresh_token", ""),
                obtained_at=time.time(),
                expires_in=int(data.get("expires_in", _DEFAULT_EXPIRES_IN)),
                refresh_expires_in=int(
                    data.get("refresh_token_expires_in", _DEFAULT_REFRESH_EXPIRES_IN)
                ),
            )
            self._token, self._device, self._error, self._expired = token, None, None, False
        self._store(token)
        return True

    # ---------- the token, refreshed as needed ----------

    def _refresh(self, token: GithubToken) -> GithubToken | None:
        """`None` when GitHub refuses the refresh token (a fresh device flow is needed).
        Raises `httpx.HTTPError`/`ValueError` on the network or an unexpected body."""
        data = self._post(
            TOKEN_URL,
            {
                "client_id": CLIENT_ID,
                "grant_type": "refresh_token",
                "refresh_token": token.refresh_token,
            },
        )
        if data.get("error") or "access_token" not in data:
            return None
        return GithubToken(
            access_token=data["access_token"],
            refresh_token=data.get("refresh_token", token.refresh_token),
            obtained_at=time.time(),
            expires_in=int(data.get("expires_in", _DEFAULT_EXPIRES_IN)),
            refresh_expires_in=int(data.get("refresh_token_expires_in", token.refresh_expires_in)),
        )

    def access_token(self) -> str | None:
        """A fresh access token (refreshed if it had expired); `None` when there is none, or
        the refresh failed: refused by GitHub, the state turns « expiré » (a fresh device flow
        is needed); on the network, the token is kept and retried after `_RETRY_S`."""
        with self._lock:
            token = self._token
        if token is None:
            return None
        if not token.expired:
            return token.access_token
        if token.refresh_expired:
            self._expire(token)
            return None
        if time.time() < self._retry_at:
            return None
        try:
            refreshed = self._refresh(token)
        except (httpx.HTTPError, ValueError):
            self._retry_at = time.time() + _RETRY_S
            return None
        if refreshed is None:
            self._expire(token)
            return None
        with self._lock:
            if self._token is not token:  # disconnected or replaced meanwhile
                return None
            self._token = refreshed
        self._store(refreshed)
        return refreshed.access_token

    def _expire(self, token: GithubToken) -> None:
        with self._lock:
            if self._token is not token:
                return
            self._token, self._expired = None, True
        self._store(None)

    def disconnect(self) -> str | None:
        """Forgets the token, in memory in all cases. The name of the file that still holds
        it on disk, else `None`."""
        with self._lock:
            self._token, self._device, self._error, self._expired = None, None, None, False
        self._store(None)
        with self._lock:
            left = self._left
        return None if left is None else config.shown_path(left)

    def _store(self, token: GithubToken | None) -> None:
        """Brings the file up to `token`, unless memory has moved on while waiting for its
        turn: a late write never brings back a token since removed."""
        with self._write_lock:
            with self._lock:
                if self._token is not token:
                    return
            left, saved = _save(self._path, token)
            with self._lock:
                self._left, self._unsaved = left, not saved

    def headers(self) -> dict[str, str] | None:
        """The MCP connection's extra headers, or `None` when there is no usable token (the
        caller must not even attempt the connection then)."""
        token = self.access_token()
        if token is None:
            return None
        return {"Authorization": f"Bearer {token}", "X-MCP-Toolsets": TOOLSETS}

    def local_state(self) -> dict[str, Any]:
        """`state()` for a page that only reads (the page Sécurité): no request, so no
        `access_token()` first. An expired access token whose refresh has not failed is still
        a connection: its refresh waits for the next use."""
        with self._lock:
            token, device = self._token, self._device
        if device is None and token is not None and token.expired and time.time() >= self._retry_at:
            return {"status": "expired" if token.refresh_expired else "connected"}
        return self.state()

    def state(self) -> dict[str, Any]:
        """`GET /api/mcp_lab`'s `github`: never the token itself. Call `access_token()`
        first: an expired access token is refreshed there, so one still here is a refresh that
        failed on the network (« erreur réseau », retried)."""
        with self._lock:
            token, device, error = self._token, self._device, self._error
            expired, left, unsaved = self._expired, self._left, self._unsaved
        if device is not None:
            return {
                "status": "waiting",
                "user_code": device["user_code"],
                "verification_uri": device["verification_uri"],
            }
        if token is not None:
            if token.expired:
                return {"status": "error", "error_key": NETWORK_ERROR}
            state = {"status": "connected", "expires_in_s": token.expires_in_s}
            return state | {"unsaved": True} if unsaved else state
        if error:
            state = {"status": "error", "error_key": error}
        else:
            state = {"status": "expired" if expired else "disconnected"}
        if left is not None:
            state["token_file"] = config.shown_path(left)
            if left == self._path and _named(_marker(left)) != "":  # no marker, or not sure
                state["token_resumes"] = True
        return state
