# Pilot cancellation and safe recovery task

Date: 5 December 2026. Base: `d0e1d39385ea86370a53c0d61f18d2ff052c57b0`.
Branch: `impl/pilot-cancellation-20261205`. Implementer: this Codex session,
explicitly authorized by the owner on 5 December to replace the former model
assignment and suspend session metering restrictions. No additional model APIs.

The supplied 14-day plan is the delivery scope. This task closes its local
cancellation/recovery implementation gaps. Real KVM, independently operated
observation, production signing and separate-machine qualification remain gates.

Allowed paths: M1 control-plane services/API/models/RLS and their tests; M1
schema modules and their tests; M1 worker and its tests; native Go CLI and its
tests; pilot documentation and task evidence; `.gitattributes` to preserve LF
in Linux shell scripts after the Windows checkout broke three existing tests.
The control-plane CI workflow is also allowlisted to require the real
PostgreSQL regression suite instead of silently skipping it in SQLite CI.
No V1 lifecycle, receipt wire
semantics, unrelated frontend/backend, deployment, credentials or release changes.

## Contract amendment (M1 only)

- Cancellation is durable and project scoped. An unclaimed attempt can become
  `CANCELLED` atomically because it has no execution authority or sandbox.
- A claimed attempt becomes `CANCEL_REQUESTED`, including before its first
  heartbeat. Heartbeats communicate cancellation while preserving time-limited
  authority to stop and report. Cancellation does not establish cleanup.
- A worker may report `cancelled` only with QA `not_run`; this never releases
  capacity or creates verified trust. Completion remains immutable/idempotent.
- Recovery requires an operator token and an independently signed, scoped
  cleanup statement. No lease is released on worker testimony or timeout alone.
  Retain lease history, increment its fence, and reject stale updates after
  recovery. No automatic retries or resumption of an old attempt.
- These additive M1 states do not change the frozen V1 canonical lifecycle.
  Receipt and observer signing identities stay separate from runner identity.

## Verification and stop conditions

Run focused regression tests before and after each slice, then affected full
schema, worker, control-plane and native Go suites; Go vet and formatting; Python
lint for changed files; PostgreSQL with forced RLS and a non-owner/non-BYPASSRLS
runtime role. Record commands, exit codes, counts, source and artifact digests.
Exercise duplicate/concurrent cancel, claim/cancel races, scope denial, heartbeat
cancellation, lease loss, expired/revoked/stale updates, forged/mismatched cleanup,
and uncertain cleanup retaining a fence. Independent human review is required
before acceptance of the sensitive changes. Author tests are not acceptance.

Stop dependent work on missing real host/artifacts/observer/signer; continue
local work. Do not weaken any gate, deploy, merge, or publish a release. Rollback
is this isolated worktree's base; preserve the original dirty checkout.
