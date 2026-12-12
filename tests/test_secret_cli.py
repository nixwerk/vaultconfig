from __future__ import annotations

import os
from pathlib import Path

import pytest
from click.testing import CliRunner

from vaultconfig.cli import main
from vaultconfig.secrets import FileVault

PASSPHRASE = "a sufficiently long passphrase"


def _initialized_vault(
    path: Path, name: str = "token", value: str = "old-value"
) -> None:
    vault = FileVault(path)
    vault.initialize(PASSPHRASE)
    with vault.open(PASSPHRASE) as store:
        store.create_secret(name, value)


def test_secret_init_prompts_for_passphrase_without_echoing_it(tmp_path: Path) -> None:
    path = tmp_path / "vault.vault"
    result = CliRunner().invoke(
        main,
        ["secret", "init", "--vault-file", str(path)],
        input=f"{PASSPHRASE}\n{PASSPHRASE}\n",
    )

    assert result.exit_code == 0, result.output
    assert "Vault initialized." in result.output
    assert "Vault passphrase:" in result.output
    assert "Repeat for confirmation:" in result.output
    assert PASSPHRASE not in result.output
    assert path.exists()


@pytest.mark.skipif(os.name != "posix", reason="POSIX permissions are unavailable")
def test_secret_init_rejects_unsafe_explicit_path_before_prompt(
    tmp_path: Path,
) -> None:
    shared = tmp_path / "shared"
    shared.mkdir()
    shared.chmod(0o770)
    private = shared / "private"
    private.mkdir()
    private.chmod(0o700)
    path = private / "vault.vault"

    result = CliRunner().invoke(main, ["secret", "init", "--vault-file", str(path)])

    assert result.exit_code != 0
    assert "Vault passphrase" not in result.output
    assert str(shared) in result.output
    assert "0770" in result.output
    assert "writable by group or others" in result.output
    assert "sticky bit" in result.output
    assert PASSPHRASE not in result.output
    assert not path.exists()
    assert not (private / ".vault.vault.lock").exists()


@pytest.mark.skipif(os.name != "posix", reason="POSIX permissions are unavailable")
def test_secret_init_rejects_unsafe_profile_path_before_prompt(
    tmp_path: Path,
) -> None:
    shared = tmp_path / "shared"
    shared.mkdir()
    shared.chmod(0o770)
    private = shared / "private"
    private.mkdir()
    private.chmod(0o700)
    path = private / "backup.vault"
    config_dir = tmp_path / "config"
    config_dir.mkdir()
    (config_dir / "vaults.toml").write_text(
        f'[backup]\npath = "{path.as_posix()}"\nbackend = "file"\n',
        encoding="utf-8",
    )

    result = CliRunner().invoke(
        main,
        ["secret", "--config-dir", str(config_dir), "--vault", "backup", "init"],
    )

    assert result.exit_code != 0
    assert "Vault passphrase" not in result.output
    assert str(shared) in result.output
    assert "0770" in result.output
    assert "writable by group or others" in result.output
    assert PASSPHRASE not in result.output
    assert not path.exists()


