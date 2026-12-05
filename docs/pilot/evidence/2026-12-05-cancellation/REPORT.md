# Cancellation and recovery author-test evidence

**Disposition: LOCAL_INTEGRATION_TESTED; NOT ACCEPTED / NOT RELEASE READY.**

Base: `d0e1d39385ea86370a53c0d61f18d2ff052c57b0`.
Tested implementation: `8458c539bf572a2a7dd5dbb6f631b45405252752`.
Branch: `impl/pilot-cancellation-20261205`. Date: 5 December 2026.
Implementer: this Codex session, owner-authorized. No second agent, paid model
API, deployment, merge, release publication or production credential access.
Independent sensitive-change review and owner acceptance remain open.

## What changed and why

- Replaced the `/v2/runs/{id}/cancel` stub with durable, scoped, idempotent
  cancellation. An unclaimed attempt becomes `CANCELLED`; a claimed attempt
  remains `CANCEL_REQUESTED` until independent cleanup is verified.
- Signed heartbeats deliver stop intent. The worker stops provisioning/work,
  completes teardown and submits an immutable `cancelled`/`not_run` observation.
  Neither that observation nor an expired lease releases the slot.
- Added operator-only recovery requiring an independently signed cleanup
  statement bound to the exact project/run/attempt/sandbox/runner/fence.
  All eight teardown checks must pass after completion or expiry. Recovery
  retains lease history, advances the fence, and rejects old updates/replays.
- Pinned original runner/assignment public-key fingerprints when issuing each
  lease. Retired keys cannot become observers after rotation. Older leases
  lacking this history remain fenced rather than acquiring invented provenance.
- Added project RLS for resolution history, excluded resolved work from quota,
  refused cancelled-run receipts, and exposed native `workflo cancel`.
- Added mandatory PostgreSQL CI coverage, pinned its public PostgreSQL 16.16
  image digest, and rejected skipped integration checks. Git attributes preserve
  LF for shell/Go files and Go module manifests across Windows/WSL checkouts.
- Added upgrade/recovery/rollback/emergency-stop instructions and a delivery
  tracker distinguishing local evidence from real-host qualification.

## Verification results

All commands below exited 0 in their final run. `*.command.json`, `*.log`, and
JUnit XML retain exact commands/results for the main suites. No failing test was
skipped, weakened, marked xfail or changed to continue-on-error.

| Check | Actual final result |
|---|---|
| Control plane, `python -m pytest -q -ra --tb=short --junitxml ...` with `WORKFLO_TEST_POSTGRES_URL` | **206 passed, 0 failed/errors/skipped**. Real PostgreSQL 18.6; runtime `workflo_runtime`, non-owner, NOSUPERUSER/NOBYPASSRLS, forced project RLS. Includes ordinary SQLite compatibility tests and the real PostgreSQL cases. |
| Worker host, same pytest invocation from `worker` | **157 passed, 0 failed/errors, 6 skipped**. Four KVM prerequisites unproven; two guest UID cases rerun separately below. |
| Pinned pytest protocol guest UID cases, Linux root identity, `pytest -q tests/test_m1_pinned_source.py -k pinned_pytest_protocol --basetemp=/tmp/workflo-pilot-20261205-guest-tests --tb=short` | **2 passed, 7 deselected**, exit 0. Real Git/pytest subprocesses run as UID 65534 with no-new-privileges and parent-only environment excluded. VMM/network are fakes: this is not VM isolation proof. |
| Schema suite | **312 passed, 0 failed/errors/skipped**; 3 existing warnings. |
| Sandbox-isolation/receipt compatibility suite | **87 passed, 0 failed/errors/skipped**. |
| Native `go test -race -count=1 -json ./...` | **44 top-level tests/fuzz functions passed**, plus **48 passing subcases/seeds**; 0 failures or skipped tests. Three tested packages; command entrypoint has no tests. |
| `go vet ./...`; `go mod tidy -diff`; `gofmt -l cmd internal` | Exit 0; no module delta or formatting output. |
| New Python services/schema/test module `ruff check` | Exit 0. Existing untouched style debt is not certified by this result. |
| `python packages/workflo-schema/scripts/export_schemas.py --check` | Exit 0, **24 schemas current**. New M1 recovery wire types are additive; no existing schema export changed. |
| CI YAML parsing | Parses; new job requires real PostgreSQL tests and zero skips. **Hosted CI execution is separate from this local result.** |
| Native health integration against real local FastAPI | Exit 0; **45 probes with 15 concurrent clients passed**. Readiness, authentication and isolation remain unassessed by this health check. |
| Linux amd64, macOS arm64, Windows amd64 `CGO_ENABLED=0` cross-builds | Exit 0. Manifest binds binaries to the exact tested commit. Linux rebuilt byte-identically; Linux smoke checks pass and ELF has no interpreter header. Windows version and cancel-help smoke checks pass. macOS execution and clean-install acceptance are **NOT RUN**. |

