# 14-day pilot delivery status

Owner target: release candidate by **18 December 2026**; evidence gates control
readiness. Qualification: 19 December–1 January; go/no-go: 2–4 January; conditional
partner onboarding: 5–8 January. Calendar dates do not waive missing evidence.

Implementation baseline: `d0e1d39385ea86370a53c0d61f18d2ff052c57b0`, fetched from
the exact repository/commit in the owner's supplied plan. Work is isolated in
branch `impl/pilot-cancellation-20261205`; the original dirty checkout is preserved.
The owner explicitly authorized this Codex session's implementation ownership and
suspended its former model-metering restriction. No external model was invoked.

P1 repair follow-up: the owner subsequently requested independent GPT-6 Luna
review. Repair `0b911a7` rejects currently configured runner keys even when
presence still contains an earlier key. Local execution of the required
PostgreSQL job shell steps passed **23 tests with zero skips**; Luna's bounded
read-only review found no additional issues and did not rerun pytest. The branch
and draft PR remain on hold. Hosted Actions has not run for the unpushed repair.
See [the finding and repair](P1-RECOVERY-CURRENT-KEY-FINDING.md) and
[current evidence](evidence/2026-12-05-recovery-current-key/REPORT.md).

| Target | Deliverable | Current disposition / next exit evidence |
|---|---|---|
| 5 Dec | One repo, pytest profile, runner, owners | **BLOCKED** on the owner's non-secret pilot repository and authorized host/role references. No partner choice is invented. |
| 6 Dec | Fixed candidate, PostgreSQL, pass/fail fixtures | **LOCAL_INTEGRATION_TESTED** at the cited baseline plus this branch. PostgreSQL runs with a non-owner/non-BYPASSRLS role; passing/failing guest protocol fixtures tested. Candidate freeze remains open. |
| 7 Dec | Authorized KVM access and artifact pins | **BLOCKED**. WSL device presence is not an authorized/provisioned real pilot host. Kernel/rootfs, Firecracker/jailer inventory and digests are still required. |
| 8 Dec | Real boot, handshake, read-only exact source | Existing implementation and local synthetic protocol tests; **real host NOT_PROVEN**. |
| 9 Dec | Independent measured host observation | Verifier/publisher interfaces exist; **BLOCKED** on separately operated live observer and its measured output. |
| 10 Dec | Production signing challenge and trust distribution | Existing external KMS/HSM adapter interface; **BLOCKED** on operator-provisioned real adapter and pinned public keys. No private key is requested in chat. |
| 11 Dec | CLI-to-receipt and second-machine verification | Existing fixture-backed path; **real end-to-end NOT_PROVEN**. |
| 12 Dec | Cancellation and independently confirmed terminal state | Implemented on this branch; PostgreSQL and signed worker tests. See task evidence and cancellation runbook. **Real-host cancellation NOT_PROVEN**. |
| 13 Dec | Stale fencing and cleanup-gated recovery | Implemented on this branch, including original-key pinning across rotation and RLS proof. **Real-host crash/restart recovery NOT_PROVEN**. |
| 14 Dec | Measured quotas, CPU/memory/disk/output/deadline/egress | Admission quota fixtures verified. **Real runtime enforcement NOT_PROVEN**; measure all limits on the host, including failure and cleanup behavior. |
| 15 Dec | Verified QA failure, tampering, uncertain cleanup | Existing evidence/offline tamper tests and new recovery negative tests. **Real-host negative matrix NOT_PROVEN**. |
| 16 Dec | Installation, health, custody, rollback, stop | Existing bootstrap/CLI; cancellation upgrade/rollback/emergency-stop runbook added. **Clean installation and full operations rehearsal NOT_PROVEN**. |
| 17 Dec | Clean environment, second operator | **NOT_STARTED** pending pilot host and operator. Record actual commands, hashes, results and blockers. |
| 18 Dec | Frozen candidate or honest preview | **NOT_READY**. Until real host, independent observation, real signing and separate-machine verification pass, disposition is fixture-backed preview. No release/deployment/merge was performed. |

Source status and earlier test provenance remain in
[DECISIONS-AND-STATUS.md](DECISIONS-AND-STATUS.md). This table does not turn the
author's checks into independent acceptance. See
[the task contract](PILOT-14DAY-CANCELLATION-CONTRACT.md),
[operations](CANCELLATION-AND-RECOVERY.md), and
[test evidence](evidence/2026-12-05-cancellation/REPORT.md).
