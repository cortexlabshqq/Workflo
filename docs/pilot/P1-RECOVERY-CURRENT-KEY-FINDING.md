# P1: recovery must reject currently configured runner keys

Finding received: 5 December 2026, from the owner's independent review of
`3ec0a2ecea264d9767cc996d88b6695335c39f62`.
Assigned implementation owner: this owner-authorized Codex session.
Disposition: **release blocking; repair and independent review required**.
The push and draft PR are on hold. No whole-feature rejection is implied.

Recovery discards the registry returned by `trust.load()`. Its deny set contains
original lease keys and the presence key, but misses a new runner key that is
configured before presence refresh. Rotating A to B therefore permits B to act
as an observer when the observer public-key setting also points to B.

Repair task: retain the loaded registry and reject observer fingerprints matching
**any currently configured runner key**, as well as the existing original,
presence, assignment and receipt key exclusions. Presence freshness cannot grant
or remove this signing-role separation.

Base: `3ec0a2ecea264d9767cc996d88b6695335c39f62`.
Allowlist: `apps/control-plane/app/services/m1_recovery.py`,
`apps/control-plane/tests/test_m1_cancellation_postgres.py`, this finding,
pilot status documentation and a new bounded evidence directory. No V1, schema,
worker, signing adapter, deployment or release changes.

Acceptance: first reproduce a failing PostgreSQL regression (claim with A,
rotate configuration to B, make no runner request, reject B-signed cleanup).
Verify the slot/fence remain unresolved on rejection and an independent key
still succeeds. Run all six suites named by `postgres-m1` with real forced RLS
and zero skipped tests. Run the configured CI job locally if its container
runtime is available; distinguish local job execution from hosted GitHub CI.
Then request read-only independent GPT-6 Luna review if that endpoint works.
No independent sign-off may be inferred from author tests or endpoint failure.

Real KVM execution, live independent observation, real KMS/HSM signing,
resource/egress fault qualification and separate-machine verification remain
incomplete throughout this repair.
