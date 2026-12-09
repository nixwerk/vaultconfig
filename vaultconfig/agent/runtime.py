"""Private runtime-directory resolution and validation for the local agent."""

from __future__ import annotations

import os
import re
import stat
import sys
import tempfile
from pathlib import Path

RUNTIME_ENV = "VAULTCONFIG_RUNTIME_DIR"
SOCKET_NAME = "agent.sock"
LOCK_NAME = "agent.lock"


class RuntimeDirectoryUnsafeError(Exception):
    """Raised when the runtime path is not private and owned by this user."""


def resolve_runtime_directory(path: str | os.PathLike[str] | None = None) -> Path:
    """Resolve an explicit, environment, or per-user runtime directory."""
    if os.name != "posix" or not hasattr(os, "geteuid"):
        raise RuntimeDirectoryUnsafeError("the local agent requires POSIX permissions")
    if path is not None:
        value = os.fspath(path)
        if not value:
            raise RuntimeDirectoryUnsafeError("runtime directory is invalid")
        return Path(value).expanduser().absolute()

    if RUNTIME_ENV in os.environ:
        value = os.environ[RUNTIME_ENV]
        if not value:
            raise RuntimeDirectoryUnsafeError("runtime directory is invalid")
        return Path(value).expanduser().absolute()

    xdg_runtime = os.environ.get("XDG_RUNTIME_DIR")
    if xdg_runtime:
        return (Path(xdg_runtime).expanduser() / "vaultconfig").absolute()

    return (Path(tempfile.gettempdir()) / f"vaultconfig-{os.geteuid()}").absolute()


def ensure_runtime_directory(
    path: str | os.PathLike[str] | None = None,
) -> Path:
    """Create and verify the private per-user runtime directory."""
    directory = resolve_runtime_directory(path)
    components = directory.parts[1:]
    if not components:
        raise RuntimeDirectoryUnsafeError("runtime directory is invalid")

    current = Path(directory.anchor)
    for index, part in enumerate(components):
        current = current / part
        created = False
        try:
            os.mkdir(current, 0o700)
            created = True
        except FileExistsError:
            pass
        except OSError:
            raise RuntimeDirectoryUnsafeError(
                "runtime directory is unavailable"
            ) from None

        if created:
            try:
                os.chmod(current, 0o700, follow_symlinks=False)
            except OSError:
                raise RuntimeDirectoryUnsafeError(
                    "runtime directory is unavailable"
                ) from None

        try:
            info = current.lstat()
        except OSError:
            raise RuntimeDirectoryUnsafeError(
                "runtime directory is unavailable"
            ) from None
        if stat.S_ISLNK(info.st_mode) or not stat.S_ISDIR(info.st_mode):
            raise RuntimeDirectoryUnsafeError(
                "runtime path contains an unsafe component"
            )
        if index == len(components) - 1:
            if info.st_uid != os.geteuid() or stat.S_IMODE(info.st_mode) != 0o700:
                raise RuntimeDirectoryUnsafeError(
                    "runtime directory must be user-owned with mode 0700"
                )
        elif stat.S_IMODE(info.st_mode) & 0o022 and not info.st_mode & stat.S_ISVTX:
            raise RuntimeDirectoryUnsafeError(
                "runtime path contains a shared writable directory"
            )
    return directory


def validate_runtime_directory(
    path: str | os.PathLike[str] | None = None,
) -> Path:
    """Verify every path component and the owner-only runtime directory."""
    if os.name != "posix" or not hasattr(os, "geteuid"):
        raise RuntimeDirectoryUnsafeError("the local agent requires POSIX permissions")

    directory = resolve_runtime_directory(path)
    current = Path(directory.anchor)
    components = directory.parts[1:]
    if not components:
        raise RuntimeDirectoryUnsafeError("runtime directory is invalid")
    for index, part in enumerate(components):
        current = current / part
        try:
            info = current.lstat()
        except OSError:
            raise RuntimeDirectoryUnsafeError(
                "runtime directory is unavailable"
            ) from None
        if stat.S_ISLNK(info.st_mode) or not stat.S_ISDIR(info.st_mode):
            raise RuntimeDirectoryUnsafeError(
                "runtime path contains an unsafe component"
            )

        if index == len(components) - 1:
            if info.st_uid != os.geteuid() or stat.S_IMODE(info.st_mode) != 0o700:
                raise RuntimeDirectoryUnsafeError(
                    "runtime directory must be user-owned with mode 0700"
                )
        elif stat.S_IMODE(info.st_mode) & 0o022 and not info.st_mode & stat.S_ISVTX:
            raise RuntimeDirectoryUnsafeError(
                "runtime path contains a shared writable directory"
            )
    return directory


def agent_socket_path(
    runtime_dir: str | os.PathLike[str] | None = None,
) -> Path:
    """Return the Unix socket path after validating its containing directory."""
    directory = validate_runtime_directory(runtime_dir)
    path = directory / SOCKET_NAME
    if len(os.fsencode(path)) >= 104:
        raise RuntimeDirectoryUnsafeError("runtime socket path is too long")
    return path


def runtime_directory_is_volatile(
    path: str | os.PathLike[str] | None = None,
) -> bool:
    """Return true only for Linux runtime paths on a verified tmpfs or ramfs."""
    if sys.platform != "linux":
        return False
    directory = validate_runtime_directory(path)
    try:
        mountinfo = Path("/proc/self/mountinfo").read_text(encoding="utf-8")
    except OSError:
        return False

    candidates: list[tuple[int, str]] = []
    for line in mountinfo.splitlines():
        before, separator, after = line.partition(" - ")
        fields = before.split()
        filesystem = after.split()
        if not separator or len(fields) < 5 or not filesystem:
            continue
        mount_name = re.sub(
            r"\\([0-7]{3})",
            lambda match: chr(int(match.group(1), 8)),
            fields[4],
        )
        mountpoint = Path(mount_name)
        if directory == mountpoint or mountpoint in directory.parents:
            candidates.append((len(mountpoint.parts), filesystem[0]))
    if not candidates:
        return False
    return max(candidates)[1] in {"tmpfs", "ramfs"}
