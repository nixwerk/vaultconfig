# CLI option reference

> Generated from the Click command tree. Do not edit by hand.

## `vaultconfig`

```text
Usage: vaultconfig [OPTIONS] COMMAND [ARGS]...

  VaultConfig manages local configuration and separate secret storage.

Options:
  --version  Show the version and exit.
  --help     Show this message and exit.

Commands:
  agent         Manage the per-user locked-on-start secret agent.
  copy          Copy a configuration.
  create        Create a new configuration.
  decrypt-dir   Remove encryption from all configs in directory.
  decrypt-file  Decrypt a specific config file.
  delete        Delete a configuration.
  encrypt       Manage encryption for configs.
  encrypt-dir   Encrypt all configs in directory with same password.
  encrypt-file  Encrypt a specific config file.
  encryption    Manage encryption settings.
  export        Export a configuration to a file or stdout.
  export-env    Export configuration as environment variables.
  get           Get a configuration value.
  import        Import a configuration from a file.
  init          Initialize a new config directory.
  list          List all configurations.
  obscure       Manage password obscuring.
  rename        Rename a configuration.
  run           Run a command with configuration loaded as environment variables.
  secret        Manage secrets in a local encrypted FileVault.
  set           Set configuration values.
  show          Show configuration.
  unset         Remove configuration keys.
  validate      Validate a configuration against a schema.
  vault         Create, inspect, and diagnose named secret vaults.
```

## `vaultconfig agent`

```text
Usage: vaultconfig agent [OPTIONS] COMMAND [ARGS]...

  Manage the per-user locked-on-start secret agent.

Options:
  --help  Show this message and exit.

Commands:
  lock    Lock all vault sessions held by the agent.
  start   Start the agent locked, in the foreground by default.
  status  Show agent and vault lock state without listing secret names.
  stop    Lock all sessions and stop the local agent.
  unlock  Unlock one configured vault after prompting for its passphrase.
```

## `vaultconfig agent lock`

```text
Usage: vaultconfig agent lock [OPTIONS]

  Lock all vault sessions held by the agent.

Options:
  --runtime-dir PATH
  --help              Show this message and exit.
```

## `vaultconfig agent start`

```text
Usage: vaultconfig agent start [OPTIONS]

  Start the agent locked, in the foreground by default.

Options:
  --background        Run the agent in the background.
  --foreground        Run the agent in the foreground.
  --runtime-dir PATH
  --config-dir PATH
  --help              Show this message and exit.
```

## `vaultconfig agent status`

```text
Usage: vaultconfig agent status [OPTIONS]

  Show agent and vault lock state without listing secret names.

Options:
  --runtime-dir PATH
  --help              Show this message and exit.
```

## `vaultconfig agent stop`

```text
Usage: vaultconfig agent stop [OPTIONS]

  Lock all sessions and stop the local agent.

Options:
  --runtime-dir PATH
  --help              Show this message and exit.
```

## `vaultconfig agent unlock`

```text
Usage: vaultconfig agent unlock [OPTIONS] VAULT

  Unlock one configured vault after prompting for its passphrase.

Options:
  --ttl TEXT          Lifetime, for example 8h or 0.  [default: 0]
  --runtime-dir PATH
  --help              Show this message and exit.
```

## `vaultconfig copy`

```text
Usage: vaultconfig copy [OPTIONS] SOURCE DEST

  Copy a configuration.

  Uses default config directory if not specified.

  Examples:     vaultconfig copy database database-backup

Options:
  -C, --config-dir PATH  Config directory (uses default if not specified)
  -f, --format TEXT      Config format
  --help                 Show this message and exit.
```

## `vaultconfig create`

```text
Usage: vaultconfig create [OPTIONS] NAME

  Create a new configuration.

  Uses default config directory if not specified.

  Examples:     vaultconfig create database --interactive     vaultconfig create api
  --encrypted     vaultconfig create secrets --encrypted

Options:
  -C, --config-dir PATH           Config directory (uses default if not specified)
  -f, --format TEXT               Config format
  --from-file PATH                Import from file
  --interactive / --no-interactive
                                  Interactive mode
  -e, --encrypted                 Encrypt this config
  -p, --password TEXT             Encryption password. Prefer the hidden prompt; argv
                                  may expose it in history and process listings.
  --help                          Show this message and exit.
```

