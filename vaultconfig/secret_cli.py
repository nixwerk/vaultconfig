"""Click commands for local FileVault operations."""

from __future__ import annotations

import os
import re
import secrets
import signal
import stat
import subprocess
import sys
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any, cast

import click

from vaultconfig.agent.client import AgentClient
from vaultconfig.agent.errors import AgentError
from vaultconfig.agent.runtime import (
    RuntimeDirectoryUnsafeError,
    ensure_runtime_directory,
    runtime_directory_is_volatile,
)
from vaultconfig.secrets import (
    DEFAULT_MIN_PASSPHRASE_LENGTH,
    CreateOnlySecretStore,
    FileVault,
    ListableSecretStore,
    VaultError,
    VaultPermissionError,
)
from vaultconfig.secrets.envelope import MAX_PLAINTEXT_SIZE
from vaultconfig.secrets.fileio import validate_vault_directory
from vaultconfig.vault_profiles import (
    VaultProfileError,
    default_profiles_path,
    resolve_vault_path,
)

_SELECTION_META_KEY = "vaultconfig.secret.selection"
_ENVIRONMENT_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*\Z")


def _vault_options(function: Callable[..., Any]) -> Callable[..., Any]:
    function = click.option(
        "--config-dir", type=click.Path(path_type=Path), default=None
    )(function)
    function = click.option(
        "--vault-file", type=click.Path(path_type=Path), default=None
    )(function)
    function = click.option("--vault", "vault_name", default=None)(function)
    return function


def _new_passphrase_policy_option(function: Callable[..., Any]) -> Callable[..., Any]:
    return click.option(
        "--min-passphrase-length",
        type=click.IntRange(min=1),
        default=DEFAULT_MIN_PASSPHRASE_LENGTH,
        show_default=True,
        metavar="INTEGER",
        help=(
            "Minimum number of characters required for the new vault passphrase. "
            "This policy is not stored in the vault."
        ),
    )(function)


def _file_vault_with_passphrase_policy(path: Path, minimum: int) -> FileVault:
    try:
        return FileVault(path, min_passphrase_length=minimum)
    except (TypeError, ValueError) as error:
        raise click.BadParameter(
            str(error), param_hint="--min-passphrase-length"
        ) from None


@click.group(name="secret")
@_vault_options
@click.pass_context
def secret_cli(
    ctx: click.Context,
    vault_name: str | None,
    vault_file: Path | None,
    config_dir: Path | None,
) -> None:
    """Manage secrets in a local encrypted FileVault."""
    ctx.meta[_SELECTION_META_KEY] = (vault_name, vault_file, config_dir)


def _resolve_path(
    ctx: click.Context,
    vault_name: str | None,
    vault_file: Path | None,
    config_dir: Path | None,
) -> Path:
    parent_selection = (
        ctx.parent.meta.get(_SELECTION_META_KEY, (None, None, None))
        if ctx.parent is not None
        else (None, None, None)
    )
    parent_name, parent_file, parent_config_dir = parent_selection
    selected_name = vault_name or parent_name
    selected_file = vault_file or parent_file
    selected_config_dir = config_dir or parent_config_dir
    return resolve_vault_path(
        explicit_path=selected_file,
        profile_name=selected_name,
        profiles_path=default_profiles_path(selected_config_dir),
    )


def _selected_profile_name(
    ctx: click.Context,
    vault_name: str | None,
    vault_file: Path | None,
) -> str:
    parent_selection = (
        ctx.parent.meta.get(_SELECTION_META_KEY, (None, None, None))
        if ctx.parent is not None
        else (None, None, None)
    )
    parent_name, parent_file, _ = parent_selection
    selected_name = vault_name or parent_name
    selected_file = vault_file or parent_file
    if selected_name is None or selected_file is not None:
        raise click.ClickException(
            "--agent-required requires a named vault profile, not --vault-file"
        )
    return selected_name


