"""Load non-secret named vault metadata for CLI and agent orchestration."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path

try:
    import tomllib  # type: ignore[import-not-found]
except ModuleNotFoundError:  # Python 3.10
    import tomli as tomllib

_PROFILE_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}\Z")
_ALLOWED_FIELDS = frozenset({"backend", "path", "agent"})


class VaultProfileError(Exception):
    """Raised when vault profile metadata is missing or invalid."""


@dataclass(frozen=True, slots=True)
class VaultProfile:
    name: str
    backend: str
    path: Path
    agent: bool


def default_profiles_path(config_dir: str | os.PathLike[str] | None = None) -> Path:
    """Return the standard user-local vault profile file path."""
    if config_dir is not None:
        root = Path(config_dir).expanduser()
    else:
        configured_dir = os.environ.get("VAULTCONFIG_DIR")
        if configured_dir:
            root = Path(configured_dir).expanduser()
        else:
            xdg_config = os.environ.get("XDG_CONFIG_HOME")
            root = (
                Path(xdg_config).expanduser() / "vaultconfig"
                if xdg_config
                else Path.home() / ".config" / "vaultconfig"
            )
    return root / "vaults.toml"


def load_vault_profiles(path: str | os.PathLike[str]) -> dict[str, VaultProfile]:
    """Read and validate metadata-only vault profiles from a TOML file."""
    profile_path = Path(path).expanduser()
    try:
        with profile_path.open("rb") as source:
            document = tomllib.load(source)
    except (OSError, tomllib.TOMLDecodeError):
        raise VaultProfileError(
            "vault profile file is unavailable or invalid"
        ) from None

    if not isinstance(document, dict):
        raise VaultProfileError("vault profile file is invalid")

    profiles: dict[str, VaultProfile] = {}
    for name, value in document.items():
        if not isinstance(name, str) or not _PROFILE_NAME.fullmatch(name):
            raise VaultProfileError("vault profile name is invalid")
        if not isinstance(value, dict) or set(value) - _ALLOWED_FIELDS:
            raise VaultProfileError("vault profile fields are invalid")

        backend = value.get("backend", "file")
        vault_path = value.get("path")
        agent = value.get("agent", False)
        if backend != "file" or not isinstance(vault_path, str) or not vault_path:
            raise VaultProfileError("vault profile configuration is invalid")
        if type(agent) is not bool:
            raise VaultProfileError("vault profile configuration is invalid")

        resolved_path = Path(vault_path).expanduser()
        if not resolved_path.is_absolute():
            resolved_path = profile_path.parent / resolved_path
        profiles[name] = VaultProfile(
            name=name,
            backend=backend,
            path=resolved_path,
            agent=agent,
        )
    return profiles


def resolve_vault_path(
    *,
    explicit_path: str | os.PathLike[str] | None = None,
    profile_name: str | None = None,
    profiles_path: str | os.PathLike[str] | None = None,
) -> Path:
    """Resolve an explicit vault path before a named profile."""
    if explicit_path is not None:
        return Path(explicit_path).expanduser()
    if profile_name is None:
        raise VaultProfileError("a vault path or profile is required")

    profile_file = (
        default_profiles_path() if profiles_path is None else Path(profiles_path)
    )
    profiles = load_vault_profiles(profile_file)
    try:
        return profiles[profile_name].path
    except KeyError:
        raise VaultProfileError("vault profile was not found") from None
