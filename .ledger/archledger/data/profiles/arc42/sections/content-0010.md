---
schema_version: 4
id: content-0010
kind: content
type: section
section: quality_requirements
title: Quality Requirements
order: 100
status: accepted
version: 5
body_format: markdown
source_refs:
  - tests/test_config.py
  - tests/test_crypt.py
  - tests/test_formats.py
  - tests/test_secrets_envelope.py
  - tests/test_secrets_file.py
  - tests/test_secrets_keyring.py
  - tests/test_cli.py
  - tests/test_io.py
  - tests/test_vault_profiles.py
  - tests/test_agent_cli.py
  - tests/test_agent_protocol.py
  - tests/test_agent_required.py
  - tests/test_agent_runtime.py
  - tests/test_agent_server.py
  - tests/test_secret_cli.py
  - tests/test_secret_run.py
  - .github/workflows/tests.yml
  - .github/workflows/pre-commit.yml
  - .pre-commit-config.yaml
---

The test suite exercises configuration and format behavior, V1 encryption, strict V2
envelope parsing, file-vault persistence, keyring backend selection, and the optional
local agent and process runner. CI runs the suite on Linux, Windows, and macOS across
Python 3.10 through 3.14. Agent behavior is POSIX-specific.

| Scenario                                                           | Expected result                                                                                                         |
| ------------------------------------------------------------------ | ----------------------------------------------------------------------------------------------------------------------- |
| A caller reloads an existing V1 file with the correct password.    | The manager returns the parsed configuration without converting its encryption format.                                  |
| Two unlocked file-vault sessions attempt to modify the same vault. | Once one session writes an update, the stale session raises `VaultConflictError` rather than overwriting it.            |
| The OS keyring is unavailable or unsupported.                      | The operation raises `SecretStoreUnavailableError` rather than reporting a missing secret or falling back to plaintext. |
| The agent starts or restarts.                                      | It remains locked until a manual unlock succeeds.                                                                       |
| Agent-required retrieval targets a locked or unavailable agent.    | The command fails without prompting or opening FileVault directly.                                                      |
| A requested runner secret is absent.                               | The runner fails before creating a child process.                                                                       |
| A child exits or receives a forwarded signal.                      | The runner propagates its exit status and cleans runtime files after termination.                                       |
| Volatile runtime is required on an unverified filesystem.          | The runner refuses before resolving secrets or creating the child.                                                      |
