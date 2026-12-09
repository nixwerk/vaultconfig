---
schema_version: 4
id: content-0004
kind: content
type: section
section: solution_strategy
title: Solution Strategy
order: 40
status: accepted
version: 4
body_format: markdown
source_refs:
  - vaultconfig/config.py
  - vaultconfig/formats
  - vaultconfig/secrets/api.py
  - vaultconfig/vault_profiles.py
  - vaultconfig/agent/server.py
  - vaultconfig/agent/client.py
  - vaultconfig/secret_cli.py
---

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
