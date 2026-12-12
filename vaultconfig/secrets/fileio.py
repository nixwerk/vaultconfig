from __future__ import annotations

import errno
import os
import stat
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from .envelope import MAX_ENVELOPE_SIZE
from .errors import (
    VaultConflictError,
    VaultError,
    VaultFormatError,
    VaultPermissionError,
)

if os.name != "nt":
    import fcntl


def vault_path(path: str | os.PathLike[str]) -> Path:
    try:
        value = os.fspath(path)
        if "\0" in value:
            raise ValueError
        return Path(os.path.abspath(Path(value).expanduser()))
    except (TypeError, ValueError, OSError):
        raise VaultPermissionError(
            "invalid vault path", reason="invalid-path"
        ) from None


def _check_directory(path: Path, *, create: bool) -> None:
    parent = path.parent
    current = Path(parent.anchor)
    for part in parent.parts[1:]:
        current = current / part
        try:
            info = current.lstat()
        except FileNotFoundError:
            if not create:
                raise VaultPermissionError(
                    "vault directory is unavailable",
                    reason="directory-unavailable",
                    path=current,
                ) from None
            created = False
            try:
                current.mkdir(mode=0o700)
                created = True
            except FileExistsError:
                pass
            except OSError:
                raise VaultPermissionError(
                    "vault directory is unavailable",
                    reason="directory-unavailable",
                    path=current,
                ) from None
            if created and os.name != "nt":
                try:
                    os.chmod(current, 0o700)
                except OSError:
                    raise VaultPermissionError(
                        "vault directory is unavailable",
                        reason="directory-unavailable",
                        path=current,
                    ) from None
            try:
                info = current.lstat()
            except OSError:
                raise VaultPermissionError(
                    "vault directory is unavailable",
                    reason="directory-unavailable",
                    path=current,
                ) from None
        except OSError:
            raise VaultPermissionError(
                "vault directory is unavailable",
                reason="directory-unavailable",
                path=current,
            ) from None

        mode = stat.S_IMODE(info.st_mode)
        if stat.S_ISLNK(info.st_mode):
            raise VaultPermissionError(
                "vault path contains an unsafe directory",
                reason="unsafe-directory-component",
                path=current,
                mode=mode,
                owner_uid=info.st_uid,
            )
        if not stat.S_ISDIR(info.st_mode):
            raise VaultPermissionError(
                "vault path contains a non-directory component",
                reason="not-directory",
                path=current,
                mode=mode,
                owner_uid=info.st_uid,
            )
        if os.name != "nt":
            if current == parent:
                current_uid = os.geteuid() if hasattr(os, "geteuid") else None
                if mode != 0o700 or (
                    current_uid is not None and info.st_uid != current_uid
                ):
                    raise VaultPermissionError(
                        "vault directory must be private and user-owned",
                        reason="private-directory-required",
                        path=current,
                        mode=mode,
                        owner_uid=info.st_uid,
                        expected_mode=0o700,
                    )
            elif mode & 0o022 and not mode & stat.S_ISVTX:
                raise VaultPermissionError(
                    "vault path contains a writable shared directory",
                    reason="shared-writable-ancestor",
                    path=current,
                    mode=mode,
                    owner_uid=info.st_uid,
                )

    if os.name != "nt" and current == parent == Path(parent.anchor):
        try:
            info = parent.lstat()
        except OSError:
            raise VaultPermissionError(
                "vault directory is unavailable",
                reason="directory-unavailable",
                path=parent,
            ) from None
        mode = stat.S_IMODE(info.st_mode)
        current_uid = os.geteuid() if hasattr(os, "geteuid") else None
        if mode != 0o700 or (current_uid is not None and info.st_uid != current_uid):
            raise VaultPermissionError(
                "vault directory must be private and user-owned",
                reason="private-directory-required",
                path=parent,
                mode=mode,
                owner_uid=info.st_uid,
                expected_mode=0o700,
            )


