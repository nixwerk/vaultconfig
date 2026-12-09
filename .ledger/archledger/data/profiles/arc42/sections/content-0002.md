---
schema_version: 4
id: content-0002
kind: content
type: section
section: architecture_constraints
title: Architecture Constraints
order: 20
status: accepted
version: 5
body_format: markdown
source_refs:
  - pyproject.toml
  - vaultconfig/formats/ini_format.py
  - vaultconfig/formats/toml_format.py
  - vaultconfig/formats/yaml_format.py
  - vaultconfig/crypt.py
  - vaultconfig/secrets/crypto.py
  - vaultconfig/agent/runtime.py
  - vaultconfig/agent/protocol.py
  - vaultconfig/secret_cli.py
  - vaultconfig/secret_fd_exec.py
  - vaultconfig_synology_secret_agent_plan.md
---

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
