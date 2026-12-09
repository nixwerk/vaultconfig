---
schema_version: 4
id: content-0009
kind: content
type: section
section: architecture_decisions
title: Architecture Decisions
order: 90
status: accepted
version: 5
body_format: markdown
source_refs:
  - vaultconfig/formats/ini_format.py
  - vaultconfig/formats/toml_format.py
  - vaultconfig/formats/yaml_format.py
  - vaultconfig/config.py
  - vaultconfig/crypt.py
  - vaultconfig/secrets/api.py
  - vaultconfig/secrets/encrypted_file.py
  - vaultconfig/vault_profiles.py
  - vaultconfig/agent/runtime.py
  - vaultconfig/agent/server.py
  - vaultconfig/secret_cli.py
  - vaultconfig/secret_fd_exec.py
  - vaultconfig_synology_secret_agent_plan.md
  - plan.md
---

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
