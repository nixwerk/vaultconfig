# Runnable examples

These scripts demonstrate the supported configuration formats. Shared concepts belong in
the [configuration guide](../docs/configuration.md); this directory stays focused on
runnable source and sample files.

## Run

From the repository root, install the package with YAML support and run the examples:

```bash
python -m pip install -e '.[yaml]'
python examples/ini_config/example.py
python examples/ini_config/example_default_section.py
python examples/toml_config/example.py
python examples/toml_config/example_advanced.py
python examples/yaml_config/example.py
python examples/yaml_config/example_advanced.py
python examples/custom_cipher_key_example.py
```

## Examples

| Directory                                                      | Demonstrates                                                                    |
| -------------------------------------------------------------- | ------------------------------------------------------------------------------- |
| [`ini_config`](ini_config/README.md)                           | INI sections, `DEFAULT` inheritance, and option-name case preservation          |
| [`toml_config`](toml_config/README.md)                         | Nested tables, typed values, and application configuration                      |
| [`yaml_config`](yaml_config/README.md)                         | Nested YAML, typed values, arrays, and multi-line strings                       |
| [`custom_cipher_key_example.py`](custom_cipher_key_example.py) | Custom obscurer keys. Obscuring remains reversible concealment, not encryption. |

## Read next

- [Configuration guide](../docs/configuration.md)
- [Python API reference](../docs/api.md)
- [Documentation examples index](../docs/examples.md)
