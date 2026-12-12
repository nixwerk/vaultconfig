"""Commands for creating and managing named FileVaults."""

from __future__ import annotations

import os
import stat
from pathlib import Path

import click

from vaultconfig.secrets import (
    DEFAULT_MIN_PASSPHRASE_LENGTH,
    FileVault,
    VaultError,
    VaultPermissionError,
)
from vaultconfig.secrets.fileio import (
    VaultPathDiagnostic,
    diagnose_vault_path,
    validate_vault_directory,
    vault_file_exists,
)
from vaultconfig.vault_diagnostics import (
    format_vault_path_diagnostic,
    format_vault_permission_error,
)
from vaultconfig.vault_profiles import (
    VaultProfile,
    VaultProfileError,
    default_profiles_path,
    default_vault_path,
    list_vault_profiles,
    save_vault_profile,
    validate_profile_name,
    validate_vault_profile_destination,
)


@click.group(name="vault")
def vault_cli() -> None:
    """Create, inspect, and diagnose named secret vaults."""


def _command_error(
    error: Exception,
    *,
    target_path: Path | None = None,
    profile_name: str | None = None,
) -> click.ClickException:
    if isinstance(error, VaultPermissionError):
        message = format_vault_permission_error(
            error, target_path=target_path, profile_name=profile_name
        )
        return click.ClickException(message)
    return click.ClickException(str(error))


def _remove_created_vault(path: Path, identity: tuple[int, int] | None) -> bool:
    if identity is None:
        return False
    try:
        info = path.lstat()
    except FileNotFoundError:
        return True
    except OSError:
        return False
    if stat.S_ISLNK(info.st_mode) or not stat.S_ISREG(info.st_mode):
        return False
    if (info.st_dev, info.st_ino) != identity:
        return False
    if os.name != "nt" and hasattr(os, "geteuid") and info.st_uid != os.geteuid():
        return False
    try:
        path.unlink()
    except OSError:
        return False
    return True


@vault_cli.command("create")
@click.argument("name")
@click.option("--path", "vault_path", type=click.Path(path_type=Path))
@click.option("--agent/--no-agent", default=False, show_default=True)
@click.option(
    "--min-passphrase-length",
    type=click.IntRange(min=1),
    default=DEFAULT_MIN_PASSPHRASE_LENGTH,
    show_default=True,
    metavar="INTEGER",
    help="Minimum length for the new vault passphrase. This policy is not stored.",
)
@click.option("--config-dir", type=click.Path(path_type=Path))
def create_vault(
    name: str,
    vault_path: Path | None,
    agent: bool,
    min_passphrase_length: int,
    config_dir: Path | None,
) -> None:
    """Create a named encrypted vault and its profile."""
    target: Path | None = None
    try:
        validate_profile_name(name)
        profile_path = validate_vault_profile_destination(
            default_profiles_path(config_dir), create=True
        )
        profiles = list_vault_profiles(profile_path)
        if name in profiles:
            raise VaultProfileError("vault profile already exists")

        target = (
            vault_path.expanduser()
            if vault_path is not None
            else default_vault_path(name)
        )
        target = validate_vault_directory(target, create=True)
        profile = VaultProfile(name=name, backend="file", path=target, agent=agent)
        vault = FileVault(target, min_passphrase_length=min_passphrase_length)
    except (VaultProfileError, VaultError, TypeError, ValueError) as error:
        raise _command_error(error, target_path=target, profile_name=name) from None

    passphrase = click.prompt(
        "Vault passphrase",
        hide_input=True,
        confirmation_prompt=True,
        err=True,
    )

    try:
        validate_vault_directory(target, create=False)
        validate_vault_profile_destination(profile_path)
        if name in list_vault_profiles(profile_path):
            raise VaultProfileError("vault profile already exists")
    except (VaultProfileError, VaultError) as error:
        raise _command_error(error, target_path=target, profile_name=name) from None

    initialized = False
    identity: tuple[int, int] | None = None
    try:
        vault.initialize(passphrase)
        initialized = True
        info = target.lstat()
        identity = (info.st_dev, info.st_ino)
        save_vault_profile(profile_path, profile)
    except (VaultProfileError, VaultError, OSError) as error:
        if initialized:
            if _remove_created_vault(target, identity):
                detail = f"\nNew vault file was rolled back: {target}"
            else:
                detail = (
                    f"\nRollback could not safely remove the new vault file: {target}"
                )
            raise click.ClickException(f"{error}{detail}") from None
        raise click.ClickException(str(error)) from None

    click.echo(f'Created vault "{name}".')
    click.echo()
    click.echo("Vault file:")
    click.echo(f"  {target}")
    click.echo()
    click.echo("Profile:")
    click.echo(f"  {profile_path}")
    click.echo()
    click.echo(f"Agent access: {'enabled' if agent else 'disabled'}")
    click.echo()
    click.echo("Add credentials:")
    click.echo(f"  vaultconfig secret create --vault {name} github/token")
    click.echo(f"  vaultconfig secret create --vault {name} imap/password")
    click.echo(f"  vaultconfig secret create --vault {name} chatgpt/token")
    if agent:
        click.echo()
        click.echo("Use with scheduled jobs:")
        click.echo("  vaultconfig agent start --background")
        click.echo(f"  vaultconfig agent unlock {name} --ttl 8h")