@pytest.mark.skipif(os.name != "posix", reason="POSIX permissions are unavailable")
def test_secret_init_revalidates_path_after_passphrase_prompt(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    private = tmp_path / "private"
    private.mkdir(mode=0o700)
    private.chmod(0o700)
    path = private / "vault.vault"
    prompt_calls: list[bool] = []

    def make_path_unsafe(*, confirm: bool = False) -> str:
        prompt_calls.append(confirm)
        private.chmod(0o770)
        return PASSPHRASE

    monkeypatch.setattr("vaultconfig.secret_cli._prompt_passphrase", make_path_unsafe)
    result = CliRunner().invoke(main, ["secret", "init", "--vault-file", str(path)])
    private.chmod(0o700)

    assert result.exit_code != 0
    assert prompt_calls == [True]
    assert str(private) in result.output
    assert "0770" in result.output
    assert not path.exists()


def test_secret_init_detects_existing_vault_before_prompt(tmp_path: Path) -> None:
    path = tmp_path / "vault.vault"
    FileVault(path).initialize(PASSPHRASE)

    result = CliRunner().invoke(main, ["secret", "init", "--vault-file", str(path)])

    assert result.exit_code != 0
    assert "Vault passphrase" not in result.output
    assert "vault file already exists" in result.output


def test_create_uses_hidden_prompt_and_refuses_existing_secret(tmp_path: Path) -> None:
    path = tmp_path / "vault.vault"
    _initialized_vault(path)
    runner = CliRunner()

    created = runner.invoke(
        main,
        ["secret", "create", "new-token", "--vault-file", str(path)],
        input=f"{PASSPHRASE}\nnew-value\n",
    )
    assert created.exit_code == 0, created.output
    assert "new-value" not in created.output
    with FileVault(path).open(PASSPHRASE) as store:
        assert store.get_secret("new-token") == "new-value"

    duplicate = runner.invoke(
        main,
        ["secret", "create", "token", "--vault-file", str(path)],
        input=f"{PASSPHRASE}\nreplacement\n",
    )
    assert duplicate.exit_code != 0
    assert "already exists" in duplicate.output
    assert "replacement" not in duplicate.output
    with FileVault(path).open(PASSPHRASE) as store:
        assert store.get_secret("token") == "old-value"


def test_set_reads_stdin_and_replaces_secret(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "vault.vault"
    _initialized_vault(path)
    monkeypatch.setattr(
        "vaultconfig.secret_cli._prompt_passphrase", lambda **kwargs: PASSPHRASE
    )
    result = CliRunner().invoke(
        main,
        ["secret", "set", "token", "--vault-file", str(path), "--stdin"],
        input="replacement-value",
    )

    assert result.exit_code == 0, result.output
    assert "replacement-value" not in result.output
    with FileVault(path).open(PASSPHRASE) as store:
        assert store.get_secret("token") == "replacement-value"


def test_set_reads_from_file_descriptor(tmp_path: Path) -> None:
    path = tmp_path / "vault.vault"
    _initialized_vault(path)
    read_fd, write_fd = os.pipe()
    try:
        os.write(write_fd, b"fd-secret")
        os.close(write_fd)
        result = CliRunner().invoke(
            main,
            ["secret", "set", "token", "--vault-file", str(path), "--fd", str(read_fd)],
            input=f"{PASSPHRASE}\n",
        )
    finally:
        os.close(read_fd)
        try:
            os.close(write_fd)
        except OSError:
            pass

    assert result.exit_code == 0, result.output
    assert "fd-secret" not in result.output
    with FileVault(path).open(PASSPHRASE) as store:
        assert store.get_secret("token") == "fd-secret"


def test_delete_removes_existing_secret_and_reports_missing(tmp_path: Path) -> None:
    path = tmp_path / "vault.vault"
    _initialized_vault(path)
    runner = CliRunner()

    deleted = runner.invoke(
        main,
        ["secret", "delete", "token", "--vault-file", str(path)],
        input=f"{PASSPHRASE}\n",
    )
    assert deleted.exit_code == 0, deleted.output
    assert "Secret deleted." in deleted.output
    with FileVault(path).open(PASSPHRASE) as store:
        assert store.get_secret("token") is None

    missing = runner.invoke(
        main,
        ["secret", "delete", "token", "--vault-file", str(path)],
        input=f"{PASSPHRASE}\n",
    )
    assert missing.exit_code == 0, missing.output
    assert "Secret not found." in missing.output


def test_secret_set_does_not_offer_secret_value_argument() -> None:
    result = CliRunner().invoke(main, ["secret", "set", "--help"])

    assert result.exit_code == 0
    assert "--value" not in result.output


def test_secret_options_work_before_subcommand_and_profile_is_resolved(
    tmp_path: Path,
) -> None:
    config_dir = tmp_path / "config"
    config_dir.mkdir()
    vault_path = tmp_path / "backup.vault"
    _initialized_vault(vault_path)
    (config_dir / "vaults.toml").write_text(
        f'[backup]\npath = "{vault_path.as_posix()}"\nbackend = "file"\n',
        encoding="utf-8",
    )

    result = CliRunner().invoke(
        main,
        [
            "secret",
            "--config-dir",
            str(config_dir),
            "--vault",
            "backup",
            "delete",
            "missing",
        ],
        input=f"{PASSPHRASE}\n",
    )

    assert result.exit_code == 0, result.output
    assert "Secret not found." in result.output


def test_get_is_non_disclosing_by_default_and_stdout_is_exact(
    tmp_path: Path,
) -> None:
    path = tmp_path / "vault.vault"
    _initialized_vault(path, value="private-value")
    runner = CliRunner()

    checked = runner.invoke(
        main,
        ["secret", "get", "token", "--vault-file", str(path)],
        input=f"{PASSPHRASE}\n",
    )
    assert checked.exit_code == 0, checked.output
    assert checked.stdout == "Secret exists: yes\n"
    assert "private-value" not in checked.output

    revealed = runner.invoke(
        main,
        ["secret", "get", "token", "--vault-file", str(path), "--stdout"],
        input=f"{PASSPHRASE}\n",
    )
    assert revealed.exit_code == 0, revealed.output
    assert revealed.stdout == "private-value"
    assert revealed.stderr


def test_get_missing_secret_reports_presence_or_fails_for_stdout(
    tmp_path: Path,
) -> None:
    path = tmp_path / "vault.vault"
    _initialized_vault(path)
    runner = CliRunner()

    checked = runner.invoke(
        main,
        ["secret", "get", "missing", "--vault-file", str(path)],
        input=f"{PASSPHRASE}\n",
    )
    assert checked.exit_code == 0
    assert checked.stdout == "Secret exists: no\n"

    revealed = runner.invoke(
        main,
        ["secret", "get", "missing", "--vault-file", str(path), "--stdout"],
        input=f"{PASSPHRASE}\n",
    )
    assert revealed.exit_code != 0
    assert revealed.stdout == ""
    assert "secret was not found" in revealed.stderr


def test_list_shows_names_without_values_and_inspect_needs_no_unlock(
    tmp_path: Path,
) -> None:
    path = tmp_path / "vault.vault"
    _initialized_vault(path, name="private-name", value="private-value")
    with FileVault(path).open(PASSPHRASE) as store:
        store.create_secret("another-name", "another-value")

    listed = CliRunner().invoke(
        main,
        ["secret", "list", "--vault-file", str(path)],
        input=f"{PASSPHRASE}\n",
    )
    assert listed.exit_code == 0, listed.output
    assert listed.stdout.splitlines() == ["another-name", "private-name"]
    assert "private-value" not in listed.output

    inspected = CliRunner().invoke(
        main, ["secret", "inspect", "--vault-file", str(path)]
    )
    assert inspected.exit_code == 0, inspected.output
    assert "Entries: 2" in inspected.stdout
    assert "private-name" not in inspected.output
    assert "private-value" not in inspected.output


def test_passwd_changes_file_vault_passphrase(tmp_path: Path) -> None:
    path = tmp_path / "vault.vault"
    _initialized_vault(path)
    new_passphrase = "a different sufficiently long passphrase"
    result = CliRunner().invoke(
        main,
        ["secret", "passwd", "--vault-file", str(path)],
        input=f"{PASSPHRASE}\n{new_passphrase}\n{new_passphrase}\n",
    )

    assert result.exit_code == 0, result.output
    assert "Vault passphrase changed." in result.stdout
    assert PASSPHRASE not in result.output
    assert new_passphrase not in result.output
    with FileVault(path).open(new_passphrase) as store:
        assert store.get_secret("token") == "old-value"


@pytest.mark.parametrize("command", ["init", "passwd"])
def test_passphrase_policy_help(command: str) -> None:
    result = CliRunner().invoke(main, ["secret", command, "--help"])
    assert result.exit_code == 0
    assert "--min-passphrase-length" in result.output
    assert "12" in result.output


@pytest.mark.parametrize(
    "minimum,length,success",
    [
        (None, 11, False),
        (10, 9, False),
        (10, 10, True),
        (20, 19, False),
        (20, 20, True),
    ],
)
def test_init_passphrase_policy(
    tmp_path: Path, minimum: int | None, length: int, success: bool
) -> None:
    path = tmp_path / "vault.vault"
    phrase = "x" * length
    args = ["secret", "init", "--vault-file", str(path)]
    if minimum is not None:
        args += ["--min-passphrase-length", str(minimum)]
    result = CliRunner().invoke(main, args, input=f"{phrase}\n{phrase}\n")
    assert (result.exit_code == 0) == success, result.output
    assert phrase not in result.output
    assert path.exists() == success
    if success:
        with FileVault(path).open(phrase):
            pass
    else:
        assert f"at least {minimum or 12} characters" in result.output


@pytest.mark.parametrize("command", ["init", "passwd"])
@pytest.mark.parametrize("minimum", ["0", "-1", "4097"])
def test_invalid_policy_before_prompt(
    tmp_path: Path, command: str, minimum: str
) -> None:
    path = tmp_path / "vault.vault"
    result = CliRunner().invoke(
        main,
        [
            "secret",
            command,
            "--vault-file",
            str(path),
            "--min-passphrase-length",
            minimum,
        ],
    )
    assert result.exit_code == 2
    assert "--min-passphrase-length" in result.output
    assert "Vault passphrase" not in result.output
    assert not path.exists()


def test_passwd_policy_and_non_persistence(tmp_path: Path) -> None:
    path = tmp_path / "vault.vault"
    old = "abcdefghij"
    new = "klmnopqrst"
    FileVault(path, min_passphrase_length=10).initialize(old)
    runner = CliRunner()
    args = ["secret", "passwd", "--vault-file", str(path)]
    failed = runner.invoke(main, args, input=f"{old}\n{new}\n{new}\n")
    assert failed.exit_code != 0
    assert "at least 12 characters" in failed.output
    assert old not in failed.output and new not in failed.output
    with FileVault(path).open(old):
        pass
    changed = runner.invoke(
        main, args + ["--min-passphrase-length", "10"], input=f"{old}\n{new}\n{new}\n"
    )
    assert changed.exit_code == 0, changed.output
    assert old not in changed.output and new not in changed.output
    with FileVault(path).open(new):
        pass
    from vaultconfig.secrets import VaultError

    with pytest.raises(VaultError), FileVault(path).open(old):
        pass


@pytest.mark.parametrize("command", ["init", "inspect", "passwd"])
def test_legacy_vault_lifecycle_commands_warn_on_stderr(
    tmp_path: Path,
    command: str,
) -> None:
    path = tmp_path / "vault.vault"
    new_passphrase = "a new sufficiently long passphrase"
    if command != "init":
        FileVault(path).initialize(PASSPHRASE)

    args = ["secret", command, "--vault-file", str(path)]
    input_value = None
    if command == "init":
        input_value = f"{PASSPHRASE}\n{PASSPHRASE}\n"
    elif command == "passwd":
        input_value = f"{PASSPHRASE}\n{new_passphrase}\n{new_passphrase}\n"

    result = CliRunner().invoke(main, args, input=input_value)

    assert result.exit_code == 0, result.output
    assert f"Warning: `vaultconfig secret {command}` is deprecated." in result.stderr
    assert "vaultconfig vault" in result.stderr
    assert "deprecated" not in result.stdout
    assert PASSPHRASE not in result.output
    assert new_passphrase not in result.output
