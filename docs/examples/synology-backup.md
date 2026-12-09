# Synology DSM backup deployment

This guide describes a deployment pattern, not a claim that VaultConfig has been run on
every DSM version or Synology model. Verify filesystem permissions, runtime mounts,
scheduler environments, and package paths on the target NAS.

## Separate operating-system users

Use one account for backup data and credentials, such as `backupsvc`, and a different
account for coding tools, such as `pisvc`. Do not grant the coding account access to the
backup vault or agent runtime directory. The agent's access boundary is the OS user, not
an individual process or secret.

| Resource                              |                   `backupsvc` |                       `pisvc` |
| ------------------------------------- | ----------------------------: | ----------------------------: |
| Backup FileVault and profile          |                    Read/write |                          None |
| Agent socket and runtime directory    |                    Read/write |                          None |
| IMAP, GitHub, and ChatGPT backup data |               Required access | None unless explicitly needed |
| Coding projects                       | None unless explicitly needed |                    Read/write |
| Backup credentials                    |                           Yes |                            No |

Create the V2 FileVault and profile as `backupsvc`. Keep the encrypted vault, profile,
and parent directories accessible only to that account. The profile contains metadata
only:

```toml
[backup]
backend = "file"
path = "/volume1/private/vaultconfig/backup.vault"
agent = true
```

Initialize the vault as `backupsvc` with a hidden passphrase prompt before using that
profile:

```bash
vaultconfig secret init --vault-file /volume1/private/vaultconfig/backup.vault
```

Add entries using a hidden prompt or stdin/file-descriptor input. Do not put secret
values or the vault passphrase in scheduler arguments, scripts, or profile files.

Keep an encrypted backup of the vault in a separate protected location and store its
passphrase separately. A lost FileVault passphrase cannot be recovered. The agent does
not change the V2 format and does not provide a passphrase recovery mechanism.

## Runtime directory setup

All agent and client invocations must use the same runtime directory. Set
`VAULTCONFIG_RUNTIME_DIR` in the boot task, manual unlock session, and scheduled jobs.
For example, an administrator may choose a per-user path below `/tmp`:

```sh
export VAULTCONFIG_RUNTIME_DIR=/tmp/vaultconfig-backupsvc
```

Check that the chosen path and its parent components are not symlinks, that the agent
can create it, and that the final directory is owned by `backupsvc` with mode `0700`.
The agent rejects unsafe permissions and paths. Do not assume that a path named `/tmp`
is volatile on a particular DSM release. The `--require-volatile-runtime` option accepts
only Linux mount information that verifies the selected runtime directory is on `tmpfs`
or `ramfs`.

A boot wrapper can set the environment and start the agent. Configure the DSM Task
Scheduler task to run as `backupsvc`:

```sh
#!/bin/sh
set -eu
export VAULTCONFIG_RUNTIME_DIR=/tmp/vaultconfig-backupsvc
exec /path/to/backupsvc/venv/bin/vaultconfig agent start --background
```

The agent starts locked. The boot task must not try to unlock it or retrieve a
passphrase from a file, environment variable, keyring fallback, or another service.

## Manual unlock after reboot

After reboot, connect as `backupsvc` and unlock the vault interactively. Use the same
runtime directory selected by the boot task:

```sh
export VAULTCONFIG_RUNTIME_DIR=/tmp/vaultconfig-backupsvc
/path/to/backupsvc/venv/bin/vaultconfig agent status
/path/to/backupsvc/venv/bin/vaultconfig agent unlock backup
```

The passphrase prompt does not echo the input. The default TTL is `0`, meaning no
automatic expiry. To limit an unlock session, pass a duration such as `--ttl 8h`.
`agent lock` locks all sessions, and `agent stop` locks sessions before stopping the
agent. Scheduled jobs using `--agent-required` fail without prompting if the service is
stopped or locked.

## DSM Task Scheduler examples

Ensure each task runs as `backupsvc`, uses the same profile and runtime configuration,
and invokes the intended virtual environment executable.

### Hourly IMAP synchronization

Configure `mbsync` with a `PassCmd` that explicitly asks the agent for the password. For
example:

```text
IMAPAccount personal
Host imap.example.net
User backup@example.net
PassCmd "env VAULTCONFIG_RUNTIME_DIR=/tmp/vaultconfig-backupsvc /path/to/backupsvc/venv/bin/vaultconfig secret get --vault backup --agent-required --stdout imap/personal"
TLSType IMAPS
```

Stdout is the deliberate boundary that delivers the secret to `mbsync`. The scheduler
task can run:

```sh
/path/to/backupsvc/venv/bin/mbsync -a
```

### Daily GitHub backup

If the backup program accepts an environment variable, inject only the token it needs:

```sh
export VAULTCONFIG_RUNTIME_DIR=/tmp/vaultconfig-backupsvc
/path/to/backupsvc/venv/bin/vaultconfig secret run \
    --vault backup \
    --agent-required \
    --env GH_TOKEN=github/personal \
    -- /path/to/github-backup --output /volume1/backup/github
```

The child and its descendants can read or copy `GH_TOKEN`. Prefer stdin or a supported
file descriptor when the program offers those interfaces. VaultConfig does not
substitute secrets into argv or invoke a shell for the child.

### ChatGPT exporter

Use the exporter’s supported secret input. If it accepts an environment variable:

```sh
export VAULTCONFIG_RUNTIME_DIR=/tmp/vaultconfig-backupsvc
/path/to/backupsvc/venv/bin/vaultconfig secret run \
    --vault backup \
    --agent-required \
    --env CHATGPT_TOKEN=chatgpt/session \
    -- /path/to/chatgpt-exporter --output /volume1/backup/chatgpt
```

Use stdin or a file descriptor instead when supported. If the exporter requires a path,
a runtime file is a last resort:

```sh
/path/to/backupsvc/venv/bin/vaultconfig secret run \
    --vault backup \
    --agent-required \
    --runtime-file CHATGPT_TOKEN_FILE=chatgpt/session \
    --require-volatile-runtime \
    -- /path/to/chatgpt-exporter
```

The exporter must use `CHATGPT_TOKEN_FILE` as its token-file path. `secret run` sets
this variable for the child; the shell invoking `secret run` cannot see or expand the
generated path. The command succeeds only when the runtime filesystem is verified as
`tmpfs` or `ramfs`; otherwise it fails closed. Runtime files are mode `0600` and
unlinked after child termination, but unlinking is not secure deletion. Without
volatile-runtime enforcement, do not assume the file was kept off persistent storage.

## Deployment checks on the target NAS

Before relying on scheduled backups, verify these items on the actual DSM installation:

- The boot task runs as `backupsvc` and starts the agent locked.
- The profile, vault, and runtime directory have the intended owner and permissions.
- The same `VAULTCONFIG_RUNTIME_DIR` is used by startup, unlock, and jobs.
- Manual post-reboot unlock works and does not leave a passphrase in a script, argument
  list, or environment variable.
- `agent lock` blocks a subsequent `secret get --agent-required` request.
- IMAP, GitHub, and ChatGPT jobs fail closed when the agent is unavailable or locked,
  and complete only after manual unlock.
- The runtime mount is verified through `/proc/self/mountinfo` before enabling
  `--require-volatile-runtime`.
- Encrypted vault backups can be restored with the separately protected passphrase.

This guide does not claim that these hardware-specific checks have been performed.
Record the DSM model, DSM version, Python environment, runtime mount, and results when
carrying out the smoke test.
