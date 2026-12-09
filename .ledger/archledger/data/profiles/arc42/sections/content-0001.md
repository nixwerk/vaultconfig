---
schema_version: 4
id: content-0001
kind: content
type: section
section: introduction_and_goals
title: Introduction and Goals
order: 10
status: accepted
version: 5
body_format: markdown
source_refs:
  - vaultconfig/__init__.py
  - vaultconfig/config.py
  - vaultconfig/secrets/api.py
  - vaultconfig/secret_cli.py
  - vaultconfig/agent_cli.py
  - vaultconfig/agent/server.py
  - vaultconfig/vault_profiles.py
  - README.md
  - docs/cli.md
  - vaultconfig_synology_secret_agent_plan.md
---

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
