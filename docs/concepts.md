# Core concepts

VaultConfig manages configuration and secrets separately. Choose a mechanism based on
the data and the protection needed.

## Choose the right mechanism

| Need                                 | Use                       |
| ------------------------------------ | ------------------------- |
| Normal application settings          | Configuration             |
| Schema validation                    | Configuration and schema  |
| Casual concealment only              | Obscuring                 |
| Encrypt an entire configuration file | Configuration encryption  |
| Store a credential or token          | FileVault or KeyringVault |
| Avoid repeated FileVault prompts     | Local agent               |
| Supply a secret to a child process   | `secret run`              |

## Configuration and obscuring

Configuration files contain named application settings. Schema-sensitive fields can be
obscured, but obscuring is reversible and is not encryption or secret storage. See
{doc}`configuration`.

## Configuration-file encryption

V1 configuration encryption protects complete configuration files at rest using a
configuration encryption password. See {doc}`encryption`.

## FileVault and OS keyring

FileVault stores individual named secret values in a V2 encrypted vault unlocked with a
FileVault passphrase. KeyringVault delegates individual secrets to an accepted OS
keyring. See {doc}`secrets`.

## Local agent and secret delivery

The local agent holds unlocked FileVault sessions for processes running as the same OS
user. `secret run` delivers selected secret values to a child using an explicit channel.
See {doc}`agent` and {doc}`secret-delivery`.

## Terminology and boundaries

A configuration encryption password, FileVault passphrase, secret value, obscuring key,
and vault profile are not interchangeable. The profile is non-secret metadata selecting
a FileVault. VaultConfig is not remote secret management, a same-user process isolation
boundary, or a recovery service. See {doc}`security` and {doc}`vault-profiles`.
