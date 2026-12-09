# Command-line reference

The `vaultconfig` command manages configuration files. Run `vaultconfig --help` or
`vaultconfig <command> --help` for the options supported by the installed version.

## Directory and format selection

If no directory is supplied, the CLI uses its platform default: `~/.config/vaultconfig`
on Linux and macOS, or `%APPDATA%\vaultconfig` on Windows. `VAULTCONFIG_DIR` overrides
that default.

Commands expose different directory option aliases: for example, `init` and `set` use
`-d`, while `get`, `create`, and `export` use `-C`. Most accept the long option
`--config-dir`; `list` instead uses `--dir` and also accepts a positional directory.
Check the command-specific help rather than assuming short aliases are uniform.

Commands that autodetect the configuration format accept a single format in the
directory. If multiple formats are present, specify `--format`. TOML is used as the
default when no format is detected. Managed YAML files support `.yaml` and `.yml`.

## Create and read configurations

```bash
vaultconfig init --config-dir ./app-config --format toml
vaultconfig set --config-dir ./app-config --create database host=localhost port=5432
vaultconfig get --config-dir ./app-config database host
vaultconfig show --config-dir ./app-config database --output json
vaultconfig list --dir ./app-config --output plain
```

`init` creates the directory and reports the format used for that invocation. It does
not persist a format setting or enable encryption. `set --create` creates the
configuration when it is absent. `get` and `show` can reveal values that were previously
obscured when passed `--reveal`.

Use `--obscure` only when you explicitly want reversible concealment of an assigned
string:

```bash
vaultconfig set --config-dir ./app-config --obscure database password=VALUE
```

This is not a substitute for encrypted storage. Avoid placing literal credentials in
shell history.

## Import and export

```bash
vaultconfig import --config-dir ./app-config database --from-file database.json
vaultconfig export --config-dir ./app-config database --export-format json --output database.json
```

Import accepts JSON, YAML, TOML, or INI. It autodetects the input format when
`--import-format` is omitted and refuses to replace an existing configuration unless
`--overwrite` is supplied. Export supports JSON, YAML, and TOML. Both commands support
repeated `--include` and `--exclude` filters; export also supports `--reveal`.

## Execute with environment variables

`run` flattens nested values, normalizes dotted and hyphenated keys to underscores, and
converts keys to uppercase by default. Its prefix defaults to the empty string, not the
configuration name.

```bash
vaultconfig run --config-dir ./app-config --prefix DB_ database python app.py
vaultconfig run --config-dir ./app-config --no-uppercase database python app.py
vaultconfig run --config-dir ./app-config --no-override database python app.py
```

`export-env` supports Bash, Zsh, Fish, Nushell, and PowerShell. Use `--dry-run` to
inspect a preview before evaluating generated shell commands. Its default prefix is also
empty.

```bash
vaultconfig export-env --config-dir ./app-config database --prefix DB_ --shell bash --dry-run
```

Both `run` and `export-env` support `--uppercase` and `--no-uppercase`.

## Configuration-file encryption

The CLI provides V1 configuration-file encryption separately from directory
initialization. `create --encrypted` creates one encrypted configuration. `encrypt set`
sets or changes directory-level encryption for the loaded configurations;
`encrypt check` reports status, and `encrypt remove` removes encryption. The
`encrypt-file`, `decrypt-file`, `encrypt-dir`, and `decrypt-dir` commands offer file-
and directory-level operations.

```bash
vaultconfig create --config-dir ./app-config --encrypted database
vaultconfig encrypt set --config-dir ./app-config
vaultconfig encrypt check --config-dir ./app-config
```

Password prompts and password-related environment variables are described in
{doc}`security`. V1 configuration encryption is distinct from the V2 `FileVault` format.

## Command groups

## FileVault secrets and local agent

`secret init` creates an empty V2 FileVault. Use `--vault-file PATH` for an explicit
path or `--vault NAME` for a metadata-only profile in `vaults.toml`. `secret create`
refuses to replace an existing name, while `secret set` may replace it. Values are
entered at a hidden prompt by default, or supplied through `--stdin` or `--fd FD`.
Secret values are not accepted as positional or option arguments.

`secret get NAME` checks for the named secret without printing its value. Add `--stdout`
only when the receiving command or pipeline should receive the value. Add
`--agent-required` to fail immediately if the local agent is unavailable or locked. That
mode never prompts and never falls back to opening FileVault directly. `secret list`,
`secret inspect`, `secret delete`, and `secret passwd` list names, report non-secret
vault metadata, delete entries, and change the vault passphrase.

The local agent commands are:

```bash
vaultconfig agent start --background
vaultconfig agent unlock backup --ttl 8h
vaultconfig agent status
vaultconfig agent lock
vaultconfig agent stop
```

The optional agent is POSIX-only and starts locked. `unlock` prompts for the passphrase.
`--ttl 0` disables the session expiry timer. `lock` locks all vault sessions, and `stop`
locks sessions before stopping the agent. The agent uses a private Unix socket and has
no TCP or HTTP listener.

`secret run` resolves every requested secret before creating the child process. It never
uses a shell and does not substitute secrets into arguments:

```bash
vaultconfig secret run --vault backup --agent-required \
    --env GH_TOKEN=github/personal -- github-backup
vaultconfig secret run --vault backup --stdin imap/password -- mbsync -a
vaultconfig secret run --vault backup --fd 3=signing/key -- signer
vaultconfig secret run --vault backup \
    --runtime-file TOKEN_FILE=chatgpt/session --require-volatile-runtime -- exporter
```

Environment injection exposes the value in the child environment. Use stdin or a
supported inherited file descriptor when the program accepts them. On supported POSIX
systems, `--fd` uses an anonymous memory-backed descriptor. Runtime files are created
with random names and mode `0600` under the private runtime directory, then unlinked
after the child exits. Unlinking is not secure deletion. `--require-volatile-runtime`
succeeds only when Linux mount information verifies that the runtime directory is on
`tmpfs` or `ramfs`; it fails closed when that policy cannot be verified. See
{doc}`secrets` and {doc}`security` for limits and recovery behavior.

See {doc}`agent` for profiles, lifecycle details, and deployment guidance.

| Command                                    | Purpose                                                |
| ------------------------------------------ | ------------------------------------------------------ |
| `init`, `create`, `set`, `unset`, `delete` | Create and change configuration files and values       |
| `list`, `show`, `get`                      | Inspect configurations and values                      |
| `import`, `export`                         | Read and write interchange formats                     |
| `run`, `export-env`                        | Provide configuration values to processes or shells    |
| `encrypt`, `encrypt-file`, `encrypt-dir`   | Encrypt configuration files                            |
| `decrypt-file`, `decrypt-dir`              | Remove configuration-file encryption                   |
| `encryption`                               | Show encryption status                                 |
| `copy`, `rename`                           | Copy or rename a configuration                         |
| `validate`                                 | Validate a configuration against a YAML or JSON schema |
| `obscure generate-key`                     | Generate a custom key for reversible obscuring         |
| `secret`, `agent`                          | Manage FileVault secrets and the local secret agent    |

For the exact options and defaults, use the CLI help for each command.