## `vaultconfig decrypt-dir`

```text
Usage: vaultconfig decrypt-dir [OPTIONS]

  Remove encryption from all configs in directory.

  Uses default config directory if not specified.

  Examples:     vaultconfig decrypt-dir

Options:
  -d, --config-dir PATH  Config directory (uses default if not specified)
  -f, --format TEXT      Config format
  --yes                  Confirm the action without prompting.
  --help                 Show this message and exit.
```

## `vaultconfig decrypt-file`

```text
Usage: vaultconfig decrypt-file [OPTIONS] NAME

  Decrypt a specific config file.

  Uses default config directory if not specified.

  Examples:     vaultconfig decrypt-file database

Options:
  -d, --config-dir PATH  Config directory (uses default if not specified)
  -f, --format TEXT      Config format
  --help                 Show this message and exit.
```

## `vaultconfig delete`

```text
Usage: vaultconfig delete [OPTIONS] NAME

  Delete a configuration.

  Uses default config directory if not specified.

Options:
  -d, --config-dir PATH  Config directory (uses default if not specified)
  -f, --format TEXT      Config format
  -y, --yes              Skip confirmation prompt
  --help                 Show this message and exit.
```

## `vaultconfig encrypt`

```text
Usage: vaultconfig encrypt [OPTIONS] COMMAND [ARGS]...

  Manage encryption for configs.

Options:
  --help  Show this message and exit.

Commands:
  check   Check encryption status for all configs.
  remove  Remove encryption from all configs in directory.
  set     Set encryption password for all configs in directory.
```

## `vaultconfig encrypt check`

```text
Usage: vaultconfig encrypt check [OPTIONS]

  Check encryption status for all configs.

  Uses default config directory if not specified.

  Examples:     vaultconfig encrypt check

Options:
  -d, --config-dir PATH  Config directory (uses default if not specified)
  -f, --format TEXT      Config format
  --help                 Show this message and exit.
```

## `vaultconfig encrypt remove`

```text
Usage: vaultconfig encrypt remove [OPTIONS]

  Remove encryption from all configs in directory.

  Uses default config directory if not specified.

  Examples:     vaultconfig encrypt remove

Options:
  -d, --config-dir PATH  Config directory (uses default if not specified)
  -f, --format TEXT      Config format
  -y, --yes              Skip confirmation prompt
  --help                 Show this message and exit.
```

## `vaultconfig encrypt set`

```text
Usage: vaultconfig encrypt set [OPTIONS]

  Set encryption password for all configs in directory.

  Uses default config directory if not specified.

  Examples:     vaultconfig encrypt set     vaultconfig encrypt set

Options:
  -d, --config-dir PATH  Config directory (uses default if not specified)
  -f, --format TEXT      Config format
  -p, --password TEXT    Encryption password. Prefer the hidden prompt; argv may expose
                         it in history and process listings.
  --help                 Show this message and exit.
```

## `vaultconfig encrypt-dir`

```text
Usage: vaultconfig encrypt-dir [OPTIONS]

  Encrypt all configs in directory with same password.

  Uses default config directory if not specified.

  Examples:     vaultconfig encrypt-dir     vaultconfig encrypt-dir

Options:
  -d, --config-dir PATH  Config directory (uses default if not specified)
  -f, --format TEXT      Config format
  -p, --password TEXT    Encryption password. Prefer the hidden prompt; argv may expose
                         it in history and process listings.
  --help                 Show this message and exit.
```

## `vaultconfig encrypt-file`

```text
Usage: vaultconfig encrypt-file [OPTIONS] NAME

  Encrypt a specific config file.

  Uses default config directory if not specified.

  Examples:     vaultconfig encrypt-file database     vaultconfig encrypt-file api

Options:
  -d, --config-dir PATH  Config directory (uses default if not specified)
  -f, --format TEXT      Config format
  -p, --password TEXT    Encryption password. Prefer the hidden prompt; argv may expose
                         it in history and process listings.
  --help                 Show this message and exit.
```

