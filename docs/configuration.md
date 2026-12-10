# Configuration guide

Use configuration files for application settings that can be kept as ordinary files.
Store credentials and tokens in a secret store instead. This guide covers VaultConfig's
formats, Python API, CLI, schemas, obscuring, and configuration delivery to processes.

## Choose a format

| Format | Availability              | Notes                                                    |
| ------ | ------------------------- | -------------------------------------------------------- |
| TOML   | Core installation         | Default for `ConfigManager` and for a new CLI directory. |
| INI    | Core installation         | Useful when an application already expects INI files.    |
| YAML   | `vaultconfig[yaml]` extra | Managed `.yaml` and `.yml` files are supported.          |

A `ConfigManager` uses one format per instance. The CLI detects the format already
present in a directory. If it finds more than one, pass `--format` explicitly. An empty
directory defaults to TOML. `init --format` selects the format for that invocation. It
does not save a directory-wide format setting.

## Create and use a manager

`ConfigManager` maps a configuration name to a file with the selected format's
extension. The Python API defaults to TOML.

```{doctest}
>>> from tempfile import TemporaryDirectory
>>> from vaultconfig import ConfigManager
>>> with TemporaryDirectory() as directory:
...     manager = ConfigManager(directory, format="toml")
...     manager.add_config("database", {"host": "localhost", "port": 5432})
...     entry = manager.get_config("database")
...     print(entry.get("host"))
localhost
```

`add_config` creates or updates a loaded entry and writes it to disk. If a file already
exists but was not loaded into the manager, pass `overwrite=True` to replace it.
`get_config` returns `None` when the named file does not exist. Use `list_configs` for
loaded entries and `list_config_files` to list matching files without loading them.

`ConfigEntry.get` accepts dotted paths for nested values. For example,
`entry.get("database.host")` reads `host` inside a nested `database` mapping. A missing
path returns the supplied default, or `None` by default. `get_all()` returns a mapping
and reveals values marked sensitive by the schema; pass `reveal_secrets=False` to return
the stored representation.

## Validate with a schema

Schemas validate and normalize mappings using Pydantic. A schema can also mark selected
fields as sensitive. VaultConfig obscures those string values when saving and reveals
them through `ConfigEntry`.

```{doctest}
>>> from tempfile import TemporaryDirectory
>>> from vaultconfig import ConfigManager, FieldDef, create_simple_schema
>>> schema = create_simple_schema({"password": FieldDef(str, sensitive=True)})
>>> with TemporaryDirectory() as directory:
...     manager = ConfigManager(directory, format="toml", schema=schema)
...     manager.add_config("database", {"password": "supplied-at-runtime"})
...     entry = manager.get_config("database")
...     print(entry.get("password"))
supplied-at-runtime
```

For nested Pydantic models, mark the field with `json_schema_extra={"sensitive": True}`.
VaultConfig discovers nested sensitive paths and obscures matching string values when
saving.

Schema validation applies declared defaults and Pydantic coercion before storage. Nested
sensitive fields are obscured as well; use a secret store rather than obscuring for
credentials.

```{warning}
Obscuring is reversible concealment. It is not encryption and is not secret storage. A reader who can access the file and the package or key can reveal the value. Do not use it to protect credentials.
```

For one-off CLI updates, `vaultconfig set --obscure` requests the same kind of
concealment for the assigned string. The default obscuring key is part of the package. A
custom key does not turn obscuring into encryption. See {doc}`security` for the security
boundary.

## Use the CLI

Use the long `--config-dir` option in guides. Short aliases and directory option names
differ between commands, so use the CLI reference for exact syntax.

```bash
vaultconfig init --config-dir ./app-config --format toml
vaultconfig set --config-dir ./app-config --create database host=localhost port=5432
vaultconfig get --config-dir ./app-config database host
vaultconfig unset --config-dir ./app-config database port
vaultconfig delete --config-dir ./app-config database
```

`set` and `get` accept dotted paths for nested values. `copy` and `rename` operate on
named configuration files. Use `validate` to check a configuration against a JSON or
YAML schema file.

## Import and export

The CLI imports JSON, YAML, TOML, or INI data and exports JSON, YAML, or TOML. Use
`--from-file` to select an import source and `--output` to write an export to a file.
Import refuses to replace an existing configuration unless `--overwrite` is given.
Include and exclude filters are available for selecting values.

Include filters select keys first; exclude filters then remove matching keys. The
resulting data is exported in the requested format. See {doc}`cli-reference` for exact
filter syntax.

```bash
vaultconfig import --config-dir ./app-config database --from-file database.json
vaultconfig export --config-dir ./app-config database --export-format json --output database.json
```

## Common errors

| Symptom                   | Action                                                |
| ------------------------- | ----------------------------------------------------- |
| Mixed managed formats     | Select `--format` explicitly.                         |
| YAML support missing      | Install `vaultconfig[yaml]`.                          |
| Schema validation fails   | Correct the reported field or schema before saving.   |
| Import destination exists | Use a new name or deliberately specify `--overwrite`. |

See {doc}`troubleshooting` for more diagnostics.

## Use configuration in a process

`export-env` formats configuration values as shell environment assignments. Use
`--dry-run` to inspect the generated commands before evaluating them. `run` starts a
child process with flattened configuration values in its environment. Both commands use
an empty prefix by default; set `--prefix` when the application expects one.

```bash
vaultconfig export-env --config-dir ./app-config database --prefix DB_ --shell bash --dry-run
vaultconfig run --config-dir ./app-config --prefix DB_ database python app.py
```

These commands are for ordinary configuration values. For credential delivery, use
`secret run` and select a channel supported by the child process. See {doc}`agent`.

## Errors and next steps

Specify `--format` when a directory contains multiple managed formats. Install the YAML
extra before using YAML configuration or YAML schemas. Schema failures are reported as
validation errors rather than silently saving invalid data.

Next:

- {doc}`encryption` for whole-configuration protection at rest
- {doc}`secrets` for individual credentials and tokens
- {doc}`cli` for command options and defaults
