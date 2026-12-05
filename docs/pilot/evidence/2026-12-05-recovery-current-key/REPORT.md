# P1 current-runner recovery-key repair

Owner: the active Codex implementation session. GPT-6 Luna completed a separate
bounded read-only review; this author report is not independent sign-off.

Finding base: `3ec0a2ecea264d9767cc996d88b6695335c39f62`.
Repaired implementation: `0b911a7b55db04503454b8a7c4151e87a714e0cc`.
Branch: `impl/pilot-cancellation-20261205`. Date: 5 December 2026.
Push and draft PR remain on hold.

## Finding and repair

The initial implementation discarded the current registry during recovery.
Its earlier rotation test refreshed runner presence, so it missed a
configuration-only key rotation. With a lease issued to A and presence still A,
a newly configured B could pass the cleanup signer separation check.

The repair retains the validated registry and adds **all currently configured
runner public-key fingerprints** to the deny set. Original lease keys, current
assignment key, presence key and configured receipt key remain excluded. This
also prevents a runner in another project from acting as an independent observer.
There is no API, schema, worker, cryptographic format or lifecycle change.

## Reproduction and targeted regression

Before the production fix, the newly added tests failed twice against the
finding base: recovery returned HTTP 200 where HTTP 422 was required. These
were new regression tests against uncommitted test additions, not a claim that
the old base already contained these tests. The test file is now pinned in the
repair commit. Both cases rotate only the configuration and explicitly check
that presence remains A; no runner request refreshes it.

After the minimal repair, the entire cancellation/recovery suite passed:
**8 passed, 0 failed/errors/skipped**, exit 0, on the isolated PostgreSQL 18.6
forced-RLS development database. The tests verify no fence advance or resolution
on rejection, the correct error code, and success with a separate observer key.
The red and green JUnit artifacts are retained here.

Actual targeted commands (from `apps/control-plane`, with the isolated
`WORKFLO_TEST_POSTGRES_URL` configured):

```text
python -m pytest -q tests/test_m1_cancellation_postgres.py -k current_runner_key --tb=short --junitxml=/tmp/workflo-p1-current-key-red.xml
python -m pytest -q tests/test_m1_cancellation_postgres.py --tb=short --junitxml=/tmp/workflo-p1-current-key-green.xml
```

## Required PostgreSQL job

Executed the **four checked-in `postgres-m1` shell steps**, including its
zero-skip XML guard, locally with the job's pinned PostgreSQL 16.16 image and a
pinned Python 3.11 image. Source came from a tracked-only Git archive of the
repair commit. The job's bootstrap and non-owner runtime-role grants ran on a
fresh, task-owned database. Containers were removed after the run.

Result: **23 passed, 0 failures, 0 errors, 0 skipped**, pytest exit 0 and the
zero-skip guard exit 0. `postgres-m1.xml`, `job-result.json`, exact Docker/job
commands and bounded step transcripts retain the evidence. Python reported
3.11.18 and the server reported PostgreSQL 16.16. The local psql client was 15.20.
Text transcripts normalize line endings and trailing terminal whitespace for
Git review; exit statuses and the JUnit results are preserved.

This is **LOCAL_CONTAINER_JOB_STEPS**, not hosted GitHub Actions. The checkout
and Python setup actions were represented by the exact tracked source archive
and Python container. No source was uploaded and no GitHub workflow was
dispatched. No environment limitation was converted into a skipped pass.

Other checks: `ruff check --output-format concise` on the two changed Python
files passed; `git diff --check` passed. No unrelated full suite was represented
as rerun for this two-line production repair. Earlier evidence remains bound to
its original implementation SHA; its old binaries are not labelled as builds
of this repair.

## Independent review

The owner-requested `gpt-6-luna` reviewer completed read-only review of the exact
repair commit against the finding base. Result: **no additional findings in the
bounded repair scope**. It reviewed the production diff, new regression cases,
trust configuration and the local job result/commands/XML/transcript. It did
not independently execute pytest or the WSL reproduction. See
`INDEPENDENT-REVIEW.md` for the separate review statement and its limits.

## Release disposition

The P1 finding is repaired, author-tested and independently source-reviewed.
Owner disposition remains separate. Push/PR remain held for a subsequent owner
decision. Real Firecracker/KVM qualification,
independent live observation, production KMS/HSM signing, measured resource and
egress fault qualification, and separate-machine verification remain explicitly
**INCOMPLETE / NOT PROVEN**. This report makes no pilot-release acceptance claim.