Environment versions are recorded in `ENVIRONMENT.json`: Python 3.14.7,
Go 1.26.7, PostgreSQL 18.6, WSL2 Linux. These are development checks, not
reproducible guest-image provenance or proof for the CI Python 3.11/Go 1.25.5/
PostgreSQL 16.16 environment. Build archives are unsigned development artifacts;
`BUILD.json` and `BUILD-SHA256SUMS` record identity, not release authorization.

## Negative and concurrency evidence

The new PostgreSQL suite covers scoped 404s, concurrent idempotent cancel,
cancel/claim serialization, cancellation before the first heartbeat, quota
release for unclaimed work, live signed worker cancellation, operator consent,
active-lease recovery rejection, wrong project/sandbox/fence, forged/future/stale
statements, incomplete cleanup, runner-as-observer rejection, retired runner-key
rejection after rotation, concurrent idempotent recovery, conflicting recovery,
old heartbeat/completion rejection, different next attempt/sandbox, and RLS on
the signed resolution record. Existing evidence tests retain signature,
tampering, QA failure and receipt binding coverage.

## Problems found and resolved

1. New cancellation regressions initially failed: 2 API cases returned 503 and
   2 worker cases raised lease loss without cancellation reporting. Implemented
   the durable stop/report path; reruns passed.
2. An initial combined multi-package pytest invocation had 7 test-import
   collection errors from competing `tests` packages. Ran each package with its
   own working directory, as its suite expects; no product/test code changed.
3. Initial worker full run: 154 passed, 3 failed, 6 skipped. All three failures
   came from CRLF in `provision_firecracker.sh` after Windows checkout. Restored
   byte-for-byte HEAD LF contents and added `.gitattributes`; final suite passes.
   `go mod tidy -diff` similarly exposed CRLF-only module-file differences;
   normalization eliminated the delta without changing a dependency.
4. Initial receipt compatibility run: 52 passed, 10 failed, 25 errors because
   the local `sandbox-runtime` package was absent. Installed that repository
   dependency in the isolated environment; final 87 pass. No gate was weakened.
5. The GitHub connector could not access the supplied repository (404). The
   existing authorized GitHub CLI connection can read it; review handoff uses
   that connection. No credential values/stores were inspected.

## Remaining blockers and review

- Owner-selected pilot repository/profile, authorized Linux/KVM host and
  pinned kernel/rootfs/Firecracker/jailer artifacts have not been supplied.
- No independently operated live observer or real KMS/HSM adapter was used.
- Four KVM checks remain unproven. WSL device presence is not Gate B evidence.
- No real CPU/memory/disk/output/egress fault matrix, host-crash recovery,
  separately operated clean-machine rehearsal, or second-machine offline
  verification of a real run was performed.
- Independent security/release review remains open. This report is author
  verification, not independent approval or proof of defect-free code.

Follow `docs/pilot/14-DAY-DELIVERY-STATUS.md` for the remaining dated exits.
Until the external gates pass, retain the fixture-backed preview disposition.
