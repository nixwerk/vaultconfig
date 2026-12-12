from __future__ import annotations

import os
import stat
from pathlib import Path

import pytest
from click.testing import CliRunner

from vaultconfig.cli import main
from vaultconfig.secrets import FileVault, VaultUnlockError
from vaultconfig.vault_profiles import (
    VaultProfile,
    VaultProfileError,
    load_vault_profiles,
    save_vault_profile,
)

PASSPHRASE = "a sufficiently long passphrase"


def test_vault_create_uses_private_default_path_and_saves_agent_profile(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    data_home = tmp_path / "data"
    config_dir = tmp_path / "config"
    monkeypatch.setenv("XDG_DATA_HOME", str(data_home))
    target = data_home / "vaultconfig" / "vaults" / "backup.vault"

    result = CliRunner().invoke(
        main,
        ["vault", "create", "backup", "--agent", "--config-dir", str(config_dir)],
        input=f"{PASSPHRASE}\n{PASSPHRASE}\n",
    )

    assert result.exit_code == 0, result.output
    assert 'Created vault "backup".' in result.output
    assert str(target) in result.output
    assert "vaultconfig secret create --vault backup github/token" in result.output
    assert PASSPHRASE not in result.output
    assert target.is_file()
    profiles_path = config_dir / "vaults.toml"
    assert load_vault_profiles(profiles_path)["backup"].agent is True
    assert FileVault(target).inspect().entry_count == 0
    if os.name == "posix":
        assert stat.S_IMODE(target.stat().st_mode) == 0o600
        assert stat.S_IMODE(target.parent.stat().st_mode) == 0o700
        assert stat.S_IMODE(profiles_path.stat().st_mode) == 0o600


def test_vault_create_rejects_duplicate_profile_before_prompt(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    config_dir = tmp_path / "config"
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    runner = CliRunner()
    first = runner.invoke(
        main,
        ["vault", "create", "backup", "--config-dir", str(config_dir)],
        input=f"{PASSPHRASE}\n{PASSPHRASE}\n",
    )
    assert first.exit_code == 0, first.output

    duplicate = runner.invoke(
        main,
        ["vault", "create", "backup", "--config-dir", str(config_dir)],
    )

    assert duplicate.exit_code != 0
    assert "vault profile already exists" in duplicate.output
    assert "Vault passphrase" not in duplicate.output


def test_vault_create_rejects_existing_file_before_prompt(tmp_path: Path) -> None:
    config_dir = tmp_path / "config"
    existing = tmp_path / "existing.vault"
    FileVault(existing).initialize(PASSPHRASE)
    original = existing.read_bytes()

    result = CliRunner().invoke(
        main,
        [
            "vault",
            "create",
            "backup",
            "--path",
            str(existing),
            "--config-dir",
            str(config_dir),
        ],
    )

    assert result.exit_code != 0
    assert "vault file already exists" in result.output
    assert "Vault passphrase" not in result.output
    assert existing.read_bytes() == original


@pytest.mark.skipif(os.name != "posix", reason="POSIX permissions are unavailable")
def test_vault_create_rejects_unsafe_path_before_prompt(tmp_path: Path) -> None:
    shared = tmp_path / "shared"
    shared.mkdir()
    shared.chmod(0o777)
    private = shared / "private"
    private.mkdir(mode=0o700)
    private.chmod(0o700)
    target = private / "backup.vault"

    result = CliRunner().invoke(
        main,
        [
            "vault",
            "create",
            "backup",
            "--path",
            str(target),
            "--config-dir",
            str(tmp_path / "config"),
        ],
    )

    assert result.exit_code != 0
    assert "Vault passphrase" not in result.output
    assert "writable shared directory" in result.output
    assert not target.exists()


def test_vault_create_rolls_back_new_file_if_profile_save_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    config_dir = tmp_path / "config"
    private = tmp_path / "private"
    private.mkdir(mode=0o700)
    private.chmod(0o700)
    target = private / "backup.vault"
    sentinel = private / "unrelated"
    sentinel.write_text("keep", encoding="utf-8")

    def fail_save(*args: object, **kwargs: object) -> None:
        raise VaultProfileError("simulated profile persistence failure")

    monkeypatch.setattr("vaultconfig.vault_cli.save_vault_profile", fail_save)
    result = CliRunner().invoke(
        main,
        [
            "vault",
            "create",
            "backup",
            "--path",
            str(target),
            "--config-dir",
            str(config_dir),
        ],
        input=f"{PASSPHRASE}\n{PASSPHRASE}\n",
    )

    assert result.exit_code != 0
    assert "simulated profile persistence failure" in result.output
    assert "New vault file was rolled back" in result.output
    assert not target.exists()
    assert not (config_dir / "vaults.toml").exists()
    assert sentinel.read_text(encoding="utf-8") == "keep"


def test_vault_add_registers_existing_vault_without_mutating_it(tmp_path: Path) -> None:
    vault_path = tmp_path / "existing.vault"
    vault = FileVault(vault_path)
    vault.initialize(PASSPHRASE)
    with vault.open(PASSPHRASE) as store:
        store.create_secret("github/token", "private-token")
    original = vault_path.read_bytes()
    config_dir = tmp_path / "config"

    result = CliRunner().invoke(
        main,
        [
            "vault",
            "add",
            "backup",
            "--path",
            str(vault_path),
            "--agent",
            "--config-dir",
            str(config_dir),
        ],
    )

    assert result.exit_code == 0, result.output
    assert 'Registered existing vault "backup".' in result.output
    assert "Vault passphrase" not in result.output
    assert "private-token" not in result.output
    assert load_vault_profiles(config_dir / "vaults.toml")["backup"].agent is True
    assert vault_path.read_bytes() == original


def test_vault_add_rejects_invalid_vault_without_creating_profile(
    tmp_path: Path,
) -> None:
    vault_path = tmp_path / "invalid.vault"
    vault_path.write_text("not a vault", encoding="utf-8")
    config_dir = tmp_path / "config"

    result = CliRunner().invoke(
        main,
        [
            "vault",
            "add",
            "backup",
            "--path",
            str(vault_path),
            "--config-dir",
            str(config_dir),
        ],
    )

    assert result.exit_code != 0
    assert "Vault passphrase" not in result.output
    assert not (config_dir / "vaults.toml").exists()


def test_vault_list_shows_profiles_without_opening_vaults(tmp_path: Path) -> None:
    config_dir = tmp_path / "config"
    profiles_path = config_dir / "vaults.toml"
    save_vault_profile(
        profiles_path,
        VaultProfile("backup", "file", tmp_path / "not-created.vault", True),
    )

    result = CliRunner().invoke(
        main, ["vault", "list", "--config-dir", str(config_dir)]
    )

    assert result.exit_code == 0, result.output
    assert "NAME\tAGENT\tFILE" in result.output
    assert "backup\tyes\t" in result.output
    assert "not-created.vault" in result.output
    assert "Vault passphrase" not in result.output


def test_vault_show_displays_metadata_without_secret_names_or_values(
    tmp_path: Path,
) -> None:
    config_dir = tmp_path / "config"
    vault_path = tmp_path / "backup.vault"
    vault = FileVault(vault_path)
    vault.initialize(PASSPHRASE)
    with vault.open(PASSPHRASE) as store:
        store.create_secret("private/name", "private-value")
    save_vault_profile(
        config_dir / "vaults.toml",
        VaultProfile("backup", "file", vault_path, True),
    )

    result = CliRunner().invoke(
        main, ["vault", "show", "backup", "--config-dir", str(config_dir)]
    )

    assert result.exit_code == 0, result.output
    assert "Name: backup" in result.output
    assert "Agent access: enabled" in result.output
    assert "File exists: yes" in result.output
    assert "Path safety: ok" in result.output
    assert "Entries: 1" in result.output
    assert "private/name" not in result.output
    assert "private-value" not in result.output
    assert "Vault passphrase" not in result.output


def test_vault_show_reports_missing_file_without_prompting(tmp_path: Path) -> None:
    config_dir = tmp_path / "config"
    save_vault_profile(
        config_dir / "vaults.toml",
        VaultProfile("backup", "file", tmp_path / "missing.vault", False),
    )

    result = CliRunner().invoke(
        main, ["vault", "show", "backup", "--config-dir", str(config_dir)]
    )

    assert result.exit_code == 0, result.output
    assert "File exists: no" in result.output
    assert "Vault passphrase" not in result.output


def test_vault_doctor_reports_safe_profile_path_without_unlocking(
    tmp_path: Path,
) -> None:
    config_dir = tmp_path / "config"
    vault_path = tmp_path / "backup.vault"
    vault = FileVault(vault_path)
    vault.initialize(PASSPHRASE)
    with vault.open(PASSPHRASE) as store:
        store.set_secret("private/name", "private-value")
    save_vault_profile(
        config_dir / "vaults.toml",
        VaultProfile("backup", "file", vault_path, True),
    )

    result = CliRunner().invoke(
        main, ["vault", "doctor", "backup", "--config-dir", str(config_dir)]
    )

    assert result.exit_code == 0, result.output
    assert "Vault path is safe." in result.output
    assert "File exists: yes" in result.output
    assert "Lock file exists: yes" in result.output
    assert "Vault passphrase" not in result.output
    assert PASSPHRASE not in result.output
    assert "private/name" not in result.output
    assert "private-value" not in result.output


@pytest.mark.skipif(os.name != "posix", reason="POSIX permissions are unavailable")
def test_vault_doctor_explains_shared_path_without_changing_permissions(
    tmp_path: Path,
) -> None:
    shared = tmp_path / "shared"
    shared.mkdir()
    shared.chmod(0o770)
    private = shared / "private"
    private.mkdir(mode=0o700)
    private.chmod(0o700)
    path = private / "backup.vault"

    result = CliRunner().invoke(main, ["vault", "doctor", "--path", str(path)])

    assert result.exit_code != 0
    assert str(shared) in result.output
    assert "writable by group or others" in result.output
    assert "sticky bit" in result.output
    assert "mode 0770" in result.output
    assert "vaultconfig vault create backup --agent" in result.output
    assert "Default vault location:" in result.output
    assert "A private 0700 directory below it" in result.output
    assert "chmod +t" in result.output
    assert "Vault passphrase" not in result.output
    assert stat.S_IMODE(shared.stat().st_mode) == 0o770
    assert not path.exists()
    assert not (private / ".backup.vault.lock").exists()


def test_vault_passwd_changes_named_vault_passphrase_without_disclosure(
    tmp_path: Path,
) -> None:
    config_dir = tmp_path / "config"
    vault_path = tmp_path / "backup.vault"
    vault = FileVault(vault_path)
    vault.initialize(PASSPHRASE)
    with vault.open(PASSPHRASE) as store:
        store.set_secret("token", "preserved-value")
    save_vault_profile(
        config_dir / "vaults.toml",
        VaultProfile("backup", "file", vault_path, True),
    )
    new_passphrase = "a new sufficiently long passphrase"

    result = CliRunner().invoke(
        main,
        [
            "vault",
            "passwd",
            "backup",
            "--config-dir",
            str(config_dir),
            "--min-passphrase-length",
            "10",
        ],
        input=f"{PASSPHRASE}\n{new_passphrase}\n{new_passphrase}\n",
    )

    assert result.exit_code == 0, result.output
    assert "Vault passphrase changed." in result.output
    assert PASSPHRASE not in result.output
    assert new_passphrase not in result.output
    with pytest.raises(VaultUnlockError), vault.open(PASSPHRASE):
        pass
    with vault.open(new_passphrase) as store:
        assert store.get_secret("token") == "preserved-value"


def test_vault_passwd_enforces_new_passphrase_policy(tmp_path: Path) -> None:
    config_dir = tmp_path / "config"
    vault_path = tmp_path / "backup.vault"
    vault = FileVault(vault_path)
    vault.initialize(PASSPHRASE)
    save_vault_profile(
        config_dir / "vaults.toml",
        VaultProfile("backup", "file", vault_path, False),
    )

    result = CliRunner().invoke(
        main,
        ["vault", "passwd", "backup", "--config-dir", str(config_dir)],
        input=f"{PASSPHRASE}\nshort\nshort\n",
    )

    assert result.exit_code != 0
    assert "at least 12 characters" in result.output
    assert PASSPHRASE not in result.output
    assert "short" not in result.output
    with vault.open(PASSPHRASE):
        pass
