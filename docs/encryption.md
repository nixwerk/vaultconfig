# Configuration-file encryption

Use configuration-file encryption when an entire configuration file must be protected at
rest. For individual credentials or tokens, use {doc}`secrets` instead. This page covers
the workflow; algorithms and security limits belong to {doc}`security`.

## When to use it

Configuration-file encryption protects the bytes of a complete configuration while it is
stored. VaultConfig decrypts the file when it is loaded for use. It does not protect
values from a process that has already unlocked the file, and it does not replace secret
storage for individual credentials.

Use obscuring only for reversible concealment from casual viewing. Obscuring is not
encryption. A FileVault is a separate secret-storage format and API. These mechanisms
are not interchangeable.

## Encrypt one configuration

Initialize a configuration directory, then create the encrypted configuration. Both the
configuration values and encryption password are entered interactively:

```bash
vaultconfig init --config-dir ./app-config --format toml
vaultconfig create --config-dir ./app-config --encrypted database
```

To encrypt an existing configuration, use `encrypt-file`. Without `--password`, the
command prompts twice without echoing the password:

```bash
vaultconfig encrypt-file database --config-dir ./app-config
```

`decrypt-file` removes encryption from one named file and leaves it stored as plaintext.
For current options, see {doc}`cli`.

## Manage encryption for a directory

The grouped commands provide one directory-level lifecycle. `encrypt set` applies a
password to the configurations loaded from the selected directory and format. The
command prompts for the new password twice when `--password` is not supplied.
`encrypt check` reports which files are encrypted. `encrypt remove` removes encryption
and stores the files as plaintext, after a confirmation prompt unless `--yes` is used.

```bash
vaultconfig encrypt set --config-dir ./app-config
vaultconfig encrypt check --config-dir ./app-config
vaultconfig encrypt remove --config-dir ./app-config
```

For a directory containing more than one managed format, specify `--format`. Back up
configuration files before changing encryption, then verify the expected files and
status.

## Password sources

For normal CLI use, let VaultConfig prompt without echoing. The `--password` option
remains supported, but placing a password in an argument may expose it through shell
history, process inspection, or command logs. Do not use a literal password in examples
or automation commands.

Python callers can pass a password to `ConfigManager` and change directory-level
encryption with `set_encryption_password`. For an individual loaded configuration, use
`encrypt_config` or `decrypt_config`.

For CLI loading, VaultConfig first checks the per-configuration
`VAULTCONFIG_PASSWORD_<CONFIG_NAME>` variable, then the manager-level
`VAULTCONFIG_PASSWORD`. If neither supplies a password, the decryption flow checks
`VAULTCONFIG_PASSWORD_COMMAND` and then prompts when a terminal is available. Python
callers can pass `password=` to `ConfigManager`; otherwise the same password-command and
prompt fallbacks apply. The password command is parsed into arguments and run without a
shell, with a 30-second timeout. A configured command that fails or times out is an
error, not a reason to fall back to a prompt. Avoid placing secrets in environments
where other processes or diagnostics can read them.

The V1 `vaultconfig.crypt.check_password()` helper applies NFKC normalization and a
four-character minimum to configuration-encryption passwords. It is not the FileVault
passphrase policy; FileVault uses exact Unicode input. Directory-wide changes stage
writes and use best-effort rollback, not a single atomic transaction. See
{doc}`backup-recovery` before changing encryption.

## Backup and recovery

There is no password reset or recovery path. Keep a protected backup of the encrypted
configuration and keep its password separately. Before removing encryption, verify that
the decrypted files are readable and that an appropriate backup exists. Losing the
password makes the encrypted configuration unrecoverable.

## Security details

V1 configuration-file encryption, V2 FileVault storage, OS keyring storage, and
obscuring have different formats and trust boundaries. See {doc}`security` for the
threat model, cryptographic parameters, file behavior, and recovery limitations.

Next:

- {doc}`configuration` for formats, schemas, and ordinary configuration use
- {doc}`secrets` for individual secret storage
- {doc}`cli` for all encryption command forms
