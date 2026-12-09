---
title: "Architecture Documentation"
version: 3
generator: "archledger 0.4.1.dev1+g67b8cac44.d19800101"
arc42_template_version: "9.0-EN"
---

# Architecture Documentation

Generated from archledger records. Do not edit this generated file directly.

# Introduction and Goals

VaultConfig is a Python library and local CLI for managing named application
configurations, validating their contents, and optionally encrypting configuration files
at rest. It also provides a separate Python API for storing individual named secrets
without embedding them in application configuration.

Application developers use the Python API to load validated settings and retrieve
secrets. Operators use the CLI to inspect, modify, encrypt, and export configuration or
supply it to a child process. Maintainers need changes to preserve compatibility with
existing configuration files and keep optional integrations isolated.

The optional CLI also provides a per-user POSIX agent for FileVault sessions and a
`secret run` process runner. The agent starts locked, accepts manual unlocks, and serves
requests over a private Unix socket. These additions do not alter the V2 FileVault
format or provide passphrase recovery.

## Requirements Overview

<!-- archledger: no accepted records for this section yet -->

## Quality Goals

<!-- archledger: no accepted records for this section yet -->

## Stakeholders

<!-- archledger: no accepted records for this section yet -->

# Architecture Constraints

- The package supports Python 3.10 and later. TOML and INI are available in the core
  install. YAML requires the `yaml` extra.
- A `ConfigManager` uses one format per instance. The config name is the file stem, and
  the format handler supplies the allowed extensions. JSON is supported by shared
  mapping I/O, not as a managed configuration format.
- V1 configuration files and V2 secret vaults have separate wire formats. Neither
  implementation automatically migrates data to the other.
- The optional local agent is POSIX-only and uses a private Unix-domain socket. It has
  no TCP or HTTP listener, starts locked, and never persists a vault passphrase.
- Agent access is scoped to the current OS user, not to an individual process or secret.
- `secret run` resolves all secrets before spawning, uses no shell, and does not
  substitute secret values into argv. Injection through environment, stdin, descriptors,
  and optional runtime files has explicit disclosure and cleanup boundaries.
- Volatile-runtime enforcement accepts only Linux `tmpfs` or `ramfs` verified through
  mount information. The system does not promise secure file deletion or memory erasure.

<!-- archledger: no accepted records for this section yet -->

# Context and Scope

VaultConfig runs in the calling application or CLI process. It manages local files and
delegates keyring operations to a supported OS backend. It does not provide remote
synchronization, shared access policy, or credential recovery.

The optional POSIX local agent adds a per-user process that keeps unlocked FileVault
sessions and serves bounded requests over a private Unix-domain socket. It starts locked
and requires an explicit manual unlock. Separate OS accounts remain the intended
isolation boundary between backup automation and unrelated workloads.

## Business Context

<!-- archledger: no accepted records for this section yet -->

## Technical Context

<!-- archledger: no accepted records for this section yet -->

# Solution Strategy

The configuration path normalizes format-specific input to Python mappings, optionally
validates those mappings against a schema, and serializes them independently of
encryption. The secret-storage path instead exposes a small `SecretStore` protocol for
named strings. This keeps callers independent of the selected secret backend without
coupling secret storage to configuration parsing.

The CLI keeps named vault profiles as metadata separate from V2 vault contents. The
optional local agent exposes manual-unlock sessions only to same-user Unix-socket
clients. A process runner resolves every requested value before starting a child and
uses only explicitly requested environment, stdin, descriptor, or runtime-file
injection. Runtime files are opt-in and volatile-storage enforcement fails closed.

## Strategy Items

<!-- archledger: no accepted records for this section yet -->

# Building Block View

| Component                           | Responsibility                                                                                                                                                 |
| ----------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `vaultconfig.cli`                   | Click entry point for configuration management, import and export, encryption, and process launch.                                                             |
| `ConfigManager` and `ConfigEntry`   | Resolve and persist named files, cache loaded entries, and read values by dotted path.                                                                         |
| `formats` and `io`                  | Adapt TOML, INI, and optional YAML to mappings. Shared I/O handles JSON as well.                                                                               |
| `schema`                            | Wrap Pydantic validation and identify sensitive paths, including nested fields.                                                                                |
| `crypt` and `obscure`               | Encrypt complete configuration byte streams or reversibly conceal selected string values, respectively.                                                        |
| `env_export`                        | Flatten and filter configuration values and format them for shell export or use in a child process.                                                            |
| `secrets`                           | Define `SecretStore`, implement `FileVault` and `KeyringVault`, and keep envelope parsing, cryptography, and filesystem handling separate from the public API. |
| `vaultconfig.vault_profiles`        | Load and validate metadata-only vault profiles and resolve explicit paths before named profiles.                                                               |
| `vaultconfig.secret_cli`            | Implement secret operations and resolve all `secret run` inputs before child creation.                                                                         |
| `vaultconfig.agent_cli` and `agent` | Manage agent lifecycle and the bounded same-user Unix-socket client/server for in-memory FileVault sessions.                                                   |
| `vaultconfig.secret_fd_exec`        | Map inherited anonymous descriptors to requested child descriptors without shell execution.                                                                    |

