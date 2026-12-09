---
schema_version: 2
object_type: release_entry
versioning:
  schema_version: 1
  revision: 1
entry_id: entry-0001
release_version: v0.4.0
kind: added
summary: Added encrypted FileVault secrets and a locked-on-start local agent with
  controlled child-process secret delivery
status: accepted
audience: null
scopes: []
source_refs:
- git:02a6b163e6fe44174da0449c58dfd6ed4b65e128
paths:
- README.md
- docs/agent.md
- docs/cli.md
- docs/secrets.md
- docs/security.md
- tests/test_agent_cli.py
- tests/test_agent_protocol.py
- tests/test_agent_required.py
- tests/test_agent_runtime.py
- tests/test_agent_server.py
- tests/test_secret_cli.py
- tests/test_secret_run.py
- vaultconfig/agent/client.py
- vaultconfig/agent/errors.py
- vaultconfig/agent/protocol.py
- vaultconfig/agent/runtime.py
- vaultconfig/agent/server.py
- vaultconfig/agent/worker.py
- vaultconfig/agent_cli.py
- vaultconfig/secret_cli.py
- vaultconfig/secret_fd_exec.py
- vaultconfig/secrets/api.py
- vaultconfig/secrets/encrypted_file.py
- vaultconfig/secrets/keyring_store.py
- vaultconfig/vault_profiles.py
issues: []
prs: []
sources:
- git:02a6b163e6fe44174da0449c58dfd6ed4b65e128
contributors:
- '@holgern'
breaking: false
internal: false
order: 1
---
