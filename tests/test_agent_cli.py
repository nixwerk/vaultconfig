from __future__ import annotations

import hashlib
import os
import sys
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


@pytest.mark.skipif(os.name != "posix", reason="the agent requires POSIX sockets")
def test_named_vault_agent_required_secret_delivery_end_to_end(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    data_home = tmp_path / "data"
    config_home = tmp_path / "config"
    runtime = tmp_path / "runtime"
    monkeypatch.setenv("XDG_DATA_HOME", str(data_home))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(config_home))
    monkeypatch.setenv("VAULTCONFIG_RUNTIME_DIR", str(runtime))

    runner = CliRunner()
    created = runner.invoke(
        main,
        ["vault", "create", "backup", "--agent"],
        input=f"{PASSPHRASE}\n{PASSPHRASE}\n",
    )
    assert created.exit_code == 0, created.output
    assert PASSPHRASE not in created.output
    vault_path = data_home / "vaultconfig" / "vaults" / "backup.vault"
    assert vault_path.is_file()

    secret_value = "opaque-restic-password"
    added = runner.invoke(
        main,
        ["secret", "create", "--vault", "backup", "restic/password"],
        input=f"{PASSPHRASE}\n{secret_value}\n",
    )
    assert added.exit_code == 0, added.output
    assert secret_value not in added.output
    assert FileVault(vault_path).inspect().entry_count == 1

    common = ["--runtime-dir", str(runtime)]
    start = runner.invoke(main, ["agent", "start", "--background", *common])
    assert start.exit_code == 0, start.output
    agent_started = True
    digest_path = tmp_path / "credential-digest"
    child_source = (
        "import hashlib, os, pathlib, sys; "
        "pathlib.Path(sys.argv[1]).write_text("
        "hashlib.sha256(os.environ['RESTIC_PASSWORD'].encode()).hexdigest())"
    )
    command = [
        "secret",
        "run",
        "--vault",
        "backup",
        "--agent-required",
        "--env",
        "RESTIC_PASSWORD=restic/password",
        "--",
        sys.executable,
        "-c",
        child_source,
        str(digest_path),
    ]

    try:
        locked = runner.invoke(main, command)
        assert locked.exit_code != 0
        assert "vault is locked" in locked.output
        assert "Vault passphrase" not in locked.output
        assert not digest_path.exists()

        unlock = runner.invoke(
            main,
            ["agent", "unlock", "backup", *common],
            input=f"{PASSPHRASE}\n",
        )
        assert unlock.exit_code == 0, unlock.output
        assert PASSPHRASE not in unlock.output

        delivered = runner.invoke(main, command)
        assert delivered.exit_code == 0, delivered.output
        assert secret_value not in delivered.output
        assert (
            digest_path.read_text(encoding="utf-8")
            == hashlib.sha256(secret_value.encode()).hexdigest()
        )

        digest_path.unlink()
        lock = runner.invoke(main, ["agent", "lock", *common])
        assert lock.exit_code == 0, lock.output
        locked_again = runner.invoke(main, command)
        assert locked_again.exit_code != 0
        assert "vault is locked" in locked_again.output
        assert not digest_path.exists()
    finally:
        if agent_started:
            runner.invoke(main, ["agent", "stop", *common])
