# Command-line reference

Use `vaultconfig --help` to list top-level commands, `vaultconfig --version` to print
the installed version, or `vaultconfig COMMAND --help` for that command's exact options
and defaults.

## Configuration directory and format

An explicit `--config-dir` takes precedence over `VAULTCONFIG_DIR`. Otherwise, Unix-like
systems use `$XDG_CONFIG_HOME/vaultconfig` when set, or `~/.config/vaultconfig`; Windows
uses `%APPDATA%\vaultconfig`, falling back to `~/vaultconfig` when `APPDATA` is unset.
Some commands use aliases such as `-d`, `-C`, or `--dir`; check the individual help.

Format selection is per command, not saved in the directory. `init` defaults to TOML.
Commands that autodetect format use the selected or detected format; if a directory
contains multiple managed formats, specify `--format`. Managed formats are TOML, YAML,
and INI. Import also accepts JSON.

## Command index

This index lists each implemented leaf command. The first column is checked against the
installed Click command tree by the documentation tests.

| Command                            | Argument shape        | Purpose                                                          |
| ---------------------------------- | --------------------- | ---------------------------------------------------------------- |
| `vaultconfig init`                 | Options               | Create or initialize a configuration directory.                  |
| `vaultconfig list`                 | `[CONFIG_DIR]`        | List configuration names and encryption state.                   |
| `vaultconfig show`                 | `NAME`                | Display one configuration, optionally revealing obscured values. |
| `vaultconfig create`               | `NAME`                | Create a configuration, optionally encrypted.                    |
| `vaultconfig set`                  | `NAME ASSIGNMENTS...` | Set configuration values or create a missing configuration.      |
| `vaultconfig get`                  | `NAME KEY`            | Read one configuration value.                                    |
| `vaultconfig unset`                | `NAME KEYS...`        | Remove keys from a configuration.                                |
| `vaultconfig delete`               | `NAME`                | Delete a configuration.                                          |
| `vaultconfig copy`                 | `SOURCE DEST`         | Copy one configuration to another name.                          |
| `vaultconfig rename`               | `OLD_NAME NEW_NAME`   | Rename a configuration.                                          |
| `vaultconfig validate`             | `NAME`                | Validate a configuration against a schema.                       |
| `vaultconfig import`               | `NAME`                | Import a configuration from a file.                              |
| `vaultconfig export`               | `NAME`                | Export a configuration to a file or stdout.                      |
| `vaultconfig export-env`           | `NAME`                | Render configuration values as shell environment commands.       |
| `vaultconfig run`                  | `NAME COMMANDLINE...` | Run a command with configuration values in its environment.      |
| `vaultconfig encrypt set`          | Options               | Set directory-level encryption for managed configurations.       |
| `vaultconfig encrypt check`        | Options               | Report encryption status for configurations.                     |
| `vaultconfig encrypt remove`       | Options               | Remove directory-level configuration encryption.                 |
| `vaultconfig encrypt-file`         | `NAME`                | Encrypt one configuration file.                                  |
| `vaultconfig decrypt-file`         | `NAME`                | Decrypt one configuration file.                                  |
| `vaultconfig encrypt-dir`          | Options               | Encrypt all managed configurations in a directory.               |
| `vaultconfig decrypt-dir`          | Options               | Decrypt all managed configurations in a directory.               |
| `vaultconfig encryption status`    | Options               | Show encryption status.                                          |
| `vaultconfig obscure generate-key` | Options               | Generate a custom key for reversible obscuring.                  |
| `vaultconfig secret init`          | Options               | Initialize an encrypted FileVault.                               |
| `vaultconfig secret create`        | `NAME`                | Add a secret, refusing to replace an existing name.              |
| `vaultconfig secret set`           | `NAME`                | Create or replace a secret.                                      |
| `vaultconfig secret get`           | `NAME`                | Check for a secret or deliberately print it with `--stdout`.     |
| `vaultconfig secret delete`        | `NAME`                | Delete a secret entry.                                           |
| `vaultconfig secret list`          | Options               | List secret names without values.                                |
| `vaultconfig secret inspect`       | Options               | Inspect validated vault metadata without unlocking it.           |
| `vaultconfig secret passwd`        | Options               | Change the vault passphrase.                                     |
| `vaultconfig secret run`           | `[COMMAND]...`        | Deliver selected secrets to a child process.                     |
| `vaultconfig agent start`          | Options               | Start the POSIX agent, locked.                                   |
| `vaultconfig agent unlock`         | `VAULT`               | Unlock a named profile with a hidden passphrase prompt.          |
| `vaultconfig agent lock`           | Options               | Lock all active agent vault sessions.                            |
| `vaultconfig agent status`         | Options               | Show agent availability and vault lock state.                    |
| `vaultconfig agent stop`           | Options               | Lock sessions and stop the agent.                                |

## Configuration commands

`init` creates the directory but does not save a format preference. `set --create` can
create the configuration when it is missing. `show` uses `--reveal` to display values
that were stored with reversible obscuring. Obscuring is not encryption; use
{doc}`configuration` for field and schema behavior.

The `import` command accepts JSON, YAML, TOML, or INI and refuses to replace an existing
configuration unless `--overwrite` is supplied. `export` supports JSON, YAML, and TOML.
Both commands support repeated include and exclude filters. See {doc}`configuration` for
examples and format semantics.

`run` flattens nested values and normalizes key names. It uppercases variable names by
default, and its environment prefix defaults to the empty string. Use `--no-uppercase`
to preserve case. `export-env` supports Bash, Zsh, Fish, Nushell, and PowerShell; use
`--dry-run` to inspect generated shell commands before evaluating them.

## Configuration encryption

`create --encrypted` creates one encrypted configuration. `encrypt set`,
`encrypt check`, and `encrypt remove` manage directory-level encryption. The file and
directory commands operate separately. See {doc}`encryption` for prompts, password
sources, backup guidance, and the warning about `--password`: supplying a password in
argv may expose it through shell history, process inspection, or command logs. The
hidden prompt is the normal interactive path.

## Secrets and local agent

The secret CLI and vault profiles use FileVault. `KeyringVault` is available through the
Python API, not as a CLI backend. The secret command group takes `--vault-file PATH` for
direct selection or `--vault NAME` for a metadata-only profile. Secret values are
entered at a hidden prompt or read through `--stdin` or `--fd`; they are not accepted as
command arguments. `secret get` does not print a value unless `--stdout` is requested.

`secret init` prompts twice without echoing and refuses overwrite. `secret passwd`
prompts for the current passphrase and a confirmed new passphrase. Both accept
`--min-passphrase-length INTEGER` (default 12); only the new passphrase is checked, and
the policy is not persisted. See {doc}`secrets`.

`secret run` resolves values before starting the child, does not use a shell, and does
not substitute secrets into argv. Environment, stdin, file-descriptor, and runtime-file
delivery have different exposure and compatibility properties. `--agent-required`
requires a named profile and fails rather than prompting or falling back to a direct
FileVault read. See {doc}`secrets`, {doc}`agent`, and {doc}`security` for operation,
deployment, and delivery boundaries.

## Agent commands and exit behavior

Agent commands start, unlock, inspect, lock and stop a local agent. Failures are
reported as errors; `secret run` propagates the child exit status. See {doc}`agent` and
{doc}`secret-delivery`.

## Security-sensitive options

`--stdout` reveals a secret and configuration-encryption `--password` can expose a
password in argv. Prefer hidden prompts and explicit delivery channels. See
{doc}`security`.

## Exact generated reference

See {doc}`cli-reference` for complete generated usage and options for every command.