## `vaultconfig encryption`

```text
Usage: vaultconfig encryption [OPTIONS] COMMAND [ARGS]...

  Manage encryption settings.

Options:
  --help  Show this message and exit.

Commands:
  status  Show encryption status for all configs.
```

## `vaultconfig encryption status`

```text
Usage: vaultconfig encryption status [OPTIONS]

  Show encryption status for all configs.

  Uses default config directory if not specified.

  Examples:     vaultconfig encryption status

Options:
  -d, --config-dir PATH  Config directory (uses default if not specified)
  -f, --format TEXT      Config format
  --help                 Show this message and exit.
```

## `vaultconfig export`

```text
Usage: vaultconfig export [OPTIONS] NAME

  Export a configuration to a file or stdout.

  Uses default config directory if not specified.

  Examples:     vaultconfig export database --export-format json     vaultconfig export
  database -o database.json --reveal     vaultconfig export database -e yaml -o
  database.yaml     vaultconfig export database --include "database.*" --exclude
  "*.password"     vaultconfig export database -i "host" -i "port" -o connection.json

Options:
  -C, --config-dir PATH     Config directory (uses default if not specified)
  -f, --format TEXT         Config format (toml/ini/yaml)
  -o, --output PATH         Output file (stdout if not specified)
  -e, --export-format TEXT  Export format (json/yaml/toml)
  -r, --reveal              Reveal obscured passwords
  -i, --include TEXT        Include only keys matching pattern (supports wildcards, can
                            be used multiple times)
  -x, --exclude TEXT        Exclude keys matching pattern (supports wildcards, can be
                            used multiple times)
  --help                    Show this message and exit.
```

## `vaultconfig export-env`

```text
Usage: vaultconfig export-env [OPTIONS] NAME

  Export configuration as environment variables.

  Uses default config directory if not specified. Supports bash, zsh, fish, nushell, and
  powershell.

  Examples:     vaultconfig export-env database --prefix DB_     eval $(vaultconfig
  export-env database --prefix DB_ --reveal)     vaultconfig export-env database --shell
  nushell | from json | load-env     vaultconfig export-env database --shell fish |
  source     vaultconfig export-env database --dry-run  # Preview only     vaultconfig
  export-env database --include "host" --include "port"     vaultconfig export-env
  database --exclude "*.password" --exclude "*.secret"

Options:
  -C, --config-dir PATH           Config directory (uses default if not specified)
  -f, --format TEXT               Config format
  -p, --prefix TEXT               Environment variable prefix
  -r, --reveal                    Reveal obscured passwords
  -u, --uppercase / --no-uppercase
                                  Convert keys to uppercase
  -s, --shell [bash|zsh|fish|nushell|powershell]
                                  Shell type (auto-detected if not specified)
  --dry-run                       Show preview of variables without shell-specific
                                  formatting
  -i, --include TEXT              Include only keys matching pattern (supports
                                  wildcards, can be used multiple times)
  -x, --exclude TEXT              Exclude keys matching pattern (supports wildcards, can
                                  be used multiple times)
  --help                          Show this message and exit.
```

## `vaultconfig get`

```text
Usage: vaultconfig get [OPTIONS] NAME KEY

  Get a configuration value.

  Uses default config directory if not specified.

  Examples:     vaultconfig get database host     vaultconfig get database password
  --reveal

Options:
  -C, --config-dir PATH  Config directory (uses default if not specified)
  -f, --format TEXT      Config format
  -r, --reveal           Reveal obscured passwords
  -D, --default TEXT     Default value if key not found
  --help                 Show this message and exit.
```

## `vaultconfig import`

```text
Usage: vaultconfig import [OPTIONS] NAME

  Import a configuration from a file.

  Uses default config directory if not specified.

  Examples:     vaultconfig import database --from-file database.json     vaultconfig
  import database --from-file config.yaml -i yaml

Options:
  -C, --config-dir PATH     Config directory (uses default if not specified)
  -f, --format TEXT         Config format
  --from-file PATH          File to import from  [required]
  -i, --import-format TEXT  Import format (json/yaml/toml/ini, autodetect if not
                            specified)
  --overwrite               Overwrite if config already exists
  --help                    Show this message and exit.
```

