# Python API reference

The supported package exports are listed in `vaultconfig.__all__` and
`vaultconfig.secrets.__all__`. This page documents those symbols; workflow guidance is
in the linked feature guides.

## Package version

```{autodata} vaultconfig.__version__

```

## Configuration and schemas

```{autoclass} vaultconfig.ConfigManager
:members:
:show-inheritance:
```

```{autoclass} vaultconfig.ConfigEntry
:members:
:show-inheritance:
```

```{autoclass} vaultconfig.ConfigSchema
:members:
:show-inheritance:
```

```{autoclass} vaultconfig.FieldDef
:members:
:show-inheritance:
```

```{autofunction} vaultconfig.create_simple_schema

```

Configuration failures use these public exception types:

```{autoclass} vaultconfig.VaultConfigError

```

```{autoclass} vaultconfig.ConfigNotFoundError

```

```{autoclass} vaultconfig.ConfigExistsError

```

```{autoclass} vaultconfig.FormatError

```

```{autoclass} vaultconfig.SchemaValidationError

```

## Obscuring API

Obscuring is reversible concealment, not encryption or secret storage. See
{doc}`configuration` for schema and CLI use, and {doc}`security` for the trust boundary.

```{autoclass} vaultconfig.Obscurer
:members:
:show-inheritance:
```

```{autofunction} vaultconfig.create_obscurer_from_bytes

```

```{autofunction} vaultconfig.create_obscurer_from_hex

```

```{autofunction} vaultconfig.create_obscurer_from_passphrase

```

```{autofunction} vaultconfig.obscure.obscure

```

```{autofunction} vaultconfig.obscure.reveal

```

```{autofunction} vaultconfig.obscure.is_obscured

```

## Configuration encryption API

The `vaultconfig.crypt` module implements V1 configuration-file encryption. See
{doc}`encryption` for the CLI and password-source workflow and {doc}`security` for
cryptographic parameters and limitations.

```{autofunction} vaultconfig.crypt.derive_key

```

```{autofunction} vaultconfig.crypt.encrypt

```

```{autofunction} vaultconfig.crypt.decrypt

```

```{autofunction} vaultconfig.crypt.is_encrypted

```

```{autofunction} vaultconfig.crypt.get_password

```

```{autofunction} vaultconfig.crypt.check_password

```

```{autoclass} vaultconfig.EncryptionError

```

```{autoclass} vaultconfig.DecryptionError

```

```{autoclass} vaultconfig.InvalidPasswordError

```

## Secret-storage API

The secret API is documented separately to keep its lifecycle and backend limits
together. See {doc}`secrets` for FileVault and KeyringVault usage, and {doc}`agent` for
local-agent access.

```{autodata} vaultconfig.secrets.DEFAULT_MIN_PASSPHRASE_LENGTH

```

```{autoclass} vaultconfig.secrets.SecretStore
:members:
```

```{autoclass} vaultconfig.secrets.CreateOnlySecretStore
:members:
```

```{autoclass} vaultconfig.secrets.ListableSecretStore
:members:
```

```{autoclass} vaultconfig.secrets.FileVault
:members:
:show-inheritance:
```

```{autoclass} vaultconfig.secrets.FileVaultInfo
:members:
:show-inheritance:
```

```{autoclass} vaultconfig.secrets.KeyringVault
:members:
:show-inheritance:
```

```{autoclass} vaultconfig.secrets.SecretBackendInfo
:members:
:show-inheritance:
```

```{autoclass} vaultconfig.secrets.VaultError

```

```{autoclass} vaultconfig.secrets.VaultFormatError

```

```{autoclass} vaultconfig.secrets.VaultLockedError

```

```{autoclass} vaultconfig.secrets.VaultUnlockError

```

```{autoclass} vaultconfig.secrets.VaultPermissionError

```

`diagnose_vault_path(path)` applies the FileVault filesystem policy without creating a
vault or lock file and without unlocking or enumerating secrets. It returns non-secret
filesystem facts in `VaultPathDiagnostic`, including the target, safety result, failing
component, observed mode and ownership, and whether the vault and lock files exist.

```{autoclass} vaultconfig.secrets.VaultPathDiagnostic
:members:
```

```{autofunction} vaultconfig.secrets.diagnose_vault_path

```

```{autoclass} vaultconfig.secrets.VaultConflictError

```

```{autoclass} vaultconfig.secrets.VaultPassphrasePolicyError
:members:
```

```{autoclass} vaultconfig.secrets.SecretExistsError

```

```{autoclass} vaultconfig.secrets.SecretNotFoundError

```

```{autoclass} vaultconfig.secrets.SecretStoreUnavailableError

```

## Migration from 0.2.x

The 0.3 line adds the separate `vaultconfig.secrets` API. Existing V1 configuration
encryption remains a distinct format; VaultConfig does not convert V1 files to V2 secret
vaults automatically.

`vaultconfig init` creates a directory. Its `--format` option applies to that invocation
and is not saved as a directory setting. If automation previously passed
`init --encrypt`, remove that option and choose an explicit configuration-encryption
operation such as `create --encrypted` or `encrypt set`.

The `ConfigManager` API remains available. Review command-specific help when updating
scripts because directory option aliases differ by command. The `run` command supports
both `--uppercase` and `--no-uppercase`; the default environment-variable prefix is
empty.