def _existing_file(path: Path, *, lock: bool = False) -> os.stat_result | None:
    try:
        info = path.lstat()
    except FileNotFoundError:
        return None
    except OSError:
        reason = "lock-access" if lock else "file-unavailable"
        raise VaultPermissionError(
            "vault file is unavailable",
            reason=reason,
            path=path,
        ) from None

    mode = stat.S_IMODE(info.st_mode)
    if stat.S_ISLNK(info.st_mode) or not stat.S_ISREG(info.st_mode):
        reason = "lock-not-regular" if lock else "file-not-regular"
        raise VaultPermissionError(
            "vault path is not a regular file",
            reason=reason,
            path=path,
            mode=mode,
            owner_uid=info.st_uid,
        )
    if os.name != "nt":
        if mode != 0o600:
            reason = "lock-mode" if lock else "file-mode"
            raise VaultPermissionError(
                "vault file must have mode 0600",
                reason=reason,
                path=path,
                mode=mode,
                owner_uid=info.st_uid,
                expected_mode=0o600,
            )
        if hasattr(os, "geteuid") and info.st_uid != os.geteuid():
            reason = "lock-owner" if lock else "file-owner"
            raise VaultPermissionError(
                "vault file must be user-owned",
                reason=reason,
                path=path,
                mode=mode,
                owner_uid=info.st_uid,
            )
    return info


def validate_vault_directory(path: str | os.PathLike[str], *, create: bool) -> Path:
    target = vault_path(path)
    _check_directory(target, create=create)
    if _existing_file(target) is not None:
        raise VaultConflictError("vault file already exists")
    return target


def vault_file_exists(path: str | os.PathLike[str]) -> bool:
    target = vault_path(path)
    _check_directory(target, create=False)
    return _existing_file(target) is not None


@dataclass(frozen=True, slots=True)
class VaultPathDiagnostic:
    """Non-secret filesystem facts from the FileVault path policy."""

    target: Path
    ok: bool
    reason: str | None = None
    failing_component: Path | None = None
    mode: int | None = None
    owner_uid: int | None = None
    current_uid: int | None = None
    file_exists: bool = False
    lock_exists: bool = False


def diagnose_vault_path(path: str | os.PathLike[str]) -> VaultPathDiagnostic:
    """Check a vault path without creating files or requesting a passphrase."""
    target = vault_path(path)
    current_uid = os.geteuid() if hasattr(os, "geteuid") else None
    try:
        _check_directory(target, create=False)
        file_exists = _existing_file(target) is not None
        lock_exists = _existing_file(_lock_file_path(target), lock=True) is not None
    except VaultPermissionError as error:
        return VaultPathDiagnostic(
            target=target,
            ok=False,
            reason=error.reason,
            failing_component=error.path,
            mode=error.mode,
            owner_uid=error.owner_uid,
            current_uid=current_uid,
        )
    return VaultPathDiagnostic(
        target=target,
        ok=True,
        current_uid=current_uid,
        file_exists=file_exists,
        lock_exists=lock_exists,
    )


def read_vault_file(path: str | os.PathLike[str]) -> bytes:
    target = vault_path(path)
    _check_directory(target, create=False)
    _existing_file(target)
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    try:
        descriptor = os.open(target, flags)
    except FileNotFoundError:
        raise
    except OSError as exc:
        if exc.errno in (errno.ELOOP, errno.EACCES, errno.EPERM, errno.ENOTDIR):
            raise VaultPermissionError(
                "vault file is not safely accessible",
                reason="file-access",
                path=target,
            ) from None
        raise VaultError("could not read vault file") from None

    try:
        info = os.fstat(descriptor)
        mode = stat.S_IMODE(info.st_mode)
        if not stat.S_ISREG(info.st_mode):
            raise VaultPermissionError(
                "vault path is not a regular file",
                reason="file-not-regular",
                path=target,
                mode=mode,
                owner_uid=info.st_uid,
            )
        if os.name != "nt":
            if mode != 0o600:
                raise VaultPermissionError(
                    "vault file must have mode 0600",
                    reason="file-mode",
                    path=target,
                    mode=mode,
                    owner_uid=info.st_uid,
                    expected_mode=0o600,
                )
            if hasattr(os, "geteuid") and info.st_uid != os.geteuid():
                raise VaultPermissionError(
                    "vault file must be user-owned",
                    reason="file-owner",
                    path=target,
                    mode=mode,
                    owner_uid=info.st_uid,
                )
        with os.fdopen(descriptor, "rb", closefd=True) as source:
            descriptor = -1
            data = source.read(MAX_ENVELOPE_SIZE + 1)
    finally:
        if descriptor >= 0:
            os.close(descriptor)
    if len(data) > MAX_ENVELOPE_SIZE:
        raise VaultFormatError("vault file exceeds size limit")
    return data