## `vaultconfig init`

```text
Usage: vaultconfig init [OPTIONS]

  Initialize a new config directory.

  If no directory is specified, uses the default config directory: - Linux/macOS:
  ~/.config/vaultconfig - Windows: %APPDATA%\vaultconfig

  Set VAULTCONFIG_DIR environment variable to override the default.

Options:
  -d, --config-dir PATH  Config directory (uses default if not specified)
  -f, --format TEXT      Config format (toml/ini/yaml)
  --help                 Show this message and exit.
```

## `vaultconfig list`

```text
Usage: vaultconfig list [OPTIONS] [CONFIG_DIR]

  List all configurations.

  Uses default config directory if not specified.

  Examples:     vaultconfig list     vaultconfig list /path/to/config     vaultconfig
  list -d /path/to/config

Options:
  -d, --dir PATH     Config directory (uses default if not specified)
  -f, --format TEXT  Config format (autodetect if not specified)
  -o, --output TEXT  Output format (table/json/plain)
  --help             Show this message and exit.
```

## `vaultconfig obscure`

```text
Usage: vaultconfig obscure [OPTIONS] COMMAND [ARGS]...

  Manage password obscuring.

Options:
  --help  Show this message and exit.

Commands:
  generate-key  Generate a new cipher key for password obscuring.
```

## `vaultconfig obscure generate-key`

```text
Usage: vaultconfig obscure generate-key [OPTIONS]

  Generate a new cipher key for password obscuring.

  This generates a 32-byte (256-bit) AES key that can be used with vaultconfig for
  custom password obscuring. The key is output as a 64-character hex string.

  Examples:     # Generate random key and save to file     vaultconfig obscure generate-
  key -o ~/.myapp_cipher_key

      # Generate from passphrase     vaultconfig obscure generate-key --from-passphrase

      # Print to stdout     vaultconfig obscure generate-key

Options:
  -o, --output PATH      Output file path (prints to stdout if not specified)
  -p, --from-passphrase  Generate key from passphrase instead of random bytes
  --help                 Show this message and exit.
```

## `vaultconfig rename`

```text
Usage: vaultconfig rename [OPTIONS] OLD_NAME NEW_NAME

  Rename a configuration.

  Uses default config directory if not specified.

  Examples:     vaultconfig rename database database-prod

Options:
  -C, --config-dir PATH  Config directory (uses default if not specified)
  -f, --format TEXT      Config format
  --help                 Show this message and exit.
```

## `vaultconfig run`

```text
Usage: vaultconfig run [OPTIONS] NAME COMMANDLINE...

  Run a command with configuration loaded as environment variables.

  This loads a configuration and runs a command with the config values set as
  environment variables. Similar to 'dotenv run' but for vaultconfig.

  Uses default config directory if not specified.

  Examples:     # Run a script with database config     vaultconfig run database python
  manage.py migrate

      # Run with custom prefix     vaultconfig run database --prefix DB_ ./start-
      server.sh

      # Run with revealed passwords     vaultconfig run database --reveal env | grep
      PASSWORD

      # Don't override existing env vars     vaultconfig run database --no-override
      python script.py

Options:
  -d, --config-dir PATH           Config directory (uses default if not specified)
  -f, --format TEXT               Config format
  -p, --prefix TEXT               Environment variable prefix
  -r, --reveal                    Reveal obscured passwords
  -u, --uppercase / --no-uppercase
                                  Convert keys to uppercase
  --override / --no-override      Override existing environment variables
  --help                          Show this message and exit.
```

## `vaultconfig secret`

