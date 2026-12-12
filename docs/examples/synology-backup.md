# Synology DSM backup deployment

This is a deployment pattern, not a claim that VaultConfig has been tested on every DSM
version or Synology model. Verify permissions, mount behavior, scheduler environment,
and executable paths on the target NAS.

## Separate credential and backup-data paths

Run vault and backup commands as a dedicated account such as `backupsvc`. Keep the
credential vault and local-agent runtime private to that account. The vault is
credential storage; it is not the backup repository or a backup destination.

| Resource                 | `backupsvc`                   | `pisvc`                       |
| ------------------------ | ----------------------------- | ----------------------------- |
| Credential vault         | Private user-data directory   | None                          |
| Vault profile            | User configuration directory  | None                          |
| Agent runtime and socket | Private runtime directory     | None                          |
| Backup repository/data   | Shared NAS backup path        | None unless explicitly needed |
| Coding projects          | None unless explicitly needed | Read/write                    |

As `backupsvc`, use the private default data location. If DSM does not set
`XDG_DATA_HOME`, the default is `$HOME/.local/share`:

```bash
export XDG_DATA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}"
export XDG_CONFIG_HOME="${XDG_CONFIG_HOME:-$HOME/.config}"
vaultconfig vault create backup --agent
vaultconfig secret create --vault backup imap/personal
vaultconfig secret create --vault backup github/personal
vaultconfig secret create --vault backup chatgpt/session
vaultconfig secret create --vault backup restic/password
```

VaultConfig creates the vault at `$XDG_DATA_HOME/vaultconfig/vaults/backup.vault` and
writes the profile automatically under the account's configuration directory (normally
`~/.config/vaultconfig/vaults.toml`). The prompts do not echo the passphrase or
credential. `--agent` marks the profile eligible for local-agent access; the agent
remains locked until a manual unlock.

Use the same `XDG_DATA_HOME` and `XDG_CONFIG_HOME` values for vault creation, agent
startup, and scheduled commands. If either variable was set explicitly during setup,
export the same value in each wrapper. Keep backup output separate, for example:

```text
Credential vault:  $XDG_DATA_HOME/vaultconfig/vaults/backup.vault
Backup repository: /volume1/backup/restic
Backup output:     /volume1/backup/github
```

Do not put the credential vault under a shared backup directory just because that is
where the backup data lives. Verify profile metadata without unlocking and diagnose the
actual path with:

```bash
vaultconfig vault show backup
vaultconfig vault doctor backup
```

For an existing FileVault, register it without rewriting its contents or passphrase:

```bash
vaultconfig vault add backup --path /path/to/existing/backup.vault --agent
```

`vault add` verifies metadata and path safety without requesting the passphrase. Before
selecting a custom NAS path, run
`vaultconfig vault doctor --path /absolute/path/to/backup.vault`. On POSIX, the vault's
containing directory must be owned by `backupsvc` and have mode `0700`. Ancestors must
not be group- or world-writable unless protected by the sticky bit. A private `0700`
child does not make an unsafe writable ancestor safe.

VaultConfig checks POSIX mode bits and ownership; DSM ACL restrictions do not override
its path checks, and DSM ACLs are not interpreted by VaultConfig. Do not change
permissions on a shared directory without understanding its users, services, ACLs, and
share configuration. If a path is rejected, use the exact failing component and mode
from `vault doctor` to investigate it. See {doc}`../troubleshooting` for
administrator-controlled alternatives.

## Choose and verify the runtime path

Choose a runtime directory available to `backupsvc` at boot and in scheduler tasks. For
example:

```sh
export XDG_DATA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}"
export XDG_CONFIG_HOME="${XDG_CONFIG_HOME:-$HOME/.config}"
export VAULTCONFIG_RUNTIME_DIR=/tmp/vaultconfig-backupsvc
```

Do not assume `/tmp` is volatile on the installed DSM release. Verify ownership, mode
`0700`, symlinks, and the actual mount. `--require-volatile-runtime` is Linux-specific
and accepts only a runtime mount verified as `tmpfs` or `ramfs`. See {doc}`../security`
for runtime-file limits.

## Start locked at boot, unlock manually

Install VaultConfig and the backup clients in that account's virtual environment.
Configure DSM Task Scheduler to run this wrapper as `backupsvc`, using the installed
virtual environment path:

```sh
#!/bin/sh
set -eu
export XDG_DATA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}"
export XDG_CONFIG_HOME="${XDG_CONFIG_HOME:-$HOME/.config}"
export VAULTCONFIG_RUNTIME_DIR=/tmp/vaultconfig-backupsvc
exec /path/to/backupsvc/venv/bin/vaultconfig agent start --background
```

The agent starts locked. Do not unlock it from the boot task or retrieve a passphrase
from a script, argument, or environment variable. After each reboot, connect as
`backupsvc` and unlock manually using the same runtime directory:

