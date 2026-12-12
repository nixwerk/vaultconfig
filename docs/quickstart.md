# Quick start

VaultConfig manages application configuration and individual credentials. This quick
start shows the named-vault workflow first, including passing a credential to a backup
tool. For configuration files, continue to the configuration section below.

## Install

```bash
pip install vaultconfig
```

## Create a named vault and back up data with Restic

Create a named vault with local-agent access, then store the Restic repository password:

```bash
vaultconfig vault create backup --agent
vaultconfig secret create --vault backup restic/password
```

VaultConfig stores the vault in the private user data directory by default and creates a
profile automatically. The CLI prompts for the vault passphrase and secret value without
echoing them. Do not put either value in a command argument. New passphrases require at
least 12 characters by default. Set `--min-passphrase-length INTEGER` on `vault create`
to use another minimum. That policy is not saved in the vault.

Start the local agent and unlock the vault for the operating window:

```bash
vaultconfig agent start --background
vaultconfig agent unlock backup --ttl 8h
```

Run Restic through VaultConfig. Restic reads its password from the environment, while
its repository and backup-data locations remain independent of the credential vault:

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

The secret is not printed or placed in process arguments by VaultConfig.
`--agent-required` means the command fails if the agent or unlocked vault is
unavailable. Keep credentials in the private user data location, not in a shared backup
directory. Use `vaultconfig vault doctor backup` to diagnose path permissions without
unlocking the vault. See {doc}`secrets`, {doc}`agent`, and
{doc}`examples/synology-backup` for more detail.

For an interactive run without the agent, omit `--agent-required`; VaultConfig prompts
for the vault passphrase. Use `vaultconfig vault passwd backup` to change the
passphrase.

## Manage an application configuration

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

## Next steps

- {doc}`configuration` for configuration formats and schemas
- {doc}`encryption` for complete configuration files
- {doc}`secrets` for individual credentials, vault profiles, and recovery
- {doc}`cli` for exact command options
- {doc}`security` for secret-delivery boundaries

The older `secret init`, `secret inspect`, and `secret passwd` lifecycle commands remain
available for compatibility and print deprecation guidance to stderr. Prefer
`vault create`, `vault show`, and `vault passwd` for vault lifecycle operations.
Secret-entry commands such as `secret create`, `secret get`, and `secret run` remain the
normal way to work with credentials.
