# Backup and recovery

There is no FileVault passphrase recovery or reset. Keep a protected backup of the
encrypted vault and store the passphrase separately. A backup does not protect against a
lost passphrase, compromised authorized process, or accidental disclosure.

## Back up and restore FileVault

Copy the encrypted vault while it is not being modified to a protected backup location.
Preserve owner-only permissions and the private user-owned directory required by
FileVault on POSIX. On Windows protect the directory with appropriate ACLs. Back up
`vaults.toml` separately if profiles are used; it contains paths, not passphrases.

Restore a copy to a separate private directory and never overwrite the live vault for a
restore test. Use
`vaultconfig secret inspect --vault-file /private/restore/backup.vault`, then
`vaultconfig secret list --vault-file /private/restore/backup.vault` and enter the
passphrase at the hidden prompt. Confirm expected names without displaying secret
values. Remove the test copy according to your storage policy; unlinking is not secure
erase.

## Configuration encryption and rotation

Back up encrypted configuration files and their configuration encryption password
separately before changing encryption. Verify a restored copy in a separate directory.
For FileVault passphrase rotation, use `vaultconfig secret passwd --vault-file PATH` and
repeat any custom `--min-passphrase-length`; verify the new passphrase on a separate
backup before retiring the old backup. A backup encrypted with the old passphrase
continues to require that old passphrase.

## Operational checklist

Regularly test restoration, restrict backup access, track which passphrase opens each
backup, and protect both live and backup paths. For deployment-specific instructions see
{doc}`examples/synology-backup`; for policy details see {doc}`secrets` and
{doc}`security`.