def _format_vault_permission_error(error: VaultPermissionError) -> str:
    path = None if error.path is None else str(error.path)
    mode = None if error.mode is None else f"{error.mode:04o}"
    current_uid = os.geteuid() if hasattr(os, "geteuid") else None

    if error.reason == "shared-writable-ancestor":
        lines = [
            "vault path is unsafe: an ancestor directory is writable by group or others"
        ]
        if path is not None:
            lines.append(f"Directory: {path}")
        if mode is not None:
            lines.append(f"Mode: {mode}")
        lines.extend(
            [
                (
                    "Problem: group/other write bits are set and the sticky bit is not "
                    "set."
                ),
                (
                    "Required: vault path ancestors must not be writable by other users"
                    " unless protected by the sticky bit."
                ),
                (
                    "Hint: choose a vault location with a safe ancestor chain."
                    " A private 0700 child directory alone does not make"
                    " a writable ancestor safe."
                ),
            ]
        )
        return "\n".join(lines)

    if error.reason == "private-directory-required":
        wrong_owner = (
            error.owner_uid is not None
            and current_uid is not None
            and error.owner_uid != current_uid
        )
        headline = (
            "vault directory is owned by another user"
            if wrong_owner
            else "vault directory is not private"
        )
        lines = [headline]
        if path is not None:
            lines.append(f"Directory: {path}")
        if mode is not None:
            lines.append(f"Mode: {mode}")
        if error.owner_uid is not None:
            lines.append(f"Owner UID: {error.owner_uid}")
        if current_uid is not None:
            lines.append(f"Current UID: {current_uid}")
        lines.append(
            "Required: the vault's containing directory must be owned by the current "
            "user and have mode 0700."
        )
        lines.append(
            "Hint: use a dedicated private directory. Do not change permissions on a "
            "shared system directory without understanding its other users."
        )
        return "\n".join(lines)

    if error.reason in {"unsafe-directory-component", "not-directory"}:
        symlink = error.reason == "unsafe-directory-component"
        lines = [
            "vault path is unsafe: a path component is a symlink"
            if symlink
            else "vault path is unsafe: a path component is not a directory"
        ]
        if path is not None:
            lines.append(f"Directory: {path}")
        lines.append(
            "Required: FileVault paths must not contain symlinked or non-directory "
            "components."
        )
        if symlink:
            lines.append("Hint: use the real directory path instead of a symlink.")
        return "\n".join(lines)

    if error.reason in {"file-mode", "lock-mode"}:
        lock_file = error.reason == "lock-mode"
        lines = [
            "vault lock file permissions are unsafe"
            if lock_file
            else "vault file permissions are unsafe"
        ]
        if path is not None:
            lines.append(f"{'Lock file' if lock_file else 'File'}: {path}")
        if mode is not None:
            lines.append(f"Mode: {mode}")
        lines.append(
            "Required: existing lock files must have mode 0600."
            if lock_file
            else "Required: existing FileVault files must have mode 0600."
        )
        return "\n".join(lines)

    if error.reason in {"file-owner", "lock-owner"}:
        lock_file = error.reason == "lock-owner"
        lines = [
            "vault lock file is owned by another user"
            if lock_file
            else "vault file is owned by another user"
        ]
        if path is not None:
            lines.append(f"{'Lock file' if lock_file else 'File'}: {path}")
        if error.owner_uid is not None:
            lines.append(f"Owner UID: {error.owner_uid}")
        if current_uid is not None:
            lines.append(f"Current UID: {current_uid}")
        lines.append(
            "Required: the vault lock file must be owned by the current user."
            if lock_file
            else "Required: the vault file must be owned by the current user."
        )
        return "\n".join(lines)

    messages: dict[str | None, str] = {
        "invalid-path": "vault path is invalid",
        "directory-unavailable": "vault directory is unavailable",
        "file-unavailable": "vault file is unavailable",
        "file-not-regular": "vault path is not a regular file",
        "file-access": "vault file is not safely accessible",
        "file-write": "vault file is not safely writable",
        "lock-access": "vault lock is not safely accessible",
        "lock-not-regular": "vault lock is not a regular file",
    }
    message = messages.get(error.reason, "vault filesystem permissions are unsafe")
    if path is None:
        return message
    label = "Directory" if error.reason == "directory-unavailable" else "File"
    if error.reason in {"lock-access", "lock-not-regular"}:
        label = "Lock file"
    return f"{message}\n{label}: {path}"


