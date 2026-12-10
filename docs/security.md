# Security model

VaultConfig provides distinct mechanisms for configuration obscuring, configuration-file
encryption, and secret storage. Choose by purpose. None protects a value from a process
that is already authorized to read it while in use.

## Compare the mechanisms

| Mechanism                     | Protects                                                                       | Does not protect against                                               |
| ----------------------------- | ------------------------------------------------------------------------------ | ---------------------------------------------------------------------- |
| Obscuring                     | Casual viewing of selected strings                                             | Anyone who can access the file and the package or obscuring key.       |
| Configuration-file encryption | Complete configuration bytes at rest                                           | A compromised process or user after decryption.                        |
| FileVault                     | Named secret entries in an encrypted file at rest                              | A process or user that can access an unlocked vault.                   |
| OS keyring                    | Storage delegated to an accepted native keyring                                | A compromised authorized session or the keyring's own policy limits.   |
| Local agent                   | Repeated same-user access after a manual unlock                                | Other processes inside the same-user trust boundary.                   |
| `secret run`                  | Avoids putting a secret in child argv and selects an explicit delivery channel | A child process that retains, logs, or transmits a secret it receives. |

## Security invariants

| Boundary  | Invariant                                                                   |
| --------- | --------------------------------------------------------------------------- |
| FileVault | Caller-side policy is not persisted; existing vaults remain unlockable.     |
| Agent     | Starts locked and trusts processes running as the same OS user.             |
| Delivery  | Secrets are resolved before child creation and never substituted into argv. |
| Recovery  | Lost FileVault passphrases cannot be recovered.                             |

## Threat model and non-goals

VaultConfig is designed to reduce exposure of local configuration and secret files at
rest, and to make secret delivery channels explicit. It is not a boundary against a
compromised application, a process running as the same authorized OS user, an
administrator or root user, or malware that can inspect process memory. It does not
provide remote secret management, shared access control, secure deletion, guaranteed
memory erasure, or recovery of lost passphrases.

## Obscuring

Obscuring is reversible concealment. It is not encryption and is not secret storage. The
implementation uses AES-CTR with a random 16-byte IV and URL-safe Base64. The default
obscuring key is part of the package, and the format does not authenticate the concealed
value. Schema-marked strings and explicit CLI `--obscure` values are concealed for
display, not protected from someone with access to the data and key. A custom key does
not change this boundary.

## Configuration-file encryption

The V1 configuration-encryption format uses NaCl SecretBox (XSalsa20-Poly1305), which
authenticates ciphertext. It derives its key with PBKDF2-HMAC-SHA256 using 600,000
iterations and a random 16-byte salt. Each encryption uses a random 24-byte nonce. A
wrong password or modified ciphertext does not produce valid plaintext.

Encryption protects the complete configuration byte stream while stored. After loading,
the decrypted values are available to the application process. Password prompting,
supported password sources, and the grouped CLI workflow are documented in
{doc}`encryption`. A lost password cannot be recovered.

## FileVault and OS keyring

V2 FileVault uses Argon2id and NaCl SecretBox. New vaults default to 2 operations and 64
MiB of memory. The parser bounds stored KDF settings to 2 to 10 operations and 19 to 256
MiB before deriving a key. The envelope is limited to 16 MiB, plaintext to approximately
12 MiB, and the vault to 4096 entries. Secret names and values are encrypted. The
format, KDF settings, salt, and entry count remain visible. Exact lifecycle, name
limits, and passphrase policy are in {doc}`secrets`.

A FileVault passphrase is checked against the configured caller-side minimum when a
vault is initialized or its passphrase is changed. The default minimum is 12 characters
and the policy is not stored in the envelope. Opening an existing vault does not impose
a new minimum on its existing passphrase. The independent hard limit is 4096 UTF-8
bytes, and no Unicode normalization is applied. Argon2id slows offline guessing but does
not make a short, low-entropy PIN equivalent to a strong passphrase.

`KeyringVault` delegates to Secret Service, KWallet, macOS Keychain, or Windows Vault.
VaultConfig rejects plaintext and composite fallback backends and does not silently
store data elsewhere. Installing the Python `keyring` extra does not configure or unlock
the OS service. Keyring access and recovery depend on the operating system, backend, and
user session.

Neither backend protects decrypted values from code that can access them during use. A
lost FileVault passphrase and lost OS keyring data have no VaultConfig recovery path.

## Filesystem behavior and concurrency

On POSIX, configuration writes use private temporary files with mode `0600` and atomic
replacement. FileVault path safety covers every directory component leading to the
vault. The containing directory must be owned by the current user and have mode `0700`.
An intermediate group- or world-writable directory is rejected unless it has the sticky
bit, because a writable ancestor can allow another user to rename, replace, or redirect
path components even when the final directory is private. FileVault rejects symlinks.
Vault files and safe regular lock files must be owned by the current user with mode
`0600`. These checks use POSIX ownership and mode bits; DSM ACL policy is not evaluated.
Windows ACLs are not audited or changed by the FileVault backend, so protect the vault
directory with Windows permissions.

FileVault locks modifications and compares the on-disk revision with the unlocked
session before committing. A stale session raises `VaultConflictError` rather than
silently overwriting a newer update. Manager operations that update multiple
configuration files stage temporary files and use backups with best-effort rollback.
They are not a single atomic directory transaction. Temporary cleanup, unlinking, and
rollback cannot guarantee physical erasure on SSDs, snapshots, or copy-on-write
filesystems.

## Local agent trust boundary

The optional agent is POSIX-only. It starts locked, stores unlocked FileVault sessions
in memory after a manual passphrase entry, and uses a private Unix-domain socket with no
TCP or HTTP listener. The runtime directory is owner-only and the socket is mode `0600`.
The server verifies the peer user where the platform exposes peer credentials. Agent
access is by OS user, not by process or secret. A compromised process running as that
user is generally inside the trust boundary.

The protocol limits request frames to 64 KiB and response frames to 16 MiB. Accepted
socket connections have a 250 ms I/O timeout so a stalled partial frame cannot
indefinitely block other work or TTL expiry. These limits are implementation bounds, not
a substitute for OS-user isolation.

## Secret delivery

`secret get` reports presence without printing a value unless `--stdout` is requested.
Stdout can be captured by a terminal, pipeline, or caller. `secret run` resolves
requested values before starting the child, does not use a shell, and never substitutes
secrets into argv.

Delivery channels expose secrets differently. See {doc}`secret-delivery` for the channel
matrix, cleanup, and operational guidance. `--require-volatile-runtime` succeeds only on
Linux when `/proc/self/mountinfo` verifies the runtime directory is on `tmpfs` or
`ramfs`. It fails closed if the platform or mount cannot be verified. Even then,
VaultConfig cannot promise that other layers do not retain data.

## Memory, recovery, and platform limits

Closing a FileVault session clears its mutable mapping. Python cannot guarantee erasure
of immutable strings, passphrases, or previous copies. A child process may retain, log,
or transmit values it receives. Keep a protected encrypted backup of a FileVault and
store its passphrase separately. There is no password reset or recovery workflow.

FileVault permission checks differ by platform. The local agent requires POSIX sockets
and permissions. Volatile-runtime verification is Linux-only. Synology deployment
behavior must be tested on the target DSM device. See {doc}`examples/synology-backup`
for a deployment checklist.

Next:

- {doc}`configuration` for ordinary configuration and obscuring
- {doc}`encryption` for the configuration-encryption workflow
- {doc}`secrets` and {doc}`agent` for operational guides
