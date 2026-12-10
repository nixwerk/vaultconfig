# VaultConfig

VaultConfig manages local application configuration and provides separate storage for
application secrets. Choose the feature that matches what you need to do.

## Choose what you need

| I want to…                                   | Use                                      | Start here                               |
| -------------------------------------------- | ---------------------------------------- | ---------------------------------------- |
| Manage normal application settings           | `ConfigManager` or the configuration CLI | {doc}`quickstart`, {doc}`configuration`  |
| Validate configuration with a schema         | `ConfigSchema` and `FieldDef`            | {doc}`configuration`                     |
| Hide a value from casual viewing             | Obscuring                                | {doc}`configuration` and {doc}`security` |
| Encrypt complete configuration files at rest | Configuration-file encryption            | {doc}`encryption`                        |
| Store individual credentials or tokens       | `FileVault` or `KeyringVault`            | {doc}`secrets`                           |
| Keep a FileVault unlocked for same-user jobs | Local agent                              | {doc}`agent`                             |
| Deliver a secret to a child process          | `secret run`                             | {doc}`agent`                             |
| Understand security boundaries               | Threat and security model                | {doc}`security`                          |
| Find exact command syntax                    | CLI reference                            | {doc}`cli`                               |
| Find Python classes and functions            | Python API reference                     | {doc}`api`                               |

## Start with configuration

Configuration files hold ordinary application settings. Begin with the {doc}`quickstart`
for a working CLI and Python example, then use the {doc}`configuration` guide for
formats, schemas, import/export, and process use.

## Start with secrets

Store credentials and tokens separately from ordinary configuration. The {doc}`secrets`
guide explains FileVault and OS keyring choices. Operators using scheduled jobs can
continue to the {doc}`agent` guide and the {doc}`examples/synology-backup` recipe.

## Security model

Obscuring, configuration-file encryption, and secret storage are different mechanisms
with different boundaries. Obscuring is reversible concealment, not encryption. See
{doc}`security` for what each mechanism protects and does not protect.

```{toctree}
:maxdepth: 1
:caption: Start here

installation
quickstart
concepts
```

```{toctree}
:maxdepth: 1
:caption: Configuration

configuration
encryption
```

```{toctree}
:maxdepth: 1
:caption: Secrets

secrets
vault-profiles
agent
secret-delivery
backup-recovery
```

```{toctree}
:maxdepth: 1
:caption: Examples

examples
examples/synology-backup
```

```{toctree}
:maxdepth: 1
:caption: Reference

cli
cli-reference
api
security
troubleshooting
```

```{toctree}
:maxdepth: 1
:caption: Project

changelog
architecture
```
