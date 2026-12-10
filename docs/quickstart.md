# Quick start

VaultConfig has two distinct uses: managing application configuration and storing
application secrets. Choose the path you need, then continue to the relevant guide.

## Install

```bash
pip install vaultconfig
```

## Manage a configuration

Create a directory, add a named TOML configuration, and read a value:

```bash
vaultconfig init --config-dir ./app-config --format toml
vaultconfig set --config-dir ./app-config --create database host=localhost port=5432
vaultconfig get --config-dir ./app-config database host
```

The `get` command prints `localhost`; the created configuration is
`./app-config/database.toml`.

The same operation through Python uses `ConfigManager`:

```{doctest}
>>> from tempfile import TemporaryDirectory
>>> from vaultconfig import ConfigManager
>>> with TemporaryDirectory() as directory:
...     manager = ConfigManager(directory, format="toml")
...     manager.add_config("database", {"host": "localhost", "port": 5432})
...     entry = manager.get_config("database")
...     print(entry.get("host"))
localhost
```

Continue to {doc}`configuration` for schemas, obscuring, import/export, nested values,
and environment or process use. For whole-configuration encryption, see
{doc}`encryption`.

## Store a secret

Initialize a file vault once, then create a named secret:

```bash
vaultconfig secret init --vault-file ./secrets.vault --min-passphrase-length 16
vaultconfig secret create --vault-file ./secrets.vault service/token
vaultconfig secret get --vault-file ./secrets.vault service/token
```

The CLI prompts for the vault passphrase and secret value without echoing them. Do not
put either value in the command. Initialization refuses to overwrite an existing vault.
For Python applications, `FileVault` receives its passphrase from the caller and does
not prompt implicitly.

The new passphrase minimum defaults to 12 characters. The option applies to the new
passphrase and is not stored in the vault. Repeat it with `secret passwd` to enforce the
same non-default policy later. The final command reports presence without disclosing the
value. See {doc}`secrets` and {doc}`security`.

Continue to {doc}`secrets` to choose FileVault or KeyringVault, manage profiles, inspect
a vault, change a passphrase, and plan for backup or recovery. Operators who need a
local agent or process secret delivery can read {doc}`agent`.

## Next steps

- {doc}`configuration` for configuration formats and schemas
- {doc}`encryption` for complete configuration files
- {doc}`secrets` for individual credentials and tokens
- {doc}`cli` for exact command options
