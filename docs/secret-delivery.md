# Deliver secrets to child processes

Use `vaultconfig secret run` when a child program needs secrets without putting values
in command arguments. Set up a FileVault and its named entries first, or unlock an
agent-enabled profile as described in {doc}`agent`.

## Security model and execution

All required secrets are resolved before child creation. Missing secrets, a locked
agent, or other resolution failures prevent the child from starting. The command
executes without a shell and secret values are never substituted into argv. The child
exit code is propagated; SIGINT, SIGTERM and available SIGHUP and SIGQUIT signals are
forwarded. The child can retain, log, or transmit anything it receives.

## Choose a delivery channel

| Channel         | Visible to child | Typical leak surfaces                         | Portability               | Cleanup             |
| --------------- | ---------------- | --------------------------------------------- | ------------------------- | ------------------- |
| Environment     | yes              | descendants, diagnostics, process environment | high                      | process lifetime    |
| Stdin           | yes              | child handling and logging                    | high                      | stream consumed     |
| File descriptor | yes              | child process                                 | POSIX with `memfd_create` | descriptor lifetime |
| Runtime file    | yes              | filesystem readers and child                  | broad                     | unlink after child  |

Use `--env NAME=secret` for environment, `--stdin secret` for one stdin secret,
`--fd FD=secret` for an inherited descriptor, or `--runtime-file NAME=secret` to supply
a path in an environment variable. Runtime files are private and unlinked after the
child exits. Unlinking is not secure erase.

```bash
vaultconfig secret run --vault backup --agent-required \
    --env GH_TOKEN=github/personal -- github-backup
vaultconfig secret run --vault backup --agent-required \
    --stdin imap/password -- mbsync -a
vaultconfig secret run --vault backup --agent-required \
    --fd 3=signing/key -- signer
```

## Require an agent or volatile runtime

`--agent-required` uses a named profile and fails closed rather than prompting or
falling back. `--require-volatile-runtime` requires `--runtime-file` and Linux mount
verification of `tmpfs` or `ramfs`. It fails if volatility cannot be verified; even
verified volatile storage does not guarantee erasure. Check the exit status and consult
{doc}`troubleshooting` on failure. See {doc}`security` for trust boundaries.
