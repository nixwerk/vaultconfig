"""User-facing rendering for non-secret FileVault path diagnostics."""

from __future__ import annotations

import os
from pathlib import Path

from vaultconfig.secrets import VaultPermissionError
from vaultconfig.secrets.fileio import VaultPathDiagnostic
from vaultconfig.vault_profiles import (
    VaultProfileError,
    default_vault_data_dir,
    default_vault_path,
)


def format_vault_permission_error(
    error: VaultPermissionError,
    *,
    target_path: Path | None = None,
    profile_name: str | None = None,
) -> str:
    """Render structured FileVault permission details with next steps."""
    return _format_path_problem(
        reason=error.reason,
        component=error.path,
        mode=error.mode,
        owner_uid=error.owner_uid,
        current_uid=os.geteuid() if hasattr(os, "geteuid") else None,
        target_path=target_path,
        profile_name=profile_name,
    )


def format_vault_path_diagnostic(
    diagnostic: VaultPathDiagnostic,
    *,
    profile_name: str | None = None,
) -> str:
    """Render a path diagnosis produced by the FileVault validation policy."""
    return _format_path_problem(
        reason=diagnostic.reason,
        component=diagnostic.failing_component,
        mode=diagnostic.mode,
        owner_uid=diagnostic.owner_uid,
        current_uid=diagnostic.current_uid,
        target_path=diagnostic.target,
        profile_name=profile_name,
    )


def _format_path_problem(
    *,
    reason: str | None,
    component: Path | None,
    mode: int | None,
    owner_uid: int | None,
    current_uid: int | None,
    target_path: Path | None,
    profile_name: str | None,
) -> str:
    lines = ["Vault path cannot be used safely."]
    if target_path is not None:
        lines.extend(["", "Vault file:", f"  {target_path}"])
    if component is not None:
        lines.extend(["", "Failing path component:", f"  {component}"])
    if mode is not None or owner_uid is not None or current_uid is not None:
        lines.extend(["", "Permissions:"])
        if mode is not None:
            lines.append(f"  mode {mode:04o}")
        if owner_uid is not None:
            lines.append(f"  owner UID {owner_uid}")
        if current_uid is not None:
            lines.append(f"  current UID {current_uid}")

    if reason == "shared-writable-ancestor":
        component_name = str(component) if component is not None else "An ancestor"
        mode_value = f"{mode:04o}" if mode is not None else "unknown"
        lines.extend(
            [
                "",
                "Why VaultConfig blocks this:",
                (
                    f"  {component_name} is mode {mode_value} and is writable "
                    "by other users."
                ),
                (
                    "  This is a writable shared directory, writable by group "
                    "or others; the sticky bit is not set."
                ),
                (
                    "  Another writer may be able to replace or redirect "
                    "a descendant path."
                ),
                (
                    "  A private 0700 directory below it does not remove "
                    "that ancestor risk."
                ),
            ]
        )
    elif reason == "private-directory-required":
        lines.extend(
            [
                "",
                "Why VaultConfig blocks this:",
                (
                    "  The vault's containing directory must be owned by this user "
                    "and have mode 0700."
                ),
            ]
        )
    elif reason == "unsafe-directory-component":
        lines.extend(
            ["", "Why VaultConfig blocks this:", "  The path component is a symlink."]
        )
    elif reason == "not-directory":
        lines.extend(
            [
                "",
                "Why VaultConfig blocks this:",
                "  A path component is not a directory.",
            ]
        )
    elif reason in {"file-mode", "lock-mode"}:
        kind = "lock file" if reason == "lock-mode" else "vault file"
        lines.extend(
            [
                "",
                "Why VaultConfig blocks this:",
                f"  The {kind} must have mode 0600.",
            ]
        )
    elif reason in {"file-owner", "lock-owner"}:
        lines.extend(
            [
                "",
                "Why VaultConfig blocks this:",
                "  The vault file and lock file must be owned by this user.",
            ]
        )
    elif reason in {"lock-access", "lock-not-regular"}:
        lines.extend(
            [
                "",
                "Why VaultConfig blocks this:",
                "  The lock file is not safely accessible.",
            ]
        )
    elif reason == "directory-unavailable":
        lines.extend(
            [
                "",
                "Why VaultConfig blocks this:",
                "  A required directory is unavailable.",
            ]
        )
    elif reason is not None:
        lines.extend(["", "Why VaultConfig blocks this:", f"  {reason}."])

    try:
        default_path = (
            default_vault_path(profile_name)
            if profile_name is not None
            else default_vault_data_dir() / "<name>.vault"
        )
    except VaultProfileError:
        default_path = default_vault_data_dir() / "<name>.vault"
    command_name = profile_name or "NAME"
    lines.extend(
        [
            "",
            "Ways to continue:",
            "",
            "  Recommended: keep credentials outside shared backup data.",
            f"    vaultconfig vault create {command_name} --agent",
            "",
            "  Default vault location:",
            f"    {default_path}",
        ]
    )

    if reason == "shared-writable-ancestor" and component is not None:
        lines.extend(
            [
                "",
                (
                    "  If the directory is intentionally shared with "
                    "sticky-directory semantics:"
                ),
                f"    chmod +t {component}",
                "",
                "  If it should not be writable by group or other users:",
                f"    chmod go-w {component}",
            ]
        )
    elif reason == "private-directory-required":
        lines.extend(
            [
                "",
                "  Use a dedicated user-owned directory with mode 0700.",
                (
                    "  Do not change permissions on a shared system directory "
                    "without understanding its other users."
                ),
            ]
        )
    if reason == "shared-writable-ancestor":
        lines.extend(
            [
                "",
                "Important:",
                (
                    "  Do not change permissions on a shared Synology folder unless "
                    "its users, services, ACLs, and share configuration are understood."
                ),
                "  POSIX mode checks do not evaluate DSM ACL policy.",
            ]
        )

    lines.extend(["", "Verify:"])
    if target_path is not None:
        lines.append(f"  namei -l {target_path}")
    if component is not None:
        lines.append(f"  stat -c '%A %a %U:%G %n' {component}")
    return "\n".join(lines)
