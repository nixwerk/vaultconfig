from __future__ import annotations

import os
import threading
from pathlib import Path

import pytest
from click.testing import CliRunner

from vaultconfig.agent.client import AgentClient
from vaultconfig.agent.server import AgentServer
from vaultconfig.cli import main
from vaultconfig.secrets import FileVault

PASSPHRASE = "a sufficiently long example passphrase"
SECRET_VALUE = "opaque-secret-value"


def _profile_and_vault(config_dir: Path) -> Path:
    config_dir.mkdir(mode=0o700)
    config_dir.chmod(0o700)
    profile_file = config_dir / "vaults.toml"
    profile_file.write_text(
        '[backup]\npath = "backup.vault"\nagent = true\n', encoding="utf-8"
    )
    vault = FileVault(config_dir / "backup.vault")
    vault.initialize(PASSPHRASE)
    with vault.open(PASSPHRASE) as store:
        store.set_secret("repository-password", SECRET_VALUE)
    return profile_file


def _get_command(config_dir: Path) -> list[str]:
    return [
        "secret",
        "get",
        "--agent-required",
        "--stdout",
        "--vault",
        "backup",
        "--config-dir",
        str(config_dir),
        "repository-password",
    ]


@pytest.mark.skipif(os.name != "posix", reason="the agent requires POSIX sockets")
def test_agent_required_read_fails_closed_without_prompt_or_fallback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    config_dir = tmp_path / "config"
    _profile_and_vault(config_dir)
    runtime = tmp_path / "missing-runtime"
    monkeypatch.setenv("VAULTCONFIG_RUNTIME_DIR", str(runtime))

    result = CliRunner().invoke(
        main,
        _get_command(config_dir),
        input=f"{PASSPHRASE}\n",
    )

    assert result.exit_code != 0
    assert "local secret agent is unavailable" in result.output
    assert "Vault passphrase" not in result.output
    assert SECRET_VALUE not in result.output


@pytest.mark.skipif(os.name != "posix", reason="the agent requires POSIX sockets")
def test_agent_required_read_uses_only_agent_and_stdout_is_explicit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    config_dir = tmp_path / "config"
    profiles = _profile_and_vault(config_dir)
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
    runner = CliRunner()
    command = _get_command(config_dir)

    try:
        locked = runner.invoke(main, command, input=f"{PASSPHRASE}\n")
        assert locked.exit_code != 0
        assert "vault is locked" in locked.output
        assert "Vault passphrase" not in locked.output
        assert SECRET_VALUE not in locked.output

        client.unlock("backup", PASSPHRASE)
        revealed = runner.invoke(main, command)
        assert revealed.exit_code == 0, revealed.output
        assert revealed.output == SECRET_VALUE
    finally:
        client.stop()
        thread.join(timeout=5)

    assert not thread.is_alive()
    assert not failures
