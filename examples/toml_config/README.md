# TOML examples

These files demonstrate TOML configuration using VaultConfig. Shared format, schema, and
obscuring behavior is covered in the [configuration guide](../../docs/configuration.md).

## Run

From the repository root:

```bash
python -m pip install -e .
python examples/toml_config/example.py
python examples/toml_config/example_advanced.py
```

## Files

| File                                                      | Demonstrates                                                                         |
| --------------------------------------------------------- | ------------------------------------------------------------------------------------ |
| `example.py`                                              | Load valid and invalid TOML configurations, validate fields, and read nested values. |
| `example_advanced.py`                                     | Multi-environment settings, nested tables, and type preservation.                    |
| `valid_database.toml`, `invalid_database.toml`            | Valid sample and schema-validation failure.                                          |
| `obscured_database.toml`                                  | Reversible obscuring of a schema-marked value.                                       |
| `nested_config.toml`                                      | Nested tables and dotted-path access.                                                |
| `environments.toml`, `app_config.toml`, `types_demo.toml` | Environment, application, and type examples used by the advanced script.             |

## Read next

- [Configuration guide](../../docs/configuration.md)
- [Python API reference](../../docs/api.md)
- [Examples index](../../docs/examples.md)