```text
Usage: vaultconfig secret [OPTIONS] COMMAND [ARGS]...

  Manage secrets in a local encrypted FileVault.

Options:
  --vault TEXT
  --vault-file PATH
  --config-dir PATH
  --help             Show this message and exit.

Commands:
  create   Create a secret without replacing an existing name.
  delete   Delete a stored secret.
  get      Check whether a secret exists, or explicitly write it to stdout.
  init     Initialize an empty encrypted vault.
  inspect  Inspect vault metadata without unlocking or listing secret names.
  list     List secret names without revealing their values.
  passwd   Change the encrypted vault passphrase.
  run      Run a child after resolving all requested secrets.
  set      Set or replace a secret.
```

## `vaultconfig secret create`

```text
Usage: vaultconfig secret create [OPTIONS] NAME

  Create a secret without replacing an existing name.

Options:
  --vault TEXT
  --vault-file PATH
  --config-dir PATH
  --stdin             Read the secret from stdin.
  --fd INTEGER RANGE  Read the secret from this file descriptor.  [x>=0]
  --help              Show this message and exit.
```

## `vaultconfig secret delete`

```text
Usage: vaultconfig secret delete [OPTIONS] NAME

  Delete a stored secret.

Options:
  --vault TEXT
  --vault-file PATH
  --config-dir PATH
  --help             Show this message and exit.
```

## `vaultconfig secret get`

```text
Usage: vaultconfig secret get [OPTIONS] NAME

  Check whether a secret exists, or explicitly write it to stdout.

Options:
  --vault TEXT
  --vault-file PATH
  --config-dir PATH
  --agent-required   Require the local agent and never prompt or fall back.
  --stdout           Write the secret to stdout.
  --help             Show this message and exit.
```

## `vaultconfig secret init`

```text
Usage: vaultconfig secret init [OPTIONS]

  Initialize an empty encrypted vault.

Options:
  --vault TEXT
  --vault-file PATH
  --config-dir PATH
  --min-passphrase-length INTEGER
                                  Minimum number of characters required for the new
                                  vault passphrase. This policy is not stored in the
                                  vault.  [default: 12; x>=1]
  --help                          Show this message and exit.
```

## `vaultconfig secret inspect`

```text
Usage: vaultconfig secret inspect [OPTIONS]

  Inspect vault metadata without unlocking or listing secret names.

Options:
  --vault TEXT
  --vault-file PATH
  --config-dir PATH
  --help             Show this message and exit.
```

## `vaultconfig secret list`

```text
Usage: vaultconfig secret list [OPTIONS]

  List secret names without revealing their values.

Options:
  --vault TEXT
  --vault-file PATH
  --config-dir PATH
  --help             Show this message and exit.
```

## `vaultconfig secret passwd`

```text
Usage: vaultconfig secret passwd [OPTIONS]

  Change the encrypted vault passphrase.

Options:
  --vault TEXT
  --vault-file PATH
  --config-dir PATH
  --min-passphrase-length INTEGER
                                  Minimum number of characters required for the new
                                  vault passphrase. This policy is not stored in the
                                  vault.  [default: 12; x>=1]
  --help                          Show this message and exit.
```

## `vaultconfig secret run`

```text
Usage: vaultconfig secret run [OPTIONS] [COMMAND]...

  Run a child after resolving all requested secrets.

Options:
  --vault TEXT
  --vault-file PATH
  --config-dir PATH
  --agent-required            Require the local agent and never prompt or fall back.
  --env TEXT                  Set NAME from a secret, repeatable.
  --stdin TEXT                Pipe one secret to child stdin.
  --fd TEXT                   Map FD=secret to a child file descriptor, repeatable.
  --runtime-file TEXT         Write a secret to a temporary file and set NAME to its
                              path.
  --require-volatile-runtime  Require a runtime directory verified as volatile storage.
  --help                      Show this message and exit.
```

## `vaultconfig secret set`

```text
Usage: vaultconfig secret set [OPTIONS] NAME

  Set or replace a secret.

Options:
  --vault TEXT
  --vault-file PATH
  --config-dir PATH
  --stdin             Read the secret from stdin.
  --fd INTEGER RANGE  Read the secret from this file descriptor.  [x>=0]
  --help              Show this message and exit.
```

## `vaultconfig set`

