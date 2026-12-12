# Local secret agent

Use the local agent for same-user jobs that need FileVault secrets without prompting for
the passphrase on every operation. The agent starts locked after every start or reboot.
An operator must unlock each configured vault manually.

## Requirements

- POSIX operating system. The agent is not supported on Windows.
- A named FileVault profile with agent access enabled, created with
  `vault create NAME --agent` or configured manually with `agent = true`.
- A private runtime directory owned by the current user. VaultConfig creates it with
  mode `0700` and uses a private Unix socket.
- A passphrase entered by an operator when unlocking. The agent never stores it for
  automatic unlock.

The agent and its clients must use the same runtime directory. Set
`VAULTCONFIG_RUNTIME_DIR` or pass `--runtime-dir` to agent commands. Otherwise the agent
uses `$XDG_RUNTIME_DIR/vaultconfig` when `XDG_RUNTIME_DIR` is set, and a per-user path
below the system temporary directory.

## Create a named, agent-enabled vault

Create a vault and profile without editing TOML:

```bash
vaultconfig vault create backup --agent
vaultconfig secret create --vault backup restic/password
```

The `--agent` flag records that this profile may be unlocked through the agent. It does
not unlock the vault or store its passphrase. VaultConfig places the vault in the
private user data directory by default and creates the profile in the user configuration
directory. For existing FileVaults, use `vault add NAME --path FILE --agent`; it
registers metadata without changing the file or prompting. See {doc}`vault-profiles` for
locations and the advanced TOML format. Agent operations select a named profile, for
example `--vault backup`. The profile does not unlock the vault. An operator must run
`agent unlock` after each agent start or reboot.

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

`start` runs in the foreground unless `--background` is used. It always starts locked.
`unlock` prompts without echoing the passphrase. The default `--ttl 0` has no automatic
expiry; set a duration such as `8h` to expire the unlocked session. `lock` closes all
active vault sessions. `stop` locks sessions and stops the agent.

The socket is private and scoped to the current OS user. It is not a per-process or
per-secret access-control system. Use a dedicated OS account when credentials must be
isolated from unrelated workloads. See {doc}`security` for the trust boundary.

## Deliver a credential to a backup tool

After manually unlocking the profile, use `secret run` to deliver the credential to the
child process. For Restic, initialize the repository once and then run backups:

```bash
vaultconfig secret run \
  --vault backup \
  --agent-required \
  --env RESTIC_PASSWORD=restic/password \
  -- restic --repo /volume1/backup/restic init

vaultconfig secret run \
  --vault backup \
  --agent-required \
  --env RESTIC_PASSWORD=restic/password \
  -- restic --repo /volume1/backup/restic backup /volume1/data
```

The credential vault stays in the account's private user data directory. The Restic
repository and backup data use their separate NAS paths. `--agent-required` fails rather
than prompting or opening FileVault directly if the agent is unavailable, the profile is
not agent-enabled, or it is locked. The secret is delivered to the child environment,
not placed in VaultConfig's child-process arguments. See {doc}`secret-delivery` for
other channels and their exposure boundaries.

For example, a program that accepts a GitHub token through `GH_TOKEN` can be launched
as:

```bash
vaultconfig secret run \
  --vault backup \
  --agent-required \
  --env GH_TOKEN=github/personal \
  -- /path/to/github-backup --output /volume1/backup/github
```

## Require the agent

Add `--agent-required` to `secret get` or `secret run` to require the local agent. If
the agent is unavailable, the profile is not enabled for agent use, or the vault is
locked, the operation fails without prompting or opening FileVault directly. This is
useful for scheduled jobs that must fail closed until an operator unlocks the vault.

## Run a process with secrets

`secret run` resolves secrets before starting a child and offers environment, stdin,
file descriptor, and runtime-file delivery. See {doc}`secret-delivery` for commands,
exposure, and cleanup.

## Scheduled-job pattern

A boot task can start the agent in the background while leaving it locked. After each
reboot, an operator manually unlocks the required profile. Configure scheduled jobs with
`--agent-required`; they fail closed until unlock succeeds. Lock the agent when the work
window ends, and stop it during shutdown if appropriate.

For a dedicated-account Synology DSM deployment and target-device checks, see
{doc}`examples/synology-backup`.

Next:

- {doc}`secrets` for FileVault and KeyringVault lifecycle
- {doc}`security` for the security model
- {doc}`cli` for command options
