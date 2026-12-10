# Local secret agent

Use the local agent for same-user jobs that need FileVault secrets without prompting for the passphrase on every operation. The agent starts locked after every start or reboot. An operator must unlock each configured vault manually.

## Requirements

- POSIX operating system. The agent is not supported on Windows.
- A FileVault profile enabled for agent use with `agent = true`.
- A private runtime directory owned by the current user. VaultConfig creates it with mode `0700` and uses a private Unix socket.
- A passphrase entered by an operator when unlocking. The agent never stores it for automatic unlock.

The agent and its clients must use the same runtime directory. Set `VAULTCONFIG_RUNTIME_DIR` or pass `--runtime-dir` to agent commands. Otherwise the agent uses `$XDG_RUNTIME_DIR/vaultconfig` when `XDG_RUNTIME_DIR` is set, and a per-user path below the system temporary directory.

## Configure a vault profile

Create a FileVault and a profile. The profile stores a backend and path, not a passphrase or secret value:

```bash
vaultconfig secret init --vault-file /home/backupsvc/private/backup.vault
```

Add this to `~/.config/vaultconfig/vaults.toml`:

```toml
[backup]
backend = "file"
path = "/home/backupsvc/private/backup.vault"
agent = true
```

The profile name `backup` is used by agent and secret commands. Use `--vault-file PATH` for direct, non-agent access. Agent operations select a named profile with `--vault NAME`. See {doc}`secrets` for profile paths and FileVault setup.

## Start, unlock, and stop

The lifecycle is `start -> unlock -> use -> lock -> stop`:

```bash
vaultconfig agent start --background
vaultconfig agent unlock backup --ttl 8h
vaultconfig agent status

# Run scheduled or interactive work here.

vaultconfig agent lock
vaultconfig agent stop
```

`start` runs in the foreground unless `--background` is used. It always starts locked. `unlock` prompts without echoing the passphrase. The default `--ttl 0` has no automatic expiry; set a duration such as `8h` to expire the unlocked session. `lock` closes all active vault sessions. `stop` locks sessions and stops the agent.

The socket is private and scoped to the current OS user. It is not a per-process or per-secret access-control system. Use a dedicated OS account when credentials must be isolated from unrelated workloads. See {doc}`security` for the trust boundary.

## Require the agent

Add `--agent-required` to `secret get` or `secret run` to require the local agent. If the agent is unavailable, the profile is not enabled for agent use, or the vault is locked, the operation fails without prompting or opening FileVault directly. This is useful for scheduled jobs that must fail closed until an operator unlocks the vault.

## Run a process with secrets

`secret run` resolves all requested secrets before starting the child. It does not use a shell, does not substitute secrets into argv, and returns the child's exit status. Choose a channel supported by the target program:

| Channel | Use when | Exposure or compatibility |
|---|---|---|
| `--env NAME=secret` | The program requires an environment variable | The child and descendants can read or copy it. |
| `--stdin secret` | The program accepts input on stdin | Only one secret can be assigned to stdin per invocation. |
| `--fd FD=secret` | The program can read an inherited file descriptor | Requires POSIX `memfd_create` support and a program that reads that descriptor. |
| `--runtime-file NAME=secret` | The program requires a filesystem path | Creates a temporary owner-only file and unlinks it after child termination. Unlinking is not secure erase. |

Examples:

```bash
vaultconfig secret run --vault backup --agent-required \
    --env GH_TOKEN=github/personal -- github-backup
vaultconfig secret run --vault backup --agent-required \
    --stdin imap/password -- mbsync -a
vaultconfig secret run --vault backup --agent-required \
    --fd 3=signing/key -- signer
```

Use a runtime file only when the program requires a path. `--require-volatile-runtime` makes the command fail unless Linux mount information verifies the runtime directory is on `tmpfs` or `ramfs`. Without that option, the runtime file may be on persistent storage. VaultConfig cannot guarantee secure deletion or secure memory erasure, and a child may retain or disclose a value it receives. See {doc}`security` for delivery boundaries.

## Scheduled-job pattern

A boot task can start the agent in the background while leaving it locked. After each reboot, an operator manually unlocks the required profile. Configure scheduled jobs with `--agent-required`; they fail closed until unlock succeeds. Lock the agent when the work window ends, and stop it during shutdown if appropriate.

For a dedicated-account Synology DSM deployment and target-device checks, see {doc}`examples/synology-backup`.

Next:
- {doc}`secrets` for FileVault and KeyringVault lifecycle
- {doc}`security` for the security model
- {doc}`cli` for command options
