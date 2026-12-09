"""Click commands for the per-user local secret agent."""

from __future__ import annotations

import math
import os
import re
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

import click

from vaultconfig.agent.client import AgentClient
from vaultconfig.agent.errors import (
    AgentError,
    AgentPermissionError,
    AgentResponseError,
    AgentUnavailableError,
)
from vaultconfig.agent.protocol import MAX_TTL_SECONDS
from vaultconfig.agent.runtime import (
    SOCKET_NAME,
    RuntimeDirectoryUnsafeError,
    resolve_runtime_directory,
)
from vaultconfig.vault_profiles import default_profiles_path

_TTL_PATTERN = re.compile(r"([0-9]+)([smhd]?)\Z")
_BACKGROUND_START_TIMEOUT = 5.0


@click.group(name="agent")
def agent_cli() -> None:
    """Manage the per-user locked-on-start secret agent."""


def _client(runtime_dir: Path | None) -> AgentClient:
    try:
        return AgentClient(runtime_dir)
    except RuntimeDirectoryUnsafeError:
        try:
            resolved = resolve_runtime_directory(runtime_dir)
        except RuntimeDirectoryUnsafeError:
            raise AgentPermissionError("agent runtime directory is unsafe") from None
        if not resolved.exists() and not resolved.is_symlink():
            raise AgentUnavailableError("local secret agent is unavailable") from None
        raise AgentPermissionError("agent runtime directory is unsafe") from None


def _click_agent_error(error: Exception) -> click.ClickException:
    if isinstance(error, AgentError):
        return click.ClickException(str(error))
    if isinstance(error, RuntimeDirectoryUnsafeError):
        return click.ClickException("agent runtime directory is unsafe")
    return click.ClickException("agent operation failed")


def _parse_ttl(value: str) -> int:
    match = _TTL_PATTERN.fullmatch(value.lower())
    if match is None:
        raise click.BadParameter("use 0 or a duration such as 8h")
    amount = int(match.group(1))
    multiplier = {"": 1, "s": 1, "m": 60, "h": 3600, "d": 86400}[match.group(2)]
    seconds = amount * multiplier
    if seconds > MAX_TTL_SECONDS:
        raise click.BadParameter("TTL exceeds the supported maximum")
    return seconds


def _status_vaults(response: dict[str, object]) -> list[dict[str, object]]:
    vaults = response.get("vaults")
    if not isinstance(vaults, list) or any(
        not isinstance(vault, dict) for vault in vaults
    ):
        raise AgentResponseError("agent returned an invalid status response")
    result: list[dict[str, object]] = []
    for vault in vaults:
        name = vault.get("name")
        state = vault.get("state")
        if (
            not isinstance(name, str)
            or not isinstance(state, str)
            or state not in {"locked", "unlocked"}
        ):
            raise AgentResponseError("agent returned an invalid status response")
        result.append(vault)
    return result


def _start_background(runtime_dir: Path, profiles_path: Path) -> None:
    try:
        process = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "vaultconfig.agent.worker",
                "--runtime-dir",
                str(runtime_dir),
                "--profiles-file",
                str(profiles_path),
            ],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            close_fds=True,
            start_new_session=True,
        )
    except OSError:
        raise click.ClickException("agent could not be started") from None

    socket_path = runtime_dir / SOCKET_NAME
    deadline = time.monotonic() + _BACKGROUND_START_TIMEOUT
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise click.ClickException("agent could not be started")
        if socket_path.exists():
            try:
                _client(runtime_dir).status()
            except AgentUnavailableError:
                pass
            except AgentResponseError:
                _stop_spawned_process(process)
                raise click.ClickException("agent failed its startup check") from None
            except AgentError as error:
                _stop_spawned_process(process)
                raise _click_agent_error(error) from None
            else:
                return
        time.sleep(0.05)

    _stop_spawned_process(process)
    raise click.ClickException("agent did not become ready")


def _stop_spawned_process(process: subprocess.Popen[bytes]) -> None:
    if process.poll() is not None:
        return
    process.terminate()
    try:
        process.wait(timeout=2)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()


