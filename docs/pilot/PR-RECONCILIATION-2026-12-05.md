# PR reconciliation task

Owner instruction: push the reviewed pilot repair, review every open PR, repair
reproducible failures, and merge safe changes after verification. This explicitly
authorizes branch upload and code integration, not production deployment or
release acceptance. One implementation writer; retain the original dirty checkout.

Initial main: `131fae4dbd31c1319bd504b97931c3e4fc01a0b1`.
Initial open PRs: #2–#14 (13 PRs). The pilot integration is now #15.
Pilot repair source `0b911a7` had independent GPT-6 Luna source/evidence review;
the PostgreSQL job steps passed locally with 23 tests and zero skips.

Review authority: current PR head SHA, diff, maintainer release pins, CI and
focused local integration tests. Do not merge a moved head without re-review.
Do not override failed/pending mandatory checks or branch requirements. A
conditional publish job skipped on a PR is not a failed release gate.

Allowlist for dependency repairs: manifests and both pnpm/npm lockfiles; affected
TypeScript configurations; minimal Zod 4 compatibility changes in the existing
TS packages and their affected contract tests; existing CI dependency automation;
this ledger and bounded evidence. No new feature, source-directory migration,
credential change, trust relaxation, production deployment or release publication.
Read the installed Turbo docs before command/configuration changes.

Follow-up allowlist: `.gitattributes` for consistent dependency/config line endings;
`tests/verification/ci-09/postgres-child.mjs` for the reproduced Windows ESM import
failure. The Windows failure is fixed with Node's standard file-URL conversion;
PostgreSQL failures must still propagate. No test or release gate is disabled.

The now-running Windows executor suite exposed a detached daemon surviving
teardown. Extend the follow-up allowlist to the host-development cleanup in
`packages/executor/src/process-utils.ts`, its focused tests, and a Windows
workspace job in `.github/workflows/ci.yml`. Snapshot descendants before parent
termination on Windows as on Linux; reject failed/malformed snapshots and failed
liveness probes. Keep the existing real-daemon adversarial assertion intact.
This fixes development/test cleanup and makes no production isolation claim.

Security follow-up: the full dependency audit reproduced five advisories in
development tooling (production-only scan was clear). Update the root lint plugin
to its compatible 8.74.0 release and cross-spawn to patched 7.1.1, without audit
suppression or major-version overrides. The full audit then reports zero known
advisories. Add the dashboard toolchain identity/typecheck script to the allowlist:
`apps/dashboard/scripts/check-typescript-toolchain.mjs`. A clean npm install
exposed stale compiler alias metadata left by the lockfile merge; regenerate the
API entry without installed-module metadata, and require the intended API and
native compiler identities in both pnpm and npm CI paths.

Independent review of `135277f` found two additional P2 issues: Linux's shell
`kill -0` conflated EPERM with absence, and snapshot failure prevented cleanup
of known roots. Extend the allowlist to `packages/executor/src/lifecycle.ts` and
`packages/executor/tests/adversarial.test.ts` for those fixes. Use an errno-aware
Node probe (only ESRCH proves absence); always attempt known-root cleanup and
record unsuccessful verification when discovery or probing fails. Preserve the
real detached-daemon test and add a real pipeline snapshot-failure regression.

Audit both dependency trees in CI, including development dependencies and low
severity advisories. The standalone npm tree also required a compatible
minimatch refresh. No suppressions, ignore lists or softened thresholds are used.
Bare `tsc` can resolve the compatibility compiler in npm's bin layout; the
dashboard `typecheck` script explicitly checks and invokes the native TS7 binary.

Hosted Windows follow-up: the new job on `ed1c59e` failed before database suites
ran. Bounded startup diagnostics in `8f248b9` established the exact cause:
PostgreSQL rejects GitHub's administrator account when started directly. Use the
already-pinned Windows package's `pg_ctl` to start the test server with its
standard restricted token, and wait for verified CLI startup/shutdown. Do not
change host users, grant privileges, disable PostgreSQL's safety check or skip
database tests. The local evidence below remains bound to its recorded earlier
source; this test-infrastructure follow-up requires fresh local/hosted checks.

The restricted-token hosted run started the databases and passed the existing
detached-daemon assertion. Its new snapshot-failure test failed with the scenario
marker false. The marker was set only after auxiliary discovery, so an exception
from that discovery could be misreported as the scenario never running.
Set the marker at entry, before the auxiliary call. Keep the assertions requiring
known roots to be dead, an error teardown event and `teardownVerified:false`.
Add phase/report context to any precondition failure; do not relax an assertion,
change a timeout, retry away a failure or skip the test.

Overlapping PRs #3/#12 and #4/#11 are integrated with their original heads retained
in merge ancestry, then checked together in a final reconciliation PR. The newer
Lucide bot head requests 1.86.0; both package managers use that reviewed version.
TypeScript 7 supplies `tsc` via the `typescript7` npm alias; the official
`@typescript/typescript6` compatibility package supplies the JavaScript API for
Next and ESLint via `typescript`. Root/workspace compilers remain TypeScript 6.

Confirmed failures to repair:

- #2/#3/#4/#5 update dashboard npm state without the root pnpm importer.
- #11/#12 update pnpm state without the dashboard npm lockfile.
- #4/#11 expose the dashboard's obsolete ES5 target; #11 also exposes the changed
  TypeScript rootDir default for shared test helpers.
- #13 needs explicit Zod 4 record keys and removal of obsolete effect-wrapper
  introspection while preserving canonical schema behavior.
- #3 and #12 request the same Lucide version through different lockfile paths;
  reconcile them without undoing either package manager's verified state.