def _error(error: Exception) -> click.ClickException:
    if isinstance(error, VaultPermissionError):
        return click.ClickException(_format_vault_permission_error(error))
    if isinstance(error, VaultProfileError):
        return click.ClickException(str(error))
    if isinstance(error, VaultError):
        return click.ClickException(str(error))
    return click.ClickException("secret operation failed")


def _prompt_passphrase(*, confirm: bool = False) -> str:
    return click.prompt(
        "Vault passphrase",
        hide_input=True,
        confirmation_prompt=confirm,
        err=True,
    )


def _secret_input(*, stdin: bool, fd: int | None) -> str:
    if stdin and fd is not None:
        raise click.ClickException("choose either --stdin or --fd")
    if stdin:
        source = sys.stdin.buffer
        try:
            data = source.read(MAX_PLAINTEXT_SIZE + 1)
        except OSError:
            raise click.ClickException("could not read secret input") from None
    elif fd is not None:
        try:
            descriptor = os.dup(fd)
            with os.fdopen(descriptor, "rb") as source:
                data = source.read(MAX_PLAINTEXT_SIZE + 1)
        except OSError:
            raise click.ClickException("could not read secret input") from None
    else:
        return click.prompt("Secret value", hide_input=True, err=True)

    if len(data) > MAX_PLAINTEXT_SIZE:
        raise click.ClickException("secret input exceeds the vault size limit")
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        raise click.ClickException("secret input must be UTF-8 text") from None


def _parse_environment_mappings(mappings: tuple[str, ...]) -> dict[str, str]:
    result: dict[str, str] = {}
    for mapping in mappings:
        if "=" not in mapping:
            raise click.BadParameter("environment mappings must be NAME=secret")
        name, secret_name = mapping.split("=", 1)
        if not _ENVIRONMENT_NAME.fullmatch(name) or not secret_name:
            raise click.BadParameter("environment mappings must be NAME=secret")
        if name in result:
            raise click.BadParameter("environment variable mappings must be unique")
        result[name] = secret_name
    return result


def _parse_runtime_file_mappings(mappings: tuple[str, ...]) -> dict[str, str]:
    result: dict[str, str] = {}
    for mapping in mappings:
        if "=" not in mapping:
            raise click.BadParameter("runtime-file mappings must be NAME=secret")
        name, secret_name = mapping.split("=", 1)
        if not _ENVIRONMENT_NAME.fullmatch(name) or not secret_name:
            raise click.BadParameter("runtime-file mappings must be NAME=secret")
        if name in result:
            raise click.BadParameter("runtime-file mappings must be unique")
        result[name] = secret_name
    return result


def _parse_fd_mappings(mappings: tuple[str, ...]) -> dict[int, str]:
    result: dict[int, str] = {}
    for mapping in mappings:
        if "=" not in mapping:
            raise click.BadParameter("file descriptor mappings must be FD=secret")
        descriptor_text, secret_name = mapping.split("=", 1)
        if not descriptor_text.isascii() or not descriptor_text.isdecimal():
            raise click.BadParameter("file descriptor numbers must be decimal")
        descriptor = int(descriptor_text)
        if descriptor < 3 or not secret_name:
            raise click.BadParameter("file descriptor mappings must be FD=secret")
        if descriptor in result:
            raise click.BadParameter("file descriptor mappings must be unique")
        result[descriptor] = secret_name
    return result


def _resolve_run_secrets(
    ctx: click.Context,
    vault_name: str | None,
    vault_file: Path | None,
    config_dir: Path | None,
    secret_names: tuple[str, ...],
    *,
    agent_required: bool,
) -> dict[str, str]:
    unique_names = tuple(dict.fromkeys(secret_names))
    if agent_required:
        profile_name = _selected_profile_name(ctx, vault_name, vault_file)
        try:
            client = AgentClient()
            return {name: client.get(profile_name, name) for name in unique_names}
        except AgentError as error:
            raise click.ClickException(str(error)) from None
        except RuntimeDirectoryUnsafeError:
            raise click.ClickException(
                "agent runtime directory is unsafe or unavailable"
            ) from None

    path = _resolve_path(ctx, vault_name, vault_file, config_dir)
    values: dict[str, str] = {}
    with _open_store(path, _prompt_passphrase()) as store:
        for name in unique_names:
            value = store.get_secret(name)
            if value is None:
                raise click.ClickException("required secret was not found")
            values[name] = value
    return values