@vault_cli.command("add")
@click.argument("name")
@click.option(
    "--path",
    "vault_path",
    type=click.Path(path_type=Path, exists=True, dir_okay=False),
    required=True,
)
@click.option("--agent/--no-agent", default=False, show_default=True)
@click.option("--config-dir", type=click.Path(path_type=Path))
def add_vault(
    name: str,
    vault_path: Path,
    agent: bool,
    config_dir: Path | None,
) -> None:
    """Register an existing FileVault under a profile name."""
    try:
        validate_profile_name(name)
        profile_path = validate_vault_profile_destination(
            default_profiles_path(config_dir), create=True
        )
        if name in list_vault_profiles(profile_path):
            raise VaultProfileError("vault profile already exists")

        vault = FileVault(vault_path.expanduser())
        vault.inspect()
        save_vault_profile(
            profile_path,
            VaultProfile(name=name, backend="file", path=vault.path, agent=agent),
        )
    except (VaultProfileError, VaultError, OSError, TypeError, ValueError) as error:
        raise _command_error(error, target_path=vault_path, profile_name=name) from None

    click.echo(f'Registered existing vault "{name}".')
    click.echo()
    click.echo("Vault file:")
    click.echo(f"  {vault.path}")
    click.echo()
    click.echo("Profile:")
    click.echo(f"  {profile_path}")
    click.echo(f"Agent access: {'enabled' if agent else 'disabled'}")


@vault_cli.command("list")
@click.option("--config-dir", type=click.Path(path_type=Path))
def list_vaults(config_dir: Path | None) -> None:
    """List named vault profiles without opening vaults."""
    try:
        profiles = list_vault_profiles(default_profiles_path(config_dir))
    except VaultProfileError as error:
        raise click.ClickException(str(error)) from None

    if not profiles:
        click.echo("No vaults configured.")
        return

    click.echo("NAME\tAGENT\tFILE")
    for name, profile in sorted(profiles.items()):
        agent_access = "yes" if profile.agent else "no"
        click.echo(f"{name}\t{agent_access}\t{profile.path}")


