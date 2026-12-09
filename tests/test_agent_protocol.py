from __future__ import annotations

import socket
import struct
from collections.abc import Iterator
from contextlib import contextmanager

import pytest

from vaultconfig.agent.protocol import (
    MAX_PASSPHRASE_BYTES,
    MAX_PROFILE_NAME_LENGTH,
    MAX_REQUEST_FRAME_SIZE,
    MAX_RESPONSE_FRAME_SIZE,
    MAX_SECRET_NAME_LENGTH,
    AgentProtocolError,
    decode_message,
    encode_frame,
    read_frame,
    send_frame,
    validate_request,
)


@contextmanager
def _socket_pair() -> Iterator[tuple[socket.socket, socket.socket]]:
    client, server = socket.socketpair()
    try:
        yield client, server
    finally:
        client.close()
        server.close()


def _status_request() -> dict[str, object]:
    return {"version": 1, "op": "status"}


def test_frame_roundtrip_and_request_validation() -> None:
    request = _status_request()
    frame = encode_frame(request)

    assert struct.unpack("!I", frame[:4])[0] == len(frame) - 4
    assert decode_message(frame[4:]) == request
    assert validate_request(request) == request

    with _socket_pair() as (client, server):
        send_frame(client, request)
        assert read_frame(server) == request


def test_protocol_allows_only_versioned_known_request_shapes() -> None:
    requests = [
        {"version": 1, "op": "stop"},
        {
            "version": 1,
            "op": "unlock",
            "vault": "backup",
            "passphrase": "not logged",
            "ttl_seconds": 0,
        },
        {"version": 1, "op": "lock", "vault": "backup"},
        {"version": 1, "op": "lock"},
        {"version": 1, "op": "get", "vault": "backup", "name": "imap/personal"},
    ]

    for request in requests:
        assert validate_request(request) is request


@pytest.mark.parametrize(
    "request_message",
    [
        {"version": True, "op": "status"},
        {"version": 2, "op": "status"},
        {"version": 1, "op": "unknown"},
        {"version": 1, "op": "status", "extra": "field"},
        {"version": 1, "op": "get", "vault": "backup"},
        {"version": 1, "op": "lock", "vault": ""},
        {"version": 1, "op": "get", "vault": "backup", "name": "x\0y"},
        {
            "version": 1,
            "op": "unlock",
            "vault": "backup",
            "passphrase": 7,
            "ttl_seconds": 0,
        },
        {
            "version": 1,
            "op": "unlock",
            "vault": "backup",
            "passphrase": "passphrase",
            "ttl_seconds": True,
        },
        {
            "version": 1,
            "op": "unlock",
            "vault": "backup",
            "passphrase": "passphrase",
            "ttl_seconds": -1,
        },
    ],
)
def test_request_validation_rejects_bad_version_fields_and_values(
    request_message: dict[str, object],
) -> None:
    with pytest.raises(AgentProtocolError):
        validate_request(request_message)


def test_request_validation_bounds_profile_name_secret_name_and_passphrase() -> None:
    with pytest.raises(AgentProtocolError):
        validate_request(
            {
                "version": 1,
                "op": "lock",
                "vault": "v" * (MAX_PROFILE_NAME_LENGTH + 1),
            }
        )
    with pytest.raises(AgentProtocolError):
        validate_request(
            {
                "version": 1,
                "op": "get",
                "vault": "backup",
                "name": "n" * (MAX_SECRET_NAME_LENGTH + 1),
            }
        )
    with pytest.raises(AgentProtocolError):
        validate_request(
            {
                "version": 1,
                "op": "unlock",
                "vault": "backup",
                "passphrase": "p" * (MAX_PASSPHRASE_BYTES + 1),
                "ttl_seconds": 0,
            }
        )


def test_decoder_rejects_duplicate_keys_invalid_json_non_objects_and_oversize() -> None:
    malformed = [
        b'{"version":1,"version":1,"op":"status"}',
        b'{"version":NaN,"op":"status"}',
        b"\xff",
        b"[]",
    ]
    for payload in malformed:
        with pytest.raises(AgentProtocolError):
            decode_message(payload)

    with pytest.raises(AgentProtocolError):
        decode_message(b"x" * (MAX_REQUEST_FRAME_SIZE + 1))
    with pytest.raises(AgentProtocolError):
        encode_frame({"payload": "x" * MAX_REQUEST_FRAME_SIZE})


def test_response_frames_allow_larger_payloads_with_separate_limit() -> None:
    response = {"secret": "x" * 70_000}
    frame = encode_frame(response, max_frame_size=MAX_RESPONSE_FRAME_SIZE)

    assert len(frame) - 4 > MAX_REQUEST_FRAME_SIZE
    assert decode_message(frame[4:], max_frame_size=MAX_RESPONSE_FRAME_SIZE) == response

    with _socket_pair() as (client, server):
        send_frame(client, response, max_frame_size=MAX_RESPONSE_FRAME_SIZE)
        assert read_frame(server, max_frame_size=MAX_RESPONSE_FRAME_SIZE) == response


def test_response_frames_reject_oversized_payloads() -> None:
    response = {"secret": "x" * MAX_RESPONSE_FRAME_SIZE}
    with pytest.raises(AgentProtocolError):
        encode_frame(response, max_frame_size=MAX_RESPONSE_FRAME_SIZE)

    with _socket_pair() as (client, server):
        client.sendall(struct.pack("!I", MAX_RESPONSE_FRAME_SIZE + 1))
        with pytest.raises(AgentProtocolError):
            read_frame(server, max_frame_size=MAX_RESPONSE_FRAME_SIZE)


def test_reader_rejects_zero_or_oversized_frame_before_payload() -> None:
    for length in (0, MAX_REQUEST_FRAME_SIZE + 1):
        with _socket_pair() as (client, server):
            client.sendall(struct.pack("!I", length))
            with pytest.raises(AgentProtocolError):
                read_frame(server)


def test_reader_rejects_truncated_frame_without_exposing_payload() -> None:
    with _socket_pair() as (client, server):
        client.sendall(struct.pack("!I", 20) + b"private payload")
        client.shutdown(socket.SHUT_WR)
        with pytest.raises(AgentProtocolError) as error:
            read_frame(server)

    assert "private payload" not in str(error.value)


def test_request_errors_do_not_echo_secret_payloads() -> None:
    secret = "never-display-this-passphrase"
    with pytest.raises(AgentProtocolError) as error:
        validate_request(
            {
                "version": 1,
                "op": "unlock",
                "vault": "backup",
                "passphrase": secret * 1000,
                "ttl_seconds": 0,
            }
        )

    assert secret not in str(error.value)