Required verification: frozen installs for both package managers; workspace
lint/typecheck/tests; schema parity; affected dashboard typecheck/build; native
and PostgreSQL checks for #15; fresh hosted PR/main checks after integration.
Record disposition, immutable heads, actual commands/results and merge SHAs.
Resolve confirmed failures, then rerun their exact checks. Unknown failures or
missing real prerequisites never become a pass.

Real Firecracker/KVM, live observation, production signer, measured limits and
separate-machine pilot qualification remain incomplete regardless of these merges.

<!-- REVIEW-RESULTS -->

## Review and integration evidence

| PR | Reviewed head | Disposition |
| --- | --- | --- |
| [#2](https://github.com/cortexlabshqq/Workflo/pull/2) | `e32a37f3897d153d589ba714e726eb72da77695d` | Merged `b73abba9ea35162cf654049a9a85ddb513487ab4` |
| [#3](https://github.com/cortexlabshqq/Workflo/pull/3) | `27f935fb9288a8e60a6615b0b5456e352c4222a8` | Included by preserved merge ancestry in final reconciliation |
| [#4](https://github.com/cortexlabshqq/Workflo/pull/4) | `f53fbb6e76dcee1b1052f988db887afcd2fa84f0` | Included by preserved merge ancestry in final reconciliation |
| [#5](https://github.com/cortexlabshqq/Workflo/pull/5) | `59170bd1e133f1816958a6c2cf055f13df7bf453` | Merged `700d46486b21efbe2761a6d28c4a7fc597f5fe36` |
| [#6](https://github.com/cortexlabshqq/Workflo/pull/6) | `db2049e31f52f953bf042305c9913320bc15db7d` | Merged `6f55aadd9ca79a745d0b310021580ad04e1ca582` |
| [#7](https://github.com/cortexlabshqq/Workflo/pull/7) | `16f0552744c2c548859d154353eeaffa8b1fa060` | Merged `4f3a7964fa54be5e0bd7614c25be1772cf6ca286` |
| [#8](https://github.com/cortexlabshqq/Workflo/pull/8) | `0fe99daf51a95faafd22391aaaf1d882dea41347` | Merged `7ef815c14b7b3fca2ce03cf15530ec3502c633fa` |
| [#9](https://github.com/cortexlabshqq/Workflo/pull/9) | `c55f82b04c40424ff9e4b025602003fc51f36adc` | Merged `dc5c70a237384488e7eaf2d931ea913f969adeee` |
| [#10](https://github.com/cortexlabshqq/Workflo/pull/10) | `f137aca5a0c9b45d3b243c3e2df7b12e563bb81d` | Merged `9aaba35a839dc6ec31877b78faab2c65ca6bf333` |
| [#11](https://github.com/cortexlabshqq/Workflo/pull/11) | `3c7e04193b8dfd2c7a67f2feb0c907770b071764` | Included by preserved merge ancestry in final reconciliation |
| [#12](https://github.com/cortexlabshqq/Workflo/pull/12) | `b4b224b8373e2f1e61744027f98984697ea3864e` | Included by preserved merge ancestry in final reconciliation |
| [#13](https://github.com/cortexlabshqq/Workflo/pull/13) | `8dd037f757242e5245023aefd033e3aeba0986ce` | Merged `d6e4dc9bfb32622279c8e6f51a4afcd4b11bcde5` |
| [#14](https://github.com/cortexlabshqq/Workflo/pull/14) | `c49141fec409b1d29b68a134bde80d31a32b8d72` | Merged `4b54a78fc394d335ab1c195be4fe009a2951fca5` |
| [#15](https://github.com/cortexlabshqq/Workflo/pull/15) | `c5099f27031485cf8beb05f8d08788198de2d6f4` | Merged `b3c8a0f290bffa92f3cbb2966ea4bd117732102d` |

All listed original PR heads had completed successful mandatory hosted checks;
only existing publish/main-only conditional jobs were skipped. Exact check URLs,
conclusions, heads and merge results are in [the review records](evidence/2026-12-05-pr-reconciliation/pr-review-records.json).
The remaining overlapping heads are retained in the final integration ancestry;
the combined PR must pass its own fresh hosted checks before merge.

Final implementation source: `a7f256a2026e54a1e27ca197f747eaf09007a76c`. Independent source review
found no residual findings after two P2 repairs; it did not execute tests.
Local Windows verification: 192 Vitest tests passed, zero failed, one existing
Linux-only test skipped; seven workspace test tasks succeeded. Seven lint and
seven typecheck tasks passed. Clean npm install, explicit compiler/API identities,
dashboard typecheck/lint/build and both complete dependency audits passed.
Unchanged-package Turbo cache reuse is disclosed in the logs. The hosted Linux
and Windows checks are separate clean-checkout verification.

Evidence: [local results](evidence/2026-12-05-pr-reconciliation/local-results.json),
[independent review](evidence/2026-12-05-pr-reconciliation/INDEPENDENT-REVIEW.md),
and [source blob hashes](evidence/2026-12-05-pr-reconciliation/SOURCE-SHA256SUMS).
The source manifest hashes committed Git blobs at the source SHA, not Windows
checkout line-ending transformations.

Existing lint peer-range warnings remain visible; no peer-check bypass or lint
rule suppression was added. Every actual failed check was repaired and rerun.
An intermediate bare `tsc` selected the compatibility compiler; final native7
checks explicitly invoke and assert the intended compiler identity.

Rollback: revert the final reconciliation merge as one integration change;
no database migration, deployment, release publication or trust-key rotation is
part of this batch. Reverting cancellation/recovery separately must preserve its
cleanup fence. Real KVM, live observer, production signing, measured limits/egress
and separate-machine pilot qualification remain incomplete and unaccepted.