@vault_cli.command("show")
@click.argument("name")
@click.option("--config-dir", type=click.Path(path_type=Path))
def show_vault(name: str, config_dir: Path | None) -> None:
    """Show profile and non-secret metadata for a named vault."""
    try:
        validate_profile_name(name)
        profiles = list_vault_profiles(default_profiles_path(config_dir))
        try:
            profile = profiles[name]
        except KeyError:
            raise VaultProfileError("vault profile was not found") from None
        exists = vault_file_exists(profile.path)
        info = FileVault(profile.path).inspect() if exists else None
    except (VaultProfileError, VaultError, OSError) as error:
        raise _command_error(error, profile_name=name) from None

    click.echo(f"Name: {profile.name}")
    click.echo(f"Backend: {profile.backend}")
    click.echo(f"File: {profile.path}")
    click.echo(f"Agent access: {'enabled' if profile.agent else 'disabled'}")
    click.echo(f"File exists: {'yes' if exists else 'no'}")
    click.echo("Path safety: ok")
    if info is not None:
        click.echo(f"Format: {info.format}")
        click.echo(f"Entries: {info.entry_count}")


def _format_vault_doctor_success(diagnostic: VaultPathDiagnostic) -> str:
    return "\n".join(
        [
            "Vault path is safe.",
            "",
            "Vault file:",
            f"  {diagnostic.target}",
            f"File exists: {'yes' if diagnostic.file_exists else 'no'}",
            f"Lock file exists: {'yes' if diagnostic.lock_exists else 'no'}",
        ]
    )


@vault_cli.command("doctor")
@click.argument("name", required=False)
@click.option("--path", "vault_path", type=click.Path(path_type=Path))
@click.option("--config-dir", type=click.Path(path_type=Path))
def doctor_vault(
    name: str | None,
    vault_path: Path | None,
    config_dir: Path | None,
) -> None:
    """Diagnose a named or explicitly selected vault path without unlocking."""
    if (name is None) == (vault_path is None):
        raise click.UsageError("provide either a vault name or --path")

    profile_name = name
    if name is not None:
        try:
            validate_profile_name(name)
            profiles = list_vault_profiles(default_profiles_path(config_dir))
            profile = profiles.get(name)
            if profile is None:
                raise VaultProfileError("vault profile was not found")
            target = profile.path
        except VaultProfileError as error:
            raise click.ClickException(str(error)) from None
    else:
        assert vault_path is not None
        target = vault_path.expanduser()
        candidate_name = target.name.removesuffix(".vault")
        try:
            profile_name = validate_profile_name(candidate_name)
        except VaultProfileError:
            profile_name = None

    try:
        diagnostic = diagnose_vault_path(target)
    except VaultPermissionError as error:
        raise _command_error(
            error, target_path=target, profile_name=profile_name
        ) from None

    if not diagnostic.ok:
        click.echo(
            format_vault_path_diagnostic(diagnostic, profile_name=profile_name),
            err=True,
        )
        raise click.exceptions.Exit(1)
    click.echo(_format_vault_doctor_success(diagnostic))


@vault_cli.command("passwd")
@click.argument("name")
@click.option(
    "--min-passphrase-length",
    type=click.IntRange(min=1),
    default=DEFAULT_MIN_PASSPHRASE_LENGTH,
    show_default=True,
    metavar="INTEGER",
    help=("Minimum length for the new vault passphrase. This policy is not stored."),
)
@click.option("--config-dir", type=click.Path(path_type=Path))
def change_vault_passphrase(
    name: str,
    min_passphrase_length: int,
    config_dir: Path | None,
) -> None:
    """Change the passphrase for a named vault."""
    target: Path | None = None
    try:
        validate_profile_name(name)
        profiles = list_vault_profiles(default_profiles_path(config_dir))
        profile = profiles.get(name)
        if profile is None:
            raise VaultProfileError("vault profile was not found")
        target = profile.path
        vault = FileVault(target, min_passphrase_length=min_passphrase_length)
        old_passphrase = click.prompt("Vault passphrase", hide_input=True, err=True)
        new_passphrase = click.prompt(
            "Vault passphrase",
            hide_input=True,
            confirmation_prompt=True,
            err=True,
        )
        vault.change_passphrase(old_passphrase, new_passphrase)
    except (VaultProfileError, VaultError, OSError, TypeError, ValueError) as error:
        raise _command_error(error, target_path=target, profile_name=name) from None
    click.echo("Vault passphrase changed.")
