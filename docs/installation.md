# Installation

VaultConfig supports Python 3.10 and later. Install the core package with pip:

```bash
pip install vaultconfig
```

## Optional extras

| Extra         | Install                              | Provides                                                                                                          |
| ------------- | ------------------------------------ | ----------------------------------------------------------------------------------------------------------------- |
| YAML          | `pip install 'vaultconfig[yaml]'`    | YAML configuration files and YAML schemas.                                                                        |
| Keyring       | `pip install 'vaultconfig[keyring]'` | Python integration for `KeyringVault`. The OS keyring must also be available and configured for the current user. |
| Development   | `pip install -e '.[dev]'`            | Tests, lint, formatting, and contributor tools.                                                                   |
| Documentation | `pip install -e '.[docs]'`           | Sphinx and the documentation extensions and theme.                                                                |

The keyring extra does not configure or unlock an operating-system keyring. See
{doc}`secrets` for supported backends and session requirements.

## Verify the installation

```bash
vaultconfig --help
python -c 'from vaultconfig import ConfigManager; print(ConfigManager)'
```

## Build the documentation

From a source checkout, install the docs extra and build with strict warnings:

```bash
pip install -e '.[docs]'
python docs/make.py html
```

On systems with GNU Make, `make -C docs html` runs the same nitpicky, warnings-as-errors
build.

## Development

For the complete contributor environment, install
`pip install -e '.[dev,docs,yaml,keyring]'`. Run the test and lint commands from the
repository root. See the [repository README](https://github.com/nixwerk/vaultconfig) for
development commands.

Next:

- {doc}`quickstart` for configuration and secret-storage first steps
- {doc}`configuration` for supported formats
