from __future__ import annotations

import os
import time
from pathlib import Path

import pytest
from click.testing import CliRunner

from vaultconfig.cli import main
from vaultconfig.secrets import FileVault

PASSPHRASE = "a sufficiently long example passphrase"


@pytest.mark.skipif(os.name != "posix", reason="the agent requires POSIX sockets")
def test_agent_background_lifecycle_ttl_lock_and_restart(tmp_path: Path) -> None:
    runtime = tmp_path / "runtime"
    config_dir = tmp_path / "config"
    config_dir.mkdir()
    config_dir.chmod(0o700)
    vault = FileVault(config_dir / "backup.vault")
    vault.initialize(PASSPHRASE)
    with vault.open(PASSPHRASE) as store:
        store.set_secret("repository-password", "opaque-secret-value")
    (config_dir / "vaults.toml").write_text(
        '[backup]\npath = "backup.vault"\nagent = true\n', encoding="utf-8"
    )

    runner = CliRunner()
    common = ["--runtime-dir", str(runtime)]
    start = runner.invoke(
        main,
        [
            "agent",
            "start",
            "--background",
            *common,
            "--config-dir",
            str(config_dir),
        ],
    )
    assert start.exit_code == 0, start.output
    assert "Agent started locked." in start.output

    status = runner.invoke(main, ["agent", "status", *common])
    assert status.exit_code == 0, status.output
    assert "Agent: running" in status.output
    assert "State: locked" in status.output
    assert "repository-password" not in status.output

    wrong_passphrase = runner.invoke(
        main,
        ["agent", "unlock", "backup", *common],
        input="incorrect passphrase\n",
    )
    assert wrong_passphrase.exit_code != 0
    assert "incorrect passphrase" not in wrong_passphrase.output
    status = runner.invoke(main, ["agent", "status", *common])
    assert "State: locked" in status.output

    unlock = runner.invoke(
        main,
        ["agent", "unlock", "backup", "--ttl", "1s", *common],
        input=f"{PASSPHRASE}\n",
    )
    assert unlock.exit_code == 0, unlock.output
    status = runner.invoke(main, ["agent", "status", *common])
    assert "State: unlocked" in status.output
    assert "TTL:" in status.output
    time.sleep(1.1)
    status = runner.invoke(main, ["agent", "status", *common])
    assert "State: locked" in status.output

    unlock = runner.invoke(
        main,
        ["agent", "unlock", "backup", "--ttl", "0", *common],
        input=f"{PASSPHRASE}\n",
    )
    assert unlock.exit_code == 0, unlock.output
    time.sleep(0.1)
    status = runner.invoke(main, ["agent", "status", *common])
    assert "State: unlocked" in status.output
    assert "TTL: none" in status.output

    lock = runner.invoke(main, ["agent", "lock", *common])
    assert lock.exit_code == 0, lock.output
    status = runner.invoke(main, ["agent", "status", *common])
    assert "State: locked" in status.output

    stop = runner.invoke(main, ["agent", "stop", *common])
    assert stop.exit_code == 0, stop.output
    assert "Agent stopped and locked." in stop.output

    restart = runner.invoke(
        main,
        [
            "agent",
            "start",
            "--background",
            *common,
            "--config-dir",
            str(config_dir),
        ],
    )
    assert restart.exit_code == 0, restart.output
    status = runner.invoke(main, ["agent", "status", *common])
    assert "State: locked" in status.output
    stop = runner.invoke(main, ["agent", "stop", *common])
    assert stop.exit_code == 0, stop.output


@pytest.mark.skipif(os.name != "posix", reason="the agent requires POSIX sockets")
def test_agent_status_reports_not_running_without_prompt(tmp_path: Path) -> None:
    result = CliRunner().invoke(
        main,
        ["agent", "status", "--runtime-dir", str(tmp_path / "missing-runtime")],
    )

    assert result.exit_code == 1
    assert result.output.strip() == "Agent: not running."
