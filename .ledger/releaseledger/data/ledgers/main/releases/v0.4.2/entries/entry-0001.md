---
schema_version: 2
object_type: release_entry
versioning:
  schema_version: 1
  revision: 1
entry_id: entry-0001
release_version: v0.4.2
kind: changed
summary: Improved FileVault permission diagnostics with structured error details and
  path checks before the passphrase prompt
status: accepted
audience: null
scopes: []
source_refs:
- git:300d300c6922c2c27f7473f6601ca33287eab0c9
paths:
- docs/examples/synology-backup.md
- docs/secrets.md
- docs/security.md
- docs/troubleshooting.md
- tests/test_secret_cli.py
- tests/test_secrets_file.py
- vaultconfig/secret_cli.py
- vaultconfig/secrets/errors.py
- vaultconfig/secrets/fileio.py
issues: []
prs: []
sources:
- git:300d300c6922c2c27f7473f6601ca33287eab0c9
contributors:
- '@holgern'
breaking: false
internal: false
order: 1
---
