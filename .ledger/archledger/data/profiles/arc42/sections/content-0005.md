---
schema_version: 4
id: content-0005
kind: content
type: section
section: building_block_view
title: Building Block View
order: 50
status: accepted
version: 5
body_format: markdown
source_refs:
  - vaultconfig/cli.py
  - vaultconfig/config.py
  - vaultconfig/formats/ini_format.py
  - vaultconfig/formats/toml_format.py
  - vaultconfig/formats/yaml_format.py
  - vaultconfig/io.py
  - vaultconfig/schema.py
  - vaultconfig/env_export.py
  - vaultconfig/secrets/__init__.py
  - vaultconfig/secrets
  - vaultconfig/vault_profiles.py
  - vaultconfig/secret_cli.py
  - vaultconfig/agent_cli.py
  - vaultconfig/agent/__init__.py
  - vaultconfig/agent/errors.py
  - vaultconfig/agent/worker.py
  - vaultconfig/agent
  - vaultconfig/secret_fd_exec.py
  - examples/custom_cipher_key_example.py
  - examples/ini_config/example.py
  - examples/ini_config/example_default_section.py
  - examples/toml_config/example.py
  - examples/toml_config/example_advanced.py
  - examples/yaml_config/example.py
  - examples/yaml_config/example_advanced.py
---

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
