"""Locked-on-start Unix-domain-socket server for local secret access."""

from __future__ import annotations

import os
import socket
import stat
import struct
import threading
import time
from contextlib import AbstractContextManager
from dataclasses import dataclass
from pathlib import Path
from typing import cast

from vaultconfig.agent.protocol import (
    MAX_RESPONSE_FRAME_SIZE,
    MAX_TTL_SECONDS,
    PROTOCOL_VERSION,
    AgentProtocolError,
    read_frame,
    send_frame,
    validate_request,
)
from vaultconfig.agent.runtime import (
    LOCK_NAME,
    RuntimeDirectoryUnsafeError,
    agent_socket_path,
    ensure_runtime_directory,
)
from vaultconfig.secrets import (
    CreateOnlySecretStore,
    FileVault,
    VaultError,
    VaultFormatError,
    VaultPermissionError,
    VaultUnlockError,
)
from vaultconfig.vault_profiles import (
    VaultProfile,
    VaultProfileError,
    default_profiles_path,
    load_vault_profiles,
)

_CONNECTION_IO_TIMEOUT_SECONDS = 0.25


class AgentServerError(Exception):
    """Raised when the agent server cannot safely start or run."""


class AgentAlreadyRunningError(AgentServerError):
    """Raised when another process owns the per-user agent lock."""


@dataclass(slots=True)
class _VaultSession:
    context: AbstractContextManager[CreateOnlySecretStore]
    store: CreateOnlySecretStore
    unlocked_since: float
    expires_at: float | None


