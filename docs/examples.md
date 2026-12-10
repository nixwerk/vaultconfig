# Examples and recipes

Use these after the {doc}`quickstart`. The shared concepts and security boundaries are
documented in {doc}`configuration` and {doc}`security`.

| Example             | What it demonstrates                             | Source                                                                                                   |
| ------------------- | ------------------------------------------------ | -------------------------------------------------------------------------------------------------------- |
| INI                 | `DEFAULT` sections and inherited values          | [Runnable examples](https://github.com/nixwerk/vaultconfig/tree/main/examples/ini_config)                |
| TOML                | Nested configuration and type preservation       | [Runnable examples](https://github.com/nixwerk/vaultconfig/tree/main/examples/toml_config)               |
| YAML                | Optional YAML format                             | [Runnable examples](https://github.com/nixwerk/vaultconfig/tree/main/examples/yaml_config)               |
| Custom obscurer     | Custom key construction and reversible obscuring | [Python example](https://github.com/nixwerk/vaultconfig/blob/main/examples/custom_cipher_key_example.py) |
| Synology DSM backup | Agent-backed scheduled backup deployment         | {doc}`examples/synology-backup`                                                                          |

For FileVault, KeyringVault, and secret-delivery examples, see {doc}`secrets` and
{doc}`agent`.
