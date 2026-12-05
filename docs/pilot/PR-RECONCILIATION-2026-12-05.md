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