```sh
export XDG_DATA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}"
export XDG_CONFIG_HOME="${XDG_CONFIG_HOME:-$HOME/.config}"
export VAULTCONFIG_RUNTIME_DIR=/tmp/vaultconfig-backupsvc
/path/to/backupsvc/venv/bin/vaultconfig agent status
/path/to/backupsvc/venv/bin/vaultconfig agent unlock backup
```

The prompt does not echo the passphrase. Jobs that use `--agent-required` fail while the
agent is unavailable or locked. See {doc}`../agent` for lifecycle and same-user
boundaries.

## DSM scheduled jobs

Run each task as `backupsvc` and use the same runtime directory, profile, and virtual
environment.

For IMAP synchronization, configure `mbsync` to request the value explicitly:

```text
IMAPAccount personal
Host imap.example.net
User backup@example.net
PassCmd "env VAULTCONFIG_RUNTIME_DIR=/tmp/vaultconfig-backupsvc /path/to/backupsvc/venv/bin/vaultconfig secret get --vault backup --agent-required --stdout imap/personal"
TLSType IMAPS
```

Run the synchronization command from its scheduled task:

```sh
#!/bin/sh
set -eu
export XDG_DATA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}"
export XDG_CONFIG_HOME="${XDG_CONFIG_HOME:-$HOME/.config}"
export VAULTCONFIG_RUNTIME_DIR=/tmp/vaultconfig-backupsvc
exec /path/to/backupsvc/venv/bin/mbsync -a
```

For Restic, initialize the repository once and then back up data. The repository under
`/volume1/backup/restic` is separate from the credential vault under the account's data
home:

```sh
export XDG_DATA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}"
export XDG_CONFIG_HOME="${XDG_CONFIG_HOME:-$HOME/.config}"
export VAULTCONFIG_RUNTIME_DIR=/tmp/vaultconfig-backupsvc
/path/to/backupsvc/venv/bin/vaultconfig secret run \
    --vault backup --agent-required \
    --env RESTIC_PASSWORD=restic/password -- \
    restic --repo /volume1/backup/restic init
/path/to/backupsvc/venv/bin/vaultconfig secret run \
    --vault backup --agent-required \
    --env RESTIC_PASSWORD=restic/password -- \
    restic --repo /volume1/backup/restic backup /volume1/data
```

Initialize the repository only once. Subsequent scheduled runs need the backup command.
For a GitHub backup program that accepts an environment variable:

```sh
export XDG_DATA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}"
export XDG_CONFIG_HOME="${XDG_CONFIG_HOME:-$HOME/.config}"
export VAULTCONFIG_RUNTIME_DIR=/tmp/vaultconfig-backupsvc
/path/to/backupsvc/venv/bin/vaultconfig secret run \
    --vault backup --agent-required \
    --env GH_TOKEN=github/personal -- \
    /path/to/github-backup --output /volume1/backup/github
```

For an exporter that requires a token-file path, use a runtime file only after verifying
the volatile mount:

```sh
export XDG_DATA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}"
export XDG_CONFIG_HOME="${XDG_CONFIG_HOME:-$HOME/.config}"
export VAULTCONFIG_RUNTIME_DIR=/tmp/vaultconfig-backupsvc
/path/to/backupsvc/venv/bin/vaultconfig secret run \
    --vault backup --agent-required \
    --runtime-file CHATGPT_TOKEN_FILE=chatgpt/session \
    --require-volatile-runtime -- \
    /path/to/chatgpt-exporter
```

The exporter must read `CHATGPT_TOKEN_FILE`. Secret-channel exposure and runtime-file
limitations are covered in {doc}`../security`.

## Smoke test and restore check

On the target NAS, verify that:

- The boot task runs as `backupsvc` and leaves the agent locked.
- Startup, manual unlock, and every scheduled task use the same runtime directory.
- Agent status reports locked after reboot; manual unlock works.
- A job with `--agent-required` fails while locked, succeeds after unlock, and fails
  again after `agent lock`.
- The selected runtime mount passes `--require-volatile-runtime` before any job depends
  on it.

Test a backup using a separate restore copy, not the live vault. Run this as `backupsvc`
and enter the passphrase at the prompt:

```sh
export XDG_DATA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}"
export XDG_CONFIG_HOME="${XDG_CONFIG_HOME:-$HOME/.config}"
restore_dir=$(mktemp -d "$XDG_DATA_HOME/vaultconfig/restore.XXXXXX")
cp "$XDG_DATA_HOME/vaultconfig/vaults/backup.vault" "$restore_dir/backup.vault"
chmod 600 "$restore_dir/backup.vault"
vaultconfig secret get --vault-file "$restore_dir/backup.vault" imap/personal
rm -f "$restore_dir/backup.vault" "$restore_dir/.backup.vault.lock"
rmdir "$restore_dir"
```

The `get` command reports presence without printing the secret. Record the DSM model,
DSM version, Python environment, runtime mount, and results; do not treat these checks
as completed until performed on the target device.
