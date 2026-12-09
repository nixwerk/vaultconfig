from __future__ import annotations

from pathlib import Path

import pytest

from vaultconfig.vault_profiles import (
    VaultProfileError,
    default_profiles_path,
    load_vault_profiles,
    resolve_vault_path,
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
