"""Bounded JSON framing and strict request validation for the local agent."""

from __future__ import annotations

import json
import socket
import struct
from typing import NoReturn

PROTOCOL_VERSION = 1
MAX_REQUEST_FRAME_SIZE = 64 * 1024
MAX_RESPONSE_FRAME_SIZE = 16 * 1024 * 1024
MAX_PROFILE_NAME_LENGTH = 64
MAX_SECRET_NAME_LENGTH = 1024
MAX_PASSPHRASE_BYTES = 4096
MAX_TTL_SECONDS = 2**31 - 1
_HEADER = struct.Struct("!I")


class AgentProtocolError(Exception):
    """Raised when an agent message is malformed or cannot be transported."""


class _MalformedJSON(ValueError):
    pass


def _unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise _MalformedJSON
        result[key] = value
    return result


def _reject_constant(_: str) -> NoReturn:
    raise _MalformedJSON


def encode_frame(
    message: dict[str, object],
    *,
    max_frame_size: int = MAX_REQUEST_FRAME_SIZE,
) -> bytes:
    """Encode one bounded length-prefixed JSON object."""
    if not isinstance(message, dict):
        raise AgentProtocolError("agent message must be an object")
    try:
        payload = json.dumps(
            message,
            ensure_ascii=False,
            allow_nan=False,
            separators=(",", ":"),
        ).encode("utf-8")
    except (TypeError, ValueError, UnicodeEncodeError, RecursionError):
        raise AgentProtocolError("agent message is invalid") from None
    if not payload or len(payload) > max_frame_size:
        raise AgentProtocolError("agent message exceeds the frame limit")
    return _HEADER.pack(len(payload)) + payload


def decode_message(
    payload: bytes,
    *,
    max_frame_size: int = MAX_REQUEST_FRAME_SIZE,
) -> dict[str, object]:
    """Decode one JSON object with duplicate keys and non-finite numbers rejected."""
    if not isinstance(payload, bytes) or not payload or len(payload) > max_frame_size:
        raise AgentProtocolError("agent message exceeds the frame limit")
    try:
        value = json.loads(
            payload.decode("utf-8"),
            object_pairs_hook=_unique_object,
            parse_constant=_reject_constant,
        )
    except (UnicodeDecodeError, ValueError, RecursionError):
        raise AgentProtocolError("agent message is malformed") from None
    if not isinstance(value, dict):
        raise AgentProtocolError("agent message must be an object")
    return value


def validate_request(message: dict[str, object]) -> dict[str, object]:
    """Validate the versioned request envelope and operation-specific fields."""
    if (
        type(message.get("version")) is not int
        or message["version"] != PROTOCOL_VERSION
    ):
        raise AgentProtocolError("unsupported agent protocol version")
    operation = message.get("op")
    required_fields: dict[str, set[str]] = {
        "status": {"version", "op"},
        "stop": {"version", "op"},
        "unlock": {"version", "op", "vault", "passphrase", "ttl_seconds"},
        "lock": {"version", "op"},
        "get": {"version", "op", "vault", "name"},
    }
    if not isinstance(operation, str) or operation not in required_fields:
        raise AgentProtocolError("unknown agent operation")
    fields = set(message)
    expected_fields = required_fields[operation]
    if operation == "lock":
        if fields not in (expected_fields, expected_fields | {"vault"}):
            raise AgentProtocolError("agent request fields are invalid")
    elif fields != expected_fields:
        raise AgentProtocolError("agent request fields are invalid")

    if operation in {"unlock", "get"} or (operation == "lock" and "vault" in message):
        _require_text(message, "vault", MAX_PROFILE_NAME_LENGTH)
    if operation == "get":
        _require_text(message, "name", MAX_SECRET_NAME_LENGTH)
    if operation == "unlock":
        passphrase = message["passphrase"]
        if not isinstance(passphrase, str):
            raise AgentProtocolError("agent unlock request is invalid")
        try:
            passphrase_size = len(passphrase.encode("utf-8"))
        except UnicodeEncodeError:
            raise AgentProtocolError("agent unlock request is invalid") from None
        if passphrase_size > MAX_PASSPHRASE_BYTES:
            raise AgentProtocolError("agent unlock request is invalid")
        ttl_seconds = message["ttl_seconds"]
        if (
            type(ttl_seconds) is not int
            or ttl_seconds < 0
            or ttl_seconds > MAX_TTL_SECONDS
        ):
            raise AgentProtocolError("agent unlock request is invalid")
    return message


def _require_text(message: dict[str, object], field: str, max_length: int) -> str:
    value = message[field]
    if (
        not isinstance(value, str)
        or not value
        or len(value) > max_length
        or "\0" in value
    ):
        raise AgentProtocolError("agent request fields are invalid")
    return value


def _receive_exact(sock: socket.socket, length: int) -> bytes:
    chunks: list[bytes] = []
    remaining = length
    try:
        while remaining:
            chunk = sock.recv(remaining)
            if not chunk:
                raise AgentProtocolError("agent protocol frame is incomplete")
            chunks.append(chunk)
            remaining -= len(chunk)
    except OSError:
        raise AgentProtocolError("agent protocol transport failed") from None
    return b"".join(chunks)


def read_frame(
    sock: socket.socket,
    *,
    max_frame_size: int = MAX_REQUEST_FRAME_SIZE,
) -> dict[str, object]:
    """Receive and decode one bounded frame from a connected socket."""
    header = _receive_exact(sock, _HEADER.size)
    (size,) = _HEADER.unpack(header)
    if not 0 < size <= max_frame_size:
        raise AgentProtocolError("agent frame length is invalid")
    return decode_message(_receive_exact(sock, size), max_frame_size=max_frame_size)


def send_frame(
    sock: socket.socket,
    message: dict[str, object],
    *,
    max_frame_size: int = MAX_REQUEST_FRAME_SIZE,
) -> None:
    """Send one bounded frame without exposing transport exception details."""
    frame = encode_frame(message, max_frame_size=max_frame_size)
    try:
        sock.sendall(frame)
    except OSError:
        raise AgentProtocolError("agent protocol transport failed") from None
