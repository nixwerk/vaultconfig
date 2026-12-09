---
schema_version: 2
object_type: release_entry
versioning:
  schema_version: 1
  revision: 1
entry_id: entry-0002
release_version: v0.4.0
kind: security
summary: Secured agent frame handling with 64 KiB requests, 16 MiB responses, and
  a 250 ms stalled-client timeout
status: accepted
audience: null
scopes: []
source_refs:
- tl:task-0007
paths:
- tests/test_agent_protocol.py
- tests/test_agent_server.py
- tests/test_secret_run.py
- vaultconfig/agent/protocol.py
- vaultconfig/agent/server.py
issues: []
prs: []
sources:
- tl:task-0007
contributors: []
breaking: false
internal: false
order: 2
---
