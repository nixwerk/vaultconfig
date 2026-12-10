from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol, runtime_checkable


@dataclass(frozen=True, slots=True)
class SecretBackendInfo:
    """Availability and backend identification returned by a secret-store probe."""

    kind: str
    available: bool
    backend: str | None = None
    reason: str | None = None


@dataclass(frozen=True, slots=True)
class FileVaultInfo:
    """Public vault format, entry count and KDF metadata, without secrets."""

    format: str
    entry_count: int
    kdf_name: str
    opslimit: int
    memlimit_bytes: int


@runtime_checkable
class SecretStore(Protocol):
    """Protocol for retrieving, replacing and deleting named string secrets."""

    def get_secret(self, name: str) -> str | None: ...

    def set_secret(self, name: str, value: str) -> None: ...

    def delete_secret(self, name: str) -> bool: ...


@runtime_checkable
class CreateOnlySecretStore(SecretStore, Protocol):
    """Secret store supporting creation that refuses an existing name."""

    def create_secret(self, name: str, value: str) -> None: ...


@runtime_checkable
class ListableSecretStore(SecretStore, Protocol):
    """Secret store supporting enumeration of names without values."""

    def list_secrets(self) -> list[str]: ...
