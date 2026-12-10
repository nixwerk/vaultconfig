# Secret storage

Use secret storage for individual credentials, tokens, and other values that should not
live in ordinary application configuration. `FileVault` stores named strings in an
encrypted file. `KeyringVault` delegates storage to an accepted operating-system
keyring. For whole-configuration protection, see {doc}`encryption`.

## Choose a backend

| Backend        | Best for                                                       | Dependency                                                   | Main boundary                                                                  |
| -------------- | -------------------------------------------------------------- | ------------------------------------------------------------ | ------------------------------------------------------------------------------ |
| `FileVault`    | A portable encrypted vault file controlled by the application  | Included in the core package                                 | The passphrase and decrypted values are available to the process while in use. |
| `KeyringVault` | Applications that can use the current user's native OS keyring | `vaultconfig[keyring]` and a supported, available OS keyring | Protection and unlock behavior depend on the OS service and user session.      |

The secret CLI and vault profiles currently manage FileVault files. `KeyringVault` is a
Python API; it is not a CLI profile backend. VaultConfig rejects plaintext and composite
keyring backends and does not fall back to plaintext storage.

## Use FileVault

Initialize a vault once, then explicitly open it with the passphrase. The Python API
does not prompt or read an environment variable for you.

```python
from getpass import getpass
from pathlib import Path
from vaultconfig.secrets import FileVault

vault = FileVault(Path.home() / ".local/share/example/credentials.vault")
vault.initialize(getpass("Choose a vault passphrase: "))

with vault.open(getpass("Unlock the vault: ")) as store:
    store.create_secret("service/token", getpass("Secret value: "))
    token = store.get_secret("service/token")
```

Run `initialize` only when creating a vault. It refuses to overwrite an existing file.
`FileVault.open` returns a context-managed store. Changes are committed immediately.
Leaving the context closes the logical session and clears its mutable mapping, but
Python cannot guarantee that immutable strings or earlier copies are erased.

`create_secret` adds a new name and raises `SecretExistsError` if the name already
exists. `set_secret` creates or replaces a value. `get_secret` returns a string or
`None` when the name is missing. `delete_secret` returns `False` when the name did not
exist. FileVault also supports listing names and safe metadata inspection.

## Passphrase policy

New vault passphrases must be at least 12 characters by default. The configurable
minimum is a caller-side rule applied to initialization and the new passphrase during a
change. It is not stored in the V2 vault. Repeat a non-default policy on every
subsequent change:

```bash
vaultconfig secret init --vault-file ./secrets.vault --min-passphrase-length 20
vaultconfig secret passwd --vault-file ./secrets.vault --min-passphrase-length 20
```

Python callers can configure the same rule explicitly:

```python
from vaultconfig.secrets import FileVault

vault = FileVault("./secrets.vault", min_passphrase_length=20)
vault.initialize(passphrase)  # supplied securely by the caller
```

The supported minimum is 1 through 4096 characters. Choosing less than 12 weakens the
admission policy. Argon2id slows offline guessing but does not make a short PIN strong.
Opening an existing vault, including the current passphrase during a change, does not
impose a new minimum.

The minimum counts Python characters. An independent hard maximum is 4096 UTF-8 bytes:
20 ASCII characters use 20 bytes, while 20 non-ASCII characters can use more. A
4096-character Unicode passphrase may exceed the byte limit. Passphrases are used
exactly as supplied without Unicode normalization. No passphrase recovery exists; see
{doc}`backup-recovery`.

## Use the secret CLI

The CLI prompts without echoing the passphrase and, by default, the secret value. Secret
values are not accepted as positional or option arguments. For non-interactive use,
`--stdin` or `--fd` reads the value through an explicit input channel.

```bash
vaultconfig secret init --vault-file ./secrets.vault
vaultconfig secret create --vault-file ./secrets.vault service/token
vaultconfig secret set --vault-file ./secrets.vault service/token
vaultconfig secret get --vault-file ./secrets.vault service/token
vaultconfig secret list --vault-file ./secrets.vault
vaultconfig secret inspect --vault-file ./secrets.vault
vaultconfig secret passwd --vault-file ./secrets.vault
```

`create` refuses to replace an existing entry; `set` replaces it. `get` reports whether
a value exists without printing the value. Add `--stdout` only when intentionally
disclosing it to a receiving program or pipeline. `list` prints names. `inspect` reports
validated format and KDF metadata without unlocking or listing names. `passwd` prompts
for the current and new passphrases.

## Use KeyringVault

Install the optional integration and construct a backend with a service name:

```bash
pip install 'vaultconfig[keyring]'
```

```python
from getpass import getpass
from vaultconfig.secrets import KeyringVault

store = KeyringVault(service="example:mail")
store.set_secret("alice@example.net", getpass("Secret value: "))
token = store.get_secret("alice@example.net")
```

Accepted backend families are Secret Service, KWallet, macOS Keychain, and Windows
Vault. The selected backend must be available with positive priority. Plaintext file and
composite fallback backends are rejected. `probe()` returns availability metadata
without reading a secret. A keyring may not prompt for each access or use
hardware-backed storage; behavior varies by operating system and session.

## Vault profiles

Profiles contain non-secret metadata selecting a FileVault. See {doc}`vault-profiles`
for schema, paths, precedence, and agent eligibility.

## Backup, errors, and limits

Keep a protected backup of the encrypted vault and store its passphrase separately. Test
restores without overwriting the live vault. See {doc}`backup-recovery`.

Secret names must be non-empty strings of at most 1024 characters, and values must be
strings. A FileVault is limited to 4096 entries and an encrypted envelope of 16 MiB,
with plaintext limited to approximately 12 MiB. File-vault format, permission, conflict,
and unlock errors use `VaultError` subclasses. A missing value is distinct from a
backend failure: unavailable keyring operations raise `SecretStoreUnavailableError`.

On POSIX, FileVault requires the vault's containing directory to be owned by the current
user with mode `0700`. Ancestor directories must not be group- or world-writable unless
they have the sticky bit. Vault files and lock files must be regular files owned by the
current user with mode `0600`. Symlinked path components are rejected. Permission
failures are `VaultPermissionError` instances, which expose a stable reason and
applicable path, mode, owner UID, and expected mode metadata while remaining
`VaultError` subclasses.

The Windows backend does not audit or change access-control lists, so use a directory
protected by the current user's Windows permissions. Two unlocked sessions cannot
silently overwrite one another; a stale session receives `VaultConflictError` after
another session commits an update.

## Use the local agent

The optional POSIX agent keeps a FileVault session unlocked after a manual operator
unlock. It starts locked and does not store a passphrase. Read {doc}`agent` for
lifecycle, {doc}`secret-delivery` for process delivery, and {doc}`security` for trust
boundaries.