def _cleanup_runtime_files(paths: tuple[Path, ...]) -> None:
    for path in paths:
        try:
            path.unlink()
        except OSError:
            pass


def _create_runtime_files(values: dict[str, str]) -> dict[str, Path]:
    try:
        directory = ensure_runtime_directory()
    except RuntimeDirectoryUnsafeError:
        raise click.ClickException(
            "agent runtime directory is unsafe or unavailable"
        ) from None
    files: dict[str, Path] = {}
    created_paths: list[Path] = []
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
    try:
        for name, value in values.items():
            path = directory / f".vaultconfig-secret-{secrets.token_hex(24)}"
            descriptor = os.open(path, flags, 0o600)
            created_paths.append(path)
            try:
                os.fchmod(descriptor, 0o600)
                info = os.fstat(descriptor)
                path_info = path.lstat()
                if (
                    not stat.S_ISREG(info.st_mode)
                    or info.st_uid != os.geteuid()
                    or info.st_nlink != 1
                    or stat.S_IMODE(info.st_mode) != 0o600
                    or (
                        info.st_dev,
                        info.st_ino,
                    )
                    != (
                        path_info.st_dev,
                        path_info.st_ino,
                    )
                    or path.parent != directory
                ):
                    raise OSError("runtime secret file is unsafe")
                payload = memoryview(value.encode("utf-8"))
                while payload:
                    written = os.write(descriptor, payload)
                    if written == 0:
                        raise OSError("runtime secret file write failed")
                    payload = payload[written:]
            finally:
                os.close(descriptor)
            files[name] = path
    except (OSError, UnicodeEncodeError):
        _cleanup_runtime_files(tuple(created_paths))
        raise click.ClickException("could not create runtime secret files") from None
    return files


def _create_secret_memfds(values: dict[int, str]) -> dict[int, int]:
    create_memfd = getattr(os, "memfd_create", None)
    if not values:
        return {}
    if create_memfd is None:
        raise click.ClickException("file descriptor injection is unsupported")

    descriptors: dict[int, int] = {}
    try:
        for target, value in values.items():
            descriptor = create_memfd(
                "vaultconfig-secret", getattr(os, "MFD_CLOEXEC", 0)
            )
            descriptors[target] = descriptor
            payload = memoryview(value.encode("utf-8"))
            while payload:
                written = os.write(descriptor, payload)
                if written == 0:
                    raise OSError("secret descriptor write failed")
                payload = payload[written:]
            os.lseek(descriptor, 0, os.SEEK_SET)
    except (OSError, UnicodeEncodeError):
        for descriptor in descriptors.values():
            os.close(descriptor)
        raise click.ClickException("could not prepare secret descriptors") from None
    return descriptors


def _run_child_process(
    command: list[str],
    environment: dict[str, str],
    input_payload: bytes | None,
    pass_fds: tuple[int, ...],
) -> int:
    child: subprocess.Popen[bytes] | None = None
    pending_signals: list[int] = []
    previous_handlers: dict[int, Any] = {}
    forwarded_signals = [signal.SIGINT, signal.SIGTERM]
    for name in ("SIGHUP", "SIGQUIT"):
        signum = getattr(signal, name, None)
        if signum is not None:
            forwarded_signals.append(signum)

    def forward_signal(signum: int, _frame: Any) -> None:
        if child is None:
            pending_signals.append(signum)
            return
        try:
            child.send_signal(signum)
        except ProcessLookupError:
            pass

    try:
        for signum in forwarded_signals:
            previous_handlers[signum] = signal.getsignal(signum)
            signal.signal(signum, forward_signal)
        stdin = subprocess.PIPE if input_payload is not None else None
        if pass_fds:
            child = subprocess.Popen(
                command,
                env=environment,
                stdin=stdin,
                pass_fds=pass_fds,
            )
        else:
            child = subprocess.Popen(command, env=environment, stdin=stdin)
        for signum in pending_signals:
            forward_signal(signum, None)
        if input_payload is None:
            return child.wait()
        child.communicate(input=input_payload)
        return child.returncode if child.returncode is not None else child.wait()
    except BaseException:
        if child is not None and child.poll() is None:
            try:
                child.terminate()
            except ProcessLookupError:
                pass
            child.wait()
        raise
    finally:
        for signum, handler in previous_handlers.items():
            signal.signal(signum, handler)


