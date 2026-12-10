# Synology DSM backup deployment

This is a deployment pattern, not a claim that VaultConfig has been tested on every DSM
version or Synology model. Verify permissions, mount behavior, scheduler environment,
and executable paths on the target NAS.

## Separate OS accounts and vault path

Run backup jobs as a dedicated account such as `backupsvc`. Keep the backup vault,
profile, and agent runtime inaccessible to coding tools running under another account.

| Resource                 | `backupsvc`                   | `pisvc`                       |
| ------------------------ | ----------------------------- | ----------------------------- |
| Backup vault and profile | Read/write                    | None                          |
| Agent runtime and socket | Read/write                    | None                          |
| Backup credentials       | Required access               | None unless explicitly needed |
| Coding projects          | None unless explicitly needed | Read/write                    |

As `backupsvc`, initialize the vault in a dedicated path whose complete ancestor chain
has been checked against FileVault's POSIX policy. The path below is illustrative only;
a private `0700` child does not make a writable ancestor safe.

```bash
vaultconfig secret init --vault-file /volume1/private/vaultconfig/backup.vault
```

Before initialization, verify the POSIX mode of every component in the selected path.
FileVault rejects a non-sticky ancestor that is group- or world-writable. DSM ACL
restrictions do not override this check because VaultConfig does not evaluate DSM ACLs.
Do not change permissions on a shared system directory without understanding its other
users and services. Prefer a genuinely private home or dedicated location for
`backupsvc`, then verify the actual path and modes on the target DSM device.

Add a metadata-only profile to `~/.config/vaultconfig/vaults.toml`:

```toml
[backup]
backend = "file"
path = "/volume1/private/vaultconfig/backup.vault"
agent = true
```

## Choose and verify the runtime path

Choose a runtime directory available to `backupsvc` at boot and in scheduler tasks. For
example:

```sh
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
export VAULTCONFIG_RUNTIME_DIR=/tmp/vaultconfig-backupsvc
exec /path/to/backupsvc/venv/bin/vaultconfig agent start --background
```

The agent starts locked. Do not unlock it from the boot task or retrieve a passphrase
from a script, argument, or environment variable. After each reboot, connect as
`backupsvc` and unlock manually using the same runtime directory:

```sh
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
/path/to/backupsvc/venv/bin/mbsync -a
```

For a GitHub backup program that accepts an environment variable:

```sh
export VAULTCONFIG_RUNTIME_DIR=/tmp/vaultconfig-backupsvc
/path/to/backupsvc/venv/bin/vaultconfig secret run \
    --vault backup --agent-required \
    --env GH_TOKEN=github/personal -- \
    /path/to/github-backup --output /volume1/backup/github
```

For an exporter that requires a token-file path, use a runtime file only after verifying
the volatile mount:

```sh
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
restore_dir=/volume1/private/vaultconfig/restore-check
mkdir -m 700 "$restore_dir"
cp /volume1/private/vaultconfig/backup.vault "$restore_dir/backup.vault"
chmod 600 "$restore_dir/backup.vault"
vaultconfig secret inspect --vault-file "$restore_dir/backup.vault"
vaultconfig secret get --vault-file "$restore_dir/backup.vault" imap/personal
rm -f "$restore_dir/backup.vault"
rmdir "$restore_dir"
```

The `get` command reports presence without printing the secret. Record the DSM model,
DSM version, Python environment, runtime mount, and results; do not treat these checks
as completed until performed on the target device.
