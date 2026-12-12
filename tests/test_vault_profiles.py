from __future__ import annotations

import os
import stat
from pathlib import Path

import pytest

from vaultconfig.vault_profiles import (
    VaultProfile,
    VaultProfileError,
    default_profiles_path,
    default_vault_data_dir,
    default_vault_path,
    list_vault_profiles,
    load_vault_profiles,
    resolve_vault_path,
    save_vault_profile,
    validate_profile_name,
)


def test_profiles_load_metadata_and_resolve_relative_paths(tmp_path: Path) -> None:
    profiles_path = tmp_path / "config" / "vaults.toml"
    profiles_path.parent.mkdir()
    profiles_path.write_text(
        '[backup]\nbackend = "file"\npath = "vaults/backup.vault"\nagent = true\n',
        encoding="utf-8",
    )

    profiles = load_vault_profiles(profiles_path)

    assert profiles["backup"].backend == "file"
    assert profiles["backup"].path == profiles_path.parent / "vaults/backup.vault"
    assert profiles["backup"].agent is True
    assert resolve_vault_path(profile_name="backup", profiles_path=profiles_path) == (
        profiles_path.parent / "vaults/backup.vault"
    )


def test_explicit_path_takes_precedence_without_loading_profiles(
    tmp_path: Path,
) -> None:
    explicit = tmp_path / "explicit.vault"

    assert (
        resolve_vault_path(
            explicit_path=explicit,
            profile_name="missing",
            profiles_path=tmp_path / "does-not-exist.toml",
        )
        == explicit
    )


def test_default_profile_path_uses_existing_config_directory_rules(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("VAULTCONFIG_DIR", str(tmp_path / "configured"))
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    assert default_profiles_path() == tmp_path / "configured" / "vaults.toml"

    monkeypatch.delenv("VAULTCONFIG_DIR")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    assert default_profiles_path() == tmp_path / "xdg" / "vaultconfig" / "vaults.toml"


def test_profiles_reject_unknown_fields_without_echoing_values(tmp_path: Path) -> None:
    profiles_path = tmp_path / "vaults.toml"
    profiles_path.write_text(
        '[backup]\npath = "backup.vault"\npassword = "must-not-be-persisted"\n',
        encoding="utf-8",
    )

    with pytest.raises(VaultProfileError) as error:
        load_vault_profiles(profiles_path)

    assert "must-not-be-persisted" not in str(error.value)


@pytest.mark.parametrize(
    "document",
    [
        '[backup]\npath = ""\n',
        '[backup]\npath = "backup.vault"\nagent = "yes"\n',
        '[backup]\nbackend = "keyring"\npath = "backup.vault"\n',
        '["../backup"]\npath = "backup.vault"\n',
        "not = [valid toml",
    ],
)
def test_profiles_reject_invalid_configuration(tmp_path: Path, document: str) -> None:
    profiles_path = tmp_path / "vaults.toml"
    profiles_path.write_text(document, encoding="utf-8")

    with pytest.raises(VaultProfileError):
        load_vault_profiles(profiles_path)


def test_missing_profile_and_missing_profile_argument_are_clear(tmp_path: Path) -> None:
    profiles_path = tmp_path / "vaults.toml"
    profiles_path.write_text('[backup]\npath = "backup.vault"\n', encoding="utf-8")

    with pytest.raises(VaultProfileError, match="not found"):
        resolve_vault_path(profile_name="other", profiles_path=profiles_path)
    with pytest.raises(VaultProfileError, match="path or profile"):
        resolve_vault_path()


def test_default_vault_location_uses_xdg_then_home_fallback(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    xdg_data_home = tmp_path / "xdg-data"
    monkeypatch.setenv("XDG_DATA_HOME", str(xdg_data_home))
    assert default_vault_data_dir() == xdg_data_home / "vaultconfig" / "vaults"
    assert default_vault_path("backup") == (
        xdg_data_home / "vaultconfig" / "vaults" / "backup.vault"
    )

    monkeypatch.delenv("XDG_DATA_HOME")
    monkeypatch.setattr(Path, "home", lambda: tmp_path / "home")
    assert default_vault_data_dir() == (
        tmp_path / "home" / ".local" / "share" / "vaultconfig" / "vaults"
    )


@pytest.mark.parametrize("name", ["", ".", "../backup", "bad/name", "ümlaut"])
def test_profile_name_validation_rejects_unsafe_names(name: str) -> None:
    with pytest.raises(VaultProfileError, match="name is invalid"):
        validate_profile_name(name)


def test_profile_store_writes_deterministic_private_toml(tmp_path: Path) -> None:
    profiles_path = tmp_path / "config" / "vaults.toml"
    backup = VaultProfile("backup", "file", tmp_path / "backup.vault", True)

    assert list_vault_profiles(profiles_path) == {}
    save_vault_profile(profiles_path, backup)

    profiles = load_vault_profiles(profiles_path)
    assert profiles == {"backup": backup}
    escaped_path = str(tmp_path / "backup.vault").replace("\\", "\\\\")
    assert profiles_path.read_text(encoding="utf-8") == (
        f"[backup]\n"
        f'backend = "file"\n'
        f'path = "{escaped_path}"\n'
        f"agent = true\n"
    )
    if os.name == "posix":
        assert stat.S_IMODE(profiles_path.stat().st_mode) == 0o600
        assert stat.S_IMODE(profiles_path.parent.stat().st_mode) == 0o700


def test_profile_store_requires_explicit_replacement(tmp_path: Path) -> None:
    profiles_path = tmp_path / "vaults.toml"
    first = VaultProfile("backup", "file", tmp_path / "first.vault", False)
    replacement = VaultProfile("backup", "file", tmp_path / "replacement.vault", True)
    save_vault_profile(profiles_path, first)
    original = profiles_path.read_bytes()

    with pytest.raises(VaultProfileError, match="already exists"):
        save_vault_profile(profiles_path, replacement)
    assert profiles_path.read_bytes() == original

    save_vault_profile(profiles_path, replacement, replace=True)
    assert load_vault_profiles(profiles_path)["backup"] == replacement


def test_failed_profile_replace_preserves_existing_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    profiles_path = tmp_path / "vaults.toml"
    original_profile = VaultProfile("backup", "file", tmp_path / "first.vault", False)
    save_vault_profile(profiles_path, original_profile)
    original = profiles_path.read_bytes()

    def fail_replace(
        source: str | os.PathLike[str], target: str | os.PathLike[str]
    ) -> None:
        raise OSError("simulated replace failure")

    monkeypatch.setattr("vaultconfig.vault_profiles.os.replace", fail_replace)
    with pytest.raises(VaultProfileError, match="could not be written"):
        save_vault_profile(
            profiles_path,
            VaultProfile("backup", "file", tmp_path / "replacement.vault", True),
            replace=True,
        )

    assert profiles_path.read_bytes() == original
    assert list(tmp_path.glob(".vaults.toml.*.tmp")) == []


@pytest.mark.skipif(os.name != "posix", reason="POSIX permissions are unavailable")
def test_profile_store_rejects_writable_shared_ancestor(tmp_path: Path) -> None:
    shared = tmp_path / "shared"
    shared.mkdir()
    shared.chmod(0o777)
    private = shared / "private"
    private.mkdir(mode=0o700)
    private.chmod(0o700)

    with pytest.raises(VaultProfileError, match="writable ancestor"):
        save_vault_profile(
            private / "vaults.toml",
            VaultProfile("backup", "file", private / "backup.vault", False),
        )
    assert not (private / "vaults.toml").exists()
