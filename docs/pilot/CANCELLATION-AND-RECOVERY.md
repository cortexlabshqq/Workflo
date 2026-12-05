# Pilot cancellation and recovery operations

This is the M1-specific API contract. It does not amend the frozen V1 lifecycle
or grant receipt-signing authority. Sensitive changes require independent review
before acceptance. Tests use synthetic observers and keys.

## Upgrade safely

1. Drain the pilot runner and stop new submissions. Retain any active lease and
   its artifacts; do not delete rows or reclaim a slot merely because it expired.
2. Back up PostgreSQL using the installation's existing backup mechanism. Record
   the running code SHA and image/public-key fingerprints.
3. As the separate schema-owner role, run `python -m app.db.bootstrap_schema`
   from `apps/control-plane`. This creates `m1_attempt_resolutions` and applies
   forced project RLS. Grant the non-owner API runtime role `SELECT, INSERT,
   UPDATE` on the new table. The existing strict dispatch/lease/progress grants
   remain required. No runtime superuser, ownership, or BYPASSRLS grant is needed.
4. Upgrade the worker and API together. The additive completion status
   `cancelled` is recognized only by the upgraded M1 API; an older worker stops
   on cancellation as lease loss and may leave no completion record.
5. Configure `M1_EVIDENCE_OBSERVER_KEY_PATH` with the independent observer's
   Ed25519 **public** PEM. Keep observer, runner, assignment and receipt signing
   authority separate. Production private keys remain outside this checkout.
6. Leases issued before this upgrade lack durable original key fingerprints.
   They remain fenced: automated recovery returns unavailable. Finish/drain them
   under the old installation's approved host procedure before upgrading; do not
   fabricate key history or backfill a supposed clean result.

## Cancel

Use `workflo cancel <run-id> [--json]`. It uses the authenticated personal project
and `POST /v2/runs/{run_id}/cancel` with `workflo:runs:create` authority. Retries
are idempotent; cross-project IDs return 404. A recorded immutable worker
completion wins over a later cancellation request (409).

| Situation at the serialized cancellation decision | State and action |
|---|---|
| No assignment lease was issued | `CANCELLED`; no sandbox could have been authorized. The queue entry cannot be claimed and no longer consumes pending quota. |
| Lease exists, including before the first heartbeat | `CANCEL_REQUESTED`; signed heartbeats tell the worker to stop. The worker finishes host teardown and reports `cancelled`, QA `not_run`. |
| Worker acknowledged stopping | Still `CANCEL_REQUESTED`. A worker report cannot establish independent cleanup or release capacity. |
| Worker disconnected, revoked, crashed or lease expired | Keep the slot fenced. Do not provision another attempt there until the independent cleanup procedure passes. |
| Independent cleanup accepted | `CANCELLED`; retain the old lease, advance its fence, and release capacity. |

Use `workflo status <run-id> --json` to inspect the state and
`workflo evidence <run-id> --json` for the separately labelled worker report.
Cancellation never supplies a verified QA finding or a trusted completion
receipt. The API refuses receipt publication for a cancelled run even if a file
appears in the publication directory.

## Recover a fenced slot

First stop/drain the runner at the host according to the installation's approved
procedure. Independently check all eight resource checks: VMM exited, VM stopped,
cgroups removed, network namespace removed, disk destroyed, sockets closed,
capabilities expired, and process scope empty. A boolean supplied by the worker
is not an independent measurement. Preserve failure evidence. If any check is
unknown or fails, leave the slot fenced.

The observer creates `AttemptCleanup` from
`workflo_schema.contracts.m1_recovery`. It binds the exact project, run, attempt,
sandbox, runner and **original** lease fencing token to a redacted
`TeardownVerificationV1` with all eight checks. Its canonical observation includes
`format = m1-attempt-cleanup-v1` and no diagnostic paths or free-form check details.

Sign these exact bytes through the separately controlled observer adapter:

```text
UTF8("workflo-m1-attempt-cleanup-v1") || NUL || canonical_bytes(observation)
```

The envelope is `{observation, key_id, signature}`. `key_id` is `sha256:` followed
by the hash of the raw 32-byte observer public key; `signature` is the standard
base64 encoding of the raw 64-byte Ed25519 signature. Generate signing material
outside the API, worker and model environment. This runbook deliberately supplies
no command that fabricates host measurements.

An operator with explicitly consented `workflo:runners:manage` authority submits
the envelope to `POST /v2/runs/{run_id}/recovery`. Ordinary run tokens, API keys,
runner credentials and cross-project operator tokens cannot authorize this call.
The observer public key must differ from both the original lease's runner and
assignment keys, their currently configured identities, and the configured
receipt key. Key rotation does not turn a retired runner key into an observer.

Recovery accepts a measurement only after immutable worker completion, or after
lease expiry when no completion exists. It must also follow the cancellation
request and any recorded worker teardown, and cannot be from the future. The
observer instance must differ from the worker teardown producer.

Success returns `{run_id, attempt_id, state, slot_released: true}`. Replaying the
same statement is idempotent; a different statement after release conflicts.
Lease history, signed proof and its digest remain in PostgreSQL under RLS. All
old heartbeats/completions, including a previously accepted completion replay,
are fenced. A new run receives a different attempt and sandbox.

For a non-cancelled run, cleanup recovery alone makes no runtime or QA trust
claim. Lost work becomes `INFRASTRUCTURE_FAILED`, failed execution remains
`EXECUTION_FAILED`, and a reported workload remains `VERIFYING_TEARDOWN` until
the separate evidence/receipt path establishes its full claims.

## Rollback and emergency stop

Stop admission and drain/stop workers before rolling back. Keep the additive
table, lease history, cancellation records, observer statements and evidence.
Do not run an older binary against outstanding cancellation requests without
operator review: an older claim service does not understand released slots.
An emergency stop is an operational action, not proof of cleanup. Independently
observe teardown before releasing any slot. No automatic retry is introduced by
this change.

## Qualification still required

Run the supplied plan's cancellation-before-provisioning, cancellation-during-
execution, heartbeat loss, worker restart, host restart and uncertain-cleanup
scenarios on the authorized pilot host. Verify both passing and failing QA
receipts from a separate machine. WSL, synthetic observers, PostgreSQL tests and
the author test report cannot satisfy real Firecracker/KVM acceptance.