@contextmanager
def _open_store(path: Path, passphrase: str) -> Iterator[CreateOnlySecretStore]:
    try:
        with FileVault(path).open(passphrase) as store:
            yield store
    except VaultError as error:
        raise _error(error) from None


@secret_cli.command("init")
@_vault_options
@_new_passphrase_policy_option
@click.pass_context
def init_secret(
    ctx: click.Context,
    vault_name: str | None,
    vault_file: Path | None,
    config_dir: Path | None,
    min_passphrase_length: int,
) -> None:
    """Initialize an empty encrypted vault."""
    try:
        path = _resolve_path(ctx, vault_name, vault_file, config_dir)
        vault = _file_vault_with_passphrase_policy(path, min_passphrase_length)
        validate_vault_directory(vault.path, create=True)
        vault.initialize(_prompt_passphrase(confirm=True))
    except (VaultProfileError, VaultError) as error:
        raise _error(error) from None
    click.echo("Vault initialized.")


def _write_secret(
    ctx: click.Context,
    name: str,
    vault_name: str | None,
    vault_file: Path | None,
    config_dir: Path | None,
    stdin: bool,
    fd: int | None,
    *,
    create_only: bool,
) -> None:
    try:
        path = _resolve_path(ctx, vault_name, vault_file, config_dir)
        passphrase = _prompt_passphrase()
        value = _secret_input(stdin=stdin, fd=fd)
        with _open_store(path, passphrase) as store:
            if create_only:
                store.create_secret(name, value)
            else:
                store.set_secret(name, value)
    except (VaultProfileError, VaultError) as error:
        raise _error(error) from None
    click.echo("Secret created." if create_only else "Secret set.")


@secret_cli.command("create")
@click.argument("name")
@_vault_options
@click.option(
    "--stdin", "stdin_value", is_flag=True, help="Read the secret from stdin."
)
@click.option(
    "--fd",
    type=click.IntRange(min=0),
    help="Read the secret from this file descriptor.",
)
@click.pass_context
def create_secret(
    ctx: click.Context,
    name: str,
    vault_name: str | None,
    vault_file: Path | None,
    config_dir: Path | None,
    stdin_value: bool,
    fd: int | None,
) -> None:
    """Create a secret without replacing an existing name."""
    _write_secret(
        ctx,
        name,
        vault_name,
        vault_file,
        config_dir,
        stdin_value,
        fd,
        create_only=True,
    )


@secret_cli.command("set")
@click.argument("name")
@_vault_options
@click.option(
    "--stdin", "stdin_value", is_flag=True, help="Read the secret from stdin."
)
@click.option(
    "--fd",
    type=click.IntRange(min=0),
    help="Read the secret from this file descriptor.",
)
@click.pass_context
def set_secret(
    ctx: click.Context,
    name: str,
    vault_name: str | None,
    vault_file: Path | None,
    config_dir: Path | None,
    stdin_value: bool,
    fd: int | None,
) -> None:
    """Set or replace a secret."""
    _write_secret(
        ctx,
        name,
        vault_name,
        vault_file,
        config_dir,
        stdin_value,
        fd,
        create_only=False,
    )


@secret_cli.command("delete")
@click.argument("name")
@_vault_options
@click.pass_context
def delete_secret(
    ctx: click.Context,
    name: str,
    vault_name: str | None,
    vault_file: Path | None,
    config_dir: Path | None,
) -> None:
    """Delete a stored secret."""
    try:
        path = _resolve_path(ctx, vault_name, vault_file, config_dir)
        with _open_store(path, _prompt_passphrase()) as store:
            deleted = store.delete_secret(name)
    except (VaultProfileError, VaultError) as error:
        raise _error(error) from None
    click.echo("Secret deleted." if deleted else "Secret not found.")


