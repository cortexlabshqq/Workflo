# Dependency follow-up contract

Task: PR-TOOLING-20261205. Owner instruction authorizes review, repair, upload
and merge after verification. Base: `de99409a6dce2d463d8d59bb5f69518442fd0755`.
One implementation writer in `fix/tooling-followup-20261205`; independent GPT-6
Luna review is read-only. Session ownership/metering exceptions remain authorized.

Review the finite Dependabot batch #17–#21, preserving the reviewed heads in
merge ancestry. Scope: root and existing six TS package manifests,
`pnpm-lock.yaml`, `.github/dependabot.yml` only for the reproduced alias update
failure, the redundant `detail` initialization in
`packages/executor/src/health.ts`, and this report with bounded evidence under
`docs/pilot/evidence/2026-12-05-tooling-followup/`.
Follow-up diagnostic scope: `packages/executor/tests/adversarial.test.ts` to
record fixture-only cleanup command results on assertion failure. PR #20's
Windows run 47509850060 failed on `report.teardownVerified` before the actual
daemon PID assertion. Preserve both assertions and all timeouts. Diagnose any
recurrence from recorded commands; a passing retry alone is not a repair.
No API/schema/trust changes, new feature, deployment or release publication.

Reviewed inputs:

| PR | Head | Change |
| --- | --- | --- |
| #17 | `46ef6f8231b718d92c4453b281cf205a27ee1e15` | @eslint/js 10.0.1 |
| #18 | `7ce0e0d5e7fd41ba656cbc770c6928ccbef4926d` | eslint-config-prettier 10.1.9 |
| #19 | `b92bc74d89505a115bd277193c2eefb762190ac5` | globals 17.15.0 |
| #20 | `e92bedd1c00970f9deedec532bd3469fb9ac5172` | Prettier 3.10.1 |
| #21 | `a854a6e7e06106a1f230174558b2f51e7e368342` | Vite 8.4.1, six test packages |

Reproduced failures: #17's new recommended `no-useless-assignment` rule rejects
`let detail = ""` in health.ts. Both the fetch and catch paths assign before use.
Dependabot run 47509512794 attempted nonexistent
`typescript@npm:@typescript/typescript6@7.0.2`. Inspection of the public updater
established that `pnpm update typescript@7.0.2 --lockfile-only --no-save -r`
assigns a single version to distinct packages sharing the `typescript` manifest
key. Merely excluding a group cannot fix this recursive update.

Compatibility repair: hold automated `typescript` semver-major upgrades only.
TypeScript 7 removes the JavaScript API consumed by the root ESLint toolchain;
it cannot safely replace TypeScript 6 across the workspace. Minor/patch updates
remain enabled. Native dashboard compiler 7 and compatibility API 6 retain their
verified identities. Both full audits include these packages and development
dependencies; any advisory still fails CI. No audit exclusion or gate relaxation.
Dependabot's alias handling is not claimed to provide complete automated alias
upgrades; native major/compiler API migration requires a coordinated reviewed
change. Revisit the hold when the root API consumers support that migration.
See [Microsoft's TypeScript 7 release notes](https://devblogs.microsoft.com/typescript/announcing-typescript-7-0/)
and the captured updater failure. A new hosted updater run must establish that
the incompatible request is filtered while compatible updates are still checked.

Acceptance: frozen PNPM install; full workspace lint, typecheck and tests with
the existing real health probes; both full dependency audits; immutable source
review; fresh complete Linux/Windows and applicable hosted PR/main workflows.
Review the Vite migration guide and verify the six Vitest consumers together.
Do not treat deliberate CI09 failure-injection logs as failed final gates.

Rollback: revert the eventual integration merge. Stop rather than weaken a
mandatory assertion or gate. Real KVM, live observer, production signer,
measured limits/egress and separate-machine pilot acceptance remain incomplete.

## Verification recorded before upload

Implementation source: `57c565eed8434d48527a8824bc7134dc6a5ee605`.
Independent GPT-6 Luna source/log review found no blocking findings; it did not
run tests. Frozen install, seven lint tasks, seven typecheck tasks, seven test
tasks and both full audits exited 0 on a clean checkout at this source. The
tests total 192 passed, zero failed, one existing Linux-only skip on Windows.
The executor's 26 tests executed freshly, including real health probes,
snapshot-failure cleanup, and detached-daemon death. Six unchanged tasks reused
valid Turbo cache entries; the preceding complete uncached run also passed.

Logs, exact commands, review scope, original PR heads and source/evidence hashes:
[evidence packet](evidence/2026-12-05-tooling-followup/README.md).
Hosted PR/main and corrected dependency-updater verification are separate gates.
These local results are VERIFIED for the stated environment and scope; they
are not pilot ACCEPTED or proof of production microVM isolation.
