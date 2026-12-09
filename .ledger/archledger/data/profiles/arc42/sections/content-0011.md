---
schema_version: 4
id: content-0011
kind: content
type: section
section: risks_and_technical_debt
title: Risks and Technical Debt
order: 110
status: accepted
version: 4
body_format: markdown
source_refs:
  - vaultconfig/config.py
  - vaultconfig/cli.py
  - vaultconfig/secrets/encrypted_file.py
  - vaultconfig/secrets/keyring_store.py
  - vaultconfig/agent/runtime.py
  - vaultconfig/agent/server.py
  - vaultconfig/secret_cli.py
  - docs/security.md
  - docs/examples/synology-backup.md
---

- **Runtime exposure:** Decrypted values exist in the calling process. Closing a
  file-vault session clears its mapping but cannot guarantee wiping Python strings or
  copies. Treat rendered output and child-process environments as disclosures when they
  include sensitive values.
- **Recovery:** A lost file-vault passphrase cannot be reset. Keep a protected encrypted
  backup and retain the passphrase under separate controls. Keyring availability and
  recovery depend on the OS backend.
- **Multi-file scope:** Manager-level encryption changes act on loaded entries.
  Auto-loading logs individual failures and can leave entries unloaded. Verify the
  expected file set and encryption status before and after a bulk change.
- **Agent trust boundary:** Same-user processes may be able to access the private agent
  socket or inspect its memory subject to OS controls. Use separate OS accounts for
  backup credentials and coding workloads. A child already given a secret may retain it
  after the agent is locked.
- **Runner disclosures:** Environment, stdout, stdin, descriptors, and runtime-file
  contents are visible to the receiving process. Downstream software may log or transmit
  them. VaultConfig does not use shell execution or secret argv substitution.
- **Deletion and memory:** Runtime files are unlinked after child termination, but
  unlinking is not secure deletion. Python cannot guarantee secure memory erasure.
- **Platform deployment:** The local agent and verified volatile-runtime policy are
  POSIX/Linux-specific. Synology DSM behavior must be confirmed on the target device;
  documentation provides a manual smoke checklist rather than claiming hardware tests.
