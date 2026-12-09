---
schema_version: 4
id: content-0012
kind: content
type: section
section: glossary
title: Glossary
order: 120
status: accepted
version: 4
body_format: markdown
source_refs:
  - vaultconfig/config.py
  - vaultconfig/schema.py
  - vaultconfig/secrets/api.py
  - vaultconfig/secrets/envelope.py
  - vaultconfig/vault_profiles.py
  - vaultconfig/agent/runtime.py
  - vaultconfig/secret_cli.py
---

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
