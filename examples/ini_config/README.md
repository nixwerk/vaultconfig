# INI examples

These files demonstrate INI sections and `DEFAULT` inheritance. Shared format, schema,
and obscuring behavior is covered in the
[configuration guide](../../docs/configuration.md).

## Run

From the repository root:

```bash
python -m pip install -e .
python examples/ini_config/example.py
python examples/ini_config/example_default_section.py
```

## Files

| File                                         | Demonstrates                                                  |
| -------------------------------------------- | ------------------------------------------------------------- |
| `example.py`                                 | Load valid and invalid INI files and validate section values. |
| `example_default_section.py`                 | SSH-style sections, inherited defaults, and overrides.        |
| `valid_database.ini`, `invalid_database.ini` | Valid sample and schema-validation failure.                   |
| `obscured_database.ini`                      | Reversible obscuring of a schema-marked value.                |
| `hosts_config.ini`                           | Host settings inherited from `[DEFAULT]`.                     |
| `environments.ini`                           | Multi-environment sections.                                   |

## Read next

- [Configuration guide](../../docs/configuration.md)
- [Python API reference](../../docs/api.md)
- [Examples index](../../docs/examples.md)
