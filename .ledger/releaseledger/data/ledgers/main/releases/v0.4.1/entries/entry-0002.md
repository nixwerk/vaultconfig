---
schema_version: 2
object_type: release_entry
versioning:
  schema_version: 1
  revision: 1
entry_id: entry-0002
release_version: v0.4.1
kind: added
summary: Added a configurable minimum passphrase length to secret initialization and
  passphrase changes
status: accepted
audience: null
scopes: []
source_refs:
- git:f0fa6186411161a8cf62f4c978bd378a3445b0cb
paths:
- .ledger/ledger.toml
- .ledger/releaseledger/data/ledgers/main/events/events.jsonl
- .ledger/releaseledger/data/ledgers/main/releases/v0.4.0/entries/entry-0007.md
- .ledger/releaseledger/data/ledgers/main/releases/v0.4.0/release.md
- .ledger/verdictledger/.ledger-project.toml
- .ledger/verdictledger/config.toml
- README.md
- docs/agent.md
- docs/api.md
- docs/backup-recovery.md
- docs/cli-reference.md
- docs/cli.md
- docs/concepts.md
- docs/configuration.md
- docs/encryption.md
- docs/examples.md
- docs/examples/synology-backup.md
- docs/generate_cli_reference.py
- docs/index.md
- docs/installation.md
- docs/quickstart.md
- docs/secret-delivery.md
- docs/secrets.md
- docs/security.md
- docs/troubleshooting.md
- docs/vault-profiles.md
- examples/README.md
- examples/ini_config/README.md
- examples/toml_config/README.md
- examples/yaml_config/README.md
- tests/test_documentation.py
- tests/test_secret_cli.py
- vaultconfig/secret_cli.py
- vaultconfig/secrets/api.py
- vaultconfig/secrets/encrypted_file.py
- vaultconfig/secrets/keyring_store.py
issues: []
prs: []
sources:
- git:f0fa6186411161a8cf62f4c978bd378a3445b0cb
contributors:
- '@holgern'
breaking: false
internal: false
order: 2
---
