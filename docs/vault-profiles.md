# Vault profiles

A vault profile gives a FileVault a stable name for CLI and local-agent use. The CLI is
the recommended way to create and maintain profiles; routine use does not require
editing TOML. Profiles contain paths and agent eligibility, never passphrases or secret
values.

## Manage profiles with the CLI

Create a new named vault and profile:

```bash
vaultconfig vault create backup --agent
```

VaultConfig chooses the private user data location by default:

```text
$XDG_DATA_HOME/vaultconfig/vaults/backup.vault
```

If `XDG_DATA_HOME` is unset, it uses `~/.local/share/vaultconfig/vaults/backup.vault`.
The CLI creates required VaultConfig-owned directories safely, prompts for the
passphrase without echoing it, and writes the profile without manual TOML edits.
`--agent` permits local-agent access; it does not unlock the vault or store its
passphrase.

Register an existing FileVault without changing its contents or passphrase:

```bash
vaultconfig vault add archive --path /home/alice/private/archive.vault --agent
```

`add` validates the existing vault metadata without unlocking it or prompting for a
passphrase. It does not rewrite the vault. Then use the management commands:

```bash
vaultconfig vault list
vaultconfig vault show backup
vaultconfig vault doctor backup
vaultconfig vault passwd backup
```

`list` reads profile metadata only. `show` reports non-secret metadata without unlocking
or listing secret names. `doctor` checks the path and profile without prompting or
changing filesystem permissions. `passwd` prompts for the current passphrase and a
confirmed new passphrase. Its `--min-passphrase-length INTEGER` option applies only to
the new passphrase and is not stored.

For direct diagnostics without a profile, use
`vaultconfig vault doctor --path /path/to/credentials.vault`. For detailed permission
remediation, see {doc}`troubleshooting`.

## Profile file location and selection

The profile file is named `vaults.toml`. Its directory is selected in this order:

1. explicit `--config-dir` (the profile file is `vaults.toml` inside it);
2. `VAULTCONFIG_DIR`;
3. `$XDG_CONFIG_HOME/vaultconfig`;
4. `~/.config/vaultconfig`.

The default encrypted vault data directory is separate from this configuration
directory. The profile file is written as user-private metadata where supported. CLI
updates are validated and atomic, so a failed update does not truncate an existing
profile file.

Secret commands select a profile with `--vault NAME` or use direct file selection with
`--vault-file PATH`. When both are given, `--vault-file` takes precedence. The agent
uses profiles to map a requested name to a FileVault path; `agent = true` is eligibility
only. See {doc}`agent` for the unlock lifecycle.

## Advanced: configure TOML manually

Manual TOML is available for advanced configuration. A profile has one table with only
`backend`, `path`, and `agent` fields:

```toml
[backup]
backend = "file"
path = "/home/alice/.local/share/vaultconfig/vaults/backup.vault"
agent = true
```

`backend` defaults to `"file"`, and `agent` defaults to `false`. FileVault is the only
supported CLI profile backend. `KeyringVault` remains a Python API backend, not a CLI
profile backend. Plaintext and composite keyring backends are rejected.

Profile names contain 1 to 64 ASCII characters, starting with an alphanumeric character;
the remainder may contain alphanumerics, `.`, `_`, and `-`. `path` is required. Absolute
paths remain absolute; relative paths resolve from the directory containing
`vaults.toml`.

The vault's containing directory and ancestors must satisfy the FileVault filesystem
policy. A private profile file does not make an unsafe vault path safe. Do not place
credential vaults under a shared backup directory merely because it is convenient. Use
`vault doctor` to inspect a path without unlocking it.
