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

Use `vaultconfig vault doctor NAME` for a profile or
`vaultconfig vault doctor --path PATH` for an explicit file. The command does not ask
for a passphrase, unlock the vault, or change permissions. `vault create` and the legacy
`secret init` also report unsafe paths before prompting.

On POSIX systems FileVault validates the entire directory chain. The vault's containing
directory must be owned by the current user and have mode `0700`. Ancestor directories
must not be group- or world-writable unless protected by the sticky bit. A private
`0700` child does not make an unsafe writable ancestor safe. Symlinked path components
are rejected. Vault files and lock files must be regular files owned by the current user
with mode `0600`.

For example, a shared ancestor such as `/volume1/backup` with mode `0777` and no sticky
bit is unsafe. VaultConfig reports the vault file, exact failing component, observed
mode, and why the path is blocked. The recommended choice is to keep credentials
separate from shared backup data and use the private default location:

```text
$XDG_DATA_HOME/vaultconfig/vaults/NAME.vault
~/.local/share/vaultconfig/vaults/NAME.vault  (when XDG_DATA_HOME is unset)
```

Create a named vault there with `vaultconfig vault create NAME`. Inspect the full path
and ownership with:

```console
namei -l /absolute/path/to/backup.vault
stat -c '%A %a %U:%G %n' /path/to/failing/component
```

If the directory is intentionally shared and an administrator wants sticky-directory
semantics, `chmod +t /path/to/shared-directory` is one possible policy choice. If the
directory should not be writable by group or other users,
`chmod go-w /path/to/directory` is another. These commands change the selected directory
and may affect other users or services. Do not apply them blindly, use recursive
permission changes, or change an existing shared ancestor just to make a vault path pass
validation. VaultConfig never changes existing ancestors automatically.

On Synology DSM, VaultConfig checks POSIX mode bits and ownership; it does not interpret
DSM ACLs. Check both the DSM permissions and the POSIX facts before an administrator
changes a shared folder. See {doc}`vault-profiles`, {doc}`secrets`, and {doc}`security`.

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
