from __future__ import annotations

import os
import socket
import stat
import struct
import threading
from pathlib import Path

import pytest

from vaultconfig.agent.client import AgentClient
from vaultconfig.agent.errors import AgentLockedError, AgentUnlockError
from vaultconfig.agent.runtime import agent_socket_path
from vaultconfig.agent.server import AgentAlreadyRunningError, AgentServer
from vaultconfig.secrets import FileVault

PASSPHRASE = "a sufficiently long example passphrase"


def _profiles_file(tmp_path: Path) -> Path:
    profiles = tmp_path / "vaults.toml"
    profiles.write_text(
        '[backup]\npath = "backup.vault"\nagent = true\n', encoding="utf-8"
    )
    vault = FileVault(tmp_path / "backup.vault")
    vault.initialize(PASSPHRASE)
    with vault.open(PASSPHRASE) as store:
        store.set_secret("repository-password", "opaque-secret-value")
    return profiles


def _start_server(
    runtime: Path, profiles: Path
) -> tuple[AgentServer, threading.Thread, list[Exception]]:
    server = AgentServer(runtime_dir=runtime, profiles_path=profiles)
    failures: list[Exception] = []

    def run() -> None:
        try:
            server.serve_forever()
        except Exception as error:
            failures.append(error)

    thread = threading.Thread(target=run, daemon=True)
    thread.start()
    assert server.ready.wait(10)
    assert not failures
    assert server.startup_error is None
    return server, thread, failures


@pytest.mark.skipif(os.name != "posix", reason="the agent requires POSIX sockets")
def test_agent_starts_locked_and_cleans_up_socket_and_sessions(tmp_path: Path) -> None:
    runtime = tmp_path / "runtime"
    profiles = _profiles_file(tmp_path)
    server, thread, failures = _start_server(runtime, profiles)
    client = AgentClient(runtime)
    socket_path = agent_socket_path(runtime)

    try:
        socket_info = socket_path.lstat()
        assert stat.S_ISSOCK(socket_info.st_mode)
        assert socket_info.st_uid == os.geteuid()
        assert stat.S_IMODE(socket_info.st_mode) == 0o600
        lock_info = (runtime / "agent.lock").stat()
        assert lock_info.st_uid == os.geteuid()
        assert stat.S_IMODE(lock_info.st_mode) == 0o600
        assert server._listener is not None
        assert server._listener.family == socket.AF_UNIX
        assert client.status()["vaults"] == [
            {
                "name": "backup",
                "state": "locked",
                "unlocked_since": None,
                "ttl_remaining": None,
            }
        ]
        with pytest.raises(AgentLockedError):
            client.get("backup", "repository-password")
        with pytest.raises(AgentUnlockError) as error:
            client.unlock("backup", "incorrect passphrase")
        assert str(error.value) == "vault could not be unlocked"
        assert client.status()["vaults"][0]["state"] == "locked"

        client.unlock("backup", PASSPHRASE)
        assert {path.name for path in runtime.iterdir()} == {"agent.lock", "agent.sock"}
        assert (runtime / "agent.lock").read_bytes() == b""
        assert client.get("backup", "repository-password") == "opaque-secret-value"
        client.lock("backup")
        with pytest.raises(AgentLockedError):
            client.get("backup", "repository-password")
        client.stop()
        thread.join(timeout=5)

        assert not thread.is_alive()
        assert not failures
        assert not socket_path.exists()
        assert not server._sessions
    finally:
        if thread.is_alive():
            try:
                client.stop()
            except Exception:
                pass
            thread.join(timeout=5)


@pytest.mark.skipif(os.name != "posix", reason="the agent requires POSIX sockets")
def test_agent_instance_lock_prevents_a_second_server(tmp_path: Path) -> None:
    runtime = tmp_path / "runtime"
    profiles = _profiles_file(tmp_path)
    _, thread, _ = _start_server(runtime, profiles)
    try:
        with pytest.raises(AgentAlreadyRunningError):
            AgentServer._acquire_instance_lock(runtime / "agent.lock")
    finally:
        AgentClient(runtime).stop()
        thread.join(timeout=5)


@pytest.mark.skipif(
    os.name != "posix", reason="the agent requires POSIX peer credentials"
)
def test_agent_rejects_a_peer_with_a_different_uid() -> None:
    if not hasattr(socket, "SO_PEERCRED"):
        pytest.skip("SO_PEERCRED is unavailable")

    class PeerSocket:
        def getsockopt(self, level: int, option: int, size: int) -> bytes:
            del level, option, size
            return struct.pack("3i", 100, os.geteuid() + 1, 100)

    assert not AgentServer._same_user_peer(PeerSocket())  # type: ignore[arg-type]
