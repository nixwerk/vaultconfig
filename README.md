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

## 60-second configuration example

```bash
vaultconfig init --config-dir ./app-config --format toml
vaultconfig set --config-dir ./app-config --create database host=localhost port=5432
vaultconfig get --config-dir ./app-config database host
```

The equivalent Python API uses `ConfigManager`:

```python
from vaultconfig import ConfigManager

manager = ConfigManager("./app-config", format="toml")
manager.add_config("database", {"host": "localhost", "port": 5432})
entry = manager.get_config("database")
if entry is not None:
    print(entry.get("host"))
```

## Need secret storage?

Initialize a separate file vault, then create a named secret. VaultConfig prompts for
the passphrase and secret value without echoing either value.

```bash
vaultconfig secret init --vault-file ./secrets.vault
vaultconfig secret create --vault-file ./secrets.vault service/token
```

New FileVault passphrases require at least 12 characters by default. To enforce a
different minimum, use
`vaultconfig secret init --vault-file ./secrets.vault --min-passphrase-length 20`. The
policy is not stored in the vault; repeat the option with `vaultconfig secret passwd` to
enforce it later. See the [secrets guide](docs/secrets.md) for backend selection,
recovery, and limits.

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

## Development

```bash
pip install -e '.[dev,docs,yaml,keyring]'
pytest
ruff check .
ruff format --check .
python docs/make.py html
```

VaultConfig is licensed under the MIT License. See [LICENSE](LICENSE).
