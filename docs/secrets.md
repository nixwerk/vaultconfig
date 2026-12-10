# Secret storage

Use secret storage for individual credentials, tokens, and other values that should not live in ordinary application configuration. `FileVault` stores named strings in an encrypted file. `KeyringVault` delegates storage to an accepted operating-system keyring. For whole-configuration protection, see {doc}`encryption`.

## Choose a backend

| Backend | Best for | Dependency | Main boundary |
|---|---|---|---|
| `FileVault` | A portable encrypted vault file controlled by the application | Included in the core package | The passphrase and decrypted values are available to the process while in use. |
| `KeyringVault` | Applications that can use the current user's native OS keyring | `vaultconfig[keyring]` and a supported, available OS keyring | Protection and unlock behavior depend on the OS service and user session. |

The secret CLI and vault profiles currently manage FileVault files. `KeyringVault` is a Python API; it is not a CLI profile backend. VaultConfig rejects plaintext and composite keyring backends and does not fall back to plaintext storage.

## Use FileVault

Initialize a vault once, then explicitly open it with the passphrase. The Python API does not prompt or read an environment variable for you.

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

Run `initialize` only when creating a vault. It refuses to overwrite an existing file. `FileVault.open` returns a context-managed store. Changes are committed immediately. Leaving the context closes the logical session and clears its mutable mapping, but Python cannot guarantee that immutable strings or earlier copies are erased.

`create_secret` adds a new name and raises `SecretExistsError` if the name already exists. `set_secret` creates or replaces a value. `get_secret` returns a string or `None` when the name is missing. `delete_secret` returns `False` when the name did not exist. FileVault also supports listing names and safe metadata inspection.

New vault passphrases must be at least 12 characters by default. Applications can set another positive minimum when constructing `FileVault`; it applies to initialization and passphrase changes, not to unlocking an existing vault. The hard limit is 4096 UTF-8 bytes. Passphrases are used as supplied, without Unicode normalization. A lost passphrase cannot be reset.

## Use the secret CLI

The CLI prompts without echoing the passphrase and, by default, the secret value. Secret values are not accepted as positional or option arguments. For non-interactive use, `--stdin` or `--fd` reads the value through an explicit input channel.

```bash
vaultconfig secret init --vault-file ./secrets.vault
vaultconfig secret create --vault-file ./secrets.vault service/token
vaultconfig secret set --vault-file ./secrets.vault service/token
vaultconfig secret get --vault-file ./secrets.vault service/token
vaultconfig secret list --vault-file ./secrets.vault
vaultconfig secret inspect --vault-file ./secrets.vault
vaultconfig secret passwd --vault-file ./secrets.vault
```

`create` refuses to replace an existing entry; `set` replaces it. `get` reports whether a value exists without printing the value. Add `--stdout` only when intentionally disclosing it to a receiving program or pipeline. `list` prints names. `inspect` reports validated format and KDF metadata without unlocking or listing names. `passwd` prompts for the current and new passphrases.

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

Accepted backend families are Secret Service, KWallet, macOS Keychain, and Windows Vault. The selected backend must be available with positive priority. Plaintext file and composite fallback backends are rejected. `probe()` returns availability metadata without reading a secret. A keyring may not prompt for each access or use hardware-backed storage; behavior varies by operating system and session.

## Vault profiles

A profile lets the CLI select a FileVault without repeating its path. Profiles contain metadata only, never passphrases or secret values. The default profile file is `~/.config/vaultconfig/vaults.toml`; `VAULTCONFIG_DIR`, `XDG_CONFIG_HOME`, or `--config-dir` can select another configuration directory.

```toml
[backup]
backend = "file"
path = "/volume1/private/vaultconfig/backup.vault"
agent = true
```

Relative paths are resolved from the profile file's directory. An explicit `--vault-file PATH` takes precedence over a named `--vault NAME` profile. Set `agent = true` only for profiles the local agent should serve. See {doc}`agent` for the operational workflow.

## Backup, errors, and limits

Keep a protected backup of the encrypted vault and store its passphrase separately. Test that a backup can be restored and opened. VaultConfig cannot recover a lost FileVault passphrase or lost OS keyring data.

Secret names must be non-empty strings of at most 1024 characters, and values must be strings. A FileVault is limited to 4096 entries and an encrypted envelope of 16 MiB, with plaintext limited to approximately 12 MiB. File-vault format, permission, conflict, and unlock errors use `VaultError` subclasses. A missing value is distinct from a backend failure: unavailable keyring operations raise `SecretStoreUnavailableError`.

On POSIX, FileVault requires a user-owned private directory and owner-only vault and lock files. It rejects unsafe paths and permissions. Its Windows backend does not audit or change access-control lists, so use a directory protected by the current user's Windows permissions. Two unlocked sessions cannot silently overwrite one another; a stale session receives `VaultConflictError` after another session commits an update.

## Use the local agent

The optional POSIX agent keeps a FileVault session unlocked after a manual operator unlock. It starts locked and does not store a passphrase. Read {doc}`agent` for lifecycle and child-process delivery, and {doc}`security` for trust boundaries, runtime-file limits, and memory-erasure limitations.
