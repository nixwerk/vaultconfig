"""Load non-secret named vault metadata for CLI and agent orchestration."""

from __future__ import annotations

import os
import re
import stat
import tempfile
from dataclasses import dataclass
from pathlib import Path

import tomli_w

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


def validate_profile_name(name: str) -> str:
    """Validate and return a portable named-vault profile name."""
    if not isinstance(name, str) or not _PROFILE_NAME.fullmatch(name):
        raise VaultProfileError("vault profile name is invalid")
    return name


def default_vault_data_dir() -> Path:
    """Return the private user-local directory for default vault files."""
    xdg_data_home = os.environ.get("XDG_DATA_HOME")
    data_home = (
        Path(xdg_data_home).expanduser()
        if xdg_data_home
        else Path.home() / ".local" / "share"
    )
    return data_home / "vaultconfig" / "vaults"


def default_vault_path(name: str) -> Path:
    """Return the recommended default path for a named vault."""
    return default_vault_data_dir() / f"{validate_profile_name(name)}.vault"


def _absolute_profile_path(path: str | os.PathLike[str]) -> Path:
    return Path(os.path.abspath(Path(path).expanduser()))


def _validate_profile_directory(directory: Path, *, create: bool) -> None:
    current = Path(directory.anchor)
    for part in directory.parts[1:]:
        current = current / part
        created = False
        try:
            info = current.lstat()
        except FileNotFoundError:
            if not create:
                raise VaultProfileError(
                    "vault profile directory is unavailable"
                ) from None
            try:
                current.mkdir(mode=0o700)
                created = True
            except FileExistsError:
                pass
            except OSError:
                raise VaultProfileError(
                    "vault profile directory is unavailable"
                ) from None
            if created and os.name != "nt":
                try:
                    os.chmod(current, 0o700)
                except OSError:
                    raise VaultProfileError(
                        "vault profile directory is unavailable"
                    ) from None
            try:
                info = current.lstat()
            except OSError:
                raise VaultProfileError(
                    "vault profile directory is unavailable"
                ) from None
        except OSError:
            raise VaultProfileError("vault profile directory is unavailable") from None

        if stat.S_ISLNK(info.st_mode) or not stat.S_ISDIR(info.st_mode):
            raise VaultProfileError("vault profile directory is unsafe")
        if os.name != "nt":
            mode = stat.S_IMODE(info.st_mode)
            if current == directory:
                current_uid = os.geteuid() if hasattr(os, "geteuid") else None
                if mode & 0o022 or (
                    current_uid is not None and info.st_uid != current_uid
                ):
                    raise VaultProfileError("vault profile directory is not user-safe")
            elif mode & 0o022 and not mode & stat.S_ISVTX:
                raise VaultProfileError("vault profile path has a writable ancestor")


def _validate_profile_file(path: Path) -> None:
    try:
        info = path.lstat()
    except OSError:
        raise VaultProfileError(
            "vault profile file is unavailable or invalid"
        ) from None
    if stat.S_ISLNK(info.st_mode) or not stat.S_ISREG(info.st_mode):
        raise VaultProfileError("vault profile file is unavailable or invalid")
    if os.name != "nt":
        current_uid = os.geteuid() if hasattr(os, "geteuid") else None
        if (current_uid is not None and info.st_uid != current_uid) or stat.S_IMODE(
            info.st_mode
        ) & 0o022:
            raise VaultProfileError("vault profile file is not user-safe")


def validate_vault_profile_destination(
    path: str | os.PathLike[str], *, create: bool = False
) -> Path:
    """Check a profile file location and return its absolute path."""
    profile_path = _absolute_profile_path(path)
    _validate_profile_directory(profile_path.parent, create=create)
    try:
        profile_path.lstat()
    except FileNotFoundError:
        return profile_path
    except OSError:
        raise VaultProfileError(
            "vault profile file is unavailable or invalid"
        ) from None
    _validate_profile_file(profile_path)
    return profile_path


def _parse_profile_document(
    profile_path: Path, document: object
) -> dict[str, VaultProfile]:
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


def list_vault_profiles(path: str | os.PathLike[str]) -> dict[str, VaultProfile]:
    """List profile metadata, returning an empty mapping when no file exists."""
    profile_path = _absolute_profile_path(path)
    try:
        profile_path.lstat()
    except FileNotFoundError:
        return {}
    except OSError:
        raise VaultProfileError(
            "vault profile file is unavailable or invalid"
        ) from None
    return load_vault_profiles(profile_path)


def save_vault_profile(
    path: str | os.PathLike[str],
    profile: VaultProfile,
    *,
    replace: bool = False,
) -> None:
    """Atomically add or replace a named-vault profile in a TOML file."""
    profile_path = validate_vault_profile_destination(path, create=True)
    name = validate_profile_name(profile.name)
    if (
        profile.backend != "file"
        or not isinstance(profile.path, Path)
        or not str(profile.path)
        or type(profile.agent) is not bool
    ):
        raise VaultProfileError("vault profile configuration is invalid")

    profiles = list_vault_profiles(profile_path)
    if name in profiles and not replace:
        raise VaultProfileError("vault profile already exists")
    vault_path = profile.path.expanduser()
    if not vault_path.is_absolute():
        vault_path = profile_path.parent / vault_path
    profiles[name] = VaultProfile(
        name=name,
        backend="file",
        path=Path(os.path.abspath(vault_path)),
        agent=profile.agent,
    )

    document = {
        profile_name: {
            "backend": item.backend,
            "path": str(item.path),
            "agent": item.agent,
        }
        for profile_name, item in sorted(profiles.items())
    }
    try:
        serialized = tomli_w.dumps(document).encode("utf-8")
        parsed = _parse_profile_document(
            profile_path, tomllib.loads(serialized.decode("utf-8"))
        )
    except (TypeError, ValueError, tomllib.TOMLDecodeError):
        raise VaultProfileError("vault profile data could not be serialized") from None
    if parsed != profiles:
        raise VaultProfileError("vault profile data could not be serialized")

    temporary_path: Path | None = None
    try:
        descriptor, temporary_name = tempfile.mkstemp(
            prefix=f".{profile_path.name}.", suffix=".tmp", dir=profile_path.parent
        )
        temporary_path = Path(temporary_name)
        with os.fdopen(descriptor, "wb") as destination:
            if os.name != "nt":
                os.fchmod(destination.fileno(), 0o600)
            destination.write(serialized)
            destination.flush()
            os.fsync(destination.fileno())
        os.replace(temporary_path, profile_path)
        temporary_path = None
    except OSError:
        if temporary_path is not None:
            try:
                temporary_path.unlink()
            except OSError:
                pass
        raise VaultProfileError("vault profile file could not be written") from None


def load_vault_profiles(path: str | os.PathLike[str]) -> dict[str, VaultProfile]:
    """Read and validate metadata-only vault profiles from a TOML file."""
    profile_path = validate_vault_profile_destination(path)
    try:
        with profile_path.open("rb") as source:
            document = tomllib.load(source)
    except (OSError, tomllib.TOMLDecodeError):
        raise VaultProfileError(
            "vault profile file is unavailable or invalid"
        ) from None
    return _parse_profile_document(profile_path, document)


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
