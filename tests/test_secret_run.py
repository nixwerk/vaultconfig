from __future__ import annotations

import hashlib
import os
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest
from click.testing import CliRunner

from vaultconfig.agent.client import AgentClient
from vaultconfig.agent.server import AgentServer
from vaultconfig.cli import main
from vaultconfig.secrets import FileVault

PASSPHRASE = "a sufficiently long example passphrase"
SECRETS = {
    "api/token": "opaque-api-token",
    "stdin/password": "opaque-stdin-password",
    "fd/key": "opaque-fd-key",
}


@pytest.fixture
def agent_context(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> tuple[Path, Path, AgentClient, threading.Thread]:
    if os.name != "posix":
        pytest.skip("the agent requires POSIX sockets")
    config_dir = tmp_path / "config"
    config_dir.mkdir(mode=0o700)
    config_dir.chmod(0o700)
    vault_path = config_dir / "backup.vault"
    vault = FileVault(vault_path)
    vault.initialize(PASSPHRASE)
    with vault.open(PASSPHRASE) as store:
        for name, value in SECRETS.items():
            store.set_secret(name, value)
    profiles = config_dir / "vaults.toml"
    profiles.write_text(
        '[backup]\npath = "backup.vault"\nagent = true\n', encoding="utf-8"
    )

    runtime = tmp_path / "runtime"
    monkeypatch.setenv("VAULTCONFIG_RUNTIME_DIR", str(runtime))
    server = AgentServer(runtime_dir=runtime, profiles_path=profiles)
    failures: list[Exception] = []

    def run() -> None:
        try:
            server.serve_forever()
        except Exception as error:  # noqa: BLE001 - capture server-thread failures
            failures.append(error)

    thread = threading.Thread(target=run, daemon=True)
    thread.start()
    assert server.ready.wait(10)
    assert not failures
    client = AgentClient(runtime)
    return config_dir, runtime, client, thread


def _digest_command(output: Path, expression: str) -> list[str]:
    source = (
        "import hashlib, os, pathlib, sys; "
        f"pathlib.Path(sys.argv[1]).write_text(hashlib.sha256({expression}).hexdigest())"
    )
    return [sys.executable, "-c", source, str(output)]


def _stop_agent(client: AgentClient, thread: threading.Thread) -> None:
    client.stop()
    thread.join(timeout=5)
    assert not thread.is_alive()


@pytest.mark.skipif(os.name != "posix", reason="the agent requires POSIX sockets")
def test_secret_run_injects_environment_and_stdin_after_resolving_secrets(
    agent_context: tuple[Path, Path, AgentClient, threading.Thread],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _, _, client, thread = agent_context
    client.unlock("backup", PASSPHRASE)
    runner = CliRunner()
    env_digest = tmp_path / "env-digest"
    stdin_digest = tmp_path / "stdin-digest"
    monkeypatch.setenv("VAULTCONFIG_ENV_SENTINEL", "original")
    monkeypatch.setenv("TOKEN", "parent-value")

    try:
        environment = runner.invoke(
            main,
            [
                "secret",
                "run",
                "--vault",
                "backup",
                "--agent-required",
                "--env",
                "TOKEN=api/token",
                "--env",
                "USER=stdin/password",
                "--",
                *_digest_command(
                    env_digest,
                    "(os.environ['TOKEN'] + ':' + os.environ['USER']).encode()",
                ),
            ],
        )
        assert environment.exit_code == 0, environment.output
        expected_env = (SECRETS["api/token"] + ":" + SECRETS["stdin/password"]).encode()
        assert env_digest.read_text() == hashlib.sha256(expected_env).hexdigest()
        assert os.environ["VAULTCONFIG_ENV_SENTINEL"] == "original"
        assert os.environ["TOKEN"] == "parent-value"
        assert SECRETS["api/token"] not in environment.output

        stdin = runner.invoke(
            main,
            [
                "secret",
                "run",
                "--vault",
                "backup",
                "--agent-required",
                "--stdin",
                "stdin/password",
                "--",
                *_digest_command(
                    stdin_digest,
                    "sys.stdin.buffer.read()",
                ),
            ],
        )
        assert stdin.exit_code == 0, stdin.output
        assert (
            stdin_digest.read_text()
            == hashlib.sha256(SECRETS["stdin/password"].encode()).hexdigest()
        )
        assert SECRETS["stdin/password"] not in stdin.output
    finally:
        _stop_agent(client, thread)


@pytest.mark.skipif(
    os.name != "posix" or not hasattr(os, "memfd_create"),
    reason="anonymous memory file descriptors are unavailable",
)
def test_secret_run_injects_an_anonymous_file_descriptor(
    agent_context: tuple[Path, Path, AgentClient, threading.Thread],
    tmp_path: Path,
) -> None:
    _, _, client, thread = agent_context
    client.unlock("backup", PASSPHRASE)
    digest = tmp_path / "fd-digest"

    try:
        result = CliRunner().invoke(
            main,
            [
                "secret",
                "run",
                "--vault",
                "backup",
                "--agent-required",
                "--fd",
                "3=fd/key",
                "--",
                *_digest_command(digest, "os.read(3, 4096)"),
            ],
        )
        assert result.exit_code == 0, result.output
        assert (
            digest.read_text() == hashlib.sha256(SECRETS["fd/key"].encode()).hexdigest()
        )
        assert SECRETS["fd/key"] not in result.output
    finally:
        _stop_agent(client, thread)


@pytest.mark.skipif(
    os.name != "posix", reason="runtime secret files require POSIX permissions"
)
def test_runtime_secret_file_is_private_volatile_and_cleaned(
    agent_context: tuple[Path, Path, AgentClient, threading.Thread],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _, runtime, client, thread = agent_context
    client.unlock("backup", PASSPHRASE)
    marker = tmp_path / "runtime-file-metadata"
    monkeypatch.setattr(
        "vaultconfig.secret_cli.runtime_directory_is_volatile",
        lambda _: True,
    )
    source = (
        "import hashlib, os, pathlib, stat, sys; "
        "p=pathlib.Path(os.environ['TOKEN_FILE']); s=p.stat(); "
        "data=p.read_bytes(); "
        "pathlib.Path(sys.argv[1]).write_text('|'.join(("
        "hashlib.sha256(data).hexdigest(), str(stat.S_IMODE(s.st_mode)), "
        "str(s.st_uid), str(p.parent), str(p.is_symlink()))))"
    )

    try:
        result = CliRunner().invoke(
            main,
            [
                "secret",
                "run",
                "--vault",
                "backup",
                "--agent-required",
                "--runtime-file",
                "TOKEN_FILE=api/token",
                "--require-volatile-runtime",
                "--",
                sys.executable,
                "-c",
                source,
                str(marker),
            ],
        )
        assert result.exit_code == 0, result.output
        digest, mode, owner, parent, symlink = marker.read_text().split("|")
        assert digest == hashlib.sha256(SECRETS["api/token"].encode()).hexdigest()
        assert mode == str(0o600)
        assert owner == str(os.geteuid())
        assert parent == str(runtime)
        assert symlink == "False"
        assert not list(runtime.glob(".vaultconfig-secret-*"))
    finally:
        _stop_agent(client, thread)


@pytest.mark.skipif(
    os.name != "posix", reason="runtime secret files require POSIX permissions"
)
def test_volatile_runtime_requirement_fails_before_secret_resolution_or_spawn(
    agent_context: tuple[Path, Path, AgentClient, threading.Thread],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _, runtime, client, thread = agent_context
    client.unlock("backup", PASSPHRASE)
    marker = tmp_path / "must-not-spawn"
    monkeypatch.setattr(
        "vaultconfig.secret_cli.runtime_directory_is_volatile",
        lambda _: False,
    )

    try:
        result = CliRunner().invoke(
            main,
            [
                "secret",
                "run",
                "--vault",
                "backup",
                "--agent-required",
                "--runtime-file",
                "TOKEN_FILE=api/token",
                "--require-volatile-runtime",
                "--",
                sys.executable,
                "-c",
                "from pathlib import Path; Path(__import__('sys').argv[1]).touch()",
                str(marker),
            ],
        )
        assert result.exit_code != 0
        assert "not verified as volatile storage" in result.output
        assert not marker.exists()
        assert not list(runtime.glob(".vaultconfig-secret-*"))
    finally:
        _stop_agent(client, thread)


def test_secret_run_propagates_child_exit_status(
    agent_context: tuple[Path, Path, AgentClient, threading.Thread],
) -> None:
    _, _, client, thread = agent_context
    client.unlock("backup", PASSPHRASE)
    try:
        result = CliRunner().invoke(
            main,
            [
                "secret",
                "run",
                "--vault",
                "backup",
                "--agent-required",
                "--env",
                "TOKEN=api/token",
                "--",
                sys.executable,
                "-c",
                "import sys; sys.exit(23)",
            ],
        )
        assert result.exit_code == 23
    finally:
        _stop_agent(client, thread)


@pytest.mark.skipif(os.name != "posix", reason="signal forwarding requires POSIX")
def test_secret_run_forwards_signal_and_cleans_runtime_file(
    agent_context: tuple[Path, Path, AgentClient, threading.Thread],
    tmp_path: Path,
) -> None:
    _, runtime, client, thread = agent_context
    client.unlock("backup", PASSPHRASE)
    ready = tmp_path / "child-ready"
    received = tmp_path / "child-received-signal"
    source = (
        "import os, pathlib, signal, sys, time; "
        "p=pathlib.Path(os.environ['TOKEN_FILE']); "
        "ready=pathlib.Path(sys.argv[1]); "
        "received=pathlib.Path(sys.argv[2]); "
        "signal.signal(signal.SIGTERM, lambda *_: (received.touch(), sys.exit(42))); "
        "assert p.exists(); ready.touch(); time.sleep(30)"
    )
    process: subprocess.Popen[str] | None = None
    try:
        process = subprocess.Popen(
            [
                sys.executable,
                "-c",
                "from vaultconfig.cli import main; main()",
                "secret",
                "run",
                "--vault",
                "backup",
                "--agent-required",
                "--runtime-file",
                "TOKEN_FILE=api/token",
                "--",
                sys.executable,
                "-c",
                source,
                str(ready),
                str(received),
            ],
            env=os.environ.copy(),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        deadline = time.monotonic() + 10
        while (
            not ready.exists()
            and process.poll() is None
            and time.monotonic() < deadline
        ):
            time.sleep(0.01)
        assert ready.exists(), process.communicate(timeout=5)
        process.send_signal(signal.SIGTERM)
        stdout, stderr = process.communicate(timeout=10)
        assert process.returncode == 42, (stdout, stderr)
        assert received.exists()
        assert not list(runtime.glob(".vaultconfig-secret-*"))
    finally:
        if process is not None and process.poll() is None:
            process.kill()
            process.communicate()
        _stop_agent(client, thread)


@pytest.mark.skipif(os.name != "posix", reason="the agent requires POSIX sockets")
def test_secret_run_fails_before_child_creation_when_locked_or_missing(
    agent_context: tuple[Path, Path, AgentClient, threading.Thread],
    tmp_path: Path,
) -> None:
    _, _, client, thread = agent_context
    marker = tmp_path / "spawned"
    command = [
        "secret",
        "run",
        "--vault",
        "backup",
        "--agent-required",
        "--env",
        "TOKEN=api/token",
        "--",
        sys.executable,
        "-c",
        "from pathlib import Path; Path(__import__('sys').argv[1]).touch()",
        str(marker),
    ]

    try:
        locked = CliRunner().invoke(main, command, input=f"{PASSPHRASE}\n")
        assert locked.exit_code != 0
        assert "vault is locked" in locked.output
        assert "Vault passphrase" not in locked.output
        assert not marker.exists()

        client.unlock("backup", PASSPHRASE)
        missing_command = command.copy()
        mapping_index = missing_command.index("TOKEN=api/token")
        missing_command[mapping_index] = "TOKEN=missing/secret"
        missing = CliRunner().invoke(main, missing_command)
        assert missing.exit_code != 0
        assert "secret was not found" in missing.output
        assert not marker.exists()
    finally:
        _stop_agent(client, thread)