def _sync_directory(path: Path) -> None:
    if os.name == "nt":
        return
    flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0)
    try:
        descriptor = os.open(path, flags)
    except OSError as exc:
        if exc.errno in (errno.EINVAL, errno.ENOTSUP, errno.EISDIR):
            return
        raise VaultError("could not sync vault directory") from None
    try:
        try:
            os.fsync(descriptor)
        except OSError as exc:
            if exc.errno not in (errno.EINVAL, errno.ENOTSUP, errno.EBADF):
                raise VaultError("could not sync vault directory") from None
    finally:
        os.close(descriptor)


def write_vault_file(
    path: str | os.PathLike[str],
    data: bytes,
    *,
    overwrite: bool,
) -> None:
    target = vault_path(path)
    if not isinstance(data, bytes) or not data or len(data) > MAX_ENVELOPE_SIZE:
        raise VaultFormatError("invalid vault data")
    _check_directory(target, create=True)
    existing = _existing_file(target)
    if existing is not None and not overwrite:
        raise VaultConflictError("vault file already exists")

    temporary_path: Path | None = None
    try:
        descriptor, temporary_name = tempfile.mkstemp(
            prefix=f".{target.name}.", suffix=".tmp", dir=target.parent
        )
        temporary_path = Path(temporary_name)
        if os.name != "nt":
            os.fchmod(descriptor, 0o600)
        with os.fdopen(descriptor, "wb") as destination:
            destination.write(data)
            destination.flush()
            os.fsync(destination.fileno())
        os.replace(temporary_path, target)
        temporary_path = None
        _sync_directory(target.parent)
    except OSError as exc:
        if temporary_path is not None:
            try:
                temporary_path.unlink()
            except OSError:
                pass
        if exc.errno in (errno.EACCES, errno.EPERM):
            raise VaultPermissionError(
                "vault file is not safely writable",
                reason="file-write",
                path=target,
            ) from None
        raise VaultError("could not write vault file") from None


def _lock_file_path(path: Path) -> Path:
    return path.with_name(f".{path.name}.lock")


@contextmanager
def vault_lock(path: str | os.PathLike[str]) -> Iterator[None]:
    target = vault_path(path)
    _check_directory(target, create=True)
    lock_path = _lock_file_path(target)
    _existing_file(lock_path, lock=True)
    flags = os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0)
    try:
        descriptor = os.open(lock_path, flags, 0o600)
    except OSError:
        raise VaultPermissionError(
            "vault lock is not safely accessible",
            reason="lock-access",
            path=lock_path,
        ) from None

    locked = False
    try:
        try:
            info = os.fstat(descriptor)
            if not stat.S_ISREG(info.st_mode):
                raise VaultPermissionError(
                    "vault lock is not a regular file",
                    reason="lock-not-regular",
                    path=lock_path,
                    mode=stat.S_IMODE(info.st_mode),
                    owner_uid=info.st_uid,
                )
            if os.name == "nt":
                import msvcrt

                if info.st_size == 0:
                    os.write(descriptor, b"\0")
                    os.fsync(descriptor)
                os.lseek(descriptor, 0, os.SEEK_SET)
                msvcrt.locking(descriptor, msvcrt.LK_LOCK, 1)  # type: ignore[attr-defined]
            else:
                if hasattr(os, "geteuid") and info.st_uid != os.geteuid():
                    raise VaultPermissionError(
                        "vault lock must be user-owned",
                        reason="lock-owner",
                        path=lock_path,
                        mode=stat.S_IMODE(info.st_mode),
                        owner_uid=info.st_uid,
                    )
                os.fchmod(descriptor, 0o600)
                fcntl.flock(descriptor, fcntl.LOCK_EX)
            locked = True
        except OSError:
            raise VaultError("could not lock vault file") from None
        yield
    finally:
        try:
            if locked:
                try:
                    if os.name == "nt":
                        import msvcrt

                        os.lseek(descriptor, 0, os.SEEK_SET)
                        msvcrt.locking(descriptor, msvcrt.LK_UNLCK, 1)  # type: ignore[attr-defined]
                    else:
                        fcntl.flock(descriptor, fcntl.LOCK_UN)
                except OSError:
                    raise VaultError("could not unlock vault file") from None
        finally:
            os.close(descriptor)
