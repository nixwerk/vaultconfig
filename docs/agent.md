# Local secret agent

VaultConfig's optional POSIX agent holds unlocked FileVault sessions for CLI operations.
It exposes a private Unix-domain socket to processes running as the same OS user. It
does not open a TCP or HTTP listener, store a passphrase, or unlock a vault
automatically. The agent starts locked after every process start or reboot.

The framed protocol limits requests to 64 KiB and responses to 16 MiB. The response cap
is separate so valid larger FileVault secrets remain readable without enlarging the
request limit. Accepted sockets time out after 250 ms without I/O progress; a client
that stalls mid-frame is dropped so session expiry and other requests remain
serviceable.

## Configure a metadata-only vault profile

Create a V2 FileVault at a protected path. The passphrase is entered at a hidden prompt
and is not stored by the agent:

```bash
vaultconfig secret init --vault-file /home/backupsvc/private/backup.vault
```

Add a profile to `~/.config/vaultconfig/vaults.toml`:

```toml
[backup]
backend = "file"
path = "/home/backupsvc/private/backup.vault"
agent = true
```

Profiles contain only selection metadata. Keep the profile and vault readable only by
the account that operates the backup. Explicit `--vault-file PATH` selection takes
precedence over a named profile. Use `--config-dir PATH` to select a non-default profile
directory.

Populate secrets with hidden prompts or explicit stdin/file-descriptor input:

```bash
vaultconfig secret create --vault backup imap/personal
vaultconfig secret set --vault backup github/personal --stdin
```

Secret values are not accepted as command-line arguments. `secret get` is non-disclosing
by default. `--stdout` explicitly sends the value to stdout.

## Runtime directory and lifecycle

The agent runtime directory contains the socket and lock files. It must be a user-owned
directory with mode `0700`. Set `VAULTCONFIG_RUNTIME_DIR` to choose an explicit path, or
pass `--runtime-dir PATH` to agent commands. Otherwise the agent uses
`$XDG_RUNTIME_DIR/vaultconfig` when `XDG_RUNTIME_DIR` is set, and a per-user directory
under the system temporary directory as a fallback. The runtime path is validated for
ownership, permissions, and symlinks.

Start the agent in the foreground for a supervised interactive session, or in the
background for a scheduler boot task:

```bash
vaultconfig agent start
vaultconfig agent start --background
```

The background process starts locked. Unlock each configured vault interactively after
startup or reboot:

```bash
vaultconfig agent unlock backup --ttl 8h
vaultconfig agent status
```

The passphrase is prompted without echo and is not accepted as an argument or saved for
automatic unlock. The default TTL is `0`, which means no automatic expiry. Supply a
duration such as `8h` to expire the unlocked session. Lock all sessions or stop the
service with:

```bash
vaultconfig agent lock
vaultconfig agent stop
```

Lock and stop block future requests and close the agent's active vault sessions. They
cannot revoke values already delivered to a child or guarantee erasure of prior copies
from process memory. Agent status reports whether it is available and whether configured
vault sessions are locked. For command options, run `vaultconfig agent COMMAND --help`.

`secret get --agent-required --stdout NAME` and `secret run --agent-required` fail
without prompting or falling back to direct FileVault access when the agent is
unavailable or locked. The socket authorizes by OS user. It is not a per-process or
per-secret ACL. A compromised process running as the same user may be able to access the
socket or inspect agent memory subject to OS controls. Separate workloads with dedicated
OS accounts when required.

## Process-runner injection

`secret run` resolves all requested secrets before creating a child. It never uses a
shell or substitutes a secret into argv. Choose only the channels the child program
needs:

```bash
vaultconfig secret run --vault backup --agent-required \
    --env GH_TOKEN=github/personal -- github-backup
vaultconfig secret run --vault backup --agent-required \
    --stdin imap/password -- mbsync -a
vaultconfig secret run --vault backup --agent-required \
    --fd 3=signing/key -- signer
```

Environment injection exposes the value to the child and its descendants. Use stdin or
an inherited file descriptor when supported. On supported POSIX systems, `--fd` uses an
anonymous memory-backed file. For path-only programs, `--runtime-file NAME=secret`
creates an exclusive random owner-only file under the private runtime directory and
unlinks it after child termination. The file may be on persistent storage unless
`--require-volatile-runtime` is used. That option succeeds only when Linux mount
information verifies the runtime filesystem as `tmpfs` or `ramfs`; otherwise it fails
closed. Unlinking is not secure deletion, and VaultConfig does not guarantee secure
memory erasure.

See {doc}`security` for the complete threat model. The DSM deployment pattern is in
{doc}`examples/synology-backup`. Actual behavior on a particular Synology model and DSM
release must be checked on that device.