@agent_cli.command("start")
@click.option("--background", is_flag=True, help="Run the agent in the background.")
@click.option("--foreground", is_flag=True, help="Run the agent in the foreground.")
@click.option("--runtime-dir", type=click.Path(path_type=Path), default=None)
@click.option("--config-dir", type=click.Path(path_type=Path), default=None)
def start_agent(
    background: bool,
    foreground: bool,
    runtime_dir: Path | None,
    config_dir: Path | None,
) -> None:
    """Start the agent locked, in the foreground by default."""
    if background and foreground:
        raise click.ClickException("choose either --background or --foreground")
    if os.name != "posix":
        raise click.ClickException("the secret agent requires POSIX")
    from vaultconfig.agent.server import AgentServer, AgentServerError

    try:
        runtime = resolve_runtime_directory(runtime_dir)
        profiles_path = default_profiles_path(config_dir)
        if runtime.exists() or runtime.is_symlink():
            try:
                _client(runtime).status()
            except AgentUnavailableError:
                pass
            except AgentResponseError:
                click.echo("Agent is already running.")
                return
            except AgentError as error:
                raise _click_agent_error(error) from None
            else:
                click.echo("Agent is already running.")
                return
        if background:
            _start_background(runtime, profiles_path)
            click.echo("Agent started locked.")
            return
        click.echo("Starting agent locked in the foreground.", err=True)
        AgentServer(runtime_dir=runtime, profiles_path=profiles_path).serve_forever()
    except (
        AgentError,
        AgentServerError,
        RuntimeDirectoryUnsafeError,
        OSError,
    ) as error:
        raise _click_agent_error(error) from None


@agent_cli.command("unlock")
@click.argument("vault")
@click.option(
    "--ttl",
    default="0",
    show_default=True,
    help="Lifetime, for example 8h or 0.",
)
@click.option("--runtime-dir", type=click.Path(path_type=Path), default=None)
def unlock_agent(vault: str, ttl: str, runtime_dir: Path | None) -> None:
    """Unlock one configured vault after prompting for its passphrase."""
    ttl_seconds = _parse_ttl(ttl)
    try:
        client = _client(runtime_dir)
        status = client.status()
        rows = _status_vaults(status)
        selected = next((row for row in rows if row["name"] == vault), None)
        if selected is None:
            raise click.ClickException("vault is not enabled for agent access")
        if selected["state"] == "unlocked":
            raise click.ClickException("vault is already unlocked")
        passphrase = click.prompt("Vault passphrase", hide_input=True, err=True)
        client.unlock(vault, passphrase, ttl_seconds)
    except click.ClickException:
        raise
    except (AgentError, RuntimeDirectoryUnsafeError) as error:
        raise _click_agent_error(error) from None
    click.echo("Vault unlocked.")


@agent_cli.command("lock")
@click.option("--runtime-dir", type=click.Path(path_type=Path), default=None)
def lock_agent(runtime_dir: Path | None) -> None:
    """Lock all vault sessions held by the agent."""
    try:
        _client(runtime_dir).lock()
    except (AgentError, RuntimeDirectoryUnsafeError) as error:
        raise _click_agent_error(error) from None
    click.echo("Agent locked.")


@agent_cli.command("status")
@click.option("--runtime-dir", type=click.Path(path_type=Path), default=None)
def status_agent(runtime_dir: Path | None) -> None:
    """Show agent and vault lock state without listing secret names."""
    try:
        response = _client(runtime_dir).status()
        vaults = _status_vaults(response)
    except AgentUnavailableError:
        click.echo("Agent: not running.")
        raise click.exceptions.Exit(1) from None
    except (AgentError, RuntimeDirectoryUnsafeError) as error:
        raise _click_agent_error(error) from None

    click.echo("Agent: running")
    if not vaults:
        click.echo("Vaults: none enabled for agent access")
    for vault in vaults:
        click.echo(f"Vault: {vault['name']}")
        click.echo(f"State: {vault['state']}")
        unlocked_since = vault.get("unlocked_since")
        if isinstance(unlocked_since, int | float):
            timestamp = datetime.fromtimestamp(unlocked_since).astimezone()
            click.echo(f"Unlocked since: {timestamp.isoformat(timespec='seconds')}")
        ttl_remaining = vault.get("ttl_remaining")
        if isinstance(ttl_remaining, int | float):
            click.echo(f"TTL: {math.ceil(ttl_remaining)}s remaining")
        elif vault["state"] == "unlocked":
            click.echo("TTL: none")


@agent_cli.command("stop")
@click.option("--runtime-dir", type=click.Path(path_type=Path), default=None)
def stop_agent(runtime_dir: Path | None) -> None:
    """Lock all sessions and stop the local agent."""
    try:
        client = _client(runtime_dir)
        client.stop()
        deadline = time.monotonic() + _BACKGROUND_START_TIMEOUT
        while client.socket_path.exists() and time.monotonic() < deadline:
            time.sleep(0.05)
        if client.socket_path.exists():
            raise click.ClickException("agent did not stop")
    except AgentUnavailableError:
        click.echo("Agent: not running.")
        raise click.exceptions.Exit(1) from None
    except (AgentError, RuntimeDirectoryUnsafeError) as error:
        raise _click_agent_error(error) from None
    click.echo("Agent stopped and locked.")
