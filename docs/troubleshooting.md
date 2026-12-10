# Troubleshooting

Never print a passphrase or secret value for diagnostics. Check the relevant guide and
verify changes using presence or metadata rather than disclosure.

## Passphrase minimum or byte maximum

“passphrase must be at least N characters” means a new passphrase violates the caller's
minimum. Use a longer passphrase or deliberately select a different policy. “passphrase
must be no more than 4096 UTF-8 bytes” means its encoded byte length exceeds the hard
limit; Unicode characters may consume multiple bytes. See {doc}`secrets`.

## Vault could not be unlocked

The passphrase or vault may be wrong, or the file may be corrupted. Verify the selected
path and try the exact original Unicode input at the hidden prompt. Do not overwrite the
vault. Restore a separately verified backup if necessary; there is no recovery for a
lost passphrase. See {doc}`backup-recovery`.

## Vault file already exists

Initialization refuses overwrite. Inspect the selected path and use the existing vault
or choose a new path. See {doc}`secrets`.

## Vault path or permissions are unsafe

On POSIX systems FileVault validates the entire directory chain. The vault's containing
directory must be owned by the current user and have mode `0700`. Ancestor directories
must not be group- or world-writable unless protected by the sticky bit. A private
`0700` child directory is not sufficient when a higher ancestor is writable by other
users.

The error identifies the component that failed and reports its mode or owner where
available. Inspect every component in the resolved vault path with tools such as:

```console
namei -l /absolute/path/to/backup.vault
stat -c '%A %a %u:%g %n' /path/to/ancestor /path/to/private-directory
```

Vault files must have mode `0600` and be owned by the current user. Avoid symlinks in
the path. On Synology DSM, VaultConfig checks POSIX mode bits and ownership; it does not
interpret DSM ACLs. Do not change permissions on a shared system directory without
understanding its other users and services. See {doc}`security` and {doc}`secrets`.

## Vault changed during this unlocked session

Another session committed a change. Close and reopen the vault, reread current state,
and reapply the intended change. See {doc}`secrets`.

## Profile file unavailable, invalid, or profile not found

Check the selected configuration directory, `vaults.toml` syntax, allowed fields,
profile name and path without printing secret values. Explicit `--vault-file` bypasses
profile lookup. See {doc}`vault-profiles`.

## Agent unavailable or locked

The agent may not be running, may use another runtime directory, or may need manual
unlock. Check `vaultconfig agent status`, start it if necessary, then unlock the
eligible profile. Agent-required mode never falls back. See {doc}`agent`.

## Runtime directory unsafe or volatile runtime unverified

Check ownership and private permissions of the selected runtime directory. Volatile
verification requires Linux and a `tmpfs` or `ramfs` mount. Select an appropriate
private mount; do not assume unlinking securely erases files. See
{doc}`secret-delivery`.

## Keyring backend unavailable or rejected

The optional integration or OS service may be missing, locked, or unsupported. Inspect
`KeyringVault.probe()` and the OS session; configure an accepted native keyring.
Plaintext and composite fallback backends are rejected. See {doc}`secrets`.

## Mixed configuration formats or missing YAML

Specify `--format` when multiple managed formats exist. Install `vaultconfig[yaml]` to
enable YAML. See {doc}`configuration` and {doc}`installation`.

## Documentation build fails

Install the documentation dependencies and run `python docs/make.py html`. Check the
first warning and local links; network failures in linkcheck should be distinguished
from broken local references. See {doc}`installation`.