@secret_cli.command("get")
@click.argument("name")
@_vault_options
@click.option(
    "--agent-required",
    is_flag=True,
    help="Require the local agent and never prompt or fall back.",
)
@click.option("--stdout", "reveal", is_flag=True, help="Write the secret to stdout.")
@click.pass_context
def get_secret(
    ctx: click.Context,
    name: str,
    vault_name: str | None,
    vault_file: Path | None,
    config_dir: Path | None,
    reveal: bool,
    agent_required: bool,
) -> None:
    """Check whether a secret exists, or explicitly write it to stdout."""
    value: str | None
    if agent_required:
        profile_name = _selected_profile_name(ctx, vault_name, vault_file)
        try:
            value = AgentClient().get(profile_name, name)
        except AgentError as error:
            raise click.ClickException(str(error)) from None
        except RuntimeDirectoryUnsafeError:
            raise click.ClickException(
                "agent runtime directory is unsafe or unavailable"
            ) from None
    else:
        try:
            path = _resolve_path(ctx, vault_name, vault_file, config_dir)
            with _open_store(path, _prompt_passphrase()) as store:
                value = store.get_secret(name)
        except (VaultProfileError, VaultError) as error:
            raise _error(error) from None

    if reveal:
        if value is None:
            raise click.ClickException("secret was not found")
        click.echo(value, nl=False)
    else:
        click.echo("Secret exists: yes" if value is not None else "Secret exists: no")


@secret_cli.command("run")
@_vault_options
@click.option(
    "--agent-required",
    is_flag=True,
    help="Require the local agent and never prompt or fall back.",
)
@click.option(
    "--env",
    "environment_mappings",
    multiple=True,
    help="Set NAME from a secret, repeatable.",
)
@click.option(
    "--stdin",
    "stdin_secrets",
    multiple=True,
    help="Pipe one secret to child stdin.",
)
@click.option(
    "--fd",
    "fd_mappings",
    multiple=True,
    help="Map FD=secret to a child file descriptor, repeatable.",
)
@click.option(
    "--runtime-file",
    "runtime_file_mappings",
    multiple=True,
    help="Write a secret to a temporary file and set NAME to its path.",
)
@click.option(
    "--require-volatile-runtime",
    is_flag=True,
    help="Require a runtime directory verified as volatile storage.",
)
@click.argument("command", nargs=-1, type=click.UNPROCESSED)
@click.pass_context
def run_secrets(
    ctx: click.Context,
    vault_name: str | None,
    vault_file: Path | None,
    config_dir: Path | None,
    agent_required: bool,
    environment_mappings: tuple[str, ...],
    stdin_secrets: tuple[str, ...],
    fd_mappings: tuple[str, ...],
    runtime_file_mappings: tuple[str, ...],
    require_volatile_runtime: bool,
    command: tuple[str, ...],
) -> None:
    """Run a child after resolving all requested secrets."""
    if len(stdin_secrets) > 1:
        raise click.ClickException("only one secret may be injected on stdin")
    stdin_secret = stdin_secrets[0] if stdin_secrets else None
    if not command:
        raise click.ClickException("a child command is required after --")
    environment_secrets = _parse_environment_mappings(environment_mappings)
    runtime_file_secrets = _parse_runtime_file_mappings(runtime_file_mappings)
    descriptor_secrets = _parse_fd_mappings(fd_mappings)
    if set(environment_secrets) & set(runtime_file_secrets):
        raise click.BadParameter("environment and runtime-file names must be unique")
    if (
        not environment_secrets
        and stdin_secret is None
        and not descriptor_secrets
        and not runtime_file_secrets
    ):
        raise click.ClickException("at least one secret injection is required")
    if require_volatile_runtime and not runtime_file_secrets:
        raise click.ClickException("--require-volatile-runtime requires --runtime-file")
    if descriptor_secrets and (os.name != "posix" or not hasattr(os, "memfd_create")):
        raise click.ClickException("file descriptor injection is unsupported")
    if require_volatile_runtime:
        try:
            runtime_directory = ensure_runtime_directory()
            is_volatile = runtime_directory_is_volatile(runtime_directory)
        except RuntimeDirectoryUnsafeError:
            raise click.ClickException(
                "agent runtime directory is unsafe or unavailable"
            ) from None
        if not is_volatile:
            raise click.ClickException(
                "runtime directory is not verified as volatile storage"
            )

    secret_names = tuple(environment_secrets.values()) + tuple(
        runtime_file_secrets.values()
    )
    if stdin_secret is not None:
        secret_names += (stdin_secret,)
    secret_names += tuple(descriptor_secrets.values())
    values = _resolve_run_secrets(
        ctx,
        vault_name,
        vault_file,
        config_dir,
        secret_names,
        agent_required=agent_required,
    )

    child_env = os.environ.copy()
    for key, secret_name in environment_secrets.items():
        value = values[secret_name]
        if "\0" in value:
            raise click.ClickException("secret cannot be set in the child environment")
        child_env[key] = value
    try:
        stdin_payload = (
            values[stdin_secret].encode("utf-8") if stdin_secret is not None else None
        )
    except UnicodeEncodeError:
        raise click.ClickException("secret input is not valid UTF-8") from None

    descriptors: dict[int, int] = {}
    runtime_files: dict[str, Path] = {}
    try:
        runtime_files = _create_runtime_files(
            {
                name: values[secret_name]
                for name, secret_name in runtime_file_secrets.items()
            }
        )
        for name, path in runtime_files.items():
            child_env[name] = str(path)
        descriptors = _create_secret_memfds(
            {target: values[name] for target, name in descriptor_secrets.items()}
        )
        child_command = list(command)
        if descriptors:
            child_command = [sys.executable, "-m", "vaultconfig.secret_fd_exec"]
            for target, source in descriptors.items():
                child_command.extend(["--map", f"{source}:{target}"])
            child_command.extend(["--", *command])

        child_exit_code = _run_child_process(
            child_command,
            child_env,
            stdin_payload,
            tuple(descriptors.values()),
        )
    except (OSError, ValueError):
        raise click.ClickException("child command could not be started") from None
    finally:
        try:
            for descriptor in descriptors.values():
                os.close(descriptor)
        finally:
            _cleanup_runtime_files(tuple(runtime_files.values()))
    if child_exit_code < 0:
        child_exit_code = 128 + abs(child_exit_code)
    ctx.exit(child_exit_code)