```text
Usage: vaultconfig set [OPTIONS] NAME ASSIGNMENTS...

  Set configuration values.

  Uses default config directory if not specified.

  Examples:     vaultconfig set database host=localhost port=5432     vaultconfig set
  database password=secret --obscure

Options:
  -d, --config-dir PATH  Config directory (uses default if not specified)
  -f, --format TEXT      Config format
  --obscure              Obscure the value (for passwords)
  -c, --create           Create config if it doesn't exist
  --help                 Show this message and exit.
```

## `vaultconfig show`

```text
Usage: vaultconfig show [OPTIONS] NAME

  Show configuration.

  Uses default config directory if not specified.

Options:
  -d, --config-dir PATH  Config directory (uses default if not specified)
  -f, --format TEXT      Config format
  -r, --reveal           Reveal obscured passwords
  -o, --output TEXT      Output format (pretty/json/yaml/toml)
  --help                 Show this message and exit.
```

## `vaultconfig unset`

```text
Usage: vaultconfig unset [OPTIONS] NAME KEYS...

  Remove configuration keys.

  Uses default config directory if not specified.

  Examples:     vaultconfig unset database old_key     vaultconfig unset database key1
  key2 key3

Options:
  -C, --config-dir PATH  Config directory (uses default if not specified)
  -f, --format TEXT      Config format
  --help                 Show this message and exit.
```

## `vaultconfig validate`

```text
Usage: vaultconfig validate [OPTIONS] NAME

  Validate a configuration against a schema.

  Uses default config directory if not specified.

  Examples:     vaultconfig validate database --schema schema.yaml

Options:
  -C, --config-dir PATH  Config directory (uses default if not specified)
  -f, --format TEXT      Config format
  -s, --schema PATH      Schema file (YAML or JSON)
  --help                 Show this message and exit.
```

## `vaultconfig vault`

```text
Usage: vaultconfig vault [OPTIONS] COMMAND [ARGS]...

  Create, inspect, and diagnose named secret vaults.

Options:
  --help  Show this message and exit.

Commands:
  add     Register an existing FileVault under a profile name.
  create  Create a named encrypted vault and its profile.
  doctor  Diagnose a named or explicitly selected vault path without unlocking.
  list    List named vault profiles without opening vaults.
  passwd  Change the passphrase for a named vault.
  show    Show profile and non-secret metadata for a named vault.
```

## `vaultconfig vault add`

```text
Usage: vaultconfig vault add [OPTIONS] NAME

  Register an existing FileVault under a profile name.

Options:
  --path FILE           [required]
  --agent / --no-agent  [default: no-agent]
  --config-dir PATH
  --help                Show this message and exit.
```

## `vaultconfig vault create`

```text
Usage: vaultconfig vault create [OPTIONS] NAME

  Create a named encrypted vault and its profile.

Options:
  --path PATH
  --agent / --no-agent            [default: no-agent]
  --min-passphrase-length INTEGER
                                  Minimum length for the new vault passphrase. This
                                  policy is not stored.  [default: 12; x>=1]
  --config-dir PATH
  --help                          Show this message and exit.
```

## `vaultconfig vault doctor`

```text
Usage: vaultconfig vault doctor [OPTIONS] [NAME]

  Diagnose a named or explicitly selected vault path without unlocking.

Options:
  --path PATH
  --config-dir PATH
  --help             Show this message and exit.
```

## `vaultconfig vault list`

```text
Usage: vaultconfig vault list [OPTIONS]

  List named vault profiles without opening vaults.

Options:
  --config-dir PATH
  --help             Show this message and exit.
```

## `vaultconfig vault passwd`

```text
Usage: vaultconfig vault passwd [OPTIONS] NAME

  Change the passphrase for a named vault.

Options:
  --min-passphrase-length INTEGER
                                  Minimum length for the new vault passphrase. This
                                  policy is not stored.  [default: 12; x>=1]
  --config-dir PATH
  --help                          Show this message and exit.
```

## `vaultconfig vault show`

```text
Usage: vaultconfig vault show [OPTIONS] NAME

  Show profile and non-secret metadata for a named vault.

Options:
  --config-dir PATH
  --help             Show this message and exit.
```