<!-- archledger: no accepted records for this section yet -->

# Runtime View

1. **Load a configuration.** `ConfigManager` resolves the configured name and extension,
   reads the bytes, decrypts V1 data if present, parses with the selected format
   handler, and validates with the optional schema before caching a `ConfigEntry`.
2. **Save a configuration.** The manager validates the mapping, obscures schema-marked
   strings when requested, serializes the result, and encrypts it if a password is
   configured. It writes a temporary file beside the destination and replaces the
   destination atomically.
3. **Update a file vault.** The caller supplies the passphrase to `FileVault.open()`. A
   modifying operation checks under the vault lock that the file still matches the
   unlocked session's snapshot, writes a new encrypted envelope by atomic replacement,
   and rejects stale sessions. Leaving the context closes the session.
4. **Unlock an agent session.** The POSIX agent starts locked. An operator enters a
   passphrase manually; the agent keeps the open session in memory and expires it only
   when a configured TTL elapses or an explicit lock, stop, or process exit occurs.
5. **Run with secrets.** The CLI resolves every requested name before starting the
   child, then injects only requested channels. Environment variables, stdin, anonymous
   descriptors, and optional runtime files are supported without shell or argv
   substitution. The runner forwards common signals and propagates child status.

<!-- archledger: no accepted records for this section yet -->

# Deployment View

Install `vaultconfig` into the application environment. The same package exposes the
`vaultconfig` console script. No database or server deployment is required.

- **Configuration files:** The CLI chooses an explicit directory first, then
  `VAULTCONFIG_DIR`, then the platform default. Defaults use `APPDATA` on Windows or
  `XDG_CONFIG_HOME` on other platforms when set, with home-directory fallbacks. Python
  callers pass the directory directly to `ConfigManager`.
- **File vault:** The application chooses a writable, protected directory. The backend
  checks ownership and permissions on POSIX. On Windows, the deployment must supply
  appropriate access controls.
- **OS keyring:** Install the `keyring` extra and provide a supported native backend in
  the current user session. An unavailable or unsupported backend fails rather than
  falling back to plaintext.
- **Local agent:** The optional POSIX process uses a private owner-only runtime
  directory and Unix socket. `VAULTCONFIG_RUNTIME_DIR` can select an explicit location;
  otherwise the agent uses `XDG_RUNTIME_DIR` or a per-user system temporary directory.
  Start tasks may launch it locked, but unlock remains a manual operator action.
- **Synology DSM:** Run backup agent and jobs as a dedicated OS account, separate from
  coding tools. DSM Task Scheduler can start the agent at boot while locked; scheduled
  reads use `--agent-required` and fail closed until manual unlock.

<!-- archledger: no accepted records for this section yet -->

# Cross-cutting Concepts

| Protection                  | Scope and boundary                                                                                                                                                                               |
| --------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Obscuring                   | Reversible concealment of selected strings. It is not encryption and does not provide protection at rest.                                                                                        |
| V1 configuration encryption | PBKDF2-HMAC-SHA256 and NaCl SecretBox protect a complete configuration byte stream. The configuration format is parsed only after decryption.                                                    |
| V2 file vault               | Argon2id and NaCl SecretBox protect named secret entries. The envelope validates size and KDF bounds before deriving the key. Public metadata includes the entry count, not the names or values. |
| OS keyring                  | `KeyringVault` delegates storage and access control to the selected native backend. It does not use the V2 envelope.                                                                             |
| Local agent                 | A private same-user Unix socket serves manually unlocked sessions. The boundary is the OS account, not a process or secret; the agent has no TCP/HTTP listener or automatic unlock.              |
| Process runner              | Secret values are deliberately disclosed to requested child channels. Environment values may be visible to descendants; runtime files are unlinked but not securely erased.                      |

