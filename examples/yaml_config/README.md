# YAML examples

These files demonstrate the optional YAML format. Install the extra with
`python -m pip install -e '.[yaml]'`. Shared format, schema, and obscuring behavior is
covered in the [configuration guide](../../docs/configuration.md).

## Run

From the repository root:

```bash
python examples/yaml_config/example.py
python examples/yaml_config/example_advanced.py
```

## Files

| File                                                      | Demonstrates                                                             |
| --------------------------------------------------------- | ------------------------------------------------------------------------ |
| `example.py`                                              | Load valid and invalid YAML configurations and validate fields.          |
| `example_advanced.py`                                     | Multi-environment settings, nested values, and type preservation.        |
| `valid_database.yaml`, `invalid_database.yaml`            | Valid sample and schema-validation failure.                              |
| `obscured_database.yaml`                                  | Reversible obscuring of a schema-marked value.                           |
| `nested_config.yaml`                                      | Nested mappings and dotted-path access.                                  |
| `environments.yaml`, `app_config.yaml`, `types_demo.yaml` | Environment, application, and type examples used by the advanced script. |

## Read next

- [Configuration guide](../../docs/configuration.md)
- [Python API reference](../../docs/api.md)
- [Examples index](../../docs/examples.md)
