---
schema_version: 4
id: content-0003
kind: content
type: section
section: context_and_scope
title: Context and Scope
order: 30
status: accepted
version: 4
body_format: markdown
source_refs:
  - vaultconfig/cli.py
  - vaultconfig/config.py
  - vaultconfig/secrets/keyring_store.py
  - vaultconfig/agent/server.py
  - vaultconfig/agent/client.py
  - vaultconfig/secret_cli.py
  - vaultconfig/agent_cli.py
---

VaultConfig runs in the calling application or CLI process. It manages local files and
delegates keyring operations to a supported OS backend. It does not provide remote
synchronization, shared access policy, or credential recovery.

The optional POSIX local agent adds a per-user process that keeps unlocked FileVault
sessions and serves bounded requests over a private Unix-domain socket. It starts locked
and requires an explicit manual unlock. Separate OS accounts remain the intended
isolation boundary between backup automation and unrelated workloads.