Configuration exceptions distinguish format, validation, lookup, and encryption
failures. Secret-store exceptions distinguish absence from backend failure: a missing
value returns `None`, while an unavailable keyring raises `SecretStoreUnavailableError`.

The agent rejects unavailable or locked sessions without prompting or falling back to
direct FileVault access in agent-required mode. Locking the agent cannot revoke values
already delivered to a child. Python strings and prior copies are not guaranteed to be
zeroized, and unlinking runtime files is not secure deletion. Volatile-runtime
requirements are verified only against Linux `tmpfs` or `ramfs` mount information.

<!-- archledger: no accepted records for this section yet -->

# Architecture Decisions

These decisions describe the current implementation:

| Decision                                                         | Consequence                                                                                                                                          |
| ---------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------- |
| Keep format handling behind adapters.                            | The manager can share validation and encryption across formats. Supported types and round-trip behavior still depend on the selected adapter.        |
| Keep V1 encrypted configuration separate from V2 secret storage. | Existing configurations remain readable. Moving credentials into a secret vault requires an explicit application or operator workflow.               |
| Update local files through atomic replacement.                   | Each replacement is atomic. Multi-file configuration updates use backups and best-effort rollback rather than a single atomic directory transaction. |
| Keep vault profiles metadata-only.                               | Profiles identify backend and path but contain no passphrases or secret values; explicit paths take precedence.                                      |
| Use a locked, per-user POSIX agent.                              | Manual unlock avoids persistent credentials. A private Unix socket and same-user checks provide local process access, not per-secret ACLs.           |
| Resolve all runner secrets before spawning.                      | Missing values prevent child creation. Injection is explicit and avoids shell execution and secret argv substitution.                                |
| Keep runtime files opt-in and fail closed on volatility checks.  | Path-only consumers can receive a mode-`0600` temporary file; volatile enforcement accepts verified Linux `tmpfs` or `ramfs` only.                   |

<!-- archledger: no accepted records for this section yet -->

# Quality Requirements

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

## Quality Requirements Overview

<!-- archledger: no accepted records for this section yet -->

## Quality Scenarios

<!-- archledger: no accepted records for this section yet -->

# Risks and Technical Debt

- **Runtime exposure:** Decrypted values exist in the calling process. Closing a
  file-vault session clears its mapping but cannot guarantee wiping Python strings or
  copies. Treat rendered output and child-process environments as disclosures when they
  include sensitive values.
- **Recovery:** A lost file-vault passphrase cannot be reset. Keep a protected encrypted
  backup and retain the passphrase under separate controls. Keyring availability and
  recovery depend on the OS backend.
- **Multi-file scope:** Manager-level encryption changes act on loaded entries.
  Auto-loading logs individual failures and can leave entries unloaded. Verify the
  expected file set and encryption status before and after a bulk change.
- **Agent trust boundary:** Same-user processes may be able to access the private agent
  socket or inspect its memory subject to OS controls. Use separate OS accounts for
  backup credentials and coding workloads. A child already given a secret may retain it
  after the agent is locked.
- **Runner disclosures:** Environment, stdout, stdin, descriptors, and runtime-file
  contents are visible to the receiving process. Downstream software may log or transmit
  them. VaultConfig does not use shell execution or secret argv substitution.
- **Deletion and memory:** Runtime files are unlinked after child termination, but
  unlinking is not secure deletion. Python cannot guarantee secure memory erasure.
- **Platform deployment:** The local agent and verified volatile-runtime policy are
  POSIX/Linux-specific. Synology DSM behavior must be confirmed on the target device;
  documentation provides a manual smoke checklist rather than claiming hardware tests.

## Risk Overview

<!-- archledger: no accepted records for this section yet -->

# Glossary

| Term                | Meaning                                                                                             |
| ------------------- | --------------------------------------------------------------------------------------------------- |
| Config entry        | A named configuration mapping held by `ConfigManager`.                                              |
| Sensitive path      | A schema-derived dotted path that identifies a value for optional obscuring.                        |
| Secret store        | A backend that reads, writes, and deletes opaque string values by name.                             |
| Envelope            | The versioned on-disk representation of a V2 file vault, containing metadata and ciphertext.        |
| Vault profile       | Non-secret metadata naming a backend and path for a vault.                                          |
| Local agent         | A locked-on-start POSIX process that serves unlocked FileVault sessions over a private Unix socket. |
| Agent-required      | A CLI mode that uses only the local agent and fails without prompting or direct-vault fallback.     |
| Runtime secret file | An opt-in random owner-only file that temporarily carries a secret to a path-only child program.    |

<!-- archledger: no accepted records for this section yet -->
