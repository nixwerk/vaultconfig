"""Client for the per-user Unix-domain-socket secret agent."""

from __future__ import annotations

import os
import socket
import stat

from vaultconfig.agent.errors import (
    AgentError,
    AgentLockedError,
    AgentPermissionError,
    AgentResponseError,
    AgentSecretNotFoundError,
    AgentUnavailableError,
    AgentUnlockError,
)
from vaultconfig.agent.protocol import (
    MAX_RESPONSE_FRAME_SIZE,
    PROTOCOL_VERSION,
    AgentProtocolError,
    read_frame,
    send_frame,
    validate_request,
)
from vaultconfig.agent.runtime import (
    RuntimeDirectoryUnsafeError,
    agent_socket_path,
    resolve_runtime_directory,
    validate_runtime_directory,
)

_SOCKET_TIMEOUT_SECONDS = 120


class AgentClient:
    """Send one request at a time to the local user-owned agent."""

    def __init__(self, runtime_dir: str | os.PathLike[str] | None = None) -> None:
        try:
            self.runtime_dir = validate_runtime_directory(runtime_dir)
        except RuntimeDirectoryUnsafeError:
            try:
                resolved = resolve_runtime_directory(runtime_dir)
            except RuntimeDirectoryUnsafeError:
                raise AgentPermissionError(
                    "agent runtime directory is unsafe"
                ) from None
            if not resolved.exists() and not resolved.is_symlink():
                raise AgentUnavailableError(
                    "local secret agent is unavailable"
                ) from None
            raise AgentPermissionError("agent runtime directory is unsafe") from None
        self.socket_path = agent_socket_path(self.runtime_dir)

    def request(self, message: dict[str, object]) -> dict[str, object]:
        try:
            request = validate_request(message)
        except AgentProtocolError:
            raise AgentResponseError("agent request is invalid") from None
        self._validate_socket()
        try:
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as connection:
                connection.settimeout(_SOCKET_TIMEOUT_SECONDS)
                connection.connect(str(self.socket_path))
                send_frame(connection, request)
                response = read_frame(
                    connection,
                    max_frame_size=MAX_RESPONSE_FRAME_SIZE,
                )
        except AgentProtocolError:
            raise AgentResponseError("agent returned an invalid response") from None
        except OSError:
            raise AgentUnavailableError("local secret agent is unavailable") from None

        if (
            type(response.get("version")) is not int
            or response["version"] != PROTOCOL_VERSION
            or type(response.get("ok")) is not bool
        ):
            raise AgentResponseError("agent returned an invalid response")
        if response["ok"]:
            return response

        code = response.get("error")
        errors: dict[str, type[AgentError]] = {
            "locked": AgentLockedError,
            "wrong_passphrase": AgentUnlockError,
            "not_found": AgentSecretNotFoundError,
            "permission_denied": AgentPermissionError,
        }
        if isinstance(code, str) and code in errors:
            messages = {
                "locked": "vault is locked",
                "wrong_passphrase": "vault could not be unlocked",
                "not_found": "secret was not found",
                "permission_denied": "agent access was denied",
            }
            raise errors[code](messages[code])
        raise AgentResponseError("agent request failed")

    def status(self) -> dict[str, object]:
        return self.request({"version": PROTOCOL_VERSION, "op": "status"})

    def unlock(
        self, vault: str, passphrase: str, ttl_seconds: int = 0
    ) -> dict[str, object]:
        return self.request(
            {
                "version": PROTOCOL_VERSION,
                "op": "unlock",
                "vault": vault,
                "passphrase": passphrase,
                "ttl_seconds": ttl_seconds,
            }
        )

    def lock(self, vault: str | None = None) -> dict[str, object]:
        message: dict[str, object] = {"version": PROTOCOL_VERSION, "op": "lock"}
        if vault is not None:
            message["vault"] = vault
        return self.request(message)

    def get(self, vault: str, name: str) -> str:
        response = self.request(
            {
                "version": PROTOCOL_VERSION,
                "op": "get",
                "vault": vault,
                "name": name,
            }
        )
        value = response.get("secret")
        if not isinstance(value, str):
            raise AgentResponseError("agent returned an invalid secret response")
        return value

    def stop(self) -> dict[str, object]:
        return self.request({"version": PROTOCOL_VERSION, "op": "stop"})

    def _validate_socket(self) -> None:
        try:
            info = self.socket_path.lstat()
        except OSError:
            raise AgentUnavailableError("local secret agent is unavailable") from None
        if (
            not stat.S_ISSOCK(info.st_mode)
            or info.st_uid != os.geteuid()
            or stat.S_IMODE(info.st_mode) != 0o600
        ):
            raise AgentPermissionError("agent socket permissions are unsafe")
