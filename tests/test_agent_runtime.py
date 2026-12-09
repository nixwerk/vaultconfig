from __future__ import annotations

import os
import stat
from pathlib import Path

import pytest

from vaultconfig.agent.runtime import (
    RuntimeDirectoryUnsafeError,
    agent_socket_path,
    ensure_runtime_directory,
    validate_runtime_directory,
)


@pytest.mark.skipif(os.name != "posix", reason="the agent requires POSIX permissions")
def test_runtime_directory_is_created_with_owner_only_permissions(
    tmp_path: Path,
) -> None:
    runtime = ensure_runtime_directory(tmp_path / "agent-runtime")

    assert runtime.is_dir()
    assert stat.S_IMODE(runtime.stat().st_mode) == 0o700
    assert agent_socket_path(runtime) == runtime / "agent.sock"


@pytest.mark.skipif(os.name != "posix", reason="the agent requires POSIX permissions")
def test_existing_runtime_directory_with_broad_permissions_is_rejected(
    tmp_path: Path,
) -> None:
    runtime = tmp_path / "agent-runtime"
    runtime.mkdir(mode=0o755)
    runtime.chmod(0o755)

    with pytest.raises(RuntimeDirectoryUnsafeError):
        ensure_runtime_directory(runtime)

    assert stat.S_IMODE(runtime.stat().st_mode) == 0o755


@pytest.mark.skipif(os.name != "posix", reason="the agent requires POSIX permissions")
def test_runtime_path_rejects_symlink_components(tmp_path: Path) -> None:
    actual = tmp_path / "actual"
    actual.mkdir(mode=0o700)
    link = tmp_path / "runtime-link"
    link.symlink_to(actual, target_is_directory=True)

    with pytest.raises(RuntimeDirectoryUnsafeError):
        ensure_runtime_directory(link)


@pytest.mark.skipif(os.name != "posix", reason="the agent requires POSIX permissions")
def test_runtime_path_rejects_shared_writable_parent(tmp_path: Path) -> None:
    parent = tmp_path / "shared"
    parent.mkdir(mode=0o700)
    parent.chmod(0o777)
    runtime = parent / "agent-runtime"
    try:
        runtime.mkdir(mode=0o700)
        with pytest.raises(RuntimeDirectoryUnsafeError):
            validate_runtime_directory(runtime)
    finally:
        parent.chmod(0o700)
