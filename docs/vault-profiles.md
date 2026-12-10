# Vault profiles

A vault profile selects a FileVault by name without storing passphrases or secret
values. Use profiles for the local agent or to avoid repeating paths. Create a private
`vaults.toml` file in the configuration directory:

```toml
[backup]
backend = "file"
path = "/volume1/private/vaultconfig/backup.vault"
agent = true
```

## Schema and selection

The only accepted fields are `backend`, `path`, and `agent`. `path` is required;
`backend` defaults to `"file"` and `agent` defaults to `false`. The only supported
backend is `file`. Profile names contain 1 to 64 ASCII characters, starting with an
alphanumeric character; the remainder may contain alphanumerics, `.`, `_`, and `-`.
`agent = true` permits agent access but does not unlock the vault.

The `vaults.toml` directory is selected in order: explicit `--config-dir`,
`VAULTCONFIG_DIR`, `$XDG_CONFIG_HOME/vaultconfig`, then `~/.config/vaultconfig`.
Absolute paths remain absolute; relative paths are resolved relative to the profile file
directory. Explicit `--vault-file` wins over `--vault`.

## Examples

A workstation may use `path = "/home/alice/.local/share/vaultconfig/work.vault"`. A
dedicated service account can use `path = "/home/backupsvc/private/backup.vault"`. The
example above shows a Synology path. For a portable relative profile use
`path = "vaults/work.vault"` and protect the destination directory.

After creating a profile, verify selection without revealing values using
`vaultconfig secret inspect --vault backup`. For agent access follow {doc}`agent`. If
profile loading fails, check {doc}`troubleshooting`.