@secret_cli.command("list")
@_vault_options
@click.pass_context
def list_secrets(
    ctx: click.Context,
    vault_name: str | None,
    vault_file: Path | None,
    config_dir: Path | None,
) -> None:
    """List secret names without revealing their values."""
    try:
        path = _resolve_path(ctx, vault_name, vault_file, config_dir)
        with _open_store(path, _prompt_passphrase()) as store:
            names = cast(ListableSecretStore, store).list_secrets()
    except (VaultProfileError, VaultError) as error:
        raise _error(error) from None

    if names:
        for name in names:
            click.echo(name)
    else:
        click.echo("No secrets found.")


@secret_cli.command("inspect")
@_vault_options
@click.pass_context
def inspect_vault(
    ctx: click.Context,
    vault_name: str | None,
    vault_file: Path | None,
    config_dir: Path | None,
) -> None:
    """Inspect vault metadata without unlocking or listing secret names."""
    try:
        info = FileVault(
            _resolve_path(ctx, vault_name, vault_file, config_dir)
        ).inspect()
    except (VaultProfileError, VaultError) as error:
        raise _error(error) from None
    click.echo(f"Format: {info.format}")
    click.echo(f"Entries: {info.entry_count}")
    click.echo(f"KDF: {info.kdf_name}")
    click.echo(f"Operations limit: {info.opslimit}")
    click.echo(f"Memory limit: {info.memlimit_bytes}")


@secret_cli.command("passwd")
@_vault_options
@_new_passphrase_policy_option
@click.pass_context
def change_vault_passphrase(
    ctx: click.Context,
    vault_name: str | None,
    vault_file: Path | None,
    config_dir: Path | None,
    min_passphrase_length: int,
) -> None:
    """Change the encrypted vault passphrase."""
    try:
        path = _resolve_path(ctx, vault_name, vault_file, config_dir)
        vault = _file_vault_with_passphrase_policy(path, min_passphrase_length)
        vault.change_passphrase(_prompt_passphrase(), _prompt_passphrase(confirm=True))
    except (VaultProfileError, VaultError) as error:
        raise _error(error) from None
    click.echo("Vault passphrase changed.")
