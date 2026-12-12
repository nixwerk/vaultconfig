[![PyPI - Version](https://img.shields.io/pypi/v/vaultconfig)](https://pypi.org/project/vaultconfig/)
![PyPI - Python Version](https://img.shields.io/pypi/pyversions/vaultconfig)
[![codecov](https://codecov.io/gh/nixwerk/vaultconfig/graph/badge.svg)](https://codecov.io/gh/nixwerk/vaultconfig)

# VaultConfig

VaultConfig manages local application configuration and provides separate storage for
application secrets.

## What it does

- Manage named TOML and INI configurations, with optional YAML support.
- Validate configuration values with schemas.
- Reversibly obscure selected values for casual concealment.
- Encrypt complete configuration files at rest.
- Store individual credentials in a passphrase-protected `FileVault` or an optional
  OS-backed `KeyringVault`.
- Use a local agent and `secret run` to deliver secrets to child processes without
  placing them in arguments.

Configuration-file encryption and secret storage are separate features. Obscuring is not
encryption or secret storage.

## Install

VaultConfig requires Python 3.10 or later.

```bash
pip install vaultconfig
```

Optional integrations are installed with `pip install 'vaultconfig[yaml]'` or
`pip install 'vaultconfig[keyring]'`. The `keyring` extra installs the Python
integration. The operating-system keyring must also be available to the current user.
See [installation](docs/installation.md).

## Create a vault and use it with a backup tool

Create a named vault. VaultConfig stores it in the private user data directory by
default and records its profile without requiring manual TOML edits:

```bash
vaultconfig vault create backup --agent
vaultconfig secret create --vault backup restic/password
```

The CLI prompts for the vault passphrase and credential without echoing either value. Do
not put either value in a command argument. The default passphrase minimum is 12
characters. A custom minimum can be set with `--min-passphrase-length`; this policy is
not stored in the vault.

Start the local agent and unlock the vault for the job window:

```bash
vaultconfig agent start --background
vaultconfig agent unlock backup --ttl 8h
```

Run Restic through VaultConfig. The repository and backup-data paths belong to Restic,
not to the credential vault:

```bash
# Initialize the repository once:
vaultconfig secret run \
  --vault backup \
  --agent-required \
  --env RESTIC_PASSWORD=restic/password \
  -- restic --repo /volume1/backup/restic init

# Run each backup:
vaultconfig secret run \
  --vault backup \
  --agent-required \
  --env RESTIC_PASSWORD=restic/password \
  -- restic --repo /volume1/backup/restic backup /volume1/data
```

`--agent-required` fails closed if the local agent or unlocked profile is unavailable.
The secret is provided to Restic through its environment and is not placed in process
arguments by VaultConfig. Keep the credential vault in its private user data directory,
separate from shared backup data. See the [secrets guide](docs/secrets.md),
[agent guide](docs/agent.md), and
[Synology backup example](docs/examples/synology-backup.md).

For an interactive run without the agent, omit `--agent-required`. VaultConfig then
prompts for the vault passphrase. Use `vaultconfig vault doctor backup` for path
permissions diagnostics without unlocking the vault.

## Manage application configuration

The equivalent Python API uses `ConfigManager`:

```bash
vaultconfig init --config-dir ./app-config --format toml
vaultconfig set --config-dir ./app-config --create database host=localhost port=5432
vaultconfig get --config-dir ./app-config database host
```

```python
from vaultconfig import ConfigManager

manager = ConfigManager("./app-config", format="toml")
manager.add_config("database", {"host": "localhost", "port": 5432})
entry = manager.get_config("database")
if entry is not None:
    print(entry.get("host"))
```

## Choose the right mechanism

| Mechanism                     | Use it for                                       | Important limit                                                          |
| ----------------------------- | ------------------------------------------------ | ------------------------------------------------------------------------ |
| Obscuring                     | Reversible concealment from casual viewing       | Not encryption; do not use for credentials.                              |
| Configuration-file encryption | Protecting a complete configuration file at rest | Does not protect values after the application decrypts the file.         |
| `FileVault` or `KeyringVault` | Storing individual credentials and tokens        | Does not protect a secret from an authorized process while it is in use. |

## Documentation

- [Quick start](docs/quickstart.md)
- [Core concepts](docs/concepts.md)
- [Configuration guide](docs/configuration.md)
- [Configuration-file encryption](docs/encryption.md)
- [Secrets](docs/secrets.md) and [local agent](docs/agent.md)
- [Security model](docs/security.md)
- [CLI reference](docs/cli.md) and [Python API reference](docs/api.md)
- [Examples and recipes](docs/examples.md)

The older `secret init`, `secret inspect`, and `secret passwd` lifecycle commands remain
available for compatibility and print deprecation guidance to stderr. Prefer the `vault`
commands for vault lifecycle operations. Secret-entry commands such as `secret create`,
`secret get`, and `secret run` remain the normal way to work with credentials.

## Development

```bash
pip install -e '.[dev,docs,yaml,keyring]'
pytest
ruff check .
ruff format --check .
python docs/make.py html
```

VaultConfig is licensed under the MIT License. See [LICENSE](LICENSE).