class AgentServer:
    """Serve FileVault requests on one private per-user Unix socket."""

    def __init__(
        self,
        runtime_dir: str | os.PathLike[str] | None = None,
        profiles_path: str | os.PathLike[str] | None = None,
    ) -> None:
        self.runtime_dir = runtime_dir
        self.profiles_path = (
            default_profiles_path() if profiles_path is None else Path(profiles_path)
        )
        self.ready = threading.Event()
        self.startup_error: Exception | None = None
        self._stop = threading.Event()
        self._sessions: dict[str, _VaultSession] = {}
        self._listener: socket.socket | None = None
        self._socket_path: Path | None = None
        self._socket_identity: tuple[int, int] | None = None

    def serve_forever(self) -> None:
        """Start locked, accept local requests, and clean up before returning."""
        runtime = ensure_runtime_directory(self.runtime_dir)
        socket_path = agent_socket_path(runtime)
        lock_fd = self._acquire_instance_lock(runtime / LOCK_NAME)
        listener: socket.socket | None = None
        try:
            self._remove_stale_socket(socket_path)
            listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            listener.bind(str(socket_path))
            self._socket_path = socket_path
            info = socket_path.lstat()
            self._socket_identity = (info.st_dev, info.st_ino)
            os.chmod(socket_path, 0o600, follow_symlinks=False)
            info = socket_path.lstat()
            if (
                not stat.S_ISSOCK(info.st_mode)
                or info.st_uid != os.geteuid()
                or stat.S_IMODE(info.st_mode) != 0o600
            ):
                raise AgentServerError("agent socket permissions are unsafe")
            listener.listen(16)
            listener.settimeout(0.25)
            self._listener = listener
            self.ready.set()

            while not self._stop.is_set():
                self._expire_sessions()
                try:
                    connection, _ = listener.accept()
                except TimeoutError:
                    continue
                except OSError:
                    if self._stop.is_set():
                        break
                    raise AgentServerError("agent socket failed") from None
                with connection:
                    connection.settimeout(_CONNECTION_IO_TIMEOUT_SECONDS)
                    self._serve_connection(connection)
        except Exception as error:
            self.startup_error = error
            self.ready.set()
            raise
        finally:
            self._lock_all()
            if listener is not None:
                listener.close()
            self._listener = None
            self._remove_owned_socket()
            os.close(lock_fd)

    def _serve_connection(self, connection: socket.socket) -> None:
        if not self._same_user_peer(connection):
            self._send_error(connection, "permission_denied")
            return
        try:
            request = validate_request(read_frame(connection))
        except AgentProtocolError:
            self._send_error(connection, "protocol_error")
            return

        try:
            response = self._dispatch(request)
        except VaultUnlockError:
            self._send_error(connection, "wrong_passphrase")
            return
        except VaultPermissionError:
            self._send_error(connection, "permission_denied")
            return
        except VaultFormatError:
            self._send_error(connection, "invalid_vault")
            return
        except VaultProfileError:
            self._send_error(connection, "profile_error")
            return
        except VaultError:
            self._send_error(connection, "vault_error")
            return
        except RuntimeDirectoryUnsafeError:
            self._send_error(connection, "permission_denied")
            return
        except Exception:  # noqa: BLE001 - sanitize internal client errors
            self._send_error(connection, "internal_error")
            return
        try:
            send_frame(
                connection,
                response,
                max_frame_size=MAX_RESPONSE_FRAME_SIZE,
            )
        except AgentProtocolError:
            return

    def _dispatch(self, request: dict[str, object]) -> dict[str, object]:
        self._expire_sessions()
        operation = request["op"]
        if operation == "status":
            return self._status_response()
        if operation == "unlock":
            return self._unlock(
                str(request["vault"]),
                str(request["passphrase"]),
                cast(int, request["ttl_seconds"]),
            )
        if operation == "lock":
            if "vault" in request:
                name = str(request["vault"])
                self._lock_vault(name)
                return self._success(vault=name, state="locked")
            self._lock_all()
            return self._success(state="locked")
        if operation == "get":
            return self._get(str(request["vault"]), str(request["name"]))
        if operation == "stop":
            self._lock_all()
            self._stop.set()
            return self._success(state="stopping")
        raise AgentProtocolError("unknown agent operation")

    def _status_response(self) -> dict[str, object]:
        profiles = self._profiles()
        self._expire_sessions()
        now = time.monotonic()
        vaults = []
        for name, profile in sorted(profiles.items()):
            if not profile.agent:
                continue
            session = self._sessions.get(name)
            vaults.append(
                {
                    "name": name,
                    "state": "unlocked" if session is not None else "locked",
                    "unlocked_since": (
                        session.unlocked_since if session is not None else None
                    ),
                    "ttl_remaining": (
                        max(0.0, session.expires_at - now)
                        if session is not None and session.expires_at is not None
                        else None
                    ),
                }
            )
        return self._success(vaults=vaults)

    def _unlock(
        self, name: str, passphrase: str, ttl_seconds: int
    ) -> dict[str, object]:
        profiles = self._profiles()
        profile = profiles.get(name)
        if profile is None or not profile.agent:
            return self._failure("profile_not_found")
        if name in self._sessions:
            return self._failure("already_unlocked")
        if not 0 <= ttl_seconds <= MAX_TTL_SECONDS:
            return self._failure("invalid_request")

        context = FileVault(profile.path).open(passphrase)
        store = context.__enter__()
        expires_at = time.monotonic() + ttl_seconds if ttl_seconds else None
        self._sessions[name] = _VaultSession(
            context=context,
            store=store,
            unlocked_since=time.time(),
            expires_at=expires_at,
        )
        return self._success(vault=name, state="unlocked", ttl_seconds=ttl_seconds)

    def _get(self, vault: str, name: str) -> dict[str, object]:
        session = self._sessions.get(vault)
        if session is None:
            return self._failure("locked")
        value = session.store.get_secret(name)
        if value is None:
            return self._failure("not_found")
        return self._success(secret=value)

    def _profiles(self) -> dict[str, VaultProfile]:
        return load_vault_profiles(self.profiles_path)

    def _lock_vault(self, name: str) -> None:
        session = self._sessions.pop(name, None)
        if session is None:
            return
        session.context.__exit__(None, None, None)

    def _lock_all(self) -> None:
        for name in tuple(self._sessions):
            try:
                self._lock_vault(name)
            except Exception:  # noqa: BLE001 - continue cleanup for other sessions
                self._sessions.pop(name, None)

    def _expire_sessions(self) -> None:
        now = time.monotonic()
        for name, session in tuple(self._sessions.items()):
            if session.expires_at is not None and now >= session.expires_at:
                self._lock_vault(name)

    @staticmethod
    def _success(**fields: object) -> dict[str, object]:
        return {"version": PROTOCOL_VERSION, "ok": True, **fields}

    @staticmethod
    def _failure(code: str) -> dict[str, object]:
        return {"version": PROTOCOL_VERSION, "ok": False, "error": code}

    def _send_error(self, connection: socket.socket, code: str) -> None:
        try:
            send_frame(
                connection,
                self._failure(code),
                max_frame_size=MAX_RESPONSE_FRAME_SIZE,
            )
        except AgentProtocolError:
            pass

    @staticmethod
    def _same_user_peer(connection: socket.socket) -> bool:
        if not hasattr(os, "geteuid"):
            return False
        peer_option = getattr(socket, "SO_PEERCRED", None)
        if peer_option is not None:
            try:
                credentials: bytes = connection.getsockopt(
                    socket.SOL_SOCKET, peer_option, struct.calcsize("3i")
                )
                _, uid, _ = struct.unpack("3i", credentials)
            except OSError:
                return False
            return cast(int, uid) == os.geteuid()
        getpeereid = getattr(connection, "getpeereid", None)
        if getpeereid is not None:
            try:
                uid, _ = getpeereid()
            except OSError:
                return False
            return cast(int, uid) == os.geteuid()
        return True

    @staticmethod
    def _acquire_instance_lock(path: Path) -> int:
        if os.name != "posix":
            raise AgentServerError("the local secret agent requires POSIX")
        try:
            import fcntl
        except ImportError:
            raise AgentServerError("the local secret agent requires POSIX") from None
        flags = os.O_RDWR | getattr(os, "O_NOFOLLOW", 0)
        try:
            descriptor = os.open(path, flags | os.O_CREAT | os.O_EXCL, 0o600)
            created = True
        except FileExistsError:
            try:
                descriptor = os.open(path, flags)
            except OSError:
                raise AgentServerError("agent runtime lock is unavailable") from None
            created = False
        except OSError:
            raise AgentServerError("agent runtime lock is unavailable") from None

        if created:
            try:
                os.fchmod(descriptor, 0o600)
            except OSError:
                os.close(descriptor)
                raise AgentServerError("agent runtime lock is unavailable") from None

        info = os.fstat(descriptor)
        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_uid != os.geteuid()
            or info.st_nlink != 1
            or stat.S_IMODE(info.st_mode) != 0o600
        ):
            os.close(descriptor)
            raise AgentServerError("agent runtime lock permissions are unsafe")
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            os.close(descriptor)
            raise AgentAlreadyRunningError(
                "local secret agent is already running"
            ) from None
        return descriptor

    @staticmethod
    def _remove_stale_socket(path: Path) -> None:
        try:
            info = path.lstat()
        except FileNotFoundError:
            return
        except OSError:
            raise AgentServerError("agent socket path is unavailable") from None
        if (
            not stat.S_ISSOCK(info.st_mode)
            or info.st_uid != os.geteuid()
            or stat.S_IMODE(info.st_mode) != 0o600
        ):
            raise AgentServerError("existing agent socket is unsafe")
        try:
            path.unlink()
        except OSError:
            raise AgentServerError("stale agent socket could not be removed") from None

    def _remove_owned_socket(self) -> None:
        if self._socket_path is None or self._socket_identity is None:
            return
        try:
            info = self._socket_path.lstat()
        except OSError:
            return
        if (
            stat.S_ISSOCK(info.st_mode)
            and info.st_uid == os.geteuid()
            and (info.st_dev, info.st_ino) == self._socket_identity
        ):
            try:
                self._socket_path.unlink()
            except OSError:
                pass
        self._socket_path = None
        self._socket_identity = None
